import { useEffect } from "react";
import Post from "./Post";
import type { Post as PostType } from "@/types";

interface PostDetailModalProps {
  post: PostType;
  onClose: () => void;
}

export default function PostDetailModal({ post, onClose }: PostDetailModalProps) {
  useEffect(() => {
    document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = "unset";
    };
  }, []);

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center glass-scrim p-3 sm:p-6"
      onClick={onClose}
    >
      <button
        type="button"
        aria-label="Đóng bài viết"
        onClick={onClose}
        className="fixed top-4 right-4 w-10 h-10 rounded-full glass-modal flex items-center justify-center text-[#0F172A] z-[60] hover:bg-white transition-colors"
      >
        <svg className="w-5 h-5" fill="none" stroke="currentColor" strokeWidth={2} viewBox="0 0 24 24">
          <path strokeLinecap="round" strokeLinejoin="round" d="M6 18 18 6M6 6l12 12" />
        </svg>
      </button>

      <div
        className="relative w-full max-w-[680px] max-h-[90vh] glass-modal rounded-3xl overflow-y-auto custom-scrollbar animate-glass-modal"
        onClick={(e) => e.stopPropagation()}
      >
        <Post post={post} isModal={true} />
      </div>
    </div>
  );
}
