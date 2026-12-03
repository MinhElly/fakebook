import BrandMark from "@/components/ui/BrandMark";

interface SplashScreenProps {
  /** Optional accessible message for screen readers or aria-label */
  message?: string;
  className?: string;
}

export default function SplashScreen({
  message = "Đang kiểm tra phiên đăng nhập...",
  className = "",
}: SplashScreenProps) {
  return (
    <main
      role="status"
      aria-live="polite"
      aria-label={message}
      className={`fixed inset-0 z-50 flex flex-col items-center justify-center glass-canvas select-none ${className}`}
    >
      <span className="sr-only">{message}</span>

      <div className="flex items-center justify-center w-[88px] h-[88px] rounded-[26px] glass-modal animate-fb-pulse">
        <BrandMark size={56} />
      </div>

      <div className="absolute bottom-8 left-0 right-0 flex flex-col items-center justify-center pointer-events-none">
        <span className="font-display text-[15px] font-bold tracking-[-0.02em] text-[#0F172A]">
          fakebook
        </span>
      </div>
    </main>
  );
}
