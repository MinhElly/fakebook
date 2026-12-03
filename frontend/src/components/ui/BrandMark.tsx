import { useId } from "react";

interface BrandMarkProps {
  size?: number;
  className?: string;
}

/**
 * Fakebook Prism Glass Emblem: two overlapping refracted glass panes forming a geometric "F".
 * Distinct brand mark for Fakebook (not a Facebook/Meta clone).
 */
export default function BrandMark({ size = 38, className = "" }: BrandMarkProps) {
  const uid = useId();
  const baseId = `fb-prism-base-${uid}`;
  const sheenId = `fb-prism-sheen-${uid}`;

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
          <stop offset="0%" stopColor="#2A80FF" />
          <stop offset="55%" stopColor="#0F62FE" />
          <stop offset="100%" stopColor="#0D9488" />
        </linearGradient>
        <linearGradient id={sheenId} x1="6" y1="2" x2="26" y2="24" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#FFFFFF" stopOpacity="0.52" />
          <stop offset="100%" stopColor="#FFFFFF" stopOpacity="0.04" />
        </linearGradient>
      </defs>
      {/* Rounded optical glass tile */}
      <rect x="2" y="2" width="36" height="36" rx="12" fill={`url(#${baseId})`} />
      {/* Specular refraction plane */}
      <path d="M14 2H26C32.627 2 38 7.373 38 14V16.5C27.5 21 15.5 18 2 14V14C2 7.373 7.373 2 14 2Z" fill={`url(#${sheenId})`} />
      {/* Crisp inner glass rim */}
      <rect x="2.75" y="2.75" width="34.5" height="34.5" rx="11.25" stroke="rgba(255,255,255,0.48)" strokeWidth="1.5" />
      {/* Layered geometric F prism bars */}
      <rect x="13" y="11" width="15" height="4.4" rx="2.2" fill="#FFFFFF" />
      <rect x="13" y="18.2" width="11.2" height="4.2" rx="2.1" fill="rgba(255,255,255,0.88)" />
      <rect x="13" y="11" width="4.5" height="18" rx="2.25" fill="#FFFFFF" />
    </svg>
  );
}
