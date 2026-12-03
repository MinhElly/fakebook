import { beginPublication, publicationStatus, cancelPublication, type PublicationDraft } from "@/services/postPublication";
import { UserRowsSkeleton } from "@/components/ui/Skeleton";
import LoadError from "@/components/ui/LoadError";
import MediaImage from "./MediaImage";
import PostAttachments, { usePostAttachments } from "./PostAttachments";
import { useState, useEffect, useRef } from "react";
import { usePostStore } from "@/stores/postStore";
import { useUserStore } from "@/stores/userStore";
import type { Post } from "@/types";
import { getMyFriends, type FriendshipItem } from "@/services/friendsService";
import { useAuth } from "@/providers/AuthProvider";
import LazyEmojiPicker from "@/components/ui/LazyEmojiPicker";
import type { EmojiStyle, Theme } from "emoji-picker-react";

interface Props {
  onClose: () => void;
  editPost?: Post;
}

const EMOJI_QUICK = ["😊", "❤️", "😂", "🔥", "👍", "🎉", "😍", "🙏"];

const BG_COLORS = [
  null,
  "linear-gradient(135deg,#1877F2,#42B72A)",
  "linear-gradient(135deg,#F5533D,#FF9A00)",
  "linear-gradient(135deg,#833AB4,#FD1D1D,#FCB045)",
  "linear-gradient(135deg,#0F2027,#203A43,#2C5364)",
  "linear-gradient(135deg,#11998e,#38ef7d)",
];

