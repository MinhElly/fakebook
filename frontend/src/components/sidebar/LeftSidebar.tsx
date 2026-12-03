import Skeleton from "@/components/ui/Skeleton";
import MediaImage from "@/components/feed/MediaImage";
import SidebarPrismIcon, { type SidebarPrismIconName } from "@/components/ui/SidebarPrismIcon";
import { useLocation, useNavigate } from "react-router";
import { useUserStore } from "@/stores/userStore";
import { useSlidingIndicator } from "@/hooks/useSlidingIndicator";

const NAV_LINKS: {
  label: string;
  path: string;
  icon: SidebarPrismIconName;
  accent: string;
  accentGlow: string;
}[] = [
  {
    label: "Bảng tin",
    path: "/",
    icon: "user-feed",
    accent: "#0F62FE",
    accentGlow: "rgba(15, 98, 254, 0.42)",
  },
  {
    label: "Bạn bè",
    path: "/friends",
    icon: "user-friends",
    accent: "#0D9488",
    accentGlow: "rgba(13, 148, 136, 0.42)",
  },
  {
    label: "Đã lưu",
    path: "/saved",
    icon: "user-saved",
    accent: "#D97706",
    accentGlow: "rgba(217, 119, 6, 0.42)",
  },
];

export default function LeftSidebar() {
  const navigate = useNavigate();
  const location = useLocation();
  const { profile, loading: profileLoading } = useUserStore();
  const activeIndex = NAV_LINKS.findIndex((item) => item.path === location.pathname);
  const activeItem = activeIndex >= 0 ? NAV_LINKS[activeIndex] : NAV_LINKS[0];
  const { containerRef, setItemRef, indicatorStyle } = useSlidingIndicator(activeIndex, "vertical");

  return (
    <aside
      aria-label="Lối tắt cá nhân"
      className="
        hidden md:flex flex-col overflow-y-auto no-scrollbar
        fixed left-3 top-20 bottom-4
        md:w-[64px] lg:w-[256px] xl:w-[296px]
        glass-panel rounded-2xl p-2 lg:p-3 animate-glass-sidebar-left
      "
    >
      {/* Profile shortcut */}
      <button
        type="button"
        onClick={() => navigate("/profile")}
        title={profile.name}
        className="flex items-center md:justify-center lg:justify-start gap-0 lg:gap-3 p-2 rounded-xl hover:bg-white/75 glass-sidebar-row group w-full mb-2 focus-visible:outline-2 focus-visible:outline-[#0F62FE]"
      >
        {profileLoading ? (
          <Skeleton className="size-9 shrink-0 rounded-full" />
        ) : (
          <MediaImage
            src={profile.avatar}
            alt="me"
            referrerPolicy="no-referrer"
            onError={(e) => {
              e.currentTarget.src = "/default-avatar.svg";
            }}
            className="w-9 h-9 rounded-full object-cover flex-shrink-0 ring-2 ring-white shadow-xs transition-transform duration-200 group-hover:scale-105 group-hover:ring-[#0F62FE]/40"
          />
        )}
        <div className="hidden lg:flex flex-col text-left min-w-0">
          <span className="font-semibold text-[14px] text-[#0F172A] truncate transition-colors group-hover:text-[#0F62FE]">
            {profileLoading ? <Skeleton className="h-4 w-28" /> : profile.name}
          </span>
          <span className="text-[12px] text-[#526075] truncate">Trang cá nhân</span>
        </div>
      </button>

      <hr className="glass-divider my-1.5" />

      {/* Nav links with vertical sliding Liquid Glass indicator */}
      <div ref={containerRef} className="relative space-y-1.5 mt-1">
        <span
          aria-hidden="true"
          style={indicatorStyle}
          className="glass-pill-slider absolute left-0 right-0 top-0 rounded-xl pointer-events-none flex items-center"
        >
          <span
            className="hidden lg:block w-[3px] h-5 rounded-full ml-1 transition-colors duration-200"
            style={{
              backgroundColor: activeItem.accent,
              boxShadow: `0 0 8px ${activeItem.accentGlow}`,
            }}
          />
        </span>

        {NAV_LINKS.map(({ icon, label, path, accent, accentGlow }, index) => {
          const active = index === activeIndex;
          return (
            <button
              type="button"
              key={label}
              ref={setItemRef(index)}
              title={label}
              aria-current={active ? "page" : undefined}
              onClick={() => navigate(path)}
              style={active ? { color: accent } : undefined}
              className={`relative z-10 flex items-center md:justify-center lg:justify-start gap-0 lg:gap-3 p-2 rounded-xl glass-sidebar-row group w-full focus-visible:outline-2 focus-visible:outline-[#0F62FE] ${
                active ? "font-semibold" : "text-[#0F172A] hover:bg-white/60 font-medium"
              }`}
            >
              <span
                style={{
                  filter: active
                    ? `drop-shadow(0 4px 10px ${accentGlow})`
                    : "drop-shadow(0 2px 5px rgba(15, 23, 42, 0.14))",
                }}
                className={`flex items-center justify-center flex-shrink-0 transition-transform duration-200 ${
                  active ? "scale-[1.05]" : "group-hover:scale-[1.07]"
                }`}
              >
                <SidebarPrismIcon name={icon} size={36} />
              </span>
              <span className="hidden lg:block text-[14px]">{label}</span>
            </button>
          );
        })}
      </div>

      <p className="hidden lg:block text-[11px] text-[#64748B] px-2 pt-4 mt-auto leading-relaxed">
        Fakebook · Mạng xã hội kết nối cộng đồng
      </p>
    </aside>
  );
}
