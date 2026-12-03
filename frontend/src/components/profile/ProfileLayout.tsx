import { PostSkeleton, UserRowsSkeleton, Skeleton } from "@/components/ui/Skeleton";
import LoadError from "@/components/ui/LoadError";
import MediaImage from "@/components/feed/MediaImage";
import { useState } from "react";
import { useNavigate } from "react-router";
import Post from "@/components/feed/Post";
import PostCreator from "@/components/feed/PostCreator";
import type { Post as PostType, FriendUser } from "@/types";
import { usePresence } from "@/providers/PresenceProvider";
import PresenceBadge from "@/components/ui/PresenceBadge";
import PresenceText from "@/components/ui/PresenceText";
import PresenceIndicator from "@/components/ui/PresenceIndicator";

export interface ProfileUser {
  name: string;
  avatar: string;
  cover?: string;
  bio?: string;
  location?: string;
  education?: string;
  work?: string;
  relationship?: string;
}

interface Props {
  presenceUserId?: string;
  user: ProfileUser;
  isOwn: boolean;
  posts: PostType[];
  friends?: FriendUser[];
  mutualFriends?: FriendUser[];
  mutualCount?: number;
  actionButtons: React.ReactNode;
  onEditCover?: () => void;
  onEditAvatar?: () => void;
  mutualLoading?: boolean;
  mutualError?: string | null;
  friendsLoading?: boolean;
  friendsError?: string | null;
  retryFriends?: () => void;
  loading?: boolean;
  hasMore?: boolean;
  feedError?: string | null;
  retryFeed?: () => void;
}

const TABS_OWN   = ["Bài viết", "Giới thiệu", "Bạn bè", "Ảnh", "Video"];
const TABS_OTHER = ["Dòng thời gian", "Giới thiệu", "Bạn bè", "Ảnh", "Video"];

