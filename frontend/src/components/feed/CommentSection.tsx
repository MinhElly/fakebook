import CommentHistory from "@/components/feed/CommentHistory";
import { CommentSkeleton } from "@/components/ui/Skeleton";
import LoadError from "@/components/ui/LoadError";
import IconButton from "@/components/ui/IconButton";
import { useAuth } from "@/providers/AuthProvider";
import MediaImage from "@/components/feed/MediaImage";
import { useState, useRef, useEffect } from "react";
import { Link } from "react-router";
import { useCommentStore } from "@/stores/commentStore";
import { useUserStore } from "@/stores/userStore";
import { useOutsideClick } from "@/hooks/useOutsideClick";
import FacebookEmoji from "@/components/ui/FacebookEmoji";
import LazyEmojiPicker from "@/components/ui/LazyEmojiPicker";
import type { EmojiStyle, Theme } from "emoji-picker-react";
import type { Comment } from "@/types";

const REACTIONS = [
  { key: "like",  unified: "1f44d",     label: "Thích",     color: "text-[#0F62FE]" },
  { key: "love",  unified: "2764-fe0f", label: "Yêu thích", color: "text-rose-500" },
  { key: "haha",  unified: "1f606",     label: "Haha",      color: "text-amber-500" },
  { key: "wow",   unified: "1f62e",     label: "Wow",       color: "text-amber-500" },
  { key: "sad",   unified: "1f622",     label: "Buồn",      color: "text-amber-500" },
  { key: "angry", unified: "1f621",     label: "Phẫn nộ",   color: "text-orange-600" },
];

// ─── Single comment item ───────────────────────────────────────────────────────

interface CommentItemProps {
  comment: Comment;
  postId: string;
  depth?: number;
  previewAuthorId?: string;
}

import useRequireLogin from "@/hooks/useRequireLogin";

