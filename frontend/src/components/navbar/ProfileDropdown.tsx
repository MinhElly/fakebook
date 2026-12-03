import Skeleton from "@/components/ui/Skeleton";
import MediaImage from "@/components/feed/MediaImage";
import { useNavigate } from "react-router";
import Dropdown from "@/components/ui/Dropdown";
import { useUserStore } from "@/stores/userStore";
import { useAuth } from "@/providers/AuthProvider";

interface Props {
  onClose: () => void;
}

const MENU_ACTIONS = [
  {
    icon: (
      <svg className="w-[18px] h-[18px]" fill="none" stroke="currentColor" strokeWidth={1.9} viewBox="0 0 24 24">
        <path strokeLinecap="round" strokeLinejoin="round" d="M10.3 4.3a1.7 1.7 0 0 1 3.4 0 1.7 1.7 0 0 0 2.6 1.1 1.7 1.7 0 0 1 2.4 2.4 1.7 1.7 0 0 0 1.1 2.6 1.7 1.7 0 0 1 0 3.4 1.7 1.7 0 0 0-1.1 2.6 1.7 1.7 0 0 1-2.4 2.4 1.7 1.7 0 0 0-2.6 1.1 1.7 1.7 0 0 1-3.4 0 1.7 1.7 0 0 0-2.6-1.1 1.7 1.7 0 0 1-2.4-2.4 1.7 1.7 0 0 0-1.1-2.6 1.7 1.7 0 0 1 0-3.4 1.7 1.7 0 0 0 1.1-2.6 1.7 1.7 0 0 1 2.4-2.4 1.7 1.7 0 0 0 2.6-1.1Z" />
        <circle cx="12" cy="12" r="3" />
      </svg>
    ),
    label: "Cài đặt & quyền riêng tư",
  },
  {
    icon: (
      <svg className="w-[18px] h-[18px]" fill="none" stroke="currentColor" strokeWidth={1.9} viewBox="0 0 24 24">
        <circle cx="12" cy="12" r="9" />
        <path strokeLinecap="round" strokeLinejoin="round" d="M9.5 9.5a2.5 2.5 0 0 1 5 .5c0 1.6-2.5 2-2.5 3.5m0 3.2h.01" />
      </svg>
    ),
    label: "Trợ giúp & hỗ trợ",
  },
  {
    icon: (
      <svg className="w-[18px] h-[18px]" fill="none" stroke="currentColor" strokeWidth={1.9} viewBox="0 0 24 24">
        <path strokeLinecap="round" strokeLinejoin="round" d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8Z" />
      </svg>
    ),
    label: "Màn hình & trợ năng",
  },
  {
    icon: (
      <svg className="w-[18px] h-[18px]" fill="none" stroke="currentColor" strokeWidth={1.9} viewBox="0 0 24 24">
        <path strokeLinecap="round" strokeLinejoin="round" d="M4 5h16a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1H8l-4 3V6a1 1 0 0 1 1-1Z" />
      </svg>
    ),
    label: "Đóng góp ý kiến",
  },
];

export default function ProfileDropdown({ onClose }: Props) {
  const navigate = useNavigate();
  const { logout } = useAuth();
  const { profile, loading: profileLoading } = useUserStore();

  function handleViewProfile() {
    onClose();
    navigate("/profile");
  }

  function handleLogout() {
    logout();
    navigate("/login");
  }

  return (
    <Dropdown className="w-[min(330px,calc(100vw-24px))]">
      <div className="p-2.5">
        <button
          type="button"
          onClick={handleViewProfile}
          className="flex items-center gap-3 w-full p-2.5 rounded-xl bg-white/70 hover:bg-white/95 border border-slate-900/[0.06] transition-colors"
        >
          {profileLoading ? (
            <Skeleton className="size-12 shrink-0 rounded-full" />
          ) : (
            <MediaImage
              src={profile.avatar}
              alt="me"
              referrerPolicy="no-referrer"
              onError={(e) => {
                e.currentTarget.src = "/default-avatar.svg";
              }}
              className="w-12 h-12 rounded-full object-cover flex-shrink-0 ring-2 ring-white shadow-xs"
            />
          )}
          <div className="text-left min-w-0">
            <p className="font-bold text-[#0F172A] truncate">
              {profileLoading ? <Skeleton className="h-4 w-28" /> : profile.name}
            </p>
            <p className="text-[#0F62FE] text-xs font-medium mt-0.5">Xem trang cá nhân của bạn</p>
          </div>
        </button>

        <hr className="my-2.5 glass-divider" />

        <div className="space-y-0.5">
          {MENU_ACTIONS.map(({ icon, label }) => (
            <button
              key={label}
              type="button"
              className="flex items-center gap-3 w-full px-2.5 py-2 rounded-xl hover:bg-slate-900/[0.045] transition-colors"
            >
              <span className="w-8 h-8 glass-icon-orb rounded-full flex items-center justify-center flex-shrink-0">
                {icon}
              </span>
              <span className="font-medium text-[#0F172A] text-sm">{label}</span>
            </button>
          ))}
        </div>

        <hr className="my-2.5 glass-divider" />

        <button
          type="button"
          onClick={handleLogout}
          className="flex items-center gap-3 w-full px-2.5 py-2 rounded-xl hover:bg-red-500/[0.07] text-[#B42318] transition-colors"
        >
          <span className="w-8 h-8 rounded-full bg-red-500/10 flex items-center justify-center flex-shrink-0">
            <svg className="w-[18px] h-[18px]" fill="none" stroke="currentColor" strokeWidth={2} viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" d="M15 3h4a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-4M10 17l5-5-5-5M15 12H3" />
            </svg>
          </span>
          <span className="font-semibold text-sm">Đăng xuất</span>
        </button>

        <p className="text-[#64748B] text-[11px] px-3 pt-2.5 pb-0.5">Fakebook · Không gian kết nối</p>
      </div>
    </Dropdown>
  );
}
