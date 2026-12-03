import { useEffect } from "react";
import Post from "./Post";
import IconButton, { CloseIcon } from "@/components/ui/IconButton";
import type { Post as PostType } from "@/types";

interface PostDetailModalProps {
  post: PostType;
  onClose: () => void;
}

export default function PostDetailModal({ post, onClose }: PostDetailModalProps) {
  useEffect(() => {
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.body.style.overflow = previousOverflow;
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, [onClose]);

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label={`Chi tiết bài viết của ${post.user}`}
      className="fixed inset-0 z-50 flex items-center justify-center glass-scrim p-3 sm:p-6"
      onClick={onClose}
    >
      <IconButton
        size="md"
        variant="subtle"
        aria-label="Đóng bài viết"
        onClick={onClose}
        className="fixed top-4 right-4 z-[60]"
      >
        <CloseIcon className="w-5 h-5" />
      </IconButton>

      <div
        className="relative w-full max-w-[680px] max-h-[90vh] glass-modal rounded-3xl overflow-y-auto custom-scrollbar animate-glass-modal"
        onClick={(e) => e.stopPropagation()}
      >
        <Post post={post} isModal={true} />
      </div>
    </div>
  );
}