export default function ProfileLayout({
  user, isOwn, posts, friends = [], mutualFriends = [], mutualCount = 0,
  mutualLoading = false, mutualError, friendsLoading = false, friendsError, retryFriends,
  actionButtons, onEditCover, onEditAvatar, loading = false, hasMore = false, feedError, retryFeed, presenceUserId
}: Props) {
  const navigate = useNavigate();
  const TABS = isOwn ? TABS_OWN : TABS_OTHER;
  const [activeTab, setActiveTab] = useState(TABS[0].toLowerCase());
  const [friendTab, setFriendTab] = useState<"all" | "mutual">("all");
  const [searchQuery, setSearchQuery] = useState("");
  const [aboutSubTab, setAboutSubTab] = useState<"overview" | "work" | "places" | "contact">("overview");

  const coverSrc = user.cover || "/default-cover.svg";

  const bioItems = [
    user.bio          && { icon: <svg className="w-5 h-5 text-[#65676B]" fill="currentColor" viewBox="0 0 24 24"><path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm0 3c1.66 0 3 1.34 3 3s-1.34 3-3 3-3-1.34-3-3 1.34-3 3-3zm0 14.2c-2.5 0-4.71-1.28-6-3.22.03-1.99 4-3.08 6-3.08 1.99 0 5.97 1.09 6 3.08-1.29 1.94-3.5 3.22-6 3.22z"/></svg>, label: "Tài khoản", text: user.bio },
    user.work         && { icon: <svg className="w-5 h-5 text-[#65676B]" fill="currentColor" viewBox="0 0 24 24"><path d="M20 6h-4V4c0-1.11-.89-2-2-2h-4c-1.11 0-2 .89-2 2v2H4c-1.11 0-1.99.89-1.99 2L2 19c0 1.11.89 2 2 2h16c1.11 0 2-.89 2-2V8c0-1.11-.89-2-2-2zm-6 0h-4V4h4v2z"/></svg>, label: "Công việc", text: `Làm việc tại ${user.work}` },
    user.education    && { icon: <svg className="w-5 h-5 text-[#65676B]" fill="currentColor" viewBox="0 0 24 24"><path d="M12 3L1 9l4 2.18v6L12 21l7-3.82v-6l2.12-1.15V17h2V7.4L12 3zm6.82 6L12 12.72 5.18 9 12 5.28 18.82 9zM17 15.99l-5 2.73-5-2.73v-3.72l5 2.73 5-2.73v3.72z"/></svg>, label: "Học vấn", text: `Học tại ${user.education}` },
    user.location     && { icon: <svg className="w-5 h-5 text-[#65676B]" fill="currentColor" viewBox="0 0 24 24"><path d="M12 3L2 12h3v8h6v-6h2v6h6v-8h3L12 3zm5 15h-2v-6H9v6H7v-7.81l5-4.5 5 4.5V18z"/></svg>, label: "Nơi sống", text: `Sống tại ${user.location}` },
    user.relationship && { icon: <svg className="w-5 h-5 text-[#65676B]" fill="currentColor" viewBox="0 0 24 24"><path d="M16 11c1.66 0 2.99-1.34 2.99-3S17.66 5 16 5c-1.66 0-3 1.34-3 3s1.34 3 3 3zm-8 0c1.66 0 2.99-1.34 2.99-3S9.66 5 8 5C6.34 5 5 6.34 5 8s1.34 3 3 3zm0 2c-2.33 0-7 1.17-7 3.5V19h14v-2.5c0-2.33-4.67-3.5-7-3.5zm8 0c-.29 0-.62.02-.97.05 1.16.84 1.97 1.97 1.97 3.45V19h6v-2.5c0-2.33-4.67-3.5-7-3.5z"/></svg>, label: "Mối quan hệ", text: user.relationship },
  ].filter(Boolean) as { icon: React.ReactNode; label: string; text: string }[];

  // Collect photos from avatar, cover, and posts
  const photos = [
    user.avatar,
    user.cover,
    ...posts.map((p) => p.image).filter(Boolean),
  ].filter((src): src is string => Boolean(src) && src !== "/default-avatar.svg" && src !== "/default-cover.svg");

  // Filter friends list for Friends tab
  const displayFriendsList = (!isOwn && friendTab === "mutual") ? mutualFriends : friends;
  const filteredFriends = displayFriendsList.filter((f) =>
    f.name.toLowerCase().includes(searchQuery.toLowerCase())
  );

  const friendList = isOwn ? friends : mutualFriends;
  const presence = usePresence(presenceUserId);

  return (
    <div className="min-h-[calc(100vh-64px)] pb-10">
      {/* ── Liquid Glass Profile Hero Stage ────────────────────── */}
      <div className="max-w-[960px] mx-auto px-3 sm:px-4 pt-4">
        <div className="glass-card rounded-3xl overflow-hidden">
          {/* Cover */}
          <div className="relative">
            <MediaImage src={coverSrc} alt="cover" className="w-full h-[200px] sm:h-[260px] md:h-[320px] object-cover" />
            <div className="pointer-events-none absolute inset-x-0 bottom-0 h-24 bg-gradient-to-t from-slate-950/30 to-transparent" />
            {isOwn && onEditCover && (
              <button
                onClick={onEditCover}
                className="absolute bottom-4 right-4 glass-modal text-[#0F172A] text-xs sm:text-sm font-semibold px-3.5 py-2 rounded-xl flex items-center gap-2 hover:bg-white transition-colors"
              >
                <svg className="w-4 h-4" fill="currentColor" viewBox="0 0 20 20"><path d="M4 3a2 2 0 00-2 2v10a2 2 0 002 2h12a2 2 0 002-2V5a2 2 0 00-2-2H4zm12 12H4l4-8 3 6 2-4 3 6z"/></svg>
                Chỉnh sửa ảnh bìa
              </button>
            )}
          </div>

          {/* Avatar + name + actions */}
          <div className="px-4 sm:px-6 pb-3">
            <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-3 -mt-12 sm:-mt-16 mb-3">
              {/* Avatar */}
              <div className="relative w-fit">
                <MediaImage
                  src={user.avatar}
                  alt={user.name}
                  referrerPolicy="no-referrer"
                  onClick={isOwn ? onEditAvatar : undefined}
                  onError={(e) => { e.currentTarget.src = "/default-avatar.svg"; }}
                  className={`w-[92px] h-[92px] sm:w-[132px] sm:h-[132px] md:w-[152px] md:h-[152px] rounded-full object-cover ring-4 ring-white shadow-md hover:opacity-95 transition-opacity bg-white ${isOwn ? "cursor-pointer" : ""}`}
                />
                {isOwn && (
                  <button
                    type="button"
                    aria-label="Đổi ảnh đại diện"
                    title="Đổi ảnh đại diện"
                    onClick={onEditAvatar}
                    className="absolute bottom-1.5 right-1.5 md:bottom-2.5 md:right-2.5 glass-modal w-9 h-9 rounded-full flex items-center justify-center hit-target-expand active:scale-[0.93] hover:bg-white transition-[background-color,transform] duration-150"
                  >
                    <svg className="w-4 h-4 text-[#0F172A]" fill="currentColor" viewBox="0 0 20 20" aria-hidden="true"><path d="M4 3a2 2 0 00-2 2v10a2 2 0 002 2h12a2 2 0 002-2V5a2 2 0 00-2-2H4zm12 12H4l4-8 3 6 2-4 3 6z"/></svg>
                  </button>
                )}
              </div>
              {/* Action buttons */}
              <div className="flex flex-wrap gap-2 pb-1">{actionButtons}</div>
            </div>

            {/* Name + stats */}
            <h1 className="text-2xl sm:text-3xl font-bold tracking-[-0.025em] text-[#0F172A] leading-tight">{user.name}</h1>
            {presenceUserId && <div className="relative mt-1 pl-4"><span className="absolute left-0 top-1 h-3 w-3"><PresenceBadge status={presence.status} /></span><PresenceText presence={presence} /></div>}
            {user.bio && <p className="text-[#526075] text-sm mt-1 max-w-[60ch]">{user.bio}</p>}
            <p className="text-[#526075] text-sm mt-1 font-medium">
              {friendsLoading && friends.length === 0 ? <Skeleton className="mt-2 h-3 w-40" /> : friendsError && friends.length === 0 ? "Chưa tải được danh sách bạn bè" : isOwn
                ? `${friends.length} người bạn`
                : `${friends.length} người bạn${mutualLoading ? "" : ` · ${mutualCount} bạn chung`}`}
            </p>

            {!isOwn && mutualLoading && <UserRowsSkeleton count={1} label="Đang tải bạn chung" />}
            {!isOwn && mutualError && <LoadError message={mutualError} onRetry={retryFriends || (() => {})} />}
            {/* Mutual friends avatars preview (others only) */}
            {!isOwn && mutualFriends.length > 0 && (
              <div className="flex items-center gap-1 mt-2">
                <div className="flex -space-x-2 overflow-hidden">
                  {mutualFriends.slice(0, 5).map((f) => (
                    <MediaImage key={f.id} src={f.avatar || "/default-avatar.svg"} alt={f.name} title={f.name}
                      className="w-8 h-8 rounded-full object-cover ring-2 ring-white cursor-pointer hover:opacity-90 transition-opacity"
                      onClick={() => navigate(`/profile/${f.id}`)} />
                  ))}
                </div>
                <span className="text-xs text-[#526075] ml-2">
                  {mutualFriends.slice(0, 2).map((f) => f.name).join(", ")}
                  {mutualFriends.length > 2 ? ` và ${mutualFriends.length - 2} người bạn chung khác` : " là bạn chung"}
                </span>
              </div>
            )}

            {/* Segmented glass Tab bar */}
            <div className="border-t glass-divider mt-4 pt-3 flex gap-1.5 overflow-x-auto no-scrollbar">
              {TABS.map(tab => (
                <button key={tab} onClick={() => setActiveTab(tab.toLowerCase())}
                  className={`flex-shrink-0 px-4 py-2 text-sm font-semibold transition-all rounded-full
                    ${activeTab === tab.toLowerCase() ? "glass-pill-active" : "text-[#526075] hover:text-[#0F172A] hover:bg-slate-900/[0.045]"}`}>
                  {tab}
                </button>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* ── Content ───────────────────────────────────────────── */}
      <div className="max-w-[960px] mx-auto px-3 sm:px-4 mt-4 pb-8">

        {/* 1. Timeline / Bài viết tab */}
        {(activeTab === "bài viết" || activeTab === "dòng thời gian") && (
          <div className="flex flex-col md:flex-row gap-4">
            {/* Left col */}
            <div className="w-full md:w-[350px] md:flex-shrink-0 space-y-4">
              {/* Bio / Giới thiệu box */}
              <div className="glass-card rounded-2xl p-4 sm:p-5">
                <h3 className="font-bold text-[#0F172A] text-[17px] tracking-[-0.015em] mb-3">Giới thiệu</h3>
                {bioItems.length === 0 ? (
                  <p className="text-sm text-[#526075] italic">Chưa có thông tin giới thiệu.</p>
                ) : (
                  bioItems.map(({ icon, text }) => (
                    <div key={text} className="flex items-start gap-2.5 py-1.5 text-sm text-[#0F172A]">
                      <span className="text-base flex-shrink-0 mt-0.5">{icon}</span>
                      <span className="leading-snug">{text}</span>
                    </div>
                  ))
                )}
                {isOwn && onEditAvatar && (
                  <button onClick={onEditAvatar}
                    className="mt-3 w-full glass-btn-secondary font-semibold text-sm py-2 rounded-xl flex items-center justify-center gap-2">
                    <svg className="w-4 h-4" fill="currentColor" viewBox="0 0 20 20"><path d="M13.586 3.586a2 2 0 112.828 2.828l-.793.793-2.828-2.828.793-.793zM11.379 5.793L3 14.172V17h2.828l8.38-8.379-2.83-2.828z"/></svg>
                    Chỉnh sửa chi tiết
                  </button>
                )}
              </div>

              {/* Friends Widget Box */}
              <div className="glass-card rounded-2xl p-4 sm:p-5">
                <div className="flex items-center justify-between mb-3">
                  <div>
                    <h3 className="font-bold text-[#0F172A] text-[17px] tracking-[-0.015em] leading-tight">Bạn bè</h3>
                    <p className="text-xs text-[#526075] mt-0.5">{friends.length} người bạn</p>
                  </div>
                  <button
                    onClick={() => setActiveTab("bạn bè")}
                    className="text-[#0F62FE] text-xs font-semibold glass-btn-soft px-3 py-1.5 rounded-full"
                  >
                    Xem tất cả
                  </button>
                </div>

                {friendsError && friends.length > 0 && <LoadError message={friendsError} onRetry={retryFriends || (() => {})} />}
                {friendsLoading && friends.length === 0 ? <UserRowsSkeleton /> : friendsError && friends.length === 0 ? <LoadError message={friendsError} onRetry={retryFriends || (() => {})} /> : friends.length === 0 ? (
                  <p className="py-4 text-center text-xs text-[#526075]">Chưa có bạn bè nào để hiển thị.</p>
                ) : (
                  <div className="grid grid-cols-3 gap-2.5">
                    {friends.slice(0, 9).map((f) => (
                      <div
                        key={f.id}
                        className="text-center cursor-pointer group"
                        onClick={() => navigate(`/profile/${f.id}`)}
                      >
                        <MediaImage
                          src={f.avatar || "/default-avatar.svg"}
                          alt={f.name}
                          className="w-full aspect-square rounded-xl object-cover group-hover:opacity-90 transition-opacity bg-slate-900/[0.04]"
                          onError={(e) => {
                            const target = e.target as HTMLImageElement;
                            if (!target.src.includes("default-avatar.svg")) {
                              target.src = "/default-avatar.svg";
                            }
                          }}
                        />
                        <p className="text-xs font-medium text-[#0F172A] mt-1 leading-tight truncate group-hover:underline">
                          {f.name}
                        </p>
                        <PresenceIndicator userId={String(f.id)} hideUnknown />
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* Mutual friends widget (others only) */}
              {!isOwn && mutualFriends.length > 0 && (
                <div className="glass-card rounded-2xl p-4 sm:p-5">
                  <div className="flex items-center justify-between mb-3">
                    <div>
                      <h3 className="font-bold text-[#0F172A] text-[17px] tracking-[-0.015em] leading-tight">Bạn chung</h3>
                      <p className="text-xs text-[#526075] mt-0.5">{mutualCount} người bạn chung</p>
                    </div>
                    <button
                      onClick={() => {
                        setActiveTab("bạn bè");
                        setFriendTab("mutual");
                      }}
                      className="text-[#0F62FE] text-xs font-semibold glass-btn-soft px-3 py-1.5 rounded-full"
                    >
                      Xem tất cả
                    </button>
                  </div>
                  <div className="grid grid-cols-3 gap-2.5">
                    {mutualFriends.slice(0, 6).map((f) => (
                      <div key={f.id} className="text-center cursor-pointer group" onClick={() => navigate(`/profile/${f.id}`)}>
                        <MediaImage src={f.avatar || "/default-avatar.svg"} alt={f.name} className="w-full aspect-square rounded-xl object-cover group-hover:opacity-90 transition-opacity bg-slate-900/[0.04]" />
                        <p className="text-xs font-medium text-[#0F172A] mt-1 leading-tight truncate group-hover:underline">{f.name}</p>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>

            {/* Right col: posts */}
            <div className="flex-1 space-y-4 min-w-0">
              {isOwn && <PostCreator />}
              {feedError && <p role="alert" className="rounded-2xl glass-card p-4 text-sm text-[#B42318]">{feedError} <button onClick={retryFeed} className="font-semibold text-[#0F62FE] underline">Thử lại</button></p>}
              {posts.length === 0 && !loading && !feedError
                ? <div className="glass-card rounded-2xl p-8 text-center text-[#526075]">
                  <div className="flex justify-center mb-3"><svg className="w-12 h-12 text-[#94A3B8]" fill="currentColor" viewBox="0 0 24 24"><path d="M19 3H5c-1.1 0-2 .9-2 2v14c0 1.1.9 2 2 2h14c1.1 0 2-.9 2-2V5c0-1.1-.9-2-2-2zM9 17H7v-2h2v2zm0-4H7v-2h2v2zm0-4H7V7h2v2zm6 8h-4v-2h4v2zm0-4h-4v-2h4v2zm0-4h-4V7h4v2z"/></svg></div>
                    <p className="font-semibold text-base text-[#0F172A]">Chưa có bài viết nào</p>
                    {isOwn ? (
                      <p className="text-sm mt-1">Hãy chia sẻ khoảnh khắc đầu tiên của bạn với bạn bè!</p>
                    ) : (
                      <p className="text-sm mt-1">{user.name} chưa đăng bài viết nào trên trang cá nhân.</p>
                    )}
                  </div>
                : posts.map((post) => <Post key={post.id} post={post} context="profile" />)
              }

              {loading && <PostSkeleton count={posts.length ? 1 : 2} />}
              {!hasMore && posts.length > 0 && (
                <div className="text-center py-6 text-[#526075] text-sm">
                  Bạn đã xem hết bài viết!
                </div>
              )}
            </div>
          </div>
        )}

        {/* 2. Giới thiệu / About tab */}
        {activeTab === "giới thiệu" && (
          <div className="glass-card rounded-2xl p-4 sm:p-6 flex flex-col md:flex-row gap-6">
            {/* About Navigation Sidebar */}
            <div className="w-full md:w-[240px] flex-shrink-0 border-b md:border-b-0 md:border-r border-slate-900/[0.08] pr-0 md:pr-4 pb-4 md:pb-0 space-y-1">
              <h2 className="text-xl font-bold text-[#0F172A] mb-3 px-2">Giới thiệu</h2>
              <button
                onClick={() => setAboutSubTab("overview")}
                className={`w-full text-left px-3 py-2 rounded-xl text-sm font-semibold transition-colors flex items-center gap-2.5 ${
                  aboutSubTab === "overview" ? "glass-pill-active" : "text-[#526075] hover:bg-slate-900/[0.05] hover:text-[#0F172A]"
                }`}
              >
                <svg className="w-5 h-5" fill="currentColor" viewBox="0 0 24 24"><path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm0 3c1.66 0 3 1.34 3 3s-1.34 3-3 3-3-1.34-3-3 1.34-3 3-3zm0 14.2c-2.5 0-4.71-1.28-6-3.22.03-1.99 4-3.08 6-3.08 1.99 0 5.97 1.09 6 3.08-1.29 1.94-3.5 3.22-6 3.22z"/></svg> Tổng quan
              </button>
              <button
                onClick={() => setAboutSubTab("work")}
                className={`w-full text-left px-3 py-2 rounded-xl text-sm font-semibold transition-colors flex items-center gap-2.5 ${
                  aboutSubTab === "work" ? "glass-pill-active" : "text-[#526075] hover:bg-slate-900/[0.05] hover:text-[#0F172A]"
                }`}
              >
                <svg className="w-5 h-5" fill="currentColor" viewBox="0 0 24 24"><path d="M20 6h-4V4c0-1.11-.89-2-2-2h-4c-1.11 0-2 .89-2 2v2H4c-1.11 0-1.99.89-1.99 2L2 19c0 1.11.89 2 2 2h16c1.11 0 2-.89 2-2V8c0-1.11-.89-2-2-2zm-6 0h-4V4h4v2z"/></svg> Công việc và học vấn
              </button>
              <button
                onClick={() => setAboutSubTab("places")}
                className={`w-full text-left px-3 py-2 rounded-xl text-sm font-semibold transition-colors flex items-center gap-2.5 ${
                  aboutSubTab === "places" ? "glass-pill-active" : "text-[#526075] hover:bg-slate-900/[0.05] hover:text-[#0F172A]"
                }`}
              >
                <svg className="w-5 h-5" fill="currentColor" viewBox="0 0 24 24"><path d="M12 3L2 12h3v8h6v-6h2v6h6v-8h3L12 3zm5 15h-2v-6H9v6H7v-7.81l5-4.5 5 4.5V18z"/></svg> Nơi từng sống
              </button>
              <button
                onClick={() => setAboutSubTab("contact")}
                className={`w-full text-left px-3 py-2 rounded-xl text-sm font-semibold transition-colors flex items-center gap-2.5 ${
                  aboutSubTab === "contact" ? "glass-pill-active" : "text-[#526075] hover:bg-slate-900/[0.05] hover:text-[#0F172A]"
                }`}
              >
                <svg className="w-5 h-5" fill="currentColor" viewBox="0 0 24 24"><path d="M16 11c1.66 0 2.99-1.34 2.99-3S17.66 5 16 5c-1.66 0-3 1.34-3 3s1.34 3 3 3zm-8 0c1.66 0 2.99-1.34 2.99-3S9.66 5 8 5C6.34 5 5 6.34 5 8s1.34 3 3 3zm0 2c-2.33 0-7 1.17-7 3.5V19h14v-2.5c0-2.33-4.67-3.5-7-3.5zm8 0c-.29 0-.62.02-.97.05 1.16.84 1.97 1.97 1.97 3.45V19h6v-2.5c0-2.33-4.67-3.5-7-3.5z"/></svg> Thông tin cơ bản & Mối quan hệ
              </button>
            </div>

            {/* About Content Area */}
            <div className="flex-1 space-y-6">
              {(aboutSubTab === "overview" || aboutSubTab === "work") && (
                <div>
                  <h3 className="font-bold text-[#0F172A] text-base mb-3 border-b border-slate-900/[0.08] pb-2">
                    Công việc và học vấn
                  </h3>
                  <div className="space-y-4">
                    {user.work ? (
                      <div className="flex items-start gap-3">
                        <div className="w-10 h-10 rounded-xl bg-slate-900/[0.05] flex items-center justify-center text-lg flex-shrink-0">
                          <svg className="w-5 h-5 text-[#526075]" fill="currentColor" viewBox="0 0 24 24"><path d="M20 6h-4V4c0-1.11-.89-2-2-2h-4c-1.11 0-2 .89-2 2v2H4c-1.11 0-1.99.89-1.99 2L2 19c0 1.11.89 2 2 2h16c1.11 0 2-.89 2-2V8c0-1.11-.89-2-2-2zm-6 0h-4V4h4v2z"/></svg>
                        </div>
                        <div>
                          <p className="text-sm font-semibold text-[#0F172A]">Làm việc tại {user.work}</p>
                          <p className="text-xs text-[#526075]">Hiện tại</p>
                        </div>
                      </div>
                    ) : (
                      <p className="text-sm text-[#526075] italic">Chưa thêm thông tin công việc.</p>
                    )}

                    {user.education ? (
                      <div className="flex items-start gap-3">
                        <div className="w-10 h-10 rounded-xl bg-slate-900/[0.05] flex items-center justify-center text-lg flex-shrink-0">
                          <svg className="w-5 h-5 text-[#526075]" fill="currentColor" viewBox="0 0 24 24"><path d="M12 3L1 9l4 2.18v6L12 21l7-3.82v-6l2.12-1.15V17h2V7.4L12 3zm6.82 6L12 12.72 5.18 9 12 5.28 18.82 9zM17 15.99l-5 2.73-5-2.73v-3.72l5 2.73 5-2.73v3.72z"/></svg>
                        </div>
                        <div>
                          <p className="text-sm font-semibold text-[#0F172A]">Từng học tại {user.education}</p>
                          <p className="text-xs text-[#526075]">Trường học</p>
                        </div>
                      </div>
                    ) : (
                      <p className="text-sm text-[#526075] italic">Chưa thêm thông tin học vấn.</p>
                    )}
                  </div>
                </div>
              )}

              {(aboutSubTab === "overview" || aboutSubTab === "places") && (
                <div>
                  <h3 className="font-bold text-[#0F172A] text-base mb-3 border-b border-slate-900/[0.08] pb-2">
                    Nơi từng sống
                  </h3>
                  {user.location ? (
                    <div className="flex items-start gap-3">
                      <div className="w-10 h-10 rounded-xl bg-slate-900/[0.05] flex items-center justify-center text-lg flex-shrink-0"><svg className="w-5 h-5 text-[#526075]" fill="currentColor" viewBox="0 0 24 24"><path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm0 3c1.66 0 3 1.34 3 3s-1.34 3-3 3-3-1.34-3-3 1.34-3 3-3zm0 14.2c-2.5 0-4.71-1.28-6-3.22.03-1.99 4-3.08 6-3.08 1.99 0 5.97 1.09 6 3.08-1.29 1.94-3.5 3.22-6 3.22z"/></svg></div>
                      <div>
                        <p className="text-sm font-semibold text-[#0F172A]">Sống tại {user.location}</p>
                        <p className="text-xs text-[#526075]">Tỉnh/Thành phố hiện tại</p>
                      </div>
                    </div>
                  ) : (
                    <p className="text-sm text-[#526075] italic">Chưa thêm thông tin vị trí.</p>
                  )}
                </div>
              )}

              {(aboutSubTab === "overview" || aboutSubTab === "contact") && (
                <div>
                  <h3 className="font-bold text-[#0F172A] text-base mb-3 border-b border-slate-900/[0.08] pb-2">
                    Thông tin cơ bản và các mối quan hệ
                  </h3>
                  <div className="space-y-4">
                    {user.relationship ? (
                      <div className="flex items-start gap-3">
                        <div className="w-10 h-10 rounded-xl bg-slate-900/[0.05] flex items-center justify-center text-lg flex-shrink-0">
                          <svg className="w-5 h-5 text-[#526075]" fill="currentColor" viewBox="0 0 24 24"><path d="M16 11c1.66 0 2.99-1.34 2.99-3S17.66 5 16 5c-1.66 0-3 1.34-3 3s1.34 3 3 3zm-8 0c1.66 0 2.99-1.34 2.99-3S9.66 5 8 5C6.34 5 5 6.34 5 8s1.34 3 3 3zm0 2c-2.33 0-7 1.17-7 3.5V19h14v-2.5c0-2.33-4.67-3.5-7-3.5zm8 0c-.29 0-.62.02-.97.05 1.16.84 1.97 1.97 1.97 3.45V19h6v-2.5c0-2.33-4.67-3.5-7-3.5z"/></svg>
                        </div>
                        <div>
                          <p className="text-sm font-semibold text-[#0F172A]">{user.relationship}</p>
                          <p className="text-xs text-[#526075]">Tình trạng quan hệ</p>
                        </div>
                      </div>
                    ) : (
                      <p className="text-sm text-[#526075] italic">Chưa cập nhật tình trạng mối quan hệ.</p>
                    )}

                    {user.location && (
                      <div className="flex items-start gap-3">
                        <div className="w-10 h-10 rounded-xl bg-slate-900/[0.05] flex items-center justify-center text-lg flex-shrink-0">
                          <svg className="w-5 h-5 text-[#526075]" fill="currentColor" viewBox="0 0 24 24"><path d="M12 3L2 12h3v8h6v-6h2v6h6v-8h3L12 3zm5 15h-2v-6H9v6H7v-7.81l5-4.5 5 4.5V18z"/></svg>
                        </div>
                        <div>
                          <p className="text-sm font-semibold text-[#0F172A]">Sống tại {user.location}</p>
                          <p className="text-xs text-[#526075]">Nơi ở</p>
                        </div>
                      </div>
                    )}

                    {user.bio && (
                      <div className="flex items-start gap-3">
                        <div className="w-10 h-10 rounded-xl bg-slate-900/[0.05] flex items-center justify-center text-lg flex-shrink-0"><svg className="w-5 h-5 text-[#526075]" fill="currentColor" viewBox="0 0 24 24"><path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm0 3c1.66 0 3 1.34 3 3s-1.34 3-3 3-3-1.34-3-3 1.34-3 3-3zm0 14.2c-2.5 0-4.71-1.28-6-3.22.03-1.99 4-3.08 6-3.08 1.99 0 5.97 1.09 6 3.08-1.29 1.94-3.5 3.22-6 3.22z"/></svg></div>
                        <div>
                          <p className="text-sm font-semibold text-[#0F172A]">{user.bio}</p>
                          <p className="text-xs text-[#526075]">Tiểu sử cá nhân</p>
                        </div>
                      </div>
                    )}
                  </div>
                </div>
              )}
            </div>
          </div>
        )}

        {/* 3. Bạn bè / Friends tab */}
        {activeTab === "bạn bè" && (
          <div className="glass-card rounded-2xl p-4 sm:p-6">
            {/* Header + Search bar */}
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-4 pb-3 border-b border-slate-900/[0.08]">
              <div>
                <h2 className="text-xl font-bold text-[#0F172A]">Bạn bè</h2>
                <p className="text-xs text-[#526075]">
                  {isOwn ? `${friends.length} người bạn` : `${friends.length} người bạn · ${mutualCount} bạn chung`}
                </p>
              </div>

              {/* Sub-tabs for other profile */}
              {!isOwn && (
                <div className="flex gap-1.5 glass-pill-rail p-1 rounded-full self-start sm:self-auto">
                  <button
                    type="button"
                    aria-pressed={friendTab === "all"}
                    onClick={() => setFriendTab("all")}
                    className={`min-h-8 px-3.5 py-1.5 text-xs font-semibold rounded-full active:scale-[0.97] transition-[background-color,color,transform] duration-150 ${
                      friendTab === "all" ? "glass-pill-active" : "text-[#526075] hover:text-[#0F172A]"
                    }`}
                  >
                    Tất cả bạn bè ({friends.length})
                  </button>
                  <button
                    type="button"
                    aria-pressed={friendTab === "mutual"}
                    onClick={() => setFriendTab("mutual")}
                    className={`min-h-8 px-3.5 py-1.5 text-xs font-semibold rounded-full active:scale-[0.97] transition-[background-color,color,transform] duration-150 ${
                      friendTab === "mutual" ? "glass-pill-active" : "text-[#526075] hover:text-[#0F172A]"
                    }`}
                  >
                    Bạn chung ({mutualCount})
                  </button>
                </div>
              )}

              {/* Search input */}
              <div className="relative w-full sm:w-64">
                <input
                  type="text"
                  placeholder="Tìm kiếm bạn bè..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  className="w-full pl-9 pr-4 py-2 glass-input rounded-full text-sm outline-none"
                />
                <svg className="w-4 h-4 text-[#526075] absolute left-3 top-2.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
                </svg>
              </div>
            </div>

            {/* Grid of friends */}
            <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-3">
              {(friendsLoading || (friendTab === "mutual" && mutualLoading)) && displayFriendsList.length === 0 ? <div className="col-span-full"><UserRowsSkeleton /></div> : friendsError && friends.length === 0 ? <div className="col-span-full"><LoadError message={friendsError} onRetry={retryFriends || (() => {})} /></div> : filteredFriends.length === 0 ? (
                <div className="col-span-full py-12 text-center">
                  <div className="flex justify-center mb-4"><svg className="w-14 h-14 text-[#526075]/70" fill="currentColor" viewBox="0 0 24 24"><path d="M15.5 14h-.79l-.28-.27C15.41 12.59 16 11.11 16 9.5 16 5.91 13.09 3 9.5 3S3 5.91 3 9.5 5.91 16 9.5 16c1.61 0 3.09-.59 4.23-1.57l.27.28v.79l5 4.99L20.49 19l-4.99-5zm-6 0C7.01 14 5 11.99 5 9.5S7.01 5 9.5 5 14 7.01 14 9.5 11.99 14 9.5 14z"/></svg></div>
                  <p className="text-[#526075] font-medium">
                    {searchQuery ? "Không tìm thấy bạn bè phù hợp." : "Chưa có bạn bè nào để hiển thị."}
                  </p>
                </div>
              ) : (
                filteredFriends.map((f) => (
                  <div
                    key={f.id}
                    className="glass-card-interactive rounded-2xl overflow-hidden cursor-pointer group flex flex-col justify-between"
                    onClick={() => navigate(`/profile/${f.id}`)}
                  >
                    <div className="aspect-square bg-slate-900/[0.04] overflow-hidden">
                      <MediaImage
                        src={f.avatar || "/default-avatar.svg"}
                        alt={f.name}
                        className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-200"
                        onError={(e) => {
                          const target = e.target as HTMLImageElement;
                          if (!target.src.includes("default-avatar.svg")) {
                            target.src = "/default-avatar.svg";
                          }
                        }}
                      />
                    </div>
                    <div className="p-3">
                      <p className="font-bold text-sm text-[#0F172A] group-hover:underline leading-tight truncate">{f.name}</p>
                      <PresenceIndicator userId={String(f.id)} hideUnknown />
                      {f.mutualFriends > 0 ? (
                        <p className="text-xs text-[#526075] mt-0.5">{f.mutualFriends} bạn chung</p>
                      ) : (
                        <p className="text-xs text-[#526075] mt-0.5">Bạn bè</p>
                      )}
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>
        )}

        {/* 4. Ảnh / Photos tab */}
        {activeTab === "ảnh" && (
          <div className="glass-card rounded-2xl p-4 sm:p-6">
            <div className="mb-4 pb-3 border-b border-slate-900/[0.08]">
              <h2 className="text-xl font-bold text-[#0F172A]">Ảnh</h2>
              <p className="text-xs text-[#526075]">Tất cả ảnh hiển thị trên trang cá nhân</p>
            </div>
            {photos.length === 0 ? (
              <div className="py-12 text-center text-[#526075]">
                <div className="flex justify-center mb-4"><svg className="w-14 h-14 text-[#526075]/70" fill="currentColor" viewBox="0 0 24 24"><path d="M21 19V5c0-1.1-.9-2-2-2H5c-1.1 0-2 .9-2 2v14c0 1.1.9 2 2 2h14c1.1 0 2-.9 2-2zM8.5 13.5l2.5 3.01L14.5 12l4.5 6H5l3.5-4.5z"/></svg></div>
                <p className="font-medium">Chưa có ảnh nào để hiển thị</p>
              </div>
            ) : (
              <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-3">
                {photos.map((src, index) => (
                  <div key={index} className="aspect-square bg-slate-900/[0.04] rounded-xl overflow-hidden group cursor-pointer border border-slate-900/[0.08]">
                    <MediaImage
                      src={src}
                      alt={`Photo ${index + 1}`}
                      className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-200"
                    />
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* 5. Video tab */}
        {activeTab === "video" && (
          <div className="glass-card rounded-2xl p-8 text-center text-[#526075]">
            <div className="flex justify-center mb-4"><svg className="w-14 h-14 text-[#526075]/70" fill="currentColor" viewBox="0 0 24 24"><path d="M18 4l2 4h-3l-2-4h-2l2 4h-3l-2-4H8l2 4H7L5 4H4c-1.1 0-1.99.9-1.99 2L2 18c0 1.1.9 2 2 2h16c1.1 0 2-.9 2-2V4h-4z"/></svg></div>
            <h3 className="font-bold text-[#0F172A] text-lg">Chưa có video nào</h3>
            <p className="text-xs mt-1">Các video được tải lên sẽ hiển thị ở đây.</p>
          </div>
        )}

      </div>
    </div>
  );
}
