import type { ReactNode } from "react";
import { Link, Navigate } from "react-router";
import BrandMark from "@/components/ui/BrandMark";
import { useAuth } from "@/providers/AuthProvider";

export default function RequireAdmin({ children }: { children: ReactNode }) {
  const { isAdmin } = useAuth();
  if (isAdmin) return children;
  return (
    <main className="flex min-h-screen items-center justify-center glass-canvas px-4 py-8 text-[#0F172A]">
      <div className="w-full max-w-[440px] glass-modal rounded-3xl p-8 text-center animate-glass-modal">
        <div className="mx-auto mb-5 flex h-16 w-16 items-center justify-center rounded-2xl bg-white/85 shadow-sm ring-1 ring-slate-900/[0.06]">
          <BrandMark size={44} />
        </div>
        <h1 className="font-display text-2xl font-bold tracking-[-0.025em] text-[#0F172A]">
          Bạn không có quyền quản trị
        </h1>
        <p className="mt-2.5 text-sm leading-6 text-[#526075]">
          Khu vực này dành cho tài khoản Quản trị viên.
        </p>
        <Link
          className="mt-6 inline-flex h-11 w-full items-center justify-center rounded-xl glass-btn-primary text-sm font-semibold focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#0F62FE]"
          to="/"
        >
          Về bảng tin
        </Link>
      </div>
    </main>
  );
}

export function RequireCommunity({ children }: { children: ReactNode }) {
  const { isAdmin } = useAuth();
  return isAdmin ? <Navigate to="/admin" replace /> : children;
}
