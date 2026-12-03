import Skeleton from "@/components/ui/Skeleton";
import MediaImage from "@/components/feed/MediaImage";
import BrandMark from "@/components/ui/BrandMark";
import { useCallback, useEffect, useRef, useState } from "react";
import { useNavigate, useLocation } from "react-router";
import { useOutsideClick } from "@/hooks/useOutsideClick";
import { useSlidingIndicator } from "@/hooks/useSlidingIndicator";
import MessagesDropdown from "./MessagesDropdown";
import NotificationsDropdown from "./NotificationsDropdown";
import ProfileDropdown from "./ProfileDropdown";
import { useUserStore } from "@/stores/userStore";
import type { DropdownType } from "@/types";

const NAV_ITEMS = [
  {
    id: "home",
    label: "Bảng tin",
    path: "/",
    icon: (
      <svg className="w-5 h-5" fill="none" stroke="currentColor" strokeWidth={2} viewBox="0 0 24 24" aria-hidden="true">
        <path strokeLinecap="round" strokeLinejoin="round" d="M3 10.5 12 3l9 7.5V20a1 1 0 0 1-1 1h-5.5v-6.5h-5V21H4a1 1 0 0 1-1-1v-9.5Z" />
      </svg>
    ),
  },
  {
    id: "friends",
    label: "Bạn bè",
    path: "/friends",
    icon: (
      <svg className="w-5 h-5" fill="none" stroke="currentColor" strokeWidth={2} viewBox="0 0 24 24" aria-hidden="true">
        <path strokeLinecap="round" strokeLinejoin="round" d="M16 19v-1.5a3.5 3.5 0 0 0-3.5-3.5h-5A3.5 3.5 0 0 0 4 17.5V19m16 0v-1.5a3.5 3.5 0 0 0-2.5-3.35M15 4.2a3.2 3.2 0 0 1 0 6.1M10 10.5a3.25 3.25 0 1 0 0-6.5 3.25 3.25 0 0 0 0 6.5Z" />
      </svg>
    ),
  },
  {
    id: "saved",
    label: "Đã lưu",
    path: "/saved",
    icon: (
      <svg className="w-5 h-5" fill="none" stroke="currentColor" strokeWidth={2} viewBox="0 0 24 24" aria-hidden="true">
        <path strokeLinecap="round" strokeLinejoin="round" d="M6.5 4.5h11a1 1 0 0 1 1 1v15l-6.5-4-6.5 4v-15a1 1 0 0 1 1-1Z" />
      </svg>
    ),
  },
];

