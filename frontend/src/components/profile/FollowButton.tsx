import Skeleton from "@/components/ui/Skeleton";
import LoadError from "@/components/ui/LoadError";
import { useState } from "react";
import { useFriendStore } from "@/stores/friendStore";
import type { FriendUser } from "@/types";

interface Props {
  user: FriendUser;
  size?: "sm" | "md";
}

export default function FollowButton({ user, size = "md" }: Props) {
  const { loading: initialLoading, loadError, retry, pendingUsers, isFollowing, follow, unfollow } = useFriendStore();
  const following = isFollowing(user.id);
  const [loading, setLoading] = useState(false);
  const pad = size === "sm" ? "min-h-8 px-3 py-1.5 text-xs" : "min-h-9 px-4 py-2 text-sm";

  const handleToggleFollow = async () => {
    if (loading) return;
    setLoading(true);
    try {
      if (following) {
        await unfollow(user.id);
      } else {
        await follow(user);
      }
    } catch (error) {
      console.error("Lỗi khi thao tác theo dõi:", error);
    } finally {
      setLoading(false);
    }
  };

  if (initialLoading) return <span role="status" aria-label="Đang tải trạng thái theo dõi"><Skeleton className="h-9 w-28" /></span>;
  if (loadError) return <LoadError message={loadError} onRetry={retry} />;

  return (
    <button
      type="button"
      onClick={handleToggleFollow}
      disabled={loading || pendingUsers.has(String(user.id))}
      aria-busy={loading || undefined}
      className={`flex items-center gap-1.5 font-semibold rounded-xl ${pad} ${
        following
          ? "glass-btn-secondary"
          : "glass-btn-primary"
      } ${loading ? "opacity-75" : ""}`}
    >
      {loading ? (
        <span className="inline-block animate-spin w-4 h-4 border-2 border-current border-t-transparent rounded-full" />
      ) : following ? (
        <>
          <svg className="w-4 h-4" fill="currentColor" viewBox="0 0 20 20">
            <path d="M10 12a2 2 0 100-4 2 2 0 000 4z" />
            <path fillRule="evenodd" d="M.458 10C1.732 5.943 5.522 3 10 3s8.268 2.943 9.542 7c-1.274 4.057-5.064 7-9.542 7S1.732 14.057.458 10zM14 10a4 4 0 11-8 0 4 4 0 018 0z" clipRule="evenodd" />
          </svg>
          Đang theo dõi
        </>
      ) : (
        <>
          <svg className="w-4 h-4" fill="currentColor" viewBox="0 0 20 20">
            <path d="M10 12a2 2 0 100-4 2 2 0 000 4z" />
            <path fillRule="evenodd" d="M.458 10C1.732 5.943 5.522 3 10 3s8.268 2.943 9.542 7c-1.274 4.057-5.064 7-9.542 7S1.732 14.057.458 10zM14 10a4 4 0 11-8 0 4 4 0 018 0z" clipRule="evenodd" />
          </svg>
          Theo dõi
        </>
      )}
    </button>
  );
}
