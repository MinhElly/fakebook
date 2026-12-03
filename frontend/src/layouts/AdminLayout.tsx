import { useEffect, useState, type CSSProperties } from "react";
import { NavLink, Outlet, useLocation } from "react-router";
import BrandMark from "@/components/ui/BrandMark";
import SidebarPrismIcon, { type SidebarPrismIconName } from "@/components/ui/SidebarPrismIcon";
import { useSlidingIndicator } from "@/hooks/useSlidingIndicator";
import { useAuth } from "@/providers/AuthProvider";
import "@/pages/admin/admin.css";

interface AdminNavItem {
  path: string;
  label: string;
  icon: SidebarPrismIconName;
  accent: string;
  accentGlow: string;
}

const NAVIGATION: AdminNavItem[] = [
  {
    path: "/admin",
    label: "Tổng quan",
    icon: "admin-overview",
    accent: "#0F62FE",
    accentGlow: "rgba(15, 98, 254, 0.42)",
  },
  {
    path: "/admin/users",
    label: "Người dùng",
    icon: "admin-users",
    accent: "#0284C7",
    accentGlow: "rgba(2, 132, 199, 0.42)",
  },
  {
    path: "/admin/admins",
    label: "Quản trị viên",
    icon: "admin-admins",
    accent: "#0D9488",
    accentGlow: "rgba(13, 148, 136, 0.42)",
  },
  {
    path: "/admin/posts",
    label: "Bài viết",
    icon: "admin-posts",
    accent: "#4F46E5",
    accentGlow: "rgba(79, 70, 229, 0.42)",
  },
  {
    path: "/admin/comments",
    label: "Bình luận",
    icon: "admin-comments",
    accent: "#D97706",
    accentGlow: "rgba(217, 119, 6, 0.42)",
  },
  {
    path: "/admin/audit",
    label: "Nhật ký",
    icon: "admin-audit",
    accent: "#7C3AED",
    accentGlow: "rgba(124, 58, 237, 0.42)",
  },
];

export default function AdminLayout() {
  const { user, logout } = useAuth();
  const location = useLocation();
  const [scrolled, setScrolled] = useState(false);

  const activeIndex = NAVIGATION.findIndex((item) =>
    item.path === "/admin"
      ? location.pathname === "/admin" || location.pathname === "/admin/"
      : location.pathname.startsWith(item.path),
  );
  const activeItem = activeIndex >= 0 ? NAVIGATION[activeIndex] : NAVIGATION[0];
  const { containerRef, setItemRef, indicatorStyle } = useSlidingIndicator(activeIndex, "vertical");

  useEffect(() => {
    const onScroll = () => {
      const next = window.scrollY > 10;
      setScrolled((prev) => (prev === next ? prev : next));
    };
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  const username = user?.username || "Quản trị viên";

  return (
    <div className="admin-shell glass-canvas">
      <a className="admin-skip" href="#admin-content">
        Đến nội dung
      </a>

      <header className={`admin-topbar${scrolled ? " admin-topbar--scrolled" : ""}`}>
        <div className="admin-brand">
          <BrandMark size={34} className="admin-brand-mark" />
          <div className="admin-brand-text">
            <span className="admin-brand-name">fakebook</span>
            <small>Quản trị hệ thống</small>
          </div>
        </div>

        <div className="admin-topbar-actions">
          <div className="admin-operator-chip">
            <span className="admin-operator-dot" aria-hidden="true" />
            <span>{username}</span>
          </div>
          <button type="button" className="admin-btn-secondary admin-logout-btn" onClick={() => void logout()}>
            <svg className="admin-btn-icon" fill="none" stroke="currentColor" strokeWidth={2} viewBox="0 0 24 24" aria-hidden="true">
              <path strokeLinecap="round" strokeLinejoin="round" d="M15.75 9V5.25A2.25 2.25 0 0 0 13.5 3h-6a2.25 2.25 0 0 0-2.25 2.25v13.5A2.25 2.25 0 0 0 7.5 21h6a2.25 2.25 0 0 0 2.25-2.25V15m3 0 3-3m0 0-3-3m3 3H9" />
            </svg>
            <span>Đăng xuất</span>
          </button>
        </div>
      </header>

      <div className="admin-body">
        <aside className="admin-sidebar" aria-label="Điều hướng quản trị">
          <nav ref={containerRef} className="admin-nav">
            <span aria-hidden="true" style={indicatorStyle} className="admin-nav-slider glass-pill-slider">
              <span
                className="admin-nav-slider-bar"
                style={{
                  background: activeItem.accent,
                  boxShadow: `0 0 8px ${activeItem.accentGlow}`,
                }}
              />
            </span>
            {NAVIGATION.map((item, index) => {
              const itemVars = {
                "--nav-accent": item.accent,
                "--nav-glow": item.accentGlow,
              } as CSSProperties;
              return (
                <NavLink
                  key={item.path}
                  ref={setItemRef(index)}
                  to={item.path}
                  end={item.path === "/admin"}
                  style={itemVars}
                  className={({ isActive }) => `admin-nav-link${isActive ? " active" : ""}`}
                >
                  <span className="admin-nav-icon-wrap">
                    <SidebarPrismIcon name={item.icon} size={34} className="admin-nav-prism" />
                  </span>
                  <span>{item.label}</span>
                </NavLink>
              );
            })}
          </nav>

          <p className="admin-sidebar-note">Tài khoản quản trị chỉ dùng để quản lý và kiểm duyệt.</p>
        </aside>

        <div className="admin-workspace">
          <main id="admin-content" className="admin-content" tabIndex={-1}>
            <Outlet />
          </main>
        </div>
      </div>
    </div>
  );
}