function CommentItem({ comment, postId, depth = 0, previewAuthorId }: CommentItemProps) {
  const requireLogin = useRequireLogin();
  const { updateComment, deleteComment, toggleLike, getReplies, createComment } = useCommentStore();
  const { profile } = useUserStore();

  const { user: account } = useAuth();
  const [historyOpen, setHistoryOpen] = useState(false);
  const [pendingAction, setPendingAction] = useState(false);
  const actionLock = useRef(false);
  const [actionError, setActionError] = useState("");
  const [editing, setEditing] = useState(false);
  const [editText, setEditText] = useState(comment.content);
  const [showReplyBox, setShowReplyBox] = useState(false);
  const [replyText, setReplyText] = useState("");
  const [showReplies, setShowReplies] = useState(depth === 0);
  const [showMenu, setShowMenu] = useState(false);
  const [commentReaction, setCommentReaction] = useState<string | null>(comment.liked ? "like" : null);
  const [showReactionPicker, setShowReactionPicker] = useState(false);

  const menuRef = useRef<HTMLDivElement>(null);
  const editRef = useRef<HTMLTextAreaElement>(null);
  const replyRef = useRef<HTMLInputElement>(null);
  const replyEmojiRef = useRef<HTMLDivElement>(null);
  const reactionTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const [showReplyEmoji, setShowReplyEmoji] = useState(false);
  useOutsideClick(replyEmojiRef, () => setShowReplyEmoji(false));

  const currentReaction = REACTIONS.find(r => r.key === commentReaction);

  function pickCommentReaction(key: string) {
    if (!requireLogin()) return;
    const wasReacted = !!commentReaction;
    if (commentReaction === key) {
      setCommentReaction(null);
      if (wasReacted) toggleLike(comment.id);
    } else {
      if (!wasReacted) toggleLike(comment.id);
      setCommentReaction(key);
    }
    setShowReactionPicker(false);
  }

  function handleCommentLikeClick() {
    if (!requireLogin()) return;
    if (commentReaction) {
      setCommentReaction(null);
      toggleLike(comment.id);
    } else {
      setCommentReaction("like");
      toggleLike(comment.id);
    }
  }

  useOutsideClick(menuRef, () => setShowMenu(false));

  const replies = getReplies(comment.id).filter(reply => !previewAuthorId || reply.authorId === previewAuthorId);
  const isOwn = comment.authorId === account?.id;

  useEffect(() => {
    if (editing) editRef.current?.focus();
  }, [editing]);

  useEffect(() => {
    if (showReplyBox) replyRef.current?.focus();
  }, [showReplyBox]);

  async function runAction(action: () => Promise<boolean>, done: () => void) {
    if (actionLock.current) return;
    actionLock.current = true; setPendingAction(true); setActionError("");
    try {
      if (await action()) done();
      else setActionError("Không thể hoàn tất thao tác. Vui lòng thử lại.");
    } catch { setActionError("Không thể hoàn tất thao tác. Vui lòng thử lại."); }
    finally { actionLock.current = false; setPendingAction(false); }
  }

  function handleSaveEdit() {
    if (!editText.trim()) return;
    void runAction(() => updateComment(comment.id, editText), () => setEditing(false));
  }

  function handleReply() {
    if (!replyText.trim()) return;
    void runAction(async () => !!(await createComment(postId, replyText, comment.id)), () => {
      setReplyText(""); setShowReplyBox(false); setShowReplies(true);
    });
  }

  return (
    <div className={`relative flex gap-2 ${depth > 0 ? "mt-2" : "mt-3"}`}>
      {/* Tree vertical line from parent to children */}
      {depth === 0 && (showReplies || showReplyBox) && replies.length > 0 && (
        <div className="absolute left-4 top-10 bottom-2 w-0.5 bg-slate-900/10 -ml-px z-0 rounded-full"></div>
      )}

      {/* Tree curved line for child */}
      {depth > 0 && (
        <div className="absolute -left-6 -top-2 w-6 h-5 border-l-2 border-b-2 border-slate-900/10 rounded-bl-xl z-0 pointer-events-none"></div>
      )}

      <div className="relative z-10 flex-shrink-0">
        <MediaImage src={comment.avatar} alt={comment.user} className={`rounded-full object-cover ring-2 ring-white bg-white ${depth > 0 ? "w-6 h-6" : "w-8 h-8"}`} />
      </div>

      <div className="flex-1 min-w-0">
        {/* Bubble */}
        {editing ? (
          <div className="glass-input rounded-2xl px-3.5 py-2.5">
            <p className="font-semibold text-[#0F172A] text-xs mb-1">{comment.user}</p>
            <textarea
              ref={editRef}
              disabled={pendingAction}
              value={editText}
              onChange={(e) => setEditText(e.target.value)}
              className="w-full bg-transparent outline-none text-sm text-[#0F172A] resize-none leading-snug"
              rows={2}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); handleSaveEdit(); }
                if (e.key === "Escape") { setEditing(false); setEditText(comment.content); }
              }}
            />
            <div className="flex items-center gap-2 mt-1.5">
              <button
                type="button"
                disabled={pendingAction}
                onClick={handleSaveEdit}
                className="px-2.5 py-1 -ml-2 rounded-lg text-xs text-[#0F62FE] font-semibold hover:bg-[#0F62FE]/10 active:scale-[0.97] transition-[background-color,transform] duration-150 disabled:opacity-50"
              >
                {pendingAction ? "Đang lưu…" : "Lưu"}
              </button>
              <button
                type="button"
                onClick={() => { setEditing(false); setEditText(comment.content); }}
                className="px-2.5 py-1 rounded-lg text-xs text-[#526075] font-medium hover:bg-slate-900/[0.06] hover:text-[#0F172A] active:scale-[0.97] transition-[background-color,color,transform] duration-150"
              >
                Hủy
              </button>
            </div>
          </div>
        ) : (
          <div className="group flex items-start gap-1">
            <div className="relative">
              <div className="bg-slate-900/[0.045] border border-slate-900/[0.05] rounded-2xl px-3.5 py-2 inline-block max-w-full">
                <p className="font-semibold text-[#0F172A] text-xs leading-none mb-1">
                  <Link to={`/profile/${comment.authorId || comment.user}`} className="hover:underline">{comment.user}</Link>
                </p>
                <p className="text-sm text-[#0F172A] leading-snug whitespace-pre-wrap break-words">{comment.content}</p>
              </div>
              
              {comment.likes > 0 && (
                <div className="absolute -bottom-2 -right-3 flex items-center gap-1 bg-white/95 rounded-full shadow-xs border border-slate-900/10 px-1.5 py-0.5 text-xs text-[#526075] cursor-pointer hover:underline z-10">
                  <span className="flex items-center -ml-0.5">
                    <FacebookEmoji unified={currentReaction ? currentReaction.unified : "1f44d"} size={14} />
                  </span>
                  <span>{comment.likes}</span>
                </div>
              )}
            </div>

            {/* Options menu trigger */}
            {isOwn && (
              <div ref={menuRef} className="relative self-center opacity-80 sm:opacity-0 sm:group-hover:opacity-100 sm:group-focus-within:opacity-100 transition-opacity duration-150 flex-shrink-0">
                <IconButton
                  size="xs"
                  variant="ghost"
                  aria-label={`Tùy chọn bình luận của ${comment.user}`}
                  aria-expanded={showMenu}
                  aria-haspopup="menu"
                  onClick={() => setShowMenu(p => !p)}
                >
                  <svg className="w-4 h-4" fill="currentColor" viewBox="0 0 20 20" aria-hidden="true"><path d="M10 6a2 2 0 110-4 2 2 0 010 4zM10 12a2 2 0 110-4 2 2 0 010 4zM10 18a2 2 0 110-4 2 2 0 010 4z"/></svg>
                </IconButton>
                {showMenu && (
                  <div
                    role="menu"
                    onKeyDown={(e) => { if (e.key === "Escape") setShowMenu(false); }}
                    className="absolute right-0 top-full mt-1 glass-dropdown rounded-2xl w-44 z-30 p-1.5 overflow-hidden animate-glass-dropdown"
                  >
                    <button
                      type="button"
                      role="menuitem"
                      onClick={() => { setEditText(comment.content); setActionError(""); setEditing(true); setShowMenu(false); }}
                      className="flex items-center gap-2 w-full px-3 py-2 rounded-xl hover:bg-slate-900/[0.05] text-sm text-[#0F172A] font-medium transition-colors"
                    >
                      <svg className="w-4 h-4 text-[#526075]" fill="currentColor" viewBox="0 0 20 20" aria-hidden="true"><path d="M13.586 3.586a2 2 0 112.828 2.828l-.793.793-2.828-2.828.793-.793zM11.379 5.793L3 14.172V17h2.828l8.38-8.379-2.83-2.828z"/></svg>
                      Chỉnh sửa
                    </button>
                    <button
                      type="button"
                      role="menuitem"
                      disabled={pendingAction}
                      onClick={() => void runAction(() => deleteComment(comment.id), () => setShowMenu(false))}
                      className="flex items-center gap-2 w-full px-3 py-2 rounded-xl hover:bg-red-500/[0.08] text-sm text-[#DC2626] font-medium transition-colors"
                    >
                      <svg className="w-4 h-4 text-[#DC2626]" fill="currentColor" viewBox="0 0 20 20" aria-hidden="true"><path fillRule="evenodd" d="M9 2a1 1 0 00-.894.553L7.382 4H4a1 1 0 000 2v10a2 2 0 002 2h8a2 2 0 002-2V6a1 1 0 100-2h-3.382l-.724-1.447A1 1 0 0011 2H9zM7 8a1 1 0 012 0v6a1 1 0 11-2 0V8zm5-1a1 1 0 00-1 1v6a1 1 0 102 0V8a1 1 0 00-1-1z" clipRule="evenodd"/></svg>
                      {pendingAction ? "Đang xóa…" : "Xóa"}
                    </button>
                  </div>
                )}
              </div>
            )}
          </div>
        )}

        {/* Meta actions */}
        {!editing && (
          <div className="flex flex-wrap items-center gap-x-2 gap-y-1 mt-0.5 ml-1 relative">
            {/* Reaction button with mini picker */}
            <div
              className="relative flex items-center"
              onMouseEnter={() => { if (reactionTimer.current) clearTimeout(reactionTimer.current); reactionTimer.current = setTimeout(() => setShowReactionPicker(true), 360); }}
              onMouseLeave={() => { if (reactionTimer.current) clearTimeout(reactionTimer.current); reactionTimer.current = setTimeout(() => setShowReactionPicker(false), 360); }}
              onFocus={() => { if (reactionTimer.current) clearTimeout(reactionTimer.current); setShowReactionPicker(true); }}
              onBlur={(e) => { if (!e.currentTarget.contains(e.relatedTarget)) setShowReactionPicker(false); }}
              onKeyDown={(e) => { if (e.key === "Escape") setShowReactionPicker(false); }}
            >
              {/* Reaction floating picker */}
              {showReactionPicker && (
                <div className="absolute bottom-[120%] left-[-8px] w-max pb-1 z-30 animate-glass-dropdown">
                  <div className="glass-dropdown rounded-full px-2.5 py-1.5 flex gap-2">
                    {REACTIONS.map((r, idx) => (
                      <button
                        key={r.key}
                        type="button"
                        aria-label={r.label}
                        onClick={(e) => { e.stopPropagation(); pickCommentReaction(r.key); }}
                        title={r.label}
                        style={{ ["--stagger-index" as string]: idx }}
                        className="relative flex flex-col items-center gap-0.5 group/r rounded-full p-0.5 animate-reaction-item"
                      >
                        <span className="text-2xl transform group-hover/r:scale-125 group-hover/r:-translate-y-2 group-active/r:scale-95 transition-transform duration-150 origin-bottom">
                          <FacebookEmoji unified={r.unified} size={28} />
                        </span>
                        <span className="absolute -top-7 text-[10px] font-bold text-white bg-slate-900/85 px-1.5 py-0.5 rounded-full opacity-0 group-hover/r:opacity-100 group-focus-visible/r:opacity-100 transition-opacity whitespace-nowrap pointer-events-none">
                          {r.label}
                        </span>
                      </button>
                    ))}
                  </div>
                </div>
              )}
              <button
                type="button"
                aria-pressed={!!currentReaction}
                onClick={handleCommentLikeClick}
                className={`px-2 py-1 rounded-lg text-xs font-bold hover:bg-slate-900/[0.05] active:scale-[0.96] transition-[background-color,color,transform] duration-150 ${currentReaction ? currentReaction.color : "text-[#526075] hover:text-[#0F172A]"}`}
              >
                {currentReaction ? currentReaction.label : "Thích"}
              </button>
            </div>
            {depth === 0 && (
              <button
                type="button"
                aria-expanded={showReplyBox}
                onClick={() => setShowReplyBox(p => !p)}
                className="px-2 py-1 rounded-lg text-xs font-bold text-[#526075] hover:text-[#0F172A] hover:bg-slate-900/[0.05] active:scale-[0.96] transition-[background-color,color,transform] duration-150"
              >
                Phản hồi
              </button>
            )}
            <span className="text-xs text-[#526075] px-1">{comment.time}</span>
            {comment.editedAt && (
              <button
                type="button"
                onClick={() => setHistoryOpen(true)}
                className="px-2 py-1 rounded-lg text-xs text-[#526075] hover:text-[#0F172A] hover:bg-slate-900/[0.05] hover:underline transition-colors"
              >
                (đã chỉnh sửa)
              </button>
            )}
          </div>
        )}

        {actionError && <p role="alert" className="mt-2 text-xs text-[#B42318]">{actionError}</p>}
        {pendingAction && showReplyBox && <p role="status" className="text-xs text-[#526075]">Đang gửi phản hồi…</p>}
        {historyOpen && <CommentHistory id={comment.id} onClose={() => setHistoryOpen(false)} />}
        {/* View replies toggle */}
        {depth === 0 && replies.length > 0 && !previewAuthorId && (
          <button
            type="button"
            aria-expanded={showReplies}
            onClick={() => setShowReplies(p => !p)}
            className="flex items-center gap-1.5 mt-1 ml-1 px-2 py-1 rounded-lg text-xs font-bold text-[#526075] hover:text-[#0F172A] hover:bg-slate-900/[0.05] transition-colors"
          >
            <svg className={`w-3.5 h-3.5 transition-transform duration-150 ${showReplies ? "rotate-180" : ""}`} fill="currentColor" viewBox="0 0 20 20" aria-hidden="true"><path fillRule="evenodd" d="M5.293 7.293a1 1 0 011.414 0L10 10.586l3.293-3.293a1 1 0 111.414 1.414l-4 4a1 1 0 01-1.414 0l-4-4a1 1 0 010-1.414z" clipRule="evenodd"/></svg>
            {showReplies ? "Ẩn câu trả lời" : `Xem ${replies.length} câu trả lời`}
          </button>
        )}

        {/* Replies */}
        {depth === 0 && showReplies && replies.map(reply => (
          <CommentItem key={reply.id} comment={reply} postId={postId} depth={1} />
        ))}

        {/* Reply input */}
        {showReplyBox && (
          <div className="flex items-center gap-2 mt-2 ml-6 sm:ml-10">
            <MediaImage src={profile.avatar} alt="me" className="w-7 h-7 rounded-full object-cover flex-shrink-0" />
            <div className="flex-1 flex items-center glass-input rounded-full pl-3.5 pr-1.5 min-h-9 gap-1.5">
              <input
                ref={replyRef}
                disabled={pendingAction}
                value={replyText}
                onChange={(e) => setReplyText(e.target.value)}
                placeholder={`Phản hồi ${comment.user}...`}
                className="flex-1 min-w-0 bg-transparent outline-none text-xs text-[#0F172A] placeholder-[#64748B]"
                onKeyDown={(e) => {
                  if (e.key === "Enter") handleReply();
                  if (e.key === "Escape") { setShowReplyBox(false); setReplyText(""); }
                }}
              />
              <div className="flex items-center gap-1.5 flex-shrink-0 relative" ref={replyEmojiRef}>
                <IconButton
                  size="xs"
                  variant="ghost"
                  active={showReplyEmoji}
                  aria-label="Chọn biểu tượng cảm xúc"
                  aria-expanded={showReplyEmoji}
                  onClick={() => setShowReplyEmoji(p => !p)}
                >
                  <svg className="w-[18px] h-[18px]" fill="currentColor" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm0 18c-4.41 0-8-3.59-8-8s3.59-8 8-8 8 3.59 8 8-3.59 8-8 8zm3.5-9c.83 0 1.5-.67 1.5-1.5S16.33 8 15.5 8 14 8.67 14 9.5s.67 1.5 1.5 1.5zm-7 0c.83 0 1.5-.67 1.5-1.5S9.33 8 8.5 8 7 8.67 7 9.5 7.67 11 8.5 11zm3.5 6.5c2.33 0 4.31-1.46 5.11-3.5H6.89c.8 2.04 2.78 3.5 5.11 3.5z"/></svg>
                </IconButton>
                {showReplyEmoji && (
                  <div className="absolute right-0 bottom-full mb-2 z-50 glass-modal rounded-2xl overflow-hidden animate-glass-dropdown max-w-[calc(100vw-32px)]">
                    <LazyEmojiPicker
                      onEmojiClick={(e) => setReplyText(prev => prev + e.emoji)}
                      emojiStyle={"facebook" as EmojiStyle}
                      theme={"light" as Theme}
                      searchPlaceholder="Tìm kiếm..."
                      previewConfig={{ showPreview: false }}
                      skinTonesDisabled={true}
                      width={300}
                      height={320}
                    />
                  </div>
                )}
                {replyText && (
                  <IconButton
                    size="xs"
                    variant="ghost"
                    loading={pendingAction}
                    aria-label="Gửi phản hồi"
                    onClick={handleReply}
                    className="text-[#0F62FE] hover:text-[#094ED4] hover:bg-[#0F62FE]/10"
                  >
                    <svg className="w-[18px] h-[18px]" fill="currentColor" viewBox="0 0 20 20" aria-hidden="true"><path d="M10.894 2.553a1 1 0 00-1.788 0l-7 14a1 1 0 001.169 1.409l5-1.429A1 1 0 009 15.571V11a1 1 0 112 0v4.571a1 1 0 00.725.962l5 1.428a1 1 0 001.17-1.408l-7-14z"/></svg>
                  </IconButton>
                )}
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

// ─── Comment section ───────────────────────────────────────────────────────────

interface CommentSectionProps {
  postId: string;
  initialVisible?: boolean;
  isModal?: boolean;
  previewAuthorId?: string;
  autoFocusInput?: boolean;
}

export default function CommentSection({ postId, initialVisible = false, isModal = false, previewAuthorId, autoFocusInput = true }: CommentSectionProps) {
  const { getPostComments, createComment, fetchComments, fetchedPosts, loadingPosts, errors } = useCommentStore();
  const [submitting, setSubmitting] = useState(false);
  const submitLock = useRef(false);
  const [submitError, setSubmitError] = useState("");
  const { profile } = useUserStore();
  const { user: account } = useAuth();

  const [text, setText] = useState("");
  const [visible, setVisible] = useState(initialVisible);
  const [showAll, setShowAll] = useState(isModal);
  // Track comments created in this specific feed component instance
  const [localCommentIds, setLocalCommentIds] = useState<Set<number | string>>(new Set());
  const [filter, setFilter] = useState<"relevant" | "all" | "newest">("newest");
  const [showFilterDropdown, setShowFilterDropdown] = useState(false);
  const [showEmojiPicker, setShowEmojiPicker] = useState(false);
  const filterRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const emojiRef = useRef<HTMLDivElement>(null);
  
  useOutsideClick(emojiRef, () => setShowEmojiPicker(false));

  useEffect(() => {
    if (initialVisible) {
      setVisible(true);
      if (isModal && autoFocusInput) {
        const timer = setTimeout(() => inputRef.current?.focus(), 100);
        return () => clearTimeout(timer);
      }
    }
  }, [initialVisible, isModal, autoFocusInput]);

  useEffect(() => {
    if (visible && (isModal || previewAuthorId)) {
      fetchComments(postId);
    }
  }, [visible, isModal, previewAuthorId, postId, fetchComments]);

  // Close filter dropdown on outside click
  useEffect(() => {
    function handleClick(e: MouseEvent) {
      if (filterRef.current && !filterRef.current.contains(e.target as Node)) {
        setShowFilterDropdown(false);
      }
    }
    document.addEventListener("mousedown", handleClick);
    return () => document.removeEventListener("mousedown", handleClick);
  }, []);

  const topComments = getPostComments(postId);
  
  // Apply filter logic
  const isEmojiOnly = (content: string) => {
    const stripped = content.replace(/\s/g, "");
    const emojiRegex = /^(?:\p{Emoji_Presentation}|\p{Extended_Pictographic})+$/u;
    return emojiRegex.test(stripped) && stripped.length <= 8;
  };

  const filteredComments = (() => {
    let result = [...topComments];
    // Default sort oldest-first
    result.sort((a, b) => a.timestamp - b.timestamp);

    if (previewAuthorId) return result.slice(0, 1);

    if (!isModal) {
      // Feed mode: only show locally created comments (the ones user just typed here)
      return result.filter(c => localCommentIds.has(c.id));
    }

    switch (filter) {
      case "relevant":
        // Hide emoji-only comments unless it's mine
        result = result.filter(c => 
          c.user === profile.name || !isEmojiOnly(c.content)
        );
        break;
      case "newest":
        // Newest first
        result.sort((a, b) => b.timestamp - a.timestamp);
        break;
      case "all":
      default:
        break;
    }
    return result;
  })();

  const PREVIEW_COUNT = 2;
  const displayed = isModal ? (showAll ? filteredComments : filteredComments.slice(-PREVIEW_COUNT)) : filteredComments;

  const FILTER_LABELS: Record<string, string> = {
    relevant: "Phù hợp nhất",
    all: "Tất cả bình luận",
    newest: "Mới nhất",
  };

  const FILTER_DESCRIPTIONS: Record<string, string> = {
    relevant: "Ẩn bình luận chỉ có icon, ưu tiên của bạn",
    all: "Hiển thị tất cả bình luận",
    newest: "Bình luận mới nhất hiện trước",
  };

  async function handleSubmit() {
    if (!text.trim() || submitLock.current) return;
    submitLock.current = true; setSubmitting(true); setSubmitError("");
    try {
      const newId = await createComment(postId, text, null);
      if (!newId) { setSubmitError("Không gửi được bình luận. Vui lòng thử lại."); return; }
      setText(""); setVisible(true); setShowAll(true);
      if (!isModal) setLocalCommentIds(prev => new Set(prev).add(newId));
    } catch { setSubmitError("Không gửi được bình luận. Vui lòng thử lại."); }
    finally { submitLock.current = false; setSubmitting(false); }
  }

  function focusInput() {
    setVisible(true);
    setTimeout(() => inputRef.current?.focus(), 50);
  }

  return (
    <div>
      {/* Filter bar - only in modal */}
      {isModal && topComments.length > 0 && (
        <div className="px-4 py-2 flex items-center justify-start">
          <div className="relative" ref={filterRef}>
            <button
              onClick={() => setShowFilterDropdown(p => !p)}
              className="flex items-center gap-1 text-[14px] font-semibold text-[#526075] hover:text-[#0F172A] transition-colors"
            >
              {FILTER_LABELS[filter]}
              <svg className={`w-3 h-3 transition-transform ${showFilterDropdown ? "rotate-180" : ""}`} fill="currentColor" viewBox="0 0 20 20">
                <path fillRule="evenodd" d="M5.293 7.293a1 1 0 011.414 0L10 10.586l3.293-3.293a1 1 0 111.414 1.414l-4 4a1 1 0 01-1.414 0l-4-4a1 1 0 010-1.414z" clipRule="evenodd"/>
              </svg>
            </button>
            {showFilterDropdown && (
              <div className="absolute left-0 top-full mt-1 w-56 glass-dropdown rounded-2xl p-1.5 z-50 animate-glass-dropdown">
                {(["relevant", "all", "newest"] as const).map(key => (
                  <button
                    key={key}
                    onClick={() => { setFilter(key); setShowFilterDropdown(false); }}
                    className={`w-full text-left px-3 py-2 rounded-xl hover:bg-slate-900/[0.05] transition-colors ${filter === key ? "bg-[#0F62FE]/[0.09]" : ""}`}
                  >
                    <div className="text-[13px] font-semibold text-[#0F172A] flex items-center gap-2">
                      {FILTER_LABELS[key]}
                      {filter === key && (
                        <svg className="w-4 h-4 text-[#0F62FE]" fill="currentColor" viewBox="0 0 20 20">
                          <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd"/>
                        </svg>
                      )}
                    </div>
                    <div className="text-[11px] text-[#526075]">
                      {FILTER_DESCRIPTIONS[key]}
                    </div>
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {visible && (isModal || previewAuthorId) && <div aria-busy={loadingPosts.has(postId)}>
        {!fetchedPosts.has(postId) && !errors[postId] && <CommentSkeleton />}
        {errors[postId] && <LoadError message={errors[postId]} onRetry={() => void fetchComments(postId, true)} />}
        {fetchedPosts.has(postId) && !errors[postId] && topComments.length === 0 && <p className="px-4 py-3 text-sm text-[#526075]">Chưa có bình luận.</p>}
      </div>}
      {submitError && <p role="alert" className="px-4 py-2 text-sm text-[#B42318]">{submitError}</p>}
      {submitting && <p role="status" className="px-4 text-xs text-[#526075]">Đang gửi bình luận…</p>}
      {/* Comments list */}
      {visible && displayed.length > 0 && (
        <div className="px-4 pb-2">
          {isModal && !showAll && filteredComments.length > PREVIEW_COUNT && (
            <button
              onClick={() => setShowAll(true)}
              className="text-sm font-bold text-[#526075] hover:text-[#0F172A] transition-colors mt-1"
            >
              Xem thêm {filteredComments.length - PREVIEW_COUNT} bình luận
            </button>
          )}
          {displayed.map(c => (
            <CommentItem key={c.id} comment={c} postId={postId} depth={0} previewAuthorId={previewAuthorId} />
          ))}
          {isModal && showAll && filteredComments.length > PREVIEW_COUNT && (
            <button
              onClick={() => setShowAll(false)}
              className="text-sm font-bold text-[#526075] hover:text-[#0F172A] transition-colors mt-2 ml-10"
            >
              Ẩn bớt bình luận
            </button>
          )}
        </div>
      )}

      {/* New comment input */}
      <div className="px-4 pb-3.5 pt-1 flex items-center gap-2.5">
        <MediaImage src={profile.avatar} alt="me" className="w-8 h-8 rounded-full object-cover ring-2 ring-white flex-shrink-0" />
        <div className="flex-1 flex items-center glass-input rounded-full pl-4 pr-1.5 min-h-10 gap-2">
          <input
            ref={inputRef}
            disabled={submitting}
            value={text}
            onChange={(e) => setText(e.target.value)}
            onClick={() => setVisible(true)}
            placeholder="Viết bình luận..."
            className="flex-1 min-w-0 bg-transparent outline-none text-sm text-[#0F172A] placeholder-[#64748B]"
            onKeyDown={(e) => { if (e.key === "Enter") handleSubmit(); }}
          />
          <div className="flex items-center gap-1.5 flex-shrink-0 relative" ref={emojiRef}>
            <IconButton
              size="xs"
              variant="ghost"
              active={showEmojiPicker}
              aria-label="Chọn biểu tượng cảm xúc"
              aria-expanded={showEmojiPicker}
              onClick={() => setShowEmojiPicker(p => !p)}
            >
              <svg className="w-[18px] h-[18px]" fill="currentColor" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm0 18c-4.41 0-8-3.59-8-8s3.59-8 8-8 8 3.59 8 8-3.59 8-8 8zm3.5-9c.83 0 1.5-.67 1.5-1.5S16.33 8 15.5 8 14 8.67 14 9.5s.67 1.5 1.5 1.5zm-7 0c.83 0 1.5-.67 1.5-1.5S9.33 8 8.5 8 7 8.67 7 9.5 7.67 11 8.5 11zm3.5 6.5c2.33 0 4.31-1.46 5.11-3.5H6.89c.8 2.04 2.78 3.5 5.11 3.5z"/></svg>
            </IconButton>
            {showEmojiPicker && (
              <div className="absolute right-0 bottom-full mb-2 z-50 glass-modal rounded-2xl overflow-hidden animate-glass-dropdown max-w-[calc(100vw-32px)]">
                <LazyEmojiPicker
                  onEmojiClick={(e) => setText(prev => prev + e.emoji)}
                  emojiStyle={"facebook" as EmojiStyle}
                  theme={"light" as Theme}
                  searchPlaceholder="Tìm kiếm..."
                  previewConfig={{ showPreview: false }}
                  skinTonesDisabled={true}
                  width={300}
                  height={320}
                />
              </div>
            )}
            {text && (
              <IconButton
                size="xs"
                variant="ghost"
                loading={submitting}
                aria-label="Gửi bình luận"
                onClick={handleSubmit}
                className="text-[#0F62FE] hover:text-[#094ED4] hover:bg-[#0F62FE]/10"
              >
                <svg className="w-[18px] h-[18px]" fill="currentColor" viewBox="0 0 20 20" aria-hidden="true"><path d="M10.894 2.553a1 1 0 00-1.788 0l-7 14a1 1 0 001.169 1.409l5-1.429A1 1 0 009 15.571V11a1 1 0 112 0v4.571a1 1 0 00.725.962l5 1.428a1 1 0 001.17-1.408l-7-14z"/></svg>
              </IconButton>
            )}
          </div>
        </div>
      </div>
    </div>
  );

  // expose focusInput for Post component
  void focusInput;
}
