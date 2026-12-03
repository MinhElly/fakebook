import { useId, type ReactNode } from "react";

export type SidebarPrismIconName =
  | "admin-overview"
  | "admin-users"
  | "admin-admins"
  | "admin-posts"
  | "admin-comments"
  | "admin-audit"
  | "user-feed"
  | "user-friends"
  | "user-saved"
  | "friends-home"
  | "friends-requests"
  | "friends-suggestions"
  | "friends-all"
  | "friends-following"
  | "friends-followers";

interface PrismTheme {
  stops: [string, string, string];
  glyph: ReactNode;
}

const PRISM_ICONS: Record<SidebarPrismIconName, PrismTheme> = {
  "admin-overview": {
    stops: ["#3B82F6", "#0F62FE", "#0284C7"],
    glyph: (
      <>
        <rect x="10.2" y="10.5" width="8.4" height="10" rx="2.6" fill="#FFFFFF" />
        <rect x="21.4" y="10.5" width="8.4" height="6.2" rx="2.4" fill="rgba(255,255,255,0.78)" />
        <rect x="21.4" y="19.3" width="8.4" height="10.2" rx="2.6" fill="#FFFFFF" />
        <rect x="10.2" y="23.1" width="8.4" height="6.4" rx="2.4" fill="rgba(255,255,255,0.78)" />
      </>
    ),
  },
  "admin-users": {
    stops: ["#38BDF8", "#0284C7", "#0369A1"],
    glyph: (
      <>
        {/* Frosted companion silhouette */}
        <circle cx="25.5" cy="15.2" r="3.4" fill="rgba(255,255,255,0.72)" />
        <path
          d="M21.8 27.6c.4-3.3 2.5-5.2 5.4-5.2 2.4 0 4.3 1.4 4.8 4.2a1.2 1.2 0 0 1-1.2 1.4h-7.8c-.7 0-1.3-.1-1.2-.4Z"
          fill="rgba(255,255,255,0.68)"
        />
        {/* Primary user silhouette */}
        <circle cx="16.4" cy="14.2" r="4.1" fill="#FFFFFF" />
        <path
          d="M8.8 27.2c.5-4.3 3.4-6.7 7.6-6.7s7.1 2.4 7.6 6.7a1.5 1.5 0 0 1-1.5 1.7H10.3a1.5 1.5 0 0 1-1.5-1.7Z"
          fill="#FFFFFF"
        />
      </>
    ),
  },
  "admin-admins": {
    stops: ["#2DD4BF", "#0D9488", "#0F766E"],
    glyph: (
      <>
        <path
          d="M20 8.8 10.6 12.6v6.8c0 5.9 3.9 10.6 9.4 12.2 5.5-1.6 9.4-6.3 9.4-12.2v-6.8L20 8.8Z"
          fill="rgba(255,255,255,0.28)"
          stroke="#FFFFFF"
          strokeWidth="2.1"
          strokeLinejoin="round"
        />
        <path
          d="M20 11.4 13.1 14.2v5.1c0 4.2 2.7 7.6 6.9 8.9 4.2-1.3 6.9-4.7 6.9-8.9v-5.1L20 11.4Z"
          fill="#FFFFFF"
        />
        <path
          d="m16.4 19.8 2.4 2.4 4.9-5.1"
          stroke="#0D9488"
          strokeWidth="2.5"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </>
    ),
  },
  "admin-posts": {
    stops: ["#818CF8", "#4F46E5", "#4338CA"],
    glyph: (
      <>
        {/* Frosted stacked card behind */}
        <rect x="13.2" y="9.2" width="16.4" height="19.2" rx="3.4" fill="rgba(255,255,255,0.45)" />
        {/* Luminous front post card */}
        <rect x="10.2" y="11.6" width="16.8" height="19.2" rx="3.4" fill="#FFFFFF" />
        <rect x="13" y="14.6" width="11.2" height="6.2" rx="1.8" fill="rgba(79,70,229,0.28)" />
        <rect x="13" y="23" width="11.2" height="2.2" rx="1.1" fill="#4F46E5" fillOpacity="0.65" />
        <rect x="13" y="26.6" width="7.2" height="2.2" rx="1.1" fill="#4F46E5" fillOpacity="0.42" />
      </>
    ),
  },
  "admin-comments": {
    stops: ["#FBBF24", "#F59E0B", "#D97706"],
    glyph: (
      <>
        {/* Frosted reply bubble behind */}
        <rect x="15.8" y="15.4" width="14.4" height="10.8" rx="4.2" fill="rgba(255,255,255,0.52)" />
        {/* Primary speech bubble */}
        <path
          d="M9.8 14.4a4.2 4.2 0 0 1 4.2-4.2h10.8a4.2 4.2 0 0 1 4.2 4.2v6.6a4.2 4.2 0 0 1-4.2 4.2h-6.6l-4.5 3.6a1 1 0 0 1-1.6-.8v-2.8H14a4.2 4.2 0 0 1-4.2-4.2v-6.6Z"
          fill="#FFFFFF"
        />
        <rect x="13.8" y="14.8" width="11" height="2.2" rx="1.1" fill="#D97706" fillOpacity="0.72" />
        <rect x="13.8" y="18.6" width="7.2" height="2.2" rx="1.1" fill="#D97706" fillOpacity="0.45" />
      </>
    ),
  },
  "admin-audit": {
    stops: ["#C084FC", "#9333EA", "#6D28D9"],
    glyph: (
      <>
        <circle cx="20.4" cy="20.2" r="9.4" fill="rgba(255,255,255,0.22)" />
        <path
          d="M20.4 10.8a9.4 9.4 0 1 1-7.8 4.2"
          stroke="#FFFFFF"
          strokeWidth="2.6"
          strokeLinecap="round"
        />
        <path
          d="M11.1 10.9v4.7h4.7"
          stroke="#FFFFFF"
          strokeWidth="2.5"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        <path
          d="M20.4 15.6v4.8l3.6 2.3"
          stroke="#FFFFFF"
          strokeWidth="2.5"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </>
    ),
  },
  "user-feed": {
    stops: ["#2A80FF", "#0F62FE", "#0EA5E9"],
    glyph: (
      <>
        <path
          d="M9.6 19.2 20 10.6l10.4 8.6v9.2a2.2 2.2 0 0 1-2.2 2.2H11.8a2.2 2.2 0 0 1-2.2-2.2v-9.2Z"
          fill="#FFFFFF"
        />
        <path
          d="M7.6 19.5 20 9.2l12.4 10.3"
          stroke="rgba(255,255,255,0.88)"
          strokeWidth="2.6"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        <rect x="16.8" y="21.4" width="6.4" height="9.2" rx="2.4" fill="#0F62FE" fillOpacity="0.82" />
      </>
    ),
  },
  "user-friends": {
    stops: ["#34D399", "#0D9488", "#059669"],
    glyph: (
      <>
        <circle cx="25.2" cy="15.2" r="3.5" fill="rgba(255,255,255,0.72)" />
        <path
          d="M21.4 27.6c.4-3.3 2.6-5.2 5.6-5.2 2.4 0 4.3 1.4 4.8 4.2a1.2 1.2 0 0 1-1.2 1.4h-8c-.7 0-1.3-.1-1.2-.4Z"
          fill="rgba(255,255,255,0.68)"
        />
        <circle cx="16.2" cy="14.2" r="4.2" fill="#FFFFFF" />
        <path
          d="M8.6 27.2c.5-4.3 3.4-6.7 7.6-6.7s7.1 2.4 7.6 6.7a1.5 1.5 0 0 1-1.5 1.7H10.1a1.5 1.5 0 0 1-1.5-1.7Z"
          fill="#FFFFFF"
        />
      </>
    ),
  },
  "user-saved": {
    stops: ["#FBBF24", "#F59E0B", "#EA580C"],
    glyph: (
      <>
        {/* Frosted offset back ribbon */}
        <path
          d="M15.4 9.6h10.2a2.4 2.4 0 0 1 2.4 2.4v16.4l-7.5-4.6-7.5 4.6V12a2.4 2.4 0 0 1 2.4-2.4Z"
          fill="rgba(255,255,255,0.42)"
        />
        {/* Crisp front bookmark ribbon */}
        <path
          d="M12.4 11.4h11.6a2.4 2.4 0 0 1 2.4 2.4v16.4l-8.2-5-8.2 5V13.8a2.4 2.4 0 0 1 2.4-2.4Z"
          fill="#FFFFFF"
        />
        <path
          d="m18.2 14.8 1.1 2.3 2.5.4-1.8 1.7.4 2.5-2.2-1.2-2.2 1.2.4-2.5-1.8-1.7 2.5-.4 1.1-2.3Z"
          fill="#EA580C"
          fillOpacity="0.82"
        />
      </>
    ),
  },
  "friends-home": {
    stops: ["#3B82F6", "#0F62FE", "#2563EB"],
    glyph: (
      <>
        <path
          d="M10.2 19.4 20 11l9.8 8.4v8.8a2.2 2.2 0 0 1-2.2 2.2H12.4a2.2 2.2 0 0 1-2.2-2.2v-8.8Z"
          fill="#FFFFFF"
        />
        <circle cx="20" cy="22.4" r="3.2" fill="#0F62FE" fillOpacity="0.8" />
      </>
    ),
  },
  "friends-requests": {
    stops: ["#FB7185", "#F43F5E", "#E11D48"],
    glyph: (
      <>
        <circle cx="16.5" cy="14.4" r="4.1" fill="#FFFFFF" />
        <path
          d="M9 27.4c.5-4.2 3.3-6.6 7.5-6.6s7 2.4 7.5 6.6a1.4 1.4 0 0 1-1.4 1.6H10.4A1.4 1.4 0 0 1 9 27.4Z"
          fill="#FFFFFF"
        />
        <circle cx="27.2" cy="16.2" r="4.8" fill="rgba(255,255,255,0.28)" />
        <path
          d="M27.2 13.4v5.6M24.4 16.2h5.6"
          stroke="#FFFFFF"
          strokeWidth="2.4"
          strokeLinecap="round"
        />
      </>
    ),
  },
  "friends-suggestions": {
    stops: ["#A78BFA", "#7C3AED", "#6D28D9"],
    glyph: (
      <>
        <path
          d="m19.2 9.4 2.7 6.8 6.8 2.7-6.8 2.7-2.7 6.8-2.7-6.8-6.8-2.7 6.8-2.7 2.7-6.8Z"
          fill="#FFFFFF"
        />
        <path
          d="m28.4 23.2 1 2.4 2.4 1-2.4 1-1 2.4-1-2.4-2.4-1 2.4-1 1-2.4Z"
          fill="rgba(255,255,255,0.78)"
        />
      </>
    ),
  },
  "friends-all": {
    stops: ["#2DD4BF", "#0D9488", "#047857"],
    glyph: (
      <>
        <circle cx="25.2" cy="15.2" r="3.5" fill="rgba(255,255,255,0.72)" />
        <path
          d="M21.4 27.6c.4-3.3 2.6-5.2 5.6-5.2 2.4 0 4.3 1.4 4.8 4.2a1.2 1.2 0 0 1-1.2 1.4h-8c-.7 0-1.3-.1-1.2-.4Z"
          fill="rgba(255,255,255,0.68)"
        />
        <circle cx="16.2" cy="14.2" r="4.2" fill="#FFFFFF" />
        <path
          d="M8.6 27.2c.5-4.3 3.4-6.7 7.6-6.7s7.1 2.4 7.6 6.7a1.5 1.5 0 0 1-1.5 1.7H10.1a1.5 1.5 0 0 1-1.5-1.7Z"
          fill="#FFFFFF"
        />
      </>
    ),
  },
  "friends-following": {
    stops: ["#38BDF8", "#0EA5E9", "#0284C7"],
    glyph: (
      <>
        <path
          d="M8.6 20s4.3-7.4 11.4-7.4S31.4 20 31.4 20s-4.3 7.4-11.4 7.4S8.6 20 8.6 20Z"
          fill="#FFFFFF"
        />
        <circle cx="20" cy="20" r="4.4" fill="#0284C7" fillOpacity="0.82" />
        <circle cx="21.4" cy="18.6" r="1.4" fill="#FFFFFF" />
      </>
    ),
  },
  "friends-followers": {
    stops: ["#FBBF24", "#F59E0B", "#D97706"],
    glyph: (
      <>
        <circle cx="20" cy="14.6" r="4.2" fill="#FFFFFF" />
        <path
          d="M12.2 27.6c.5-4.2 3.5-6.6 7.8-6.6s7.3 2.4 7.8 6.6a1.4 1.4 0 0 1-1.4 1.6H13.6a1.4 1.4 0 0 1-1.4-1.6Z"
          fill="#FFFFFF"
        />
        <path
          d="M28.6 11.6a6.4 6.4 0 0 1 0 7.4M11.4 11.6a6.4 6.4 0 0 0 0 7.4"
          stroke="rgba(255,255,255,0.82)"
          strokeWidth="2.2"
          strokeLinecap="round"
        />
      </>
    ),
  },
};

