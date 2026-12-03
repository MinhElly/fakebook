import MediaImage from "./MediaImage";
import PostStats from "./PostStats";
import IconButton, { CloseIcon } from "@/components/ui/IconButton";
import { lazy, memo, Suspense, useCallback, useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router";
import { usePostActions } from "@/stores/postStore";
import { usePostCommentCount } from "@/stores/commentStore";
import { useFriendActions, useFriendStatus } from "@/stores/friendStore";
import { useOutsideClick } from "@/hooks/useOutsideClick";
import { getTimeAgo } from "@/utils/timeUtils";
import MediaGrid from "./MediaGrid";
import type { Post as PostType } from "@/types";
import { useAuth } from "@/providers/AuthProvider";
import keycloak from "@/services/keycloak";
import FacebookEmoji from "@/components/ui/FacebookEmoji";
import {
  emptyReactionSummary,
  removePostReaction,
  setPostReaction,
  type ReactionSummary,
  type ReactionType,
} from "@/services/reactionService";
import api from "@/services/apis";
import useRequireLogin from "@/hooks/useRequireLogin";

const PostMediaViewer = lazy(() => import("./PostMediaViewer"));
const CreatePostModal = lazy(() => import("./CreatePostModal"));
const CommentSection = lazy(() => import("./CommentSection"));
const PostDetailModal = lazy(() => import("./PostDetailModal"));
const ReactorsModal = lazy(() => import("./ReactorsModal"));
const PostHistory = lazy(() => import("./PostHistory"));

const LOC_REGEX = /\[LOC:(.+?)\](?:\n|$)/;
const BG_REGEX = /\[BG:(.+?)\](?:\n|$)/;
const EMOJI_CHAR_REGEX = /\p{Emoji_Presentation}|\p{Extended_Pictographic}/u;
const GRAPHEME_SEGMENTER =
  typeof Intl !== "undefined" && "Segmenter" in Intl
    ? new (Intl as any).Segmenter("en", { granularity: "grapheme" })
    : null;
const COMPACT_NUMBER_FORMAT = new Intl.NumberFormat("en", {
  notation: "compact",
  maximumFractionDigits: 1,
});
const VI_DATE_TIME_FORMAT = new Intl.DateTimeFormat("vi-VN", {
  weekday: "long",
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
});

function formatViDateTime(value: string): string {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "Invalid Date" : VI_DATE_TIME_FORMAT.format(date);
}

interface Props {
  post: PostType;
  isModal?: boolean;
  context?: "feed" | "profile";
  presentation?: "card" | "media";
  onReactionChange?: (summary: ReactionSummary) => void;
}

const REACTIONS = [
  { key: "like", unified: "1f44d", label: "Thích", color: "text-[#0F62FE]" },
  { key: "love", unified: "2764-fe0f", label: "Yêu thích", color: "text-rose-500" },
  { key: "haha", unified: "1f606", label: "Haha", color: "text-amber-500" },
  { key: "wow", unified: "1f62e", label: "Wow", color: "text-amber-500" },
  { key: "sad", unified: "1f622", label: "Buồn", color: "text-amber-500" },
  { key: "angry", unified: "1f621", label: "Phẫn nộ", color: "text-orange-600" },
];

const Post = memo(function Post({ post, isModal = false, context = "feed", presentation = "card", onReactionChange }: Props) {
  const navigate = useNavigate();
  const requireLogin = useRequireLogin();
  const [showHistory, setShowHistory] = useState(false);
  const [selectedMediaIndex, setSelectedMediaIndex] = useState<number | null>(null);
  const { user } = useAuth();
  const { deletePost, setToastMessage } = usePostActions();
  const commentCount = usePostCommentCount(post.id, post.comments);
  const friendStatus = useFriendStatus(post.authorId);
  const { sendRequest, cancelRequest } = useFriendActions();

  const [showComments, setShowComments] = useState(isModal);
  const [showMenu, setShowMenu] = useState(false);
  const [showEditModal, setShowEditModal] = useState(false);
  const [showDeleteModal, setShowDeleteModal] = useState(false);
  const [showReactionPicker, setShowReactionPicker] = useState(false);
  const [showDetailModal, setShowDetailModal] = useState(false);
  const [showReactors, setShowReactors] = useState(false);

  const [reactionSummary, setReactionSummary] = useState<ReactionSummary>(
    post.reactionSummary ?? emptyReactionSummary(post.id),
  );

  const reactionMutationPending = useRef(false);

  useEffect(() => {
    if (post.reactionSummary && !reactionMutationPending.current) {
      setReactionSummary(post.reactionSummary);
    }
  }, [post.reactionSummary]);

  const menuRef = useRef<HTMLDivElement>(null);
  const reactionTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const closeMenu = useCallback(() => setShowMenu(false), []);
  useOutsideClick(menuRef, closeMenu, showMenu);
  useEffect(() => () => {
    if (reactionTimer.current) clearTimeout(reactionTimer.current);
  }, []);

  const isOwn = post.authorId === user?.id;
  const isAdmin = keycloak.hasRealmRole("ROLE_ADMIN");
  const canDelete = isOwn || isAdmin;
  
  const showAddFriend = !isOwn && post.visibility === "PUBLIC" && friendStatus !== "friends";
  
  let displayContent = post.content || "";
  let bgGradient = null;
  let location = null;

  const locMatch = displayContent.match(LOC_REGEX);
  if (locMatch) {
    location = locMatch[1];
    displayContent = displayContent.replace(locMatch[0], "").trim();
  }

  const bgMatch = displayContent.match(BG_REGEX);
  if (bgMatch) {
    bgGradient = bgMatch[1];
    displayContent = displayContent.replace(bgMatch[0], "").trim();
  }
  
  // Calculate computed values from the server-backed summary.
  const myReaction = reactionSummary.myReaction?.toLowerCase() ?? null;
  const currentReaction = REACTIONS.find(r => r.key === myReaction);
  const totalLikes = reactionSummary.totalCount;
  const topReactions = Object.entries(reactionSummary.counts)
    .filter(([, count]) => count > 0)
    .sort(([, countA], [, countB]) => countB - countA)
    .slice(0, 3)
    .map(([type]) => type.toLowerCase());

  function handleAuthorClick() {
    if (post.authorId === user?.id) {
      navigate("/profile");
    } else if (post.authorId) {
      navigate(`/profile/${post.authorId}`);
    }
  }

  async function handleShare() {
    try {
      if (navigator.share) {
        await navigator.share({ title: `Bài viết của ${post.user}`, text: post.content });
      } else {
        await navigator.clipboard.writeText(post.content);
        setToastMessage("Đã sao chép nội dung bài viết.");
      }
    } catch (error) {
      if (!(error instanceof DOMException && error.name === "AbortError")) {
        setToastMessage("Không thể chia sẻ. Vui lòng thử lại.");
      }
    }
  }

  const postAction = useRef(false);
  const [postBusy, setPostBusy] = useState(false);
  async function handleSavePost() {
    if (!requireLogin() || postAction.current) return;
    postAction.current = true; setPostBusy(true);
    setShowMenu(false);
    try {
      const res = await api.post(`/services/postservice/api/posts/${post.id}/save`);
      if (res.data) {
        setToastMessage("Đã lưu bài viết vào mục Đã lưu.");
      } else {
        setToastMessage("Đã bỏ lưu bài viết.");
      }
    } catch (e) {
      setToastMessage("Có lỗi xảy ra, vui lòng thử lại!");
    } finally { postAction.current = false; setPostBusy(false); }
  }

  function handleUserClick(userId: string) {
    if (userId === user?.id) {
      navigate("/profile");
    } else {
      navigate(`/profile/${userId}`);
    }
  }

  const renderTaggedUsers = () => {
    const tagged = post.taggedUsers || [];
    if (tagged.length === 0) return null;

    if (tagged.length === 1) {
      return (
        <span className="font-normal text-[#526075]">
          cùng với{" "}
          <span onClick={() => handleUserClick(tagged[0].id)} className="font-semibold text-[#0F172A] hover:underline cursor-pointer">
            {tagged[0].name}
          </span>
        </span>
      );
    }
    if (tagged.length === 2) {
      return (
        <span className="font-normal text-[#526075]">
          cùng với{" "}
          <span onClick={() => handleUserClick(tagged[0].id)} className="font-semibold text-[#0F172A] hover:underline cursor-pointer">
            {tagged[0].name}
          </span>
          {" "}và{" "}
          <span onClick={() => handleUserClick(tagged[1].id)} className="font-semibold text-[#0F172A] hover:underline cursor-pointer">
            {tagged[1].name}
          </span>
        </span>
      );
    }
    if (tagged.length === 3) {
      return (
        <span className="font-normal text-[#526075]">
          cùng với{" "}
          <span onClick={() => handleUserClick(tagged[0].id)} className="font-semibold text-[#0F172A] hover:underline cursor-pointer">
            {tagged[0].name}
          </span>
          {", "}
          <span onClick={() => handleUserClick(tagged[1].id)} className="font-semibold text-[#0F172A] hover:underline cursor-pointer">
            {tagged[1].name}
          </span>
          {" "}và{" "}
          <span onClick={() => handleUserClick(tagged[2].id)} className="font-semibold text-[#0F172A] hover:underline cursor-pointer">
            {tagged[2].name}
          </span>
        </span>
      );
    }
    
    // Nếu tag hơn 3 người (4 người trở lên)
    return (
      <span className="font-normal text-[#526075]">
        cùng với{" "}
        <span onClick={() => handleUserClick(tagged[0].id)} className="font-semibold text-[#0F172A] hover:underline cursor-pointer">
          {tagged[0].name}
        </span>
        {", "}
        <span onClick={() => handleUserClick(tagged[1].id)} className="font-semibold text-[#0F172A] hover:underline cursor-pointer">
          {tagged[1].name}
        </span>
        {", "}
        <span onClick={() => handleUserClick(tagged[2].id)} className="font-semibold text-[#0F172A] hover:underline cursor-pointer">
          {tagged[2].name}
        </span>
        {" "}và{" "}
        <span className="font-semibold text-[#0F172A] hover:underline cursor-pointer">
          {tagged.length - 3} người khác
        </span>
      </span>
    );
  };

  function updateReactionSummary(summary: ReactionSummary) {
    setReactionSummary(summary);
    onReactionChange?.(summary);
  }

  async function pickReaction(key: string) {
    if (!requireLogin() || reactionMutationPending.current) return;
    reactionMutationPending.current = true;

    const requestedType = key.toUpperCase() as ReactionType;
    const previous = reactionSummary;
    const counts = { ...reactionSummary.counts };
    const isRemoving = reactionSummary.myReaction === requestedType;

    if (isRemoving) {
      counts[requestedType] = Math.max(0, counts[requestedType] - 1);
      updateReactionSummary({
        ...reactionSummary,
        totalCount: Math.max(0, reactionSummary.totalCount - 1),
        counts,
        myReaction: null,
      });
    } else {
      if (reactionSummary.myReaction) {
        counts[reactionSummary.myReaction] = Math.max(0, counts[reactionSummary.myReaction] - 1);
      }
      counts[requestedType] += 1;
      updateReactionSummary({
        ...reactionSummary,
        totalCount: reactionSummary.myReaction ? reactionSummary.totalCount : reactionSummary.totalCount + 1,
        counts,
        myReaction: requestedType,
      });
    }

    setShowReactionPicker(false);

    try {
      const authoritative = isRemoving
        ? await removePostReaction(post.id)
        : await setPostReaction(post.id, requestedType);
      updateReactionSummary(authoritative);
    } catch (error) {
      updateReactionSummary(previous);
      setToastMessage("Không thể cập nhật cảm xúc. Vui lòng thử lại.");
      console.error("Không cập nhật được reaction", error);
    } finally {
      reactionMutationPending.current = false;
    }
  }

  const onReactionMouseLeave = () => {
    reactionTimer.current = setTimeout(() => setShowReactionPicker(false), 300);
  }
  const onReactionMouseEnter = () => {
    setShowReactionPicker(true);
    if (reactionTimer.current) clearTimeout(reactionTimer.current);
  }

  function handleLikeClick() {
    setShowReactionPicker(false);
    if (reactionTimer.current) clearTimeout(reactionTimer.current);

    if (myReaction) {
      void pickReaction(myReaction); // Will delete it
    } else {
      void pickReaction("like"); // Will add it
    }
  }

  // Time formatter

  // Icon helper
  const getPrivacyIcon = (visibility: string) => {
    switch (visibility) {
      case "PRIVATE": return <svg className="w-3.5 h-3.5 text-[#526075]" fill="currentColor" viewBox="0 0 24 24"><path d="M18 8h-1V6c0-2.76-2.24-5-5-5S7 3.24 7 6v2H6c-1.1 0-2 .9-2 2v10c0 1.1.9 2 2 2h12c1.1 0 2-.9 2-2V10c0-1.1-.9-2-2-2zM9 6c0-1.66 1.34-3 3-3s3 1.34 3 3v2H9V6zm9 14H6V10h12v10zm-6-3c1.1 0 2-.9 2-2s-.9-2-2-2-2 .9-2 2 .9 2 2 2z"/></svg>;
      case "FRIENDS": return <svg className="w-3.5 h-3.5 text-[#526075]" fill="currentColor" viewBox="0 0 24 24"><path d="M16 11c1.66 0 2.99-1.34 2.99-3S17.66 5 16 5c-1.66 0-3 1.34-3 3s1.34 3 3 3zm-8 0c1.66 0 2.99-1.34 2.99-3S9.66 5 8 5C6.34 5 5 6.34 5 8s1.34 3 3 3zm0 2c-2.33 0-7 1.17-7 3.5V19h14v-2.5c0-2.33-4.67-3.5-7-3.5zm8 0c-.29 0-.62.02-.97.05 1.16.84 1.97 1.97 1.97 3.45V19h6v-2.5c0-2.33-4.67-3.5-7-3.5z"/></svg>;
      default: return <svg className="w-3.5 h-3.5 text-[#526075]" fill="currentColor" viewBox="0 0 24 24"><path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm-1 17.93c-3.95-.49-7-3.85-7-7.93 0-.62.08-1.21.21-1.79L9 15v1c0 1.1.9 2 2 2v1.93zm6.9-2.54c-.26-.81-1-1.39-1.9-1.39h-1v-3c0-.55-.45-1-1-1H8v-2h2c.55 0 1-.45 1-1V7h2c1.1 0 2-.9 2-2v-.41c2.93 1.19 5 4.06 5 7.41 0 2.08-.8 3.97-2.1 5.39z"/></svg>;
    }
  };

  const renderFacebookText = (text: string) => {
    if (!text) return text;
    try {
      if (GRAPHEME_SEGMENTER) {
        const segments = Array.from(GRAPHEME_SEGMENTER.segment(text), (segment: any) => segment.segment) as string[];
        return segments.map((char, i) => {
          if (EMOJI_CHAR_REGEX.test(char)) {
            const unified = Array.from(char)
              .map(c => c.codePointAt(0)?.toString(16))
              .join('-');
            return (
              <span key={i} className="inline-block mx-[1px] translate-y-[3px]">
                <FacebookEmoji unified={unified} size={20} />
              </span>
            );
          }
          return char;
        });
      }
    } catch (e) {
      console.error(e);
    }
    return text;
  };

  return (
    <>
      <div
        data-post-id={post.id}
        className={`relative ${
          presentation === "media"
            ? "bg-transparent"
            : isModal
              ? "bg-transparent"
              : "glass-card rounded-2xl mb-4"
        }`}
      >
        {postBusy && (
          <p
            role="status"
            className="absolute right-14 top-4 z-10 inline-flex items-center gap-1.5 rounded-full glass-dropdown px-2.5 py-1 text-xs font-medium text-[#526075] animate-glass-dropdown"
          >
            <span className="h-3 w-3 rounded-full border-2 border-[#0F62FE] border-t-transparent animate-spin" aria-hidden="true" />
            Đang xử lý…
          </p>
        )}
        <div className="flex flex-col">
          <div className="flex items-center gap-3 px-4 pt-4">
            <MediaImage
              src={post.avatar}
              alt={post.user}
              onClick={handleAuthorClick}
              className="w-10 h-10 rounded-full object-cover cursor-pointer ring-2 ring-white shadow-xs hover:opacity-90 transition-opacity"
            />
            <div className="flex flex-col justify-center leading-snug min-w-0">
              <p className="font-semibold text-[#0F172A] text-[14.5px] inline-flex items-center flex-wrap gap-x-1">
                <span onClick={handleAuthorClick} className="hover:underline cursor-pointer">
                  {post.user}
                </span>
                
                {showAddFriend && (
                  <>
                    <span className="mx-1.5 text-[#94A3B8]">•</span>
                    {friendStatus === "none" && (
                      <button
                        type="button"
                        onClick={() => sendRequest({ id: post.authorId, name: post.user, avatar: post.avatar, cover: "", mutualFriends: 0, location: "", work: "", education: "", bio: "" })}
                        className="px-1.5 py-0.5 -mx-1 rounded-md text-[#0F62FE] font-semibold hover:bg-[#0F62FE]/10 hover:underline transition-colors"
                      >
                        Thêm bạn bè
                      </button>
                    )}
                    {friendStatus === "pending_sent" && (
                      <button
                        type="button"
                        onClick={() => cancelRequest(post.authorId)}
                        className="px-1.5 py-0.5 -mx-1 rounded-md text-[#526075] font-semibold hover:bg-slate-900/[0.06] hover:underline transition-colors"
                      >
                        Đã gửi lời mời
                      </button>
                    )}
                    {friendStatus === "pending_received" && (
                      <span className="text-[#526075] font-semibold">
                        Đã nhận lời mời
                      </span>
                    )}
                  </>
                )}

                {renderTaggedUsers()}
                {location && (
                  <span className="text-[#526075] font-normal">
                    đang ở <span className="font-semibold text-[#0F172A] cursor-pointer hover:underline">{location}</span>
                  </span>
                )}
              </p>
              <p className="text-[#526075] text-[12.5px] flex items-center gap-1.5 mt-0.5">
                <span className="hover:underline cursor-pointer relative group/time">
                  {getTimeAgo(post.time)}
                  <span className="absolute bottom-full left-1/2 -translate-x-1/2 mb-1.5 w-max bg-slate-900/90 backdrop-blur-md text-white text-[12px] font-medium px-2.5 py-1.5 rounded-xl opacity-0 group-hover/time:opacity-100 transition-opacity pointer-events-none z-10 shadow-lg">
                    {formatViDateTime(post.time)}
                  </span>
                </span>
                <span className="text-[#94A3B8]">•</span> {getPrivacyIcon(post.visibility || "PUBLIC")}
              </p>
            </div>

            <div ref={menuRef} className="relative ml-auto">
              <IconButton
                size="sm"
                variant="ghost"
                aria-label="Tùy chọn bài viết"
                aria-expanded={showMenu}
                aria-haspopup="menu"
                onClick={() => setShowMenu(p => !p)}
              >
                <svg className="w-5 h-5" fill="currentColor" viewBox="0 0 24 24" aria-hidden="true">
                  <path d="M12 8c1.1 0 2-.9 2-2s-.9-2-2-2-2 .9-2 2 .9 2 2 2zm0 2c-1.1 0-2 .9-2 2s.9 2 2 2 2-.9 2-2-.9-2-2-2zm0 6c-1.1 0-2 .9-2 2s.9 2 2 2 2-.9 2-2-.9-2-2-2z" />
                </svg>
              </IconButton>

              {showMenu && (
                <div
                  role="menu"
                  onKeyDown={(e) => { if (e.key === "Escape") setShowMenu(false); }}
                  className="absolute right-0 top-full mt-1.5 w-60 glass-dropdown rounded-2xl p-1.5 z-20 animate-glass-dropdown"
                >
                  <button
                    type="button"
                    role="menuitem"
                    className="block w-full rounded-xl px-3 py-2 text-left text-sm font-medium text-[#0F172A] hover:bg-slate-900/[0.05] transition-colors"
                    onClick={() => { setShowHistory(true); setShowMenu(false); }}
                  >
                    Lịch sử chỉnh sửa
                  </button>
                  <button
                    type="button"
                    role="menuitem"
                    disabled={postBusy} onClick={handleSavePost}
                    className="w-full flex items-center gap-2.5 rounded-xl px-3 py-2 hover:bg-slate-900/[0.05] transition-colors text-sm text-[#0F172A] font-medium"
                  >
                    <svg className="w-4 h-4 text-[#526075]" fill="currentColor" viewBox="0 0 24 24" aria-hidden="true">
                      <path d="M17 3H7c-1.1 0-1.99.9-1.99 2L5 21l7-3 7 3V5c0-1.1-.9-2-2-2zm0 15l-5-2.18L7 18V5h10v13z"/>
                    </svg>
                    Lưu bài viết
                  </button>

                  {(isOwn || isAdmin) && (
                    <>
                      <hr className="my-1 glass-divider" />
                      <button
                        type="button"
                        role="menuitem"
                        onClick={() => { setShowEditModal(true); setShowMenu(false); }}
                        className="w-full flex items-center gap-2.5 rounded-xl px-3 py-2 hover:bg-slate-900/[0.05] transition-colors text-sm text-[#0F172A] font-medium"
                      >
                        <svg className="w-4 h-4 text-[#526075]" fill="none" stroke="currentColor" strokeWidth={2} viewBox="0 0 24 24" aria-hidden="true">
                          <path strokeLinecap="round" strokeLinejoin="round" d="M15.232 5.232l3.536 3.536m-2.036-5.036a2.5 2.5 0 113.536 3.536L6.5 21.036H3v-3.572L16.732 3.732z" />
                        </svg>
                        Chỉnh sửa bài viết
                      </button>
                    </>
                  )}
                  {canDelete && (
                    <button
                      type="button"
                      role="menuitem"
                      onClick={() => { setShowDeleteModal(true); setShowMenu(false); }}
                      className="w-full flex items-center gap-2.5 rounded-xl px-3 py-2 hover:bg-red-500/[0.08] transition-colors text-sm text-[#DC2626] font-medium"
                    >
                      <svg className="w-4 h-4 text-[#DC2626]" fill="none" stroke="currentColor" strokeWidth={2} viewBox="0 0 24 24" aria-hidden="true">
                        <path strokeLinecap="round" strokeLinejoin="round" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                      </svg>
                      Xóa bài viết
                    </button>
                  )}
                </div>
              )}
            </div>
          </div>

          <div className="px-4 mt-3 mb-1">
            {bgGradient ? (
              <div
                className="w-full min-h-[280px] flex items-center justify-center p-6 text-white text-2xl sm:text-3xl font-bold text-center rounded-2xl shadow-inner"
                style={{ background: bgGradient }}
              >
                <p className="whitespace-pre-wrap">{renderFacebookText(displayContent)}</p>
              </div>
            ) : (
              <p className="text-[#0F172A] text-[15px] leading-[1.6] whitespace-pre-wrap break-words">
                {renderFacebookText(displayContent)}
              </p>
            )}
          </div>
        </div>

        {presentation !== "media" && <MediaGrid mediaIds={post.mediaIds} media={post.media} images={post.image ? [post.image] : []} onOpen={setSelectedMediaIndex} />}

        <PostStats
          reactions={totalLikes}
          comments={commentCount}
          shares={post.shares}
          topReactions={topReactions}
          onShowReactors={() => { if (requireLogin()) setShowReactors(true); }}
          onShowComments={() => { if (isModal) setShowComments(true); else setShowDetailModal(true); }}
          onShare={handleShare}
          reactionAction={
            <div
              className="relative"
              onMouseEnter={onReactionMouseEnter}
              onMouseLeave={onReactionMouseLeave}
              onFocus={onReactionMouseEnter}
              onBlur={(event) => { if (!event.currentTarget.contains(event.relatedTarget)) setShowReactionPicker(false); }}
              onKeyDown={(event) => { if (event.key === "Escape") setShowReactionPicker(false); }}
            >
              {/* Reaction floating picker */}
              {showReactionPicker && (
                <div className="absolute bottom-full left-[-10px] w-max pb-1.5 z-20 animate-glass-dropdown">
                  <div className="glass-modal rounded-full px-3 py-1.5 flex gap-2">
                    {REACTIONS.map((r, idx) => (
                      <button
                        key={r.key}
                        type="button"
                        aria-label={r.label}
                        onClick={(e) => { e.stopPropagation(); pickReaction(r.key); }}
                        title={r.label}
                        style={{ ["--stagger-index" as string]: idx }}
                        className="relative flex flex-col items-center gap-0.5 group/r rounded-full p-0.5 animate-reaction-item"
                      >
                        <span className="text-2xl transform group-hover/r:scale-125 group-hover/r:-translate-y-2 group-active/r:scale-95 transition-transform duration-150 origin-bottom">
                          <FacebookEmoji unified={r.unified} size={32} />
                        </span>
                        <span className="absolute -top-7 text-[10px] font-bold text-white bg-slate-900/85 px-1.5 py-0.5 rounded-full opacity-0 group-hover/r:opacity-100 group-focus-visible/r:opacity-100 transition-opacity whitespace-nowrap pointer-events-none">
                          {r.label}
                        </span>
                      </button>
                    ))}
                  </div>
                </div>
              )}
              {/* Nút Like */}
              <button
                type="button"
                aria-label={`${currentReaction?.label ?? "Thích"}${totalLikes > 0 ? ` · ${totalLikes} lượt cảm xúc` : ""}`}
                aria-pressed={!!myReaction}
                title={currentReaction?.label ?? "Thích · Di chuột để chọn cảm xúc"}
                onClick={handleLikeClick}
                className={`flex min-h-10 sm:min-h-9 items-center gap-1.5 px-3 py-1.5 hover:bg-slate-900/[0.05] active:scale-[0.95] rounded-xl font-medium transition-[background-color,color,transform] duration-150 ${
                  currentReaction ? currentReaction.color : "text-[#526075] hover:text-[#0F172A]"
                } text-xs focus-visible:outline-2 focus-visible:outline-[#0F62FE]`}
              >
                {currentReaction ? (
                  <span key={currentReaction.key} className="inline-flex animate-reaction-pop">
                    <FacebookEmoji unified={currentReaction.unified} size={20} />
                  </span>
                ) : (
                  <svg className="w-[19px] h-[19px]" fill="none" stroke="currentColor" strokeWidth={1.85} viewBox="0 0 24 24" aria-hidden="true">
                    <path strokeLinecap="round" strokeLinejoin="round" d="M14 10h4.764a2 2 0 011.789 2.894l-3.5 7A2 2 0 0115.263 21h-4.017c-.163 0-.326-.02-.485-.06L7 20m7-10V5a2 2 0 00-2-2h-.095c-.5 0-.905.405-.905.905 0 .714-.211 1.412-.608 2.006L7 11v9m7-10h-2M7 20H5a2 2 0 01-2-2v-6a2 2 0 012-2h2.5" />
                  </svg>
                )}
                {totalLikes > 0 && <span className="text-[#526075]">{COMPACT_NUMBER_FORMAT.format(totalLikes)}</span>}
              </button>
            </div>
          }
        />

        {(isModal || context === "profile") && (
          <Suspense fallback={null}>
            <CommentSection postId={post.id} initialVisible={showComments || context === "profile"} isModal={isModal}
              autoFocusInput={presentation !== "media"}
              previewAuthorId={!isModal ? post.authorId : undefined} />
          </Suspense>
        )}
      </div>

      {showHistory && <Suspense fallback={null}><PostHistory id={post.id} onClose={() => setShowHistory(false)} /></Suspense>}
      {selectedMediaIndex !== null && <Suspense fallback={null}><PostMediaViewer post={{ ...post, reactionSummary }} initialIndex={selectedMediaIndex} onClose={() => setSelectedMediaIndex(null)} onReactionChange={setReactionSummary} /></Suspense>}
      {!isModal && showDetailModal && (
        <Suspense fallback={null}>
          <PostDetailModal post={post} onClose={() => setShowDetailModal(false)} />
        </Suspense>
      )}

      {showEditModal && (
        <Suspense fallback={null}>
          <CreatePostModal onClose={() => setShowEditModal(false)} editPost={post} />
        </Suspense>
      )}

      {showDeleteModal && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby={`delete-post-title-${post.id}`}
          onKeyDown={(e) => { if (e.key === "Escape") setShowDeleteModal(false); }}
          onClick={(e) => { if (e.target === e.currentTarget) setShowDeleteModal(false); }}
          className="fixed inset-0 z-[60] flex items-center justify-center glass-scrim p-4"
        >
          <div className="w-full max-w-[460px] glass-modal rounded-3xl animate-glass-modal overflow-hidden">
            <div className="flex items-center justify-between border-b glass-divider px-5 py-4">
              <h3 id={`delete-post-title-${post.id}`} className="text-lg font-bold tracking-[-0.02em] text-[#0F172A]">Xóa bài viết?</h3>
              <IconButton size="sm" variant="orb" aria-label="Đóng hộp thoại xóa bài viết" onClick={() => setShowDeleteModal(false)}>
                <CloseIcon className="w-4 h-4" />
              </IconButton>
            </div>
            <div className="p-5 text-[#526075] text-[14.5px] leading-relaxed">
              Bạn có chắc chắn muốn xóa bài viết này không? Bài viết sẽ bị gỡ vĩnh viễn khỏi trang cá nhân của bạn.
            </div>
            <div className="flex items-center justify-end gap-2.5 border-t glass-divider px-5 py-3.5">
              <button
                type="button"
                onClick={() => setShowDeleteModal(false)}
                className="rounded-xl px-5 py-2 text-sm font-semibold glass-btn-secondary"
              >
                Hủy
              </button>
              <button
                type="button"
                disabled={postBusy}
                aria-busy={postBusy || undefined}
                onClick={async () => {
                  if (postAction.current) return;
                  postAction.current = true; setPostBusy(true);
                  try { await deletePost(post.id); setShowDeleteModal(false); }
                  catch { /* Provider displays the failure; keep confirmation open for retry. */ }
                  finally { postAction.current = false; setPostBusy(false); }
                }}
                className="rounded-xl bg-[#DC2626] hover:bg-[#B91C1C] active:scale-[0.97] px-7 py-2 text-sm font-semibold text-white shadow-sm transition-[background-color,transform] duration-150 disabled:opacity-60"
              >
                {postBusy ? "Đang xóa…" : "Xóa"}
              </button>
            </div>
          </div>
        </div>
      )}

      {showReactors && <Suspense fallback={null}><ReactorsModal postId={post.id} onClose={() => setShowReactors(false)} /></Suspense>}
    </>
  );
});

export default Post;