export default function NavBar() {
  const navigate = useNavigate();
  const location = useLocation();
  const { profile, loading: profileLoading } = useUserStore();
  const [openDropdown, setOpenDropdown] = useState<DropdownType>(null);
  const [searchOpen, setSearchOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);

  const activeNavIndex = NAV_ITEMS.findIndex((item) => item.path === location.pathname);
  const { containerRef: navRailRef, setItemRef: setNavItemRef, indicatorStyle: navIndicatorStyle } =
    useSlidingIndicator(activeNavIndex, "horizontal");

  useEffect(() => {
    const onScroll = () => {
      const isScrolled = window.scrollY > 12;
      setScrolled((prev) => (prev === isScrolled ? prev : isScrolled));
    };
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  const msgRef = useRef<HTMLDivElement>(null);
  const notiRef = useRef<HTMLDivElement>(null);
  const profileRef = useRef<HTMLDivElement>(null);

  const closeDropdown = useCallback(() => setOpenDropdown(null), []);
  useOutsideClick(msgRef, closeDropdown, openDropdown === "messages");
  useOutsideClick(notiRef, closeDropdown, openDropdown === "notifications");
  useOutsideClick(profileRef, closeDropdown, openDropdown === "profile");

  function toggle(d: NonNullable<DropdownType>) {
    setOpenDropdown((prev) => (prev === d ? null : d));
  }

  const [searchQuery, setSearchQuery] = useState("");

  function handleSearchSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (searchQuery.trim()) {
      navigate(`/search?q=${encodeURIComponent(searchQuery.trim())}`);
      setSearchOpen(false);
    }
  }

  return (
    <nav
      aria-label="Điều hướng chính"
      className={`fixed top-0 left-0 right-0 z-50 h-16 glass-nav animate-glass-nav flex items-center px-2.5 sm:px-3 md:px-5 gap-1.5 sm:gap-3 ${
        scrolled ? "glass-nav-scrolled" : ""
      }`}
    >
      {/* ── Brand + Search ────────────────────────────────────── */}
      <div className="flex items-center gap-1.5 sm:gap-2.5 flex-shrink-0 md:w-[300px] lg:w-[370px]">
        <button
          type="button"
          onClick={() => navigate("/")}
          aria-label="Trang chủ Fakebook"
          className="flex items-center gap-2 flex-shrink-0 rounded-xl focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#0F62FE] group active:scale-[0.97] transition-transform duration-150"
        >
          <BrandMark size={34} className="sm:w-[38px] sm:h-[38px] drop-shadow-xs transition-transform duration-200 ease-out group-hover:scale-[1.06] group-hover:-rotate-2" />
          <span className="hidden lg:inline font-display text-[19px] font-extrabold tracking-[-0.03em] text-[#0F172A] transition-colors duration-150 group-hover:text-[#0F62FE]">
            fakebook
          </span>
        </button>

        {/* Desktop frosted search pill */}
        <form
          onSubmit={handleSearchSubmit}
          className="hidden md:flex items-center gap-2 glass-input rounded-full px-3.5 h-10 flex-1 min-w-0"
        >
          <svg className="w-4 h-4 text-[#526075] flex-shrink-0" fill="none" stroke="currentColor" strokeWidth={2} viewBox="0 0 24 24" aria-hidden="true">
            <path strokeLinecap="round" strokeLinejoin="round" d="m21 21-4.35-4.35M11 18a7 7 0 1 1 0-14 7 7 0 0 1 0 14Z" />
          </svg>
          <input
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="bg-transparent outline-none text-[13.5px] w-full text-[#0F172A] placeholder-[#64748B]"
            placeholder="Tìm kiếm trên Fakebook"
            aria-label="Tìm kiếm trên Fakebook"
          />
        </form>

        {/* Mobile search toggle */}
        <button
          type="button"
          aria-label={searchOpen ? "Đóng tìm kiếm" : "Mở tìm kiếm"}
          aria-expanded={searchOpen}
          title="Tìm kiếm"
          onClick={() => setSearchOpen((p) => !p)}
          className={`md:hidden w-9 h-9 rounded-full flex items-center justify-center glass-nav-orb-motion hit-target-expand focus-visible:outline-2 focus-visible:outline-[#0F62FE] ${
            searchOpen ? "glass-icon-orb-active" : "glass-icon-orb"
          }`}
        >
          <svg className="w-4 h-4" fill="none" stroke="currentColor" strokeWidth={2} viewBox="0 0 24 24" aria-hidden="true">
            <path strokeLinecap="round" strokeLinejoin="round" d="m21 21-4.35-4.35M11 18a7 7 0 1 1 0-14 7 7 0 0 1 0 14Z" />
          </svg>
        </button>
      </div>

      {/* Mobile expandable search panel */}
      {searchOpen && (
        <div
          onKeyDown={(e) => { if (e.key === "Escape") setSearchOpen(false); }}
          className="md:hidden absolute top-16 left-0 right-0 glass-dropdown px-4 py-3 z-50 animate-glass-dropdown"
        >
          <form onSubmit={handleSearchSubmit} className="flex items-center gap-2 glass-input rounded-full pl-3.5 pr-1.5 h-10">
            <svg className="w-4 h-4 text-[#526075] flex-shrink-0" fill="none" stroke="currentColor" strokeWidth={2} viewBox="0 0 24 24" aria-hidden="true">
              <path strokeLinecap="round" strokeLinejoin="round" d="m21 21-4.35-4.35M11 18a7 7 0 1 1 0-14 7 7 0 0 1 0 14Z" />
            </svg>
            <input
              autoFocus
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="bg-transparent outline-none text-sm w-full text-[#0F172A] placeholder-[#64748B]"
              placeholder="Tìm kiếm trên Fakebook"
              aria-label="Tìm kiếm trên Fakebook"
            />
            <button
              type="button"
              aria-label="Đóng thanh tìm kiếm"
              onClick={() => setSearchOpen(false)}
              className="w-8 h-8 rounded-full flex items-center justify-center text-[#526075] hover:bg-slate-900/[0.06] hover:text-[#0F172A] active:scale-[0.93] transition-[background-color,color,transform] duration-150 shrink-0"
            >
              <svg className="w-4 h-4" fill="none" stroke="currentColor" strokeWidth={2.2} viewBox="0 0 24 24" aria-hidden="true">
                <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
              </svg>
            </button>
          </form>
        </div>
      )}

      {/* ── Center floating segmented glass capsule ───────────── */}
      <div className="flex items-center flex-1 justify-center min-w-0">
        <div
          ref={navRailRef}
          className="relative glass-pill-rail inline-flex items-center gap-1 p-1 rounded-full"
        >
          {/* Sliding Liquid Glass active pill */}
          <span
            aria-hidden="true"
            style={navIndicatorStyle}
            className="glass-pill-slider absolute top-1 bottom-1 left-0 rounded-full pointer-events-none"
          />
          {NAV_ITEMS.map(({ id, label, path, icon }, index) => {
            const active = index === activeNavIndex;
            return (
              <button
                key={id}
                ref={setNavItemRef(index)}
                type="button"
                aria-label={label}
                title={label}
                aria-current={active ? "page" : undefined}
                onClick={() => navigate(path)}
                className={`relative z-10 flex items-center justify-center gap-2 h-9 px-3 sm:px-5 rounded-full text-[13.5px] font-semibold transition-[color,background-color,transform] duration-150 active:scale-[0.96] focus-visible:outline-2 focus-visible:outline-[#0F62FE] group ${
                  active
                    ? "text-[#0F62FE]"
                    : "text-[#526075] hover:text-[#0F172A] hover:bg-white/40"
                }`}
              >
                <span className={`transition-transform duration-200 ease-out ${active ? "scale-105" : "group-hover:scale-105"}`}>
                  {icon}
                </span>
                <span className="hidden lg:inline">{label}</span>
              </button>
            );
          })}
        </div>
      </div>

      {/* ── Right glass action orbs ───────────────────────────── */}
      <div className="flex items-center gap-2 flex-shrink-0 md:w-[300px] lg:w-[370px] justify-end">
        {/* Messages */}
        <div ref={msgRef} className="relative">
          <button
            type="button"
            aria-label="Tin nhắn"
            title="Tin nhắn"
            aria-expanded={openDropdown === "messages"}
            onClick={() => toggle("messages")}
            className={`relative w-9 h-9 md:w-10 md:h-10 rounded-full flex items-center justify-center glass-nav-orb-motion hit-target-expand focus-visible:outline-2 focus-visible:outline-[#0F62FE] ${
              openDropdown === "messages" ? "glass-icon-orb-active" : "glass-icon-orb"
            }`}
          >
            <svg className="w-[17px] h-[17px] sm:w-[18px] sm:h-[18px]" fill="none" stroke="currentColor" strokeWidth={2} viewBox="0 0 24 24" aria-hidden="true">
              <path strokeLinecap="round" strokeLinejoin="round" d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5Z" />
            </svg>
          </button>
          {openDropdown === "messages" && <MessagesDropdown />}
        </div>

        {/* Notifications */}
        <div ref={notiRef} className="relative">
          <button
            type="button"
            aria-label="Thông báo"
            title="Thông báo"
            aria-expanded={openDropdown === "notifications"}
            onClick={() => toggle("notifications")}
            className={`relative w-9 h-9 md:w-10 md:h-10 rounded-full flex items-center justify-center glass-nav-orb-motion hit-target-expand focus-visible:outline-2 focus-visible:outline-[#0F62FE] ${
              openDropdown === "notifications" ? "glass-icon-orb-active" : "glass-icon-orb"
            }`}
          >
            <svg className="w-[17px] h-[17px] sm:w-[18px] sm:h-[18px]" fill="none" stroke="currentColor" strokeWidth={2} viewBox="0 0 24 24" aria-hidden="true">
              <path strokeLinecap="round" strokeLinejoin="round" d="M15 17h5l-1.4-1.4A2 2 0 0 1 18 14.2V11a6 6 0 1 0-12 0v3.2a2 2 0 0 1-.6 1.4L4 17h5m6 0a3 3 0 1 1-6 0" />
            </svg>
          </button>
          {openDropdown === "notifications" && <NotificationsDropdown />}
        </div>

        {/* Profile */}
        <div ref={profileRef} className="relative">
          <button
            type="button"
            aria-label="Tài khoản"
            title="Tài khoản"
            aria-expanded={openDropdown === "profile"}
            onClick={() => toggle("profile")}
            className={`rounded-full overflow-hidden p-[2px] glass-nav-orb-motion hit-target-expand focus-visible:outline-2 focus-visible:outline-[#0F62FE] ${
              openDropdown === "profile"
                ? "ring-2 ring-[#0F62FE] bg-white"
                : "ring-1 ring-slate-900/10 bg-white/80 hover:ring-[#0F62FE]/50"
            }`}
          >
            {profileLoading ? (
              <Skeleton className="size-8 md:size-9 shrink-0 rounded-full" />
            ) : (
              <MediaImage
                src={profile.avatar}
                alt={profile.name || "Ảnh đại diện tài khoản"}
                referrerPolicy="no-referrer"
                onError={(e) => {
                  e.currentTarget.src = "/default-avatar.svg";
                }}
                className="w-8 h-8 md:w-9 md:h-9 rounded-full object-cover"
              />
            )}
          </button>
          {openDropdown === "profile" && <ProfileDropdown onClose={closeDropdown} />}
        </div>
      </div>
    </nav>
  );
}
