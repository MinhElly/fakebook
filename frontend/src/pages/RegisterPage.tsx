import { useEffect, useRef } from "react";
import { Navigate } from "react-router";
import { useAuth } from "@/providers/AuthProvider";
import SplashScreen from "@/components/ui/SplashScreen";
import BrandMark from "@/components/ui/BrandMark";

export default function RegisterPage() {
  const { status, error, register } = useAuth();
  const redirectStarted = useRef(false);

  useEffect(() => {
    if (status !== "unauthenticated" || redirectStarted.current) return;

    redirectStarted.current = true;
    void register();
  }, [register, status]);

  if (status === "authenticated") return <Navigate to="/" replace />;

  if (status === "error") {
    return (
      <main className="flex min-h-screen items-center justify-center glass-canvas px-4">
        <div className="w-full max-w-[420px] glass-modal rounded-3xl p-7 text-center animate-glass-modal">
          <div className="mx-auto mb-4 flex h-16 w-16 items-center justify-center rounded-2xl bg-white/80 shadow-sm ring-1 ring-slate-900/[0.06]">
            <BrandMark size={44} />
          </div>
          <h1 className="text-xl font-bold tracking-[-0.02em] text-[#0F172A]">Không thể mở trang đăng ký</h1>
          <p role="alert" className="mt-2 text-sm leading-5 text-[#B42318]">
            {error ?? "Dịch vụ xác thực hiện không phản hồi. Vui lòng thử lại."}
          </p>
          <button
            type="button"
            onClick={() => {
              redirectStarted.current = true;
              void register();
            }}
            className="mt-5 h-11 w-full rounded-xl glass-btn-primary font-bold text-sm focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#0F62FE]"
          >
            Thử đăng ký lại
          </button>
        </div>
      </main>
    );
  }

  return <SplashScreen message="Đang mở trang đăng ký..." />;
}
