import { lazy, Suspense, useEffect, useRef, type ReactNode } from "react";
import { useLocation } from "react-router";
import { AppSkeleton } from "@/components/ui/Skeleton";
import { useAuth } from "@/providers/AuthProvider";

const LazyAdminShellSkeleton = lazy(() =>
  import("@/pages/admin/AdminSkeleton").then((mod) => ({ default: mod.AdminShellSkeleton })),
);

export default function RequireAuth({ children }: { children: ReactNode }) {
  const { status, login, logout, error } = useAuth();
  const loginStarted = useRef(false);
  const { pathname } = useLocation();

  useEffect(() => {
    if (status === "authenticated") loginStarted.current = false;
    if (status === "unauthenticated" && !loginStarted.current) {
      loginStarted.current = true;
      void login();
    }
  }, [status, login]);

  if (status === "error") {
    return (
      <div className="p-6 text-[#0F172A]" role="alert">
        <p>{error || "Không thể kết nối dịch vụ đăng nhập."}</p>
        <button className="mt-2 font-semibold text-[#0F62FE] hover:underline" onClick={() => window.location.reload()}>
          Thử lại
        </button>
        <button className="ml-4 mt-2 font-semibold text-[#0F62FE] hover:underline" onClick={() => void logout()}>
          Đăng xuất
        </button>
      </div>
    );
  }

  if (status === "authenticated") {
    return children;
  }

  const isAdminPath = pathname === "/admin" || pathname.startsWith("/admin/");
  if (isAdminPath) {
    return (
      <Suspense fallback={<div className="min-h-screen glass-canvas" aria-busy="true" />}>
        <LazyAdminShellSkeleton />
      </Suspense>
    );
  }

  return <AppSkeleton />;
}
