import { UserRowsSkeleton } from "@/components/ui/Skeleton";
import IconButton, { CloseIcon } from "@/components/ui/IconButton";
import MediaImage from "@/components/feed/MediaImage";
import { useEffect, useState } from "react";
import { getUserAvatarUrl, type FriendRequestItem } from "@/services/friendsService";

interface SentRequestsModalProps {
  isOpen: boolean;
  onClose: () => void;
  sentRequests: FriendRequestItem[];
  onCancelRequest: (request: FriendRequestItem) => Promise<void>;
  loading: boolean;
}

export default function SentRequestsModal({
  isOpen,
  onClose,
  sentRequests,
  onCancelRequest,
  loading,
}: SentRequestsModalProps) {
  const [cancellingId, setCancellingId] = useState<string | null>(null);

  useEffect(() => {
    if (!isOpen) return;
    const handleKey = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    document.addEventListener("keydown", handleKey);
    return () => document.removeEventListener("keydown", handleKey);
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  const handleCancel = async (req: FriendRequestItem) => {
    setCancellingId(req.id);
    try {
      await onCancelRequest(req);
    } finally {
      setCancellingId(null);
    }
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="sent-requests-title"
      onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}
      className="fixed inset-0 z-50 flex items-center justify-center glass-scrim p-4"
    >
      <div className="glass-modal rounded-3xl w-full max-w-lg overflow-hidden flex flex-col max-h-[85vh] animate-glass-modal">
        {/* Modal Header */}
        <div className="flex items-center justify-between px-5 py-4 border-b glass-divider">
          <h2 id="sent-requests-title" className="text-lg font-bold tracking-[-0.02em] text-[#0F172A]">Lời mời kết bạn đã gửi</h2>
          <IconButton size="sm" variant="orb" aria-label="Đóng danh sách lời mời đã gửi" onClick={onClose}>
            <CloseIcon className="w-4 h-4" />
          </IconButton>
        </div>

        {/* Modal Body */}
        <div className="p-4 overflow-y-auto custom-scrollbar flex-1 divide-y divide-slate-900/[0.07]">
          {loading ? (
            <UserRowsSkeleton />
          ) : sentRequests.length === 0 ? (
            <div className="py-12 text-center">
              <div className="w-14 h-14 bg-slate-900/[0.05] rounded-2xl flex items-center justify-center mx-auto mb-3 text-[#526075]">
                <svg className="w-7 h-7" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M12 19l9 2-9-18-9 18 9-2zm0 0v-8" />
                </svg>
              </div>
              <p className="text-base font-semibold text-[#0F172A]">Không có lời mời đã gửi nào</p>
              <p className="text-xs text-[#526075] mt-1">Khi bạn gửi lời mời kết bạn cho ai đó, danh sách sẽ xuất hiện tại đây.</p>
            </div>
          ) : (
            sentRequests.map((req) => {
              const receiver = req.receiver;
              const avatarUrl = getUserAvatarUrl(receiver);
              const isCancelling = cancellingId === req.id;

              return (
                <div key={req.id} className="py-3 flex items-center justify-between gap-3">
                  <div className="flex items-center gap-3 min-w-0">
                    <MediaImage
                      src={avatarUrl}
                      alt={receiver?.displayName || "User"}
                      className="w-12 h-12 rounded-full object-cover ring-2 ring-white shadow-2xs flex-shrink-0"
                      onError={(e) => {
                        const target = e.target as HTMLImageElement;
                        if (!target.src.includes("default-avatar.svg")) {
                          target.src = "/default-avatar.svg";
                        }
                      }}
                    />
                    <div className="min-w-0">
                      <p className="font-semibold text-sm text-[#0F172A] truncate">
                        {receiver?.displayName || receiver?.username || "Người dùng"}
                      </p>
                      <p className="text-xs text-[#526075]">Đã gửi {new Date(req.createdAt).toLocaleDateString("vi-VN")}</p>
                    </div>
                  </div>

                  <button
                    type="button"
                    disabled={isCancelling}
                    aria-busy={isCancelling || undefined}
                    onClick={() => handleCancel(req)}
                    className="min-h-9 px-4 py-2 glass-btn-secondary font-semibold text-xs rounded-xl flex-shrink-0 disabled:opacity-50"
                  >
                    {isCancelling ? "Đang hủy..." : "Hủy lời mời"}
                  </button>
                </div>
              );
            })
          )}
        </div>

        {/* Modal Footer */}
        <div className="px-5 py-3.5 border-t glass-divider flex justify-end">
          <button
            type="button"
            onClick={onClose}
            className="min-h-9 px-5 py-2 glass-btn-primary font-semibold text-sm rounded-xl"
          >
            Đóng
          </button>
        </div>
      </div>
    </div>
  );
}
