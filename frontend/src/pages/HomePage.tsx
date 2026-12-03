import { PostSkeleton } from "@/components/ui/Skeleton";
import LeftSidebar from "@/components/sidebar/LeftSidebar";
import RightSidebar from "@/components/sidebar/RightSidebar";

import PostCreator from "@/components/feed/PostCreator";
import Post from "@/components/feed/Post";
import { usePostStore } from "@/stores/postStore";
import FeatureEmptyState from "@/components/ui/FeatureEmptyState";
import Toast from "@/components/ui/Toast";
import { useEffect } from "react";

export default function HomePage() {
  const {
    posts,
    loadMorePosts,
    hasMore,
    loading,
    isUploading,
    pendingPost,
    toastMessage,
    setToastMessage,
    feedError,
    feedExpired,
    retryFeed,
    changeFeedMode,
    pauseFeed,
  } = usePostStore();

  useEffect(() => {
    changeFeedMode("home");
    return pauseFeed;
  }, [changeFeedMode, pauseFeed]);

  // Bắt sự kiện cuộn chuột để làm Infinity Scroll
  useEffect(() => {
    const handleScroll = () => {
      if (window.innerHeight + window.scrollY >= document.body.offsetHeight - 200) {
        if (hasMore && !loading) {
          loadMorePosts();
        }
      }
    };

    window.addEventListener("scroll", handleScroll, { passive: true });
    return () => window.removeEventListener("scroll", handleScroll);
  }, [hasMore, loading, loadMorePosts]);

  return (
    <div className="flex min-h-[calc(100vh-64px)]">
      <LeftSidebar />

      <main
        className="
          flex-1 min-w-0 py-5 px-3 sm:px-5
          ml-0 md:ml-[80px] lg:ml-[276px] xl:ml-[316px]
          mr-0 xl:mr-[316px]
        "
      >
        <div className="mx-auto w-full max-w-[660px]">
          <PostCreator />

          {feedError && (
            <p
              role="alert"
              className="my-3 rounded-2xl glass-card border-red-200/80 bg-red-50/75 px-4 py-3.5 text-sm text-[#B42318] flex items-center justify-between gap-3"
            >
              <span>{feedError}</span>
              <button
                type="button"
                onClick={retryFeed}
                className="shrink-0 font-semibold text-[#0F62FE] hover:underline"
              >
                {feedExpired ? "Tải bảng tin mới" : "Thử lại"}
              </button>
            </p>
          )}

          {/* Uploading Placeholder */}
          {isUploading && pendingPost && (
            <div className="relative mb-4 opacity-65 pointer-events-none">
              <div className="h-1 w-full bg-slate-900/10 absolute top-0 left-0 z-10 overflow-hidden rounded-t-2xl">
                <div className="h-full bg-[#0F62FE] w-1/3 animate-pulse rounded-r-full" />
              </div>
              <Post post={pendingPost} />
            </div>
          )}

          {posts.length === 0 && !loading && !feedError && (
            <section className="rounded-2xl glass-card">
              <FeatureEmptyState
                title="Chưa có bài viết"
                description="Bảng tin sẽ hiển thị bài viết sau khi bạn đăng bài."
              />
            </section>
          )}

          {posts.map((post) => (
            <Post key={post.id} post={post} />
          ))}

          {hasMore && !loading && !feedError && (
            <button
              type="button"
              onClick={loadMorePosts}
              className="my-4 w-full rounded-2xl glass-card-interactive py-3 font-semibold text-sm text-[#0F62FE]"
            >
              Xem thêm bài viết
            </button>
          )}

          {loading && <PostSkeleton count={posts.length ? 1 : 2} />}

          {!hasMore && posts.length > 0 && (
            <div className="text-center py-6 text-[#526075] text-sm">
              Bạn đã xem hết bài viết!
            </div>
          )}
        </div>
      </main>

      <RightSidebar />

      {toastMessage && (
        <Toast
          message={toastMessage}
          type={/lỗi|không thể|thất bại/i.test(toastMessage) ? "error" : "success"}
          onClose={() => setToastMessage(null)}
        />
      )}
    </div>
  );
}
