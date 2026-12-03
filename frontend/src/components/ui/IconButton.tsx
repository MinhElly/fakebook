import type { ButtonHTMLAttributes, ReactNode } from "react";

export type IconButtonSize = "xs" | "sm" | "md";
export type IconButtonVariant = "orb" | "ghost" | "dark" | "subtle";

export interface IconButtonProps
  extends Omit<ButtonHTMLAttributes<HTMLButtonElement>, "aria-label" | "children"> {
  "aria-label": string;
  children: ReactNode;
  size?: IconButtonSize;
  variant?: IconButtonVariant;
  active?: boolean;
  loading?: boolean;
  expandHitTarget?: boolean;
}

const SIZE_CLASSES: Record<IconButtonSize, string> = {
  xs: "w-8 h-8",
  sm: "w-9 h-9",
  md: "w-10 h-10",
};

const VARIANT_CLASSES: Record<IconButtonVariant, string> = {
  orb: "glass-icon-orb",
  ghost:
    "text-[#526075] hover:text-[#0F172A] hover:bg-slate-900/[0.07] transition-[background-color,color,transform] duration-150 active:scale-[0.93]",
  dark: "glass-icon-dark",
  subtle:
    "bg-white/92 text-[#0F172A] border border-slate-900/12 shadow-xs hover:bg-white transition-[background-color,color,transform] duration-150 active:scale-[0.93]",
};

export function CloseIcon({ className = "w-4 h-4" }: { className?: string }) {
  return (
    <svg
      className={className}
      fill="none"
      stroke="currentColor"
      strokeWidth={2.2}
      viewBox="0 0 24 24"
      aria-hidden="true"
    >
      <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
    </svg>
  );
}

export default function IconButton({
  "aria-label": ariaLabel,
  title,
  children,
  size = "sm",
  variant = "orb",
  active = false,
  loading = false,
  expandHitTarget,
  disabled,
  type = "button",
  className = "",
  ...props
}: IconButtonProps) {
  const shouldExpand = expandHitTarget ?? size !== "md";
  const isDisabled = Boolean(disabled || loading);

  const activeClass = active
    ? variant === "orb"
      ? "glass-icon-orb-active"
      : "bg-[#0F62FE]/12 text-[#0F62FE]"
    : "";

  return (
    <button
      type={type}
      aria-label={ariaLabel}
      title={title ?? ariaLabel}
      disabled={isDisabled}
      aria-busy={loading || undefined}
      className={[
        "inline-flex items-center justify-center rounded-full shrink-0 select-none",
        "disabled:opacity-50",
        SIZE_CLASSES[size],
        VARIANT_CLASSES[variant],
        activeClass,
        shouldExpand ? "hit-target-expand" : "",
        className,
      ]
        .filter(Boolean)
        .join(" ")}
      {...props}
    >
      {loading ? (
        <span
          className="w-4 h-4 rounded-full border-2 border-current border-t-transparent animate-spin"
          aria-hidden="true"
        />
      ) : (
        children
      )}
    </button>
  );
}
