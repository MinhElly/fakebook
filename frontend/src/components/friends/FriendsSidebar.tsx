import type { FriendTabType } from "@/services/friendsService";
import { useSlidingIndicator } from "@/hooks/useSlidingIndicator";

interface FriendsSidebarProps {
  activeTab: FriendTabType;
  onTabChange: (tab: FriendTabType) => void;
  pendingRequestsCount: number;
  onOpenSentModal: () => void;
}

export default function FriendsSidebar({
  activeTab,
  onTabChange,
  pendingRequestsCount,
  onOpenSentModal,
}: FriendsSidebarProps) {
  const menuItems = [
    {
      id: "overview" as FriendTabType,
      label: "Trang chủ bạn bè",
      icon: (
        <svg className="w-5 h-5" fill="currentColor" viewBox="0 0 24 24">
          <path d="M10 20v-6h4v6h5v-8h3L12 3 2 12h3v8z" />
        </svg>
      ),
    },
    {
      id: "requests" as FriendTabType,
      label: "Lời mời kết bạn",
      badge: pendingRequestsCount > 0 ? pendingRequestsCount : null,
      icon: (
        <svg className="w-5 h-5" fill="currentColor" viewBox="0 0 24 24">
          <path d="M15 12c2.21 0 4-1.79 4-4s-1.79-4-4-4-4 1.79-4 4 1.79 4 4 4zm-9 0c2.21 0 4-1.79 4-4s-1.79-4-4-4-4 1.79-4 4 1.79 4 4 4zm0 2c-2.67 0-8 1.34-8 4v2h16v-2c0-2.66-5.33-4-8-4zm9 0c-.29 0-.62.02-.97.05 1.16.84 1.97 1.97 1.97 3.45V20h6v-2c0-2.66-5.33-4-7-4z" />
        </svg>
      ),
    },
    {
      id: "suggestions" as FriendTabType,
      label: "Gợi ý",
      icon: (
        <svg className="w-5 h-5" fill="currentColor" viewBox="0 0 24 24">
          <path d="M19 13h-6v6h-2v-6H5v-2h6V5h2v6h6v2z" />
        </svg>
      ),
    },
    {
      id: "all" as FriendTabType,
      label: "Tất cả bạn bè",
      icon: (
        <svg className="w-5 h-5" fill="currentColor" viewBox="0 0 24 24">
          <path d="M16 11c1.66 0 2.99-1.34 2.99-3S17.66 5 16 5c-1.66 0-3 1.34-3 3s1.34 3 3 3zm-8 0c1.66 0 2.99-1.34 2.99-3S9.66 5 8 5C6.34 5 5 6.34 5 8s1.34 3 3 3zm0 2c-2.33 0-7 1.17-7 3.5V19h14v-2.5c0-2.33-4.67-3.5-7-3.5zm8 0c-.29 0-.62.02-.97.05 1.16.84 1.97 1.97 1.97 3.45V19h6v-2.5c0-2.33-4.67-3.5-7-3.5z" />
        </svg>
      ),
    },
    {
      id: "following" as FriendTabType,
      label: "Đang theo dõi",
      icon: (
        <svg className="w-5 h-5" fill="currentColor" viewBox="0 0 20 20">
          <path d="M10 12a2 2 0 100-4 2 2 0 000 4z" />
          <path fillRule="evenodd" d="M.458 10C1.732 5.943 5.522 3 10 3s8.268 2.943 9.542 7c-1.274 4.057-5.064 7-9.542 7S1.732 14.057.458 10zM14 10a4 4 0 11-8 0 4 4 0 018 0z" clipRule="evenodd" />
        </svg>
      ),
    },
    {
      id: "followers" as FriendTabType,
      label: "Người theo dõi",
      icon: (
        <svg className="w-5 h-5" fill="currentColor" viewBox="0 0 20 20">
          <path fillRule="evenodd" d="M10 9a3 3 0 100-6 3 3 0 000 6zm-7 9a7 7 0 1114 0H3z" clipRule="evenodd" />
        </svg>
      ),
    },
  ];

  const activeIndex = menuItems.findIndex((item) => item.id === activeTab);
  const { containerRef, setItemRef, indicatorStyle } = useSlidingIndicator(activeIndex, "vertical");

  return (
    <>
      {/* ── Desktop Left Floating Glass Sidebar ────────────────────── */}
      <aside className="hidden md:block w-72 lg:w-[304px] glass-panel rounded-2xl p-4 flex-shrink-0 h-fit md:sticky md:top-20 md:ml-4 md:my-5 animate-glass-sidebar-left">
        <div className="flex items-center justify-between mb-4">
          <h1 className="text-xl font-bold tracking-[-0.02em] text-[#0F172A]">Bạn bè</h1>
          <button
            onClick={onOpenSentModal}
            title="Xem lời mời đã gửi"
            aria-label="Xem lời mời đã gửi"
            className="w-9 h-9 rounded-full glass-icon-orb glass-nav-orb-motion flex items-center justify-center"
          >
            <svg className="w-[18px] h-[18px]" fill="none" stroke="currentColor" strokeWidth={1.9} viewBox="0 0 24 24" aria-hidden="true">
              <path strokeLinecap="round" strokeLinejoin="round" d="M22 2 11 13M22 2l-7 20-4-9-9-4 20-7Z" />
            </svg>
          </button>
        </div>

        <nav ref={containerRef} className="relative space-y-1">
          <span
            aria-hidden="true"
            style={indicatorStyle}
            className="glass-pill-slider absolute left-0 right-0 top-0 rounded-xl pointer-events-none flex items-center"
          >
            <span className="w-[3px] h-6 rounded-full bg-[#0F62FE] ml-1 shadow-[0_0_8px_rgba(15,98,254,0.45)]" />
          </span>

          {menuItems.map((item, index) => {
            const isActive = index === activeIndex;
            return (
              <button
                key={item.id}
                ref={setItemRef(index)}
                onClick={() => onTabChange(item.id)}
                className={`relative z-10 w-full flex items-center justify-between px-3 py-2.5 rounded-xl text-sm font-semibold glass-sidebar-row group ${
                  isActive
                    ? "text-[#0F62FE]"
                    : "hover:bg-white/55 text-[#0F172A]"
                }`}
              >
                <div className="flex items-center gap-3">
                  <div
                    className={`w-9 h-9 rounded-xl flex items-center justify-center transition-all duration-200 ${
                      isActive
                        ? "bg-[#0F62FE] text-white shadow-xs scale-[1.03]"
                        : "bg-slate-900/[0.05] text-[#526075] group-hover:bg-white/90 group-hover:text-[#0F172A] group-hover:scale-105"
                    }`}
                  >
                    {item.icon}
                  </div>
                  <span>{item.label}</span>
                </div>

                {item.badge !== null && item.badge !== undefined && (
                  <span className="bg-[#DC2626] text-white text-xs font-bold px-2 py-0.5 rounded-full transition-transform duration-200 group-hover:scale-105">
                    {item.badge}
                  </span>
                )}
              </button>
            );
          })}
        </nav>

        <hr className="my-4 glass-divider" />

        <div className="px-2">
          <button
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
        {menuItems.map((item) => {
          const isActive = activeTab === item.id;
          return (
            <button
              key={item.id}
              onClick={() => onTabChange(item.id)}
              className={`flex-shrink-0 flex items-center gap-2 px-3.5 py-1.5 rounded-full text-xs font-semibold whitespace-nowrap transition-all duration-200 active:scale-95 ${
                isActive
                  ? "glass-btn-primary"
                  : "glass-btn-secondary"
              }`}
            >
              <span>{item.label}</span>
              {item.badge !== null && item.badge !== undefined && (
                <span className="bg-[#DC2626] text-white text-[10px] px-1.5 py-0.2 rounded-full">
                  {item.badge}
                </span>
              )}
            </button>
          );
        })}
        <button
          onClick={onOpenSentModal}
          className="flex-shrink-0 glass-btn-soft px-3.5 py-1.5 rounded-full text-xs font-semibold whitespace-nowrap"
        >
          Lời mời đã gửi
        </button>
      </div>
    </>
  );
}
