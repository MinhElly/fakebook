import Skeleton from "@/components/ui/Skeleton";
import MediaImage from "@/components/feed/MediaImage";
import { lazy, Suspense, useState } from "react";
import { useUserStore } from "@/stores/userStore";
import useRequireLogin from "@/hooks/useRequireLogin";

const CreatePostModal = lazy(() => import("./CreatePostModal"));

export default function PostCreator() {
  const requireLogin = useRequireLogin();
  const { profile, loading: profileLoading } = useUserStore();
  const [showModal, setShowModal] = useState(false);

  const firstName = profile.name ? profile.name.trim().split(" ").pop() : "";

  if (profileLoading) {
    return (
      <div
        role="status"
        aria-label="Đang tải hồ sơ"
        className="mb-4 flex gap-3 rounded-2xl glass-card p-4"
      >
        <Skeleton className="size-10 rounded-full" />
        <Skeleton className="h-10 flex-1 rounded-full" />
      </div>
    );
  }

  return (
    <>
      <div className="mb-4 rounded-2xl glass-card p-3.5 sm:p-4">
        <div className="flex items-center gap-3">
          <MediaImage
            src={profile.avatar}
            alt="Avatar"
            className="h-10 w-10 flex-shrink-0 rounded-full object-cover ring-2 ring-white shadow-xs"
          />
          <button
            type="button"
            onClick={() => {
              if (requireLogin()) setShowModal(true);
            }}
            className="h-11 flex-1 rounded-full glass-input hover:bg-white/95 px-4 text-left text-[14px] text-[#526075] transition-colors cursor-pointer"
          >
            {firstName} ơi, bạn đang nghĩ gì thế?
          </button>
        </div>

        <div className="mt-3 pt-2.5 border-t glass-divider flex items-center justify-between gap-2">
          <button
            type="button"
            onClick={() => {
              if (requireLogin()) setShowModal(true);
            }}
            className="flex-1 flex items-center justify-center gap-2 py-2 rounded-xl text-[13px] font-semibold text-[#526075] hover:text-[#0F172A] hover:bg-slate-900/[0.045] transition-colors"
          >
            <svg className="w-[18px] h-[18px] text-[#0D9488]" fill="none" stroke="currentColor" strokeWidth={2} viewBox="0 0 24 24" aria-hidden="true">
              <rect x="3" y="5" width="18" height="14" rx="3" />
              <circle cx="8.5" cy="10" r="1.5" />
              <path strokeLinecap="round" strokeLinejoin="round" d="m21 16-5-5-4 4-2-2-5 5" />
            </svg>
            Ảnh / Video
          </button>
          <button
            type="button"
            onClick={() => {
              if (requireLogin()) setShowModal(true);
            }}
            className="flex-1 flex items-center justify-center gap-2 py-2 rounded-xl text-[13px] font-semibold text-[#526075] hover:text-[#0F172A] hover:bg-slate-900/[0.045] transition-colors"
          >
            <svg className="w-[18px] h-[18px] text-[#0F62FE]" fill="none" stroke="currentColor" strokeWidth={2} viewBox="0 0 24 24" aria-hidden="true">
              <circle cx="12" cy="12" r="9" />
              <path strokeLinecap="round" strokeLinejoin="round" d="M8.5 14.5s1.4 2 3.5 2 3.5-2 3.5-2M9 10h.01M15 10h.01" />
            </svg>
            Cảm xúc
          </button>
          <button
            type="button"
            onClick={() => {
              if (requireLogin()) setShowModal(true);
            }}
            className="hidden sm:flex flex-1 items-center justify-center gap-2 py-2 rounded-xl text-[13px] font-semibold text-[#526075] hover:text-[#0F172A] hover:bg-slate-900/[0.045] transition-colors"
          >
            <svg className="w-[18px] h-[18px] text-[#E11D48]" fill="none" stroke="currentColor" strokeWidth={2} viewBox="0 0 24 24" aria-hidden="true">
              <path strokeLinecap="round" strokeLinejoin="round" d="M12 21s7-5.7 7-11a7 7 0 1 0-14 0c0 5.3 7 11 7 11Z" />
              <circle cx="12" cy="10" r="2.5" />
            </svg>
            Check in
          </button>
        </div>
      </div>

      {showModal && (
        <Suspense fallback={null}>
          <CreatePostModal onClose={() => setShowModal(false)} />
        </Suspense>
      )}
    </>
  );
}
