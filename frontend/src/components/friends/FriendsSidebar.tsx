import type { FriendTabType } from "@/services/friendsService";
import SidebarPrismIcon, { type SidebarPrismIconName } from "@/components/ui/SidebarPrismIcon";
import { useSlidingIndicator } from "@/hooks/useSlidingIndicator";

interface FriendsSidebarProps {
  activeTab: FriendTabType;
  onTabChange: (tab: FriendTabType) => void;
  pendingRequestsCount: number;
  onOpenSentModal: () => void;
}

const MENU_ITEMS: {
  id: FriendTabType;
  label: string;
  icon: SidebarPrismIconName;
  accent: string;
  accentGlow: string;
}[] = [
  {
    id: "overview",
    label: "Trang chủ bạn bè",
    icon: "friends-home",
    accent: "#0F62FE",
    accentGlow: "rgba(15, 98, 254, 0.42)",
  },
  {
    id: "requests",
    label: "Lời mời kết bạn",
    icon: "friends-requests",
    accent: "#E11D48",
    accentGlow: "rgba(225, 29, 72, 0.4)",
  },
  {
    id: "suggestions",
    label: "Gợi ý",
    icon: "friends-suggestions",
    accent: "#7C3AED",
    accentGlow: "rgba(124, 58, 237, 0.4)",
  },
  {
    id: "all",
    label: "Tất cả bạn bè",
    icon: "friends-all",
    accent: "#0D9488",
    accentGlow: "rgba(13, 148, 136, 0.42)",
  },
  {
    id: "following",
    label: "Đang theo dõi",
    icon: "friends-following",
    accent: "#0284C7",
    accentGlow: "rgba(2, 132, 199, 0.42)",
  },
  {
    id: "followers",
    label: "Người theo dõi",
    icon: "friends-followers",
    accent: "#D97706",
    accentGlow: "rgba(217, 119, 6, 0.42)",
  },
];

export default function FriendsSidebar({
  activeTab,
  onTabChange,
  pendingRequestsCount,
  onOpenSentModal,
}: FriendsSidebarProps) {
  const activeIndex = MENU_ITEMS.findIndex((item) => item.id === activeTab);
  const activeItem = activeIndex >= 0 ? MENU_ITEMS[activeIndex] : MENU_ITEMS[0];
  const { containerRef, setItemRef, indicatorStyle } = useSlidingIndicator(activeIndex, "vertical");

  return (
    <>
      {/* ── Desktop Left Floating Glass Sidebar ────────────────────── */}
      <aside className="hidden md:block w-72 lg:w-[304px] glass-panel rounded-2xl p-4 flex-shrink-0 h-fit md:sticky md:top-20 md:ml-4 md:my-5 animate-glass-sidebar-left">
        <div className="flex items-center justify-between mb-4">
          <h1 className="text-xl font-bold tracking-[-0.02em] text-[#0F172A]">Bạn bè</h1>
          <button
            type="button"
            onClick={onOpenSentModal}
            title="Xem lời mời đã gửi"
            aria-label="Xem lời mời đã gửi"
            className="w-9 h-9 rounded-full glass-icon-orb glass-nav-orb-motion flex items-center justify-center text-[#0F62FE]"
          >
            <svg className="w-[18px] h-[18px]" fill="none" stroke="currentColor" strokeWidth={1.9} viewBox="0 0 24 24" aria-hidden="true">
              <path strokeLinecap="round" strokeLinejoin="round" d="M22 2 11 13M22 2l-7 20-4-9-9-4 20-7Z" />
            </svg>
          </button>
        </div>

        <nav ref={containerRef} className="relative space-y-1.5">
          <span
            aria-hidden="true"
            style={indicatorStyle}
            className="glass-pill-slider absolute left-0 right-0 top-0 rounded-xl pointer-events-none flex items-center"
          >
            <span
              className="w-[3px] h-6 rounded-full ml-1 transition-colors duration-200"
              style={{
                backgroundColor: activeItem.accent,
                boxShadow: `0 0 8px ${activeItem.accentGlow}`,
              }}
            />
          </span>

          {MENU_ITEMS.map((item, index) => {
            const isActive = index === activeIndex;
            const badge = item.id === "requests" && pendingRequestsCount > 0 ? pendingRequestsCount : null;
            return (
              <button
                type="button"
                key={item.id}
                ref={setItemRef(index)}
                onClick={() => onTabChange(item.id)}
                style={isActive ? { color: item.accent } : undefined}
                className={`relative z-10 w-full flex items-center justify-between px-3 py-2 rounded-xl text-sm font-semibold glass-sidebar-row group ${
                  isActive ? "" : "hover:bg-white/60 text-[#0F172A]"
                }`}
              >
                <div className="flex items-center gap-3">
                  <span
                    style={{
                      filter: isActive
                        ? `drop-shadow(0 4px 10px ${item.accentGlow})`
                        : "drop-shadow(0 2px 5px rgba(15, 23, 42, 0.14))",
                    }}
                    className={`flex items-center justify-center flex-shrink-0 transition-transform duration-200 ${
                      isActive ? "scale-[1.05]" : "group-hover:scale-[1.07]"
                    }`}
                  >
                    <SidebarPrismIcon name={item.icon} size={36} />
                  </span>
                  <span>{item.label}</span>
                </div>

                {badge !== null && (
                  <span className="bg-[#E11D48] text-white text-xs font-bold px-2 py-0.5 rounded-full transition-transform duration-200 group-hover:scale-105">
                    {badge}
                  </span>
                )}
              </button>
            );
          })}
        </nav>

        <hr className="my-4 glass-divider" />

        <div className="px-2">
          <button
            type="button"
            onClick={onOpenSentModal}
            className="w-full flex items-center justify-between text-left text-sm font-semibold text-[#0F62FE] hover:underline py-1 group"
          >
            <span>Lời mời đã gửi</span>
            <svg className="w-4 h-4 transition-transform duration-200 group-hover:translate-x-1" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M9 5l7 7-7 7" />
            </svg>
          </button>
        </div>
      </aside>

      {/* ── Mobile Horizontal Glass Pill Navigation ────────────────── */}
      <div className="md:hidden glass-nav px-3 py-2.5 overflow-x-auto flex items-center gap-2 scrollbar-none sticky top-16 z-30">
        {MENU_ITEMS.map((item) => {
          const isActive = activeTab === item.id;
          const badge = item.id === "requests" && pendingRequestsCount > 0 ? pendingRequestsCount : null;
          return (
            <button
              type="button"
              key={item.id}
              aria-pressed={isActive}
              onClick={() => onTabChange(item.id)}
              style={isActive ? { backgroundColor: item.accent, color: "#FFFFFF" } : undefined}
              className={`flex-shrink-0 flex items-center gap-2 min-h-9 px-3.5 py-1.5 rounded-full text-xs font-semibold whitespace-nowrap transition-[background-color,color,box-shadow,transform] duration-150 active:scale-[0.96] ${
                isActive ? "shadow-sm" : "glass-btn-secondary"
              }`}
            >
              <SidebarPrismIcon name={item.icon} size={20} />
              <span>{item.label}</span>
              {badge !== null && (
                <span className="bg-[#E11D48] text-white text-[10px] px-1.5 py-0.5 leading-none rounded-full">
                  {badge}
                </span>
              )}
            </button>
          );
        })}
        <button
          type="button"
          onClick={onOpenSentModal}
          className="flex-shrink-0 min-h-9 glass-btn-soft px-3.5 py-1.5 rounded-full text-xs font-semibold whitespace-nowrap"
        >
          Lời mời đã gửi
        </button>
      </div>
    </>
  );
}
