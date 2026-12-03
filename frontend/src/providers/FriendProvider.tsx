import Toast from "@/components/ui/Toast";
import useRequireLogin from "@/hooks/useRequireLogin";
import { useState, useEffect, useCallback, useMemo, useRef } from "react";
import { FriendActionsContext, FriendContext, FriendStatusStoreContext, type FriendActions, type FriendStatusStore } from "@/stores/friendStore";
import type { FriendUser, FriendStatus } from "@/types";
import {
  getMyFriends,
  getFriendRequests,
  getSentFriendRequests,
  sendFriendRequest,
  cancelFriendRequest,
  acceptFriendRequestById,
  rejectFriendRequest,
  unfriend,
  getUserAvatarUrl,
} from "@/services/friendsService";
import {
  getMyFollowingList,
  followUser,
  unfollowUser,
} from "@/services/followService";

import { useAuth } from "@/providers/AuthProvider";
import { resolveApiUrl } from "@/config/runtime-config";

export default function FriendProvider({ children }: { children: React.ReactNode }) {
  const { status } = useAuth();
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [pendingUsers, setPendingUsers] = useState<Set<string>>(new Set());
  const pending = useRef(new Set<string>());
  const generation = useRef(0);
  async function withPending(id: string | number, action: () => Promise<void>) {
    const key = String(id);
    if (pending.current.has(key)) return;
    pending.current.add(key); setPendingUsers(new Set(pending.current)); setActionError(null);
    try { await action(); }
    finally { pending.current.delete(key); setPendingUsers(new Set(pending.current)); }
  }
  const requireLogin = useRequireLogin();
  const [friends, setFriends] = useState<FriendUser[]>([]);
  const [following, setFollowing] = useState<FriendUser[]>([]);
  const [pendingReceived, setPendingReceived] = useState<FriendUser[]>([]);
  const [pendingSent, setPendingSent] = useState<(string | number)[]>([]);

  // Tải dữ liệu bạn bè & follow ban đầu từ Backend
  const loadInitialData = useCallback(async () => {
    const active = ++generation.current;
    setLoading(true); setLoadError(null);
    try {
      const [friendsRes, followingRes, receivedRes, sentRes] = await Promise.all([
        getMyFriends(),
        getMyFollowingList(),
        getFriendRequests(),
        getSentFriendRequests(),
      ]);

      if (active !== generation.current) return;
      // Map bạn bè
      const mappedFriends: FriendUser[] = friendsRes.map((item) => {
        const friendObj = item.friend || item.user;
        return {
          id: friendObj.id,
          name: friendObj.displayName || friendObj.username || "User",
          avatar: getUserAvatarUrl(friendObj),
          cover: friendObj.coverMediaId ? resolveApiUrl(`/services/mediaservice/api/media/${friendObj.coverMediaId}/file`) : "/default-cover.svg",
          mutualFriends: 0,
          location: friendObj.location || "",
          work: friendObj.work || "",
          education: friendObj.education || "",
          bio: friendObj.bio || "",
        };
      });
      setFriends(mappedFriends);

      // Map following
      const mappedFollowing: FriendUser[] = followingRes.map((item) => {
        const target = item.following || item.follower;
        return {
          id: target ? target.id : item.id || "",
          name: target ? (target.displayName || target.username || "User") : "User",
          avatar: getUserAvatarUrl(target),
          cover: target?.coverMediaId ? resolveApiUrl(`/services/mediaservice/api/media/${target.coverMediaId}/file`) : "/default-cover.svg",
          mutualFriends: 0,
          location: target?.location || "",
          work: target?.work || "",
          education: target?.education || "",
          bio: target?.bio || "",
        };
      });
      setFollowing(mappedFollowing);

      // Map pending received
      const mappedReceived: FriendUser[] = receivedRes.map((item) => {
        const sender = item.sender;
        return {
          id: sender.id,
          name: sender.displayName || sender.username || "User",
          avatar: getUserAvatarUrl(sender),
          cover: sender.coverMediaId ? resolveApiUrl(`/services/mediaservice/api/media/${sender.coverMediaId}/file`) : "/default-cover.svg",
          mutualFriends: 0,
          location: sender.location || "",
          work: sender.work || "",
          education: sender.education || "",
          bio: sender.bio || "",
        };
      });
      setPendingReceived(mappedReceived);

      // Map pending sent IDs
      const sentIds = sentRes.map((item) => item.receiver?.id || item.id);
      setPendingSent(sentIds);
    } catch (err) {
      if (active === generation.current) setLoadError("Không tải được trạng thái bạn bè và theo dõi.");
    } finally { if (active === generation.current) setLoading(false); }
  }, []);

  useEffect(() => {
    if (status !== "authenticated") return;
    void loadInitialData();
    return () => { generation.current++; };
  }, [status, loadInitialData]);

  const statusMap = useMemo(() => {
    const map = new Map<string, FriendStatus>();
    for (const f of pendingReceived) map.set(String(f.id), "pending_received");
    for (const id of pendingSent) map.set(String(id), "pending_sent");
    for (const f of friends) map.set(String(f.id), "friends");
    return map;
  }, [friends, pendingSent, pendingReceived]);

  const followingSet = useMemo(() => new Set(following.map((f) => String(f.id))), [following]);

  const statusMapRef = useRef(statusMap);
  statusMapRef.current = statusMap;
  const statusListenersRef = useRef(new Set<() => void>());

  useEffect(() => {
    statusListenersRef.current.forEach((listener) => listener());
  }, [statusMap]);

  const friendStatusStore = useMemo<FriendStatusStore>(
    () => ({
      subscribe: (listener) => {
        statusListenersRef.current.add(listener);
        return () => {
          statusListenersRef.current.delete(listener);
        };
      },
      getStatus: (userId) => statusMapRef.current.get(String(userId)) ?? "none",
    }),
    [],
  );

  const getStatus = useCallback((userId: string | number): FriendStatus => {
    return statusMap.get(String(userId)) ?? "none";
  }, [statusMap]);

  const isFollowing = useCallback((userId: string | number): boolean => {
    return followingSet.has(String(userId));
  }, [followingSet]);

  async function sendRequest(user: FriendUser) {
    if (!requireLogin()) return;
    try {
      const idStr = String(user.id);
      setPendingSent((prev) => [...prev, user.id]);
      await sendFriendRequest(idStr);
    } catch (err) {
      setActionError("Thao tác chưa thành công. Vui lòng thử lại.");
      console.error("Lỗi khi gửi lời mời kết bạn:", err);
      setPendingSent((prev) => prev.filter((id) => String(id) !== String(user.id)));
    }
  }

  async function cancelRequest(userId: string | number) {
    if (!requireLogin()) return;
    try {
      const idStr = String(userId);
      setPendingSent((prev) => prev.filter((id) => String(id) !== idStr));
      await cancelFriendRequest(idStr);
    } catch (err) {
      setActionError("Thao tác chưa thành công. Vui lòng thử lại.");
      console.error("Lỗi khi hủy lời mời kết bạn:", err);
      setPendingSent((prev) => [...prev, userId]);
    }
  }

  async function acceptRequest(userId: string | number) {
    if (!requireLogin()) return;
    try {
      const idStr = String(userId);
      const targetUser = pendingReceived.find((u) => String(u.id) === idStr);
      setPendingReceived((prev) => prev.filter((u) => String(u.id) !== idStr));
      if (targetUser) {
        setFriends((prev) => [...prev, targetUser]);
      }
      // Tìm requestId thích hợp để gọi API
      const receivedList = await getFriendRequests();
      const match = receivedList.find((req) => String(req.sender.id) === idStr);
      if (match) {
        await acceptFriendRequestById(match.id);
      }
    } catch (err) {
      setActionError("Thao tác chưa thành công. Vui lòng thử lại.");
      console.error("Lỗi khi chấp nhận lời mời kết bạn:", err);
      loadInitialData();
    }
  }

  async function rejectRequest(userId: string | number) {
    if (!requireLogin()) return;
    try {
      const idStr = String(userId);
      setPendingReceived((prev) => prev.filter((u) => String(u.id) !== idStr));
      const receivedList = await getFriendRequests();
      const match = receivedList.find((req) => String(req.sender.id) === idStr);
      if (match) {
        await rejectFriendRequest(match.id);
      }
    } catch (err) {
      setActionError("Thao tác chưa thành công. Vui lòng thử lại.");
      console.error("Lỗi khi từ chối lời mời kết bạn:", err);
      loadInitialData();
    }
  }

  async function removeFriend(userId: string | number) {
    if (!requireLogin()) return;
    try {
      const idStr = String(userId);
      setFriends((prev) => prev.filter((f) => String(f.id) !== idStr));
      await unfriend(idStr);
    } catch (err) {
      setActionError("Thao tác chưa thành công. Vui lòng thử lại.");
      console.error("Lỗi khi hủy kết bạn:", err);
      loadInitialData();
    }
  }

  async function follow(user: FriendUser) {
    if (!requireLogin()) return;
    try {
      const idStr = String(user.id);
      setFollowing((prev) => [...prev, user]);
      await followUser(idStr);
    } catch (err) {
      setActionError("Thao tác chưa thành công. Vui lòng thử lại.");
      console.error("Lỗi khi theo dõi người dùng:", err);
      setFollowing((prev) => prev.filter((f) => String(f.id) !== String(user.id)));
    }
  }

  async function unfollow(userId: string | number) {
    if (!requireLogin()) return;
    try {
      const idStr = String(userId);
      setFollowing((prev) => prev.filter((f) => String(f.id) !== idStr));
      await unfollowUser(idStr);
    } catch (err) {
      setActionError("Thao tác chưa thành công. Vui lòng thử lại.");
      console.error("Lỗi khi bỏ theo dõi người dùng:", err);
      loadInitialData();
    }
  }

  const latestHandlersRef = useRef({
    sendRequest,
    cancelRequest,
    acceptRequest,
    rejectRequest,
    removeFriend,
    follow,
    unfollow,
    withPending,
  });
  latestHandlersRef.current = {
    sendRequest,
    cancelRequest,
    acceptRequest,
    rejectRequest,
    removeFriend,
    follow,
    unfollow,
    withPending,
  };

  const friendActions = useMemo<FriendActions>(
    () => ({
      sendRequest: (user) => latestHandlersRef.current.withPending(user.id, () => latestHandlersRef.current.sendRequest(user)),
      cancelRequest: (userId) => latestHandlersRef.current.withPending(userId, () => latestHandlersRef.current.cancelRequest(userId)),
      acceptRequest: (userId) => latestHandlersRef.current.withPending(userId, () => latestHandlersRef.current.acceptRequest(userId)),
      rejectRequest: (userId) => latestHandlersRef.current.withPending(userId, () => latestHandlersRef.current.rejectRequest(userId)),
      removeFriend: (userId) => latestHandlersRef.current.withPending(userId, () => latestHandlersRef.current.removeFriend(userId)),
      follow: (user) => latestHandlersRef.current.withPending(user.id, () => latestHandlersRef.current.follow(user)),
      unfollow: (userId) => latestHandlersRef.current.withPending(userId, () => latestHandlersRef.current.unfollow(userId)),
    }),
    [],
  );

  const contextValue = useMemo(
    () => ({
      loading,
      loadError,
      retry: loadInitialData,
      pendingUsers,
      friends,
      following,
      pendingReceived,
      pendingSent,
      getStatus,
      isFollowing,
      ...friendActions,
    }),
    [loading, loadError, loadInitialData, pendingUsers, friends, following, pendingReceived, pendingSent, getStatus, isFollowing, friendActions],
  );

  return (
    <FriendActionsContext.Provider value={friendActions}>
      <FriendStatusStoreContext.Provider value={friendStatusStore}>
        <FriendContext.Provider value={contextValue}>
          {children}
          {actionError && <Toast message={actionError} type="error" onClose={() => setActionError(null)} />}
        </FriendContext.Provider>
      </FriendStatusStoreContext.Provider>
    </FriendActionsContext.Provider>
  );
}