export default function SidebarPrismIcon({
  name,
  size = 34,
  className = "",
}: {
  name: SidebarPrismIconName;
  size?: number;
  className?: string;
}) {
  const uid = useId();
  const { stops, glyph } = PRISM_ICONS[name];
  const baseId = `prism-bg-${name}-${uid}`;
  const sheenId = `prism-sheen-${name}-${uid}`;

  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 40 40"
      fill="none"
      aria-hidden="true"
      className={className}
    >
      <defs>
        <linearGradient id={baseId} x1="4" y1="3" x2="36" y2="37" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor={stops[0]} />
          <stop offset="55%" stopColor={stops[1]} />
          <stop offset="100%" stopColor={stops[2]} />
        </linearGradient>
        <linearGradient id={sheenId} x1="6" y1="2" x2="26" y2="24" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#FFFFFF" stopOpacity="0.52" />
          <stop offset="100%" stopColor="#FFFFFF" stopOpacity="0.04" />
        </linearGradient>
      </defs>
      {/* Rounded optical glass tile (matching BrandMark) */}
      <rect x="2" y="2" width="36" height="36" rx="12" fill={`url(#${baseId})`} />
      {/* Specular refraction plane */}
      <path
        d="M14 2H26C32.627 2 38 7.373 38 14V16.5C27.5 21 15.5 18 2 14V14C2 7.373 7.373 2 14 2Z"
        fill={`url(#${sheenId})`}
      />
      {/* Crisp inner glass rim */}
      <rect
        x="2.75"
        y="2.75"
        width="34.5"
        height="34.5"
        rx="11.25"
        stroke="rgba(255,255,255,0.48)"
        strokeWidth="1.5"
      />
      {/* Bespoke role emblem */}
      {glyph}
    </svg>
  );
}
