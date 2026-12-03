import { createContext, useContext, useSyncExternalStore } from "react";
import type { FriendUser, FriendStatus } from "@/types";

export interface FriendState {
  loading: boolean;
  loadError: string | null;
  retry: () => void;
  pendingUsers: Set<string>;
  friends: FriendUser[];
  following: FriendUser[];
  pendingReceived: FriendUser[];
  pendingSent: (string | number)[];
  getStatus: (userId: string | number) => FriendStatus;
  isFollowing: (userId: string | number) => boolean;
  sendRequest: (user: FriendUser) => void;
  cancelRequest: (userId: string | number) => void;
  acceptRequest: (userId: string | number) => void;
  rejectRequest: (userId: string | number) => void;
  removeFriend: (userId: string | number) => void;
  follow: (user: FriendUser) => void;
  unfollow: (userId: string | number) => void;
}

export const FriendContext = createContext<FriendState>({
  loading: true, loadError: null, retry: () => {}, pendingUsers: new Set(),
  friends: [],
  following: [],
  pendingReceived: [],
  pendingSent: [],
  getStatus: () => "none",
  isFollowing: () => false,
  sendRequest: () => {},
  cancelRequest: () => {},
  acceptRequest: () => {},
  rejectRequest: () => {},
  removeFriend: () => {},
  follow: () => {},
  unfollow: () => {},
});

export interface FriendActions {
  sendRequest: (user: FriendUser) => void;
  cancelRequest: (userId: string | number) => void;
  acceptRequest: (userId: string | number) => void;
  rejectRequest: (userId: string | number) => void;
  removeFriend: (userId: string | number) => void;
  follow: (user: FriendUser) => void;
  unfollow: (userId: string | number) => void;
}

export interface FriendStatusStore {
  subscribe: (listener: () => void) => () => void;
  getStatus: (userId: string | number) => FriendStatus;
}

export const FriendActionsContext = createContext<FriendActions>({
  sendRequest: () => {},
  cancelRequest: () => {},
  acceptRequest: () => {},
  rejectRequest: () => {},
  removeFriend: () => {},
  follow: () => {},
  unfollow: () => {},
});

const defaultFriendStatusStore: FriendStatusStore = {
  subscribe: () => () => {},
  getStatus: () => "none",
};

export const FriendStatusStoreContext = createContext<FriendStatusStore>(defaultFriendStatusStore);

export function useFriendStore() {
  return useContext(FriendContext);
}

export function useFriendActions() {
  return useContext(FriendActionsContext);
}

export function useFriendStatus(userId: string | number): FriendStatus {
  const store = useContext(FriendStatusStoreContext);
  return useSyncExternalStore(
    store.subscribe,
    () => store.getStatus(userId),
    () => "none",
  );
}
