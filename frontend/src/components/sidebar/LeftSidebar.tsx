import Skeleton from "@/components/ui/Skeleton";
import MediaImage from "@/components/feed/MediaImage";
import { useLocation, useNavigate } from "react-router";
import { useUserStore } from "@/stores/userStore";
import { useSlidingIndicator } from "@/hooks/useSlidingIndicator";

const NAV_LINKS = [
  {
    icon: (
      <svg className="w-[18px] h-[18px]" fill="none" stroke="currentColor" strokeWidth={2} viewBox="0 0 24 24" aria-hidden="true">
        <path strokeLinecap="round" strokeLinejoin="round" d="M3 10.5 12 3l9 7.5V20a1 1 0 0 1-1 1h-5.5v-6.5h-5V21H4a1 1 0 0 1-1-1v-9.5Z" />
      </svg>
    ),
    label: "Bảng tin",
    path: "/",
  },
  {
    icon: (
      <svg className="w-[18px] h-[18px]" fill="none" stroke="currentColor" strokeWidth={2} viewBox="0 0 24 24" aria-hidden="true">
        <path strokeLinecap="round" strokeLinejoin="round" d="M16 19v-1.5a3.5 3.5 0 0 0-3.5-3.5h-5A3.5 3.5 0 0 0 4 17.5V19m16 0v-1.5a3.5 3.5 0 0 0-2.5-3.35M15 4.2a3.2 3.2 0 0 1 0 6.1M10 10.5a3.25 3.25 0 1 0 0-6.5 3.25 3.25 0 0 0 0 6.5Z" />
      </svg>
    ),
    label: "Bạn bè",
    path: "/friends",
  },
  {
    icon: (
      <svg className="w-[18px] h-[18px]" fill="none" stroke="currentColor" strokeWidth={2} viewBox="0 0 24 24" aria-hidden="true">
        <path strokeLinecap="round" strokeLinejoin="round" d="M6.5 4.5h11a1 1 0 0 1 1 1v15l-6.5-4-6.5 4v-15a1 1 0 0 1 1-1Z" />
      </svg>
    ),
    label: "Đã lưu",
    path: "/saved",
  },
];

export default function LeftSidebar() {
  const navigate = useNavigate();
  const location = useLocation();
  const { profile, loading: profileLoading } = useUserStore();
  const activeIndex = NAV_LINKS.findIndex((item) => item.path === location.pathname);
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
      <div ref={containerRef} className="relative space-y-1 mt-1">
        <span
          aria-hidden="true"
          style={indicatorStyle}
          className="glass-pill-slider absolute left-0 right-0 top-0 rounded-xl pointer-events-none flex items-center"
        >
          <span className="hidden lg:block w-[3px] h-5 rounded-full bg-[#0F62FE] ml-1 shadow-[0_0_8px_rgba(15,98,254,0.45)]" />
        </span>

        {NAV_LINKS.map(({ icon, label, path }, index) => {
          const active = index === activeIndex;
          return (
            <button
              type="button"
              key={label}
              ref={setItemRef(index)}
              title={label}
              aria-current={active ? "page" : undefined}
              onClick={() => navigate(path)}
              className={`relative z-10 flex items-center md:justify-center lg:justify-start gap-0 lg:gap-3 p-2 rounded-xl glass-sidebar-row group w-full focus-visible:outline-2 focus-visible:outline-[#0F62FE] ${
                active
                  ? "text-[#0F62FE] font-semibold"
                  : "text-[#0F172A] hover:bg-white/55 font-medium"
              }`}
            >
              <span
                className={`w-9 h-9 rounded-xl flex items-center justify-center flex-shrink-0 transition-all duration-200 ${
                  active
                    ? "bg-[#0F62FE]/12 text-[#0F62FE] scale-[1.03]"
                    : "bg-slate-900/[0.045] text-[#526075] group-hover:bg-white/90 group-hover:text-[#0F172A] group-hover:scale-105"
                }`}
              >
                {icon}
              </span>
              <span className="hidden lg:block text-[14px]">{label}</span>
            </button>
          );
        })}
      </div>
    </aside>
  );
}