export default function CreatePostModal({ onClose, editPost }: Props) {
  const { addPost, updatePost } = usePostStore();
  const { profile } = useUserStore();
  const { user } = useAuth();

  let initContent = editPost?.content ?? "";
  let initBg = null;
  let initLoc = null;

  const bgMatch = initContent.match(/^\[BG:(.+?)\]\n/);
  if (bgMatch) {
    initBg = bgMatch[1];
    initContent = initContent.replace(bgMatch[0], "");
  }

  const locMatch = initContent.match(/^\[LOC:(.+?)\]\n/);
  if (locMatch) {
    initLoc = locMatch[1];
    initContent = initContent.replace(locMatch[0], "");
  }
  if (initContent.startsWith("[BG:")) {
    const match = initContent.match(/^\[BG:(.+?)\]\n(.*)/s);
    if (match) {
      initBg = match[1];
      initContent = match[2];
    }
  }

  const isEdit = !!editPost;

  const [content, setContent] = useState(initContent);
  const attachments = usePostAttachments(editPost);
  const publication = useRef<{ id: string; draft: PublicationDraft; mediaIds?: string[] } | null>(null);
  useEffect(() => () => { if (publication.current) void cancelPublication(publication.current.id).catch(() => {}); }, []);
  const [showImageInput, setShowImageInput] = useState(!!editPost?.mediaIds?.length);
  const [bgGradient, setBgGradient] = useState<string | null>(initBg);

  const canSubmit = (content.trim().length > 0 || attachments.items.length > 0) && attachments.ready;

  const [visibility, setVisibility] = useState(editPost?.visibility ?? "PUBLIC");
  const [showPrivacy, setShowPrivacy] = useState(false);
  const PRIVACY_OPTIONS = [
    { 
      value: "PUBLIC", label: "Công khai", 
      icon: <svg className="w-4 h-4 text-[#65676B]" fill="currentColor" viewBox="0 0 24 24">
              <path d={
                "M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm-1 17.93" +
                "c-3.95-.49-7-3.85-7-7.93 0-.62.08-1.21.21-1.79L9 15v1c0 1.1.9 2 2 2v1.93zm" +
                "6.9-2.54c-.26-.81-1-1.39-1.9-1.39h-1v-3c0-.55-.45-1-1-1H8v-2h2c.55 0 1-.45" +
                " 1-1V7h2c1.1 0 2-.9 2-2v-.41c2.93 1.19 5 4.06 5 7.41 0 2.08-.8 3.97-2.1 5.39z"
              }/>
            </svg> 
    },
    { 
      value: "FRIENDS", label: "Bạn bè", 
      icon: <svg className="w-4 h-4 text-[#65676B]" fill="currentColor" viewBox="0 0 24 24">
              <path d={
                "M16 11c1.66 0 2.99-1.34 2.99-3S17.66 5 16 5c-1.66 0-3 1.34-3 3s1.34 3 3 3zm-8 " +
                "0c1.66 0 2.99-1.34 2.99-3S9.66 5 8 5C6.34 5 5 6.34 5 8s1.34 3 3 3zm0 2c-2.33 " +
                "0-7 1.17-7 3.5V19h14v-2.5c0-2.33-4.67-3.5-7-3.5zm8 0c-.29 0-.62.02-.97.05 1.16.84 " +
                "1.97 1.97 1.97 3.45V19h6v-2.5c0-2.33-4.67-3.5-7-3.5z"
              }/>
            </svg> 
    },
    { 
      value: "PRIVATE", label: "Chỉ mình tôi", 
      icon: <svg className="w-4 h-4 text-[#65676B]" fill="currentColor" viewBox="0 0 24 24">
              <path d={
                "M18 8h-1V6c0-2.76-2.24-5-5-5S7 3.24 7 6v2H6c-1.1 0-2 .9-2 2v10c0 1.1.9 2 2 " +
                "2h12c1.1 0 2-.9 2-2V10c0-1.1-.9-2-2-2zm-6 9c-1.1 0-2-.9-2-2s.9-2 2-2 2 .9 2 " +
                "2-.9 2-2 2zm3.1-9H8.9V6c0-1.71 1.39-3.1 3.1-3.1 1.71 0 3.1 1.39 3.1 3.1v2z"
              }/>
            </svg> 
    }
  ];
  const currentPrivacy = PRIVACY_OPTIONS.find(p => p.value === visibility);
  const [showEmoji, setShowEmoji] = useState(false);
  const [activeTab, setActiveTab] = useState<string | null>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const [location, setLocation] = useState<string | null>(initLoc);
  const [showLocationInput, setShowLocationInput] = useState(!!initLoc);

  // States for Location Search Feature
  const [searchResults, setSearchResults] = useState<any[]>([]);
  const [isSearchingLoc, setIsSearchingLoc] = useState(false);
  const searchTimeout = useRef<NodeJS.Timeout | null>(null);

  // States for Tagging Friends
  const [showTagFriends, setShowTagFriends] = useState(false);
  const [friendsList, setFriendsList] = useState<FriendshipItem[]>([]);
  const [taggedUserIds, setTaggedUserIds] = useState<string[]>(editPost?.taggedUserIds || []);
  const [isLoading, setIsLoading] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const isSubmittingRef = useRef(false);

  const [friendsLoading, setFriendsLoading] = useState(false);
  const [friendsLoaded, setFriendsLoaded] = useState(false);
  const [friendsError, setFriendsError] = useState(false);
  const [friendsAttempt, setFriendsAttempt] = useState(0);
  useEffect(() => {
    if (!showTagFriends || friendsLoaded) return;
    let active = true;
    setFriendsLoading(true); setFriendsError(false);
    getMyFriends().then(res => { if (active) { setFriendsList(res); setFriendsLoaded(true); } })
      .catch(() => { if (active) setFriendsError(true); })
      .finally(() => { if (active) setFriendsLoading(false); });
    return () => { active = false; };
  }, [showTagFriends, friendsLoaded, friendsAttempt]);

  useEffect(() => {
    textareaRef.current?.focus();
  }, []);

  // Tự động mở rộng chiều cao của ô nhập văn bản theo nội dung
  useEffect(() => {
    if (textareaRef.current) {
      // Đặt lại height về 'auto' để scrollHeight tính toán đúng khi xoá bớt text
      textareaRef.current.style.height = "auto";
      // Đặt height bằng với độ dài nội dung thực tế (cộng thêm vài pixel đệm)
      textareaRef.current.style.height = textareaRef.current.scrollHeight + "px";
    }
  }, [content, bgGradient]);

  async function handleSubmit() {
    if (!canSubmit || isSubmittingRef.current) return;
    isSubmittingRef.current = true;
    setIsLoading(true);
    setSubmitError(null);

    // Nối lên mã màu nền vào đầu văn bản trước khi gửi xuống Server
    let finalContent = content.trim();

    // Ghép Background vào trước
    if (bgGradient) {
      finalContent = `[BG:` + bgGradient + `]\n` + finalContent;
    }

    // Ghép Vị trí vào đầu chuỗi
    if (location && location.trim().length > 0) {
      finalContent = `[LOC:` + location.trim() + `]\n` + finalContent;
    }

    // New posts use the upload placeholder; edits stay open until the server confirms.


    try {
      const draft: PublicationDraft = { content: finalContent, visibility, taggedUserIds, targetPostId: editPost?.id ?? null, version: editPost?.version ?? null };
      // Resolve an older ambiguous attempt before accepting a changed draft.
      if (publication.current && JSON.stringify(publication.current.draft) !== JSON.stringify(draft)) {
        let old = await publicationStatus(publication.current.id);
        if (old.status === "PENDING") old = await cancelPublication(publication.current.id);
        if (old.status === "PUBLISHED") {
          const previous = publication.current;
          if (previous.draft.targetPostId) await updatePost(previous.draft.targetPostId, previous.draft.content, old.post?.mediaIds ?? previous.mediaIds ?? [], previous.draft.visibility, previous.draft.taggedUserIds, previous.draft.version ?? undefined, previous.id);
          else await addPost(previous.draft.content, old.post?.mediaIds ?? previous.mediaIds ?? [], previous.draft.visibility, previous.draft.taggedUserIds, previous.id);
          publication.current = null; onClose(); return;
        }
        publication.current = null; attachments.resetUploads();
      }
      if (!publication.current) publication.current = { id: crypto.randomUUID(), draft };
      const attempt = publication.current;
      const state = await beginPublication(attempt.id, attempt.draft);
      const mediaIds = state.status === "PUBLISHED" ? state.post?.mediaIds ?? attempt.mediaIds ?? [] : await attachments.uploadAll(attempt.id);
      attempt.mediaIds = mediaIds;
      if (isEdit) {
        await updatePost(editPost!.id, finalContent, mediaIds, visibility, taggedUserIds, editPost!.version, attempt.id);
        publication.current = null; onClose();
      } else {
        await addPost(finalContent, mediaIds, visibility, taggedUserIds, attempt.id);
        publication.current = null; onClose();
      }
    } catch (error) {
      let committed = false;
      if (publication.current) {
        try {
          const decision = await cancelPublication(publication.current.id);
          committed = decision.status === "PUBLISHED";
          if (decision.status === "CANCELLED") { publication.current = null; attachments.resetUploads(); }
        } catch { /* Keep the idempotency key until the server decision can be recovered. */ }
      }
      const status = (error as { response?: { status?: number } }).response?.status;
      setSubmitError(committed ? "Bài đã được lưu, nhưng chưa tải lại được giao diện. Bấm Đăng để đồng bộ, không tạo bài mới." : status === 409
        ? "Bài viết đã được thay đổi. Hãy tải lại bài viết trước khi sửa tiếp. Nội dung đang nhập vẫn được giữ ở đây."
        : "Không lưu được bài viết. Nội dung đang nhập vẫn được giữ để bạn thử lại.");
      console.error(error);
    } finally {
      isSubmittingRef.current = false;
      setIsLoading(false);
    }
  }

  const locationRequest = useRef(0);
  const locationAbort = useRef<AbortController | null>(null);
  const [locationError, setLocationError] = useState(false);
  const [locationSearched, setLocationSearched] = useState(false);
  const retryLocation = useRef<() => void>(() => {});
  useEffect(() => () => {
    locationRequest.current++;
    locationAbort.current?.abort();
    if (searchTimeout.current) clearTimeout(searchTimeout.current);
  }, []);

  function startLocationRequest() {
    if (searchTimeout.current) clearTimeout(searchTimeout.current);
    locationAbort.current?.abort();
    locationAbort.current = new AbortController();
    setLocationError(false); setSearchResults([]); setLocationSearched(false);
    return ++locationRequest.current;
  }

  function handleCurrentLocation() {
    retryLocation.current = handleCurrentLocation;
    const request = startLocationRequest();
    if (!navigator.geolocation) { setLocationError(true); return; }
    setIsSearchingLoc(true);
    navigator.geolocation.getCurrentPosition(async pos => {
      if (request !== locationRequest.current) return;
      try {
        const res = await fetch(`https://nominatim.openstreetmap.org/reverse?format=json&lat=${pos.coords.latitude}&lon=${pos.coords.longitude}`, { signal: locationAbort.current?.signal });
        if (!res.ok) throw new Error("Location unavailable");
        const data = await res.json();
        if (request === locationRequest.current) { setLocation(data.display_name.split(",")[0]); setSearchResults([]); }
      } catch { if (request === locationRequest.current) setLocationError(true); }
      finally { if (request === locationRequest.current) setIsSearchingLoc(false); }
    }, () => { if (request === locationRequest.current) { setLocationError(true); setIsSearchingLoc(false); } }, { timeout: 10000 });
  }

  function handleSearchLocation(query: string) {
    setLocation(query);
    retryLocation.current = () => handleSearchLocation(query);
    const request = startLocationRequest();
    if (query.trim().length < 3) { setIsSearchingLoc(false); return; }
    setIsSearchingLoc(true);
    searchTimeout.current = setTimeout(async () => {
      try {
        const res = await fetch(`https://nominatim.openstreetmap.org/search?format=json&q=${encodeURIComponent(query)}&limit=5`, { signal: locationAbort.current?.signal });
        if (!res.ok) throw new Error("Location unavailable");
        const data = await res.json();
        if (request === locationRequest.current) { setSearchResults(data); setLocationSearched(true); }
      } catch { if (request === locationRequest.current) setLocationError(true); }
      finally { if (request === locationRequest.current) setIsSearchingLoc(false); }
    }, 500);
  }

    function insertEmoji(emoji: string) {
      const el = textareaRef.current;
      if (!el) return;
      const start = el.selectionStart;
      const end = el.selectionEnd;
      const newVal = content.slice(0, start) + emoji + content.slice(end);
      setContent(newVal);
      setTimeout(() => {
        el.selectionStart = el.selectionEnd = start + emoji.length;
        el.focus();
      }, 0);
    }

    // Function to get tagged friends names
    const getTaggedNames = () => {
      if (taggedUserIds.length === 0) return "";
      const taggedFriends = taggedUserIds.map(id => {
        const friendItem = friendsList.find(f => f.user.id === id || f.friend.id === id);
        if (friendItem) {
          return friendItem.user.id === user?.id ? friendItem.friend.displayName : friendItem.user.displayName;
        }
        return "Người dùng";
      });
      
      if (taggedFriends.length === 1) return ` cùng với ${taggedFriends[0]}`;
      if (taggedFriends.length === 2) return ` cùng với ${taggedFriends[0]} và ${taggedFriends[1]}`;
      if (taggedFriends.length === 3) return ` cùng với ${taggedFriends[0]}, ${taggedFriends[1]} và ${taggedFriends[2]}`;
      return ` cùng với ${taggedFriends[0]}, ${taggedFriends[1]}, ${taggedFriends[2]} và ${taggedFriends.length - 3} người khác`;
    };

    return (
      <div className="fixed inset-0 z-[100] flex items-center justify-center p-3">
        {/* Backdrop */}
        <div className="absolute inset-0 glass-scrim" onClick={onClose} />

        {/* Modal */}
        <div className="relative glass-modal rounded-3xl w-full max-w-[540px] flex flex-col max-h-[90vh] animate-glass-modal"
          onDragOver={event => { if (event.dataTransfer.types.includes("Files")) event.preventDefault(); }}
          onDrop={event => { if (event.dataTransfer.files.length) { event.preventDefault(); if (!isLoading) { attachments.add(event.dataTransfer.files); setShowImageInput(true); setBgGradient(null); } } }}>
          {/* Header */}
          <div className="flex items-center justify-between px-5 py-3.5 border-b glass-divider">
            <div className="w-9" />
            <h2 className="font-bold tracking-[-0.02em] text-[#0F172A] text-lg">
              {isEdit ? "Chỉnh sửa bài viết" : "Tạo bài viết"}
            </h2>
            <button
              aria-label="Đóng trình soạn bài"
              onClick={onClose}
              className="w-9 h-9 rounded-full glass-icon-orb flex items-center justify-center"
            >
              <svg className="w-4 h-4" fill="currentColor" viewBox="0 0 20 20">
                <path fillRule="evenodd" d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z" clipRule="evenodd" />
              </svg>
            </button>
          </div>

          {/* Vùng chứa nội dung có thể cuộn */}
          <div className="flex-1 overflow-y-auto custom-scrollbar">
            {/* Author */}
            <div className="flex items-center gap-3 px-5 pt-4 pb-2">
            <MediaImage src={profile.avatar} alt="me" className="w-10 h-10 rounded-full object-cover ring-2 ring-white shadow-xs" />
            <div>
              <p className="font-semibold text-[#0F172A] text-sm">
                <span className="font-bold">{profile.name}</span>
                <span className="font-normal text-[#526075]">
                  {getTaggedNames()}
                </span>
                {location && (
                  <span className="text-[#526075] font-normal">
                    {" "}đang ở <span className="font-semibold text-[#0F172A]">{location}</span>
                  </span>
                )}
              </p>
              <div className="relative mt-1">
                <button
                  onClick={() => setShowPrivacy(!showPrivacy)}
                  className="flex items-center gap-1.5 glass-btn-secondary text-xs font-semibold px-2.5 py-1 rounded-lg"
                >
                  <span>{currentPrivacy?.icon}</span>
                  {currentPrivacy?.label}
                  <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" strokeWidth={2} viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" d="M19 9l-7 7-7-7" />
                  </svg>
                </button>

                {showPrivacy && (
                  <div className="absolute top-full left-0 mt-1.5 w-40 glass-dropdown rounded-2xl p-1.5 z-50 animate-glass-dropdown">
                    {PRIVACY_OPTIONS.map(opt => (
                      <button
                        key={opt.value}
                        onClick={() => { setVisibility(opt.value); setShowPrivacy(false); }}
                        className="flex items-center gap-2 w-full px-3 py-2 text-sm font-medium text-[#0F172A] hover:bg-slate-900/[0.05] rounded-xl text-left transition-colors"
                      >
                        <span>{opt.icon}</span> {opt.label}
                      </button>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </div>

          <div
            className="mx-5 rounded-2xl overflow-hidden mb-3 transition-all"
            style={bgGradient ? { background: bgGradient } : {}}
          >
            <textarea
              ref={textareaRef}
              value={content}
              onChange={(e) => setContent(e.target.value)}
              placeholder={`${profile.name ? profile.name.trim().split(" ").pop() : ""} ơi, bạn đang nghĩ gì thế?`}
              rows={bgGradient ? 4 : 2}
              style={bgGradient ? {} : { minHeight: attachments.items.length ? "52px" : "86px" }}
              className={`w-full resize-none outline-none text-[#0F172A] placeholder-[#64748B] leading-relaxed ${bgGradient
                ? "bg-transparent text-white placeholder-white/75 text-2xl sm:text-3xl font-bold text-center py-20 px-6 max-h-[300px] overflow-y-auto custom-scrollbar transition-all" : "bg-transparent text-[15.5px] p-1 overflow-hidden"
                }`}
            />
          </div>

          {/* Background color picker */}
          {!showImageInput && (
            <div className="px-5 mb-3 flex items-center gap-2">
              {BG_COLORS.map((bg, i) => (
                  <button
                    key={i}
                    onClick={() => setBgGradient(bg === bgGradient ? null : bg)}
                    className={
                      `w-8 h-8 rounded-xl transition-all hover:scale-105 ` +
                      (bgGradient === bg 
                        ? "ring-2 ring-offset-2 ring-[#0F62FE] scale-105" 
                        : "border border-slate-900/10 shadow-2xs")
                    }
                    style={{ background: bg ?? "rgba(226, 234, 244, 0.85)" }}
                    title={bg ? "Nền màu" : "Không nền"}
                  >
                    {!bg && <span className="text-xs text-[#526075] flex items-center justify-center h-full font-bold">Aa</span>}
                  </button>
              ))}
            </div>
          )}

          {(showImageInput || attachments.items.length > 0) && <PostAttachments manager={attachments} disabled={isLoading} />}

          {/* Tag Friends UI */}
          {showTagFriends && (
            <div className="mx-5 mb-3 p-3.5 border border-slate-900/[0.08] bg-white/65 rounded-2xl max-h-60 overflow-y-auto">
              <h3 className="font-semibold text-sm text-[#0F172A] mb-2">Gắn thẻ người khác</h3>
              {friendsError ? <LoadError message="Không tải được bạn bè." onRetry={() => setFriendsAttempt(n => n + 1)} /> : friendsLoading || !friendsLoaded ? <UserRowsSkeleton count={3} /> : friendsList.length === 0 ? <p className="py-3 text-sm text-[#526075]">Chưa có bạn bè.</p> : (
                <div className="flex flex-col gap-2">
                  {friendsList.map(f => {
                    const friendId = f.user.id === user?.id ? f.friend.id : f.user.id;
                    const friendName = f.user.id === user?.id ? f.friend.displayName : f.user.displayName;
                    const friendAvatar = f.user.id === user?.id ? f.friend.avatarUrl : f.user.avatarUrl;
                    const isTagged = taggedUserIds.includes(friendId);
                    return (
                      <div key={f.id} className="flex items-center justify-between p-2 hover:bg-gray-50 rounded-lg cursor-pointer" onClick={() => {
                        if (isTagged) {
                          setTaggedUserIds(prev => prev.filter(id => id !== friendId));
                        } else {
                          setTaggedUserIds(prev => [...prev, friendId]);
                        }
                      }}>
                        <div className="flex items-center gap-2">
                          <MediaImage alt={friendName || "Bạn bè"} src={friendAvatar || "https://ui-avatars.com/api/?name=" + friendName} className="w-8 h-8 rounded-full" />
                          <span className="text-sm font-medium">{friendName}</span>
                        </div>
                        <input type="checkbox" checked={isTagged} readOnly className="w-4 h-4 rounded border-gray-300 text-blue-600 focus:ring-blue-500" />
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          )}

          {/* Location input with Search & GPS */}
          {showLocationInput && (
            <div className="mx-5 mb-3 relative">
              <div
                className={
                  "flex items-center gap-2 glass-input rounded-full " +
                  "px-4 py-2 transition-colors"
                }
              >
                <svg
                  className="w-5 h-5 text-[#526075] flex-shrink-0"
                  fill="currentColor"
                  viewBox="0 0 24 24"
                >
                  <path d={
                    "M15.5 14h-.79l-.28-.27C15.41 12.59 16 11.11 16 9.5 16 5.91 " +
                    "13.09 3 9.5 3S3 5.91 3 9.5 5.91 16 9.5 16c1.61 0 3.09-.59 " +
                    "4.23-1.57l.27.28v.79l5 4.99L20.49 19l-4.99-5zm-6 0C7.01 " +
                    "14 5 11.99 5 9.5S7.01 5 9.5 5 14 7.01 14 9.5 11.99 14 9.5 14z"
                  } />
                </svg>

                <input
                  type="text"
                  placeholder="Tìm kiếm vị trí..."
                  value={location ?? ""}
                  onChange={(e) => handleSearchLocation(e.target.value)}
                  className={
                    "w-full bg-transparent outline-none text-[15px] " +
                    "text-[#0F172A] placeholder-[#64748B]"
                  }
                />

                {/* GPS Button */}
                <button
                  onClick={handleCurrentLocation}
                  title="Sử dụng vị trí hiện tại"
                  className={
                    "flex-shrink-0 p-1.5 hover:bg-slate-900/[0.06] rounded-full " +
                    "text-[#526075] transition-colors"
                  }
                >
                  {isSearchingLoc ? (
                    <span
                      className={
                        "w-5 h-5 block border-2 border-red-500 " +
                        "border-t-transparent rounded-full animate-spin"
                      }
                    ></span>
                  ) : (
                    <svg className="w-5 h-5" fill="currentColor" viewBox="0 0 24 24">
                      <path d={
                        "M12 8c-2.21 0-4 1.79-4 4s1.79 4 4 4 4-1.79 4-4" +
                        "-1.79-4-4-4zm8.94 3c-.46-4.17-3.77-7.48-7.94-7.94" +
                        "V1h-2v2.06C6.83 3.52 3.52 6.83 3.06 11H1v2h2.06" +
                        "c.46 4.17 3.77 7.48 7.94 7.94V23h2v-2.06c4.17-.46 " +
                        "7.48-3.77 7.94-7.94H23v-2h-2.06zM12 19c-3.87 0-7" +
                        "-3.13-7-7s3.13-7 7-7 7 3.13 7 7-3.13 7-7 7z"
                      } />
                    </svg>
                  )}
                </button>
              </div>

              {isSearchingLoc && <UserRowsSkeleton count={2} label="Đang tìm địa điểm" />}
              {locationError && <LoadError message="Không tải được địa điểm." onRetry={() => retryLocation.current()} />}
              {locationSearched && !isSearchingLoc && !locationError && searchResults.length === 0 && <p className="py-2 text-sm text-[#526075]">Không tìm thấy địa điểm phù hợp.</p>}
              {/* Dropdown Results */}
              {searchResults.length > 0 && (
                <div
                  className={
                    "absolute top-full left-0 right-0 mt-2 glass-dropdown rounded-2xl z-50 max-h-60 " +
                    "overflow-y-auto custom-scrollbar"
                  }
                >
                  {searchResults.map((place, idx) => {
                    const parts = place.display_name.split(",");
                    const mainName = parts[0];
                    const subName = parts.slice(1).join(",").trim();
                    return (
                      <div
                        key={idx}
                        onClick={() => {
                          setLocation(mainName);
                          setSearchResults([]);
                        }}
                        className={
                          "flex items-center gap-3 p-3 hover:bg-slate-900/[0.04] " +
                          "cursor-pointer transition-colors border-b " +
                          "border-slate-900/[0.06] last:border-0"
                        }
                      >
                        <div
                          className={
                            "w-10 h-10 rounded-full bg-slate-900/[0.06] flex " +
                            "items-center justify-center flex-shrink-0"
                          }
                        >
                          <svg
                            className="w-6 h-6 text-[#0F172A]"
                            fill="currentColor"
                            viewBox="0 0 24 24"
                          >
                            <path d={
                              "M12 2C8.13 2 5 5.13 5 9c0 5.25 7 13 7 13s7-7.75 " +
                              "7-13c0-3.87-3.13-7-7-7zm0 9.5c-1.38 0-2.5-1.12-" +
                              "2.5-2.5s1.12-2.5 2.5-2.5 2.5 1.12 2.5 2.5-1.12 " +
                              "2.5-2.5 2.5z"
                            } />
                          </svg>
                        </div>
                        <div className="flex flex-col overflow-hidden">
                          <span
                            className={
                              "text-[15px] font-semibold text-[#0F172A] truncate"
                            }
                          >
                            {mainName}
                          </span>
                          <span className="text-[13px] text-[#526075] truncate">
                            {subName}
                          </span>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          )}
          
          </div> {/* Kết thúc Vùng chứa nội dung có thể cuộn */}

          {/* Toolbar */}
          <div className="mx-5 mb-3 rounded-2xl border border-slate-900/[0.08] bg-white/65 px-3.5 py-2 flex items-center justify-between">
            <span className="text-sm font-semibold text-[#0F172A]">
              Thêm vào bài viết của bạn
            </span>

            {/* Relative wrapper to anchor the emoji picker precisely above the button */}
            <div className="flex items-center gap-1 relative">

              {/* Full Emoji Picker anchored to the toolbar */}
              {showEmoji && (
                <div
                  className={
                    "absolute right-0 bottom-12 z-[100] shadow-2xl rounded-2xl " +
                    "overflow-hidden border border-slate-900/10"
                  }
                >
                  <LazyEmojiPicker
                    onEmojiClick={(emojiData) => insertEmoji(emojiData.emoji)}
                    emojiStyle={"facebook" as EmojiStyle}
                    theme={"light" as Theme}
                    searchPlaceholder="Tìm kiếm cảm xúc..."
                    previewConfig={{ showPreview: false }}
                    skinTonesDisabled={true}
                    width={320}
                    height={320}
                  />
                </div>
              )}

              <button
                onClick={() => {
                  setShowImageInput(p => !p);
                  setActiveTab(p => p === 'image' ? null : 'image');
                  setBgGradient(null);
                  setShowLocationInput(false);
                  setShowTagFriends(false);
                  setShowEmoji(false);
                }}
                className={
                  "w-9 h-9 rounded-full hover:bg-slate-900/[0.06] " +
                  "flex items-center justify-center transition-colors " +
                  (activeTab === 'image' ? "bg-[#0F62FE]/12 text-[#0F62FE]" : "bg-transparent text-[#0D9488]")
                }
                title="Photo/Video"
              >
                <svg
                  className="w-5 h-5"
                  fill="currentColor"
                  viewBox="0 0 24 24"
                >
                  <path d={
                    "M21 19V5c0-1.1-.9-2-2-2H5c-1.1 0-2 .9-2 2v14" +
                    "c0 1.1.9 2 2 2h14c1.1 0 2-.9 2-2zM8.5 13.5" +
                    "l2.5 3.01L14.5 12l4.5 6H5l3.5-4.5z"
                  } />
                </svg>
              </button>

              <button
                onClick={() => {
                  setShowEmoji(p => !p);
                  setActiveTab(p => p === 'emoji' ? null : 'emoji');
                  setShowLocationInput(false);
                  setShowTagFriends(false);
                }}
                className={
                  "w-9 h-9 rounded-full hover:bg-slate-900/[0.06] " +
                  "flex items-center justify-center transition-colors " +
                  (activeTab === 'emoji' ? "bg-[#0F62FE]/12 text-[#0F62FE]" : "bg-transparent text-[#0F62FE]")
                }
                title="Feeling/Activity"
              >
                <svg
                  className="w-5 h-5"
                  fill="currentColor"
                  viewBox="0 0 24 24"
                >
                  <path d={
                    "M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 " +
                    "10-10S17.52 2 12 2zm0 18c-4.41 0-8-3.59-8-8" +
                    "s3.59-8 8-8 8 3.59 8 8-3.59 8-8 8zm3.5-9c.83 " +
                    "0 1.5-.67 1.5-1.5S16.33 8 15.5 8 14 8.67 14 9.5" +
                    "s.67 1.5 1.5 1.5zm-7 0c.83 0 1.5-.67 1.5-1.5" +
                    "S9.33 8 8.5 8 7 8.67 7 9.5 7.67 11 8.5 11zm3.5 " +
                    "6.5c2.33 0 4.31-1.46 5.11-3.5H6.89c.8 2.04 2.78 " +
                    "3.5 5.11 3.5z"
                  } />
                </svg>
              </button>

              <button
                onClick={() => {
                  setShowTagFriends(p => !p);
                  setActiveTab(p => p === 'tag' ? null : 'tag');
                  setShowLocationInput(false);
                  setShowEmoji(false);
                }}
                className={
                  "w-9 h-9 rounded-full hover:bg-slate-900/[0.06] " +
                  "flex items-center justify-center transition-colors " +
                  (activeTab === 'tag' ? "bg-[#0F62FE]/12 text-[#0F62FE]" : "bg-transparent text-[#526075]")
                }
                title="Tag friends"
              >
                <svg
                  className="w-5 h-5"
                  fill="currentColor"
                  viewBox="0 0 24 24"
                >
                  <path d={
                    "M12 12c2.21 0 4-1.79 4-4s-1.79-4-4-4-4 1.79-4 4 " +
                    "1.79 4 4 4zm0 2c-2.67 0-8 1.34-8 4v2h16v-2" +
                    "c0-2.66-5.33-4-8-4z"
                  } />
                </svg>
              </button>

              <button
                onClick={() => {
                  setShowLocationInput(p => !p);
                  setActiveTab(p => p === 'location' ? null : 'location');
                  setShowTagFriends(false);
                  setShowEmoji(false);
                }}
                className={
                  "w-9 h-9 rounded-full hover:bg-slate-900/[0.06] " +
                  "flex items-center justify-center transition-colors " +
                  (activeTab === 'location' ? "bg-[#0F62FE]/12 text-[#0F62FE]" : "bg-transparent text-[#E11D48]")
                }
                title="Check in"
              >
                <svg
                  className="w-5 h-5"
                  fill="currentColor"
                  viewBox="0 0 24 24"
                >
                  <path d={
                    "M12 2C8.13 2 5 5.13 5 9c0 5.25 7 13 7 13s7-7.75 " +
                    "7-13c0-3.87-3.13-7-7-7zm0 9.5c-1.38 0-2.5-1.12-" +
                    "2.5-2.5s1.12-2.5 2.5-2.5 2.5 1.12 2.5 2.5-1.12 " +
                    "2.5-2.5 2.5z"
                  } />
                </svg>
              </button>
            </div>
          </div>

          {submitError && <p role="alert" className="mx-5 mb-3 text-sm text-[#B42318]">{submitError}</p>}
          {/* Submit */}
          <div className="px-5 pb-5">
            <button
              onClick={handleSubmit}
              disabled={!canSubmit || isLoading}
              className={`w-full h-11 rounded-xl font-bold text-sm transition-all ${canSubmit && !isLoading
                  ? "glass-btn-primary"
                  : "bg-slate-900/[0.07] text-[#94A3B8] cursor-not-allowed"
                }`}
            >
              {isLoading ? (isEdit ? "Đang lưu..." : "Đang đăng...") : (isEdit ? "Lưu" : "Đăng")}
            </button>
          </div>
        </div>
      </div>
    );
  }
