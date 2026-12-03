import { useCallback, useEffect, useState } from "react";
import IconButton, { CloseIcon } from "@/components/ui/IconButton";

export interface ToastProps {
  message: string;
  type: "success" | "error" | "info";
  onClose: () => void;
  duration?: number;
}

export default function Toast({ message, type, onClose, duration = 3000 }: ToastProps) {
  const [closing, setClosing] = useState(false);

  const dismiss = useCallback(() => {
    setClosing(true);
    window.setTimeout(onClose, 130);
  }, [onClose]);

  useEffect(() => {
    const timer = window.setTimeout(dismiss, duration);
    return () => window.clearTimeout(timer);
  }, [dismiss, duration]);

  const isError = type === "error";
  const isSuccess = type === "success";

  return (
    <div
      role={isError ? "alert" : "status"}
      aria-live={isError ? "assertive" : "polite"}
      className={`fixed bottom-5 left-5 z-[200] flex items-center gap-3 px-4 py-3 rounded-2xl glass-modal max-w-[calc(100vw-40px)] ${
        closing ? "animate-toast-out" : "animate-slide-up"
      }`}
    >
      <div
        className={`w-8 h-8 rounded-full flex items-center justify-center flex-shrink-0 ${
          isSuccess
            ? "bg-[#0D9488]/12 text-[#0D9488]"
            : isError
              ? "bg-red-500/12 text-[#DC2626]"
              : "bg-[#0F62FE]/12 text-[#0F62FE]"
        }`}
        aria-hidden="true"
      >
        {isSuccess ? (
          <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2.5} d="M5 13l4 4L19 7" />
          </svg>
        ) : isError ? (
          <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2.5} d="M6 18L18 6M6 6l12 12" />
          </svg>
        ) : (
          <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2.2} d="M13 16h-1v-4h-1m1-4h.01M12 20a8 8 0 100-16 8 8 0 000 16z" />
          </svg>
        )}
      </div>

      <div className="flex-1 text-sm font-semibold text-[#0F172A]">{message}</div>

      <IconButton
        size="xs"
        variant="ghost"
        aria-label="Đóng thông báo"
        onClick={dismiss}
      >
        <CloseIcon className="w-4 h-4" />
      </IconButton>
    </div>
  );
}
