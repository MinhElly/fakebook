import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";

export interface SlidingIndicatorStyle {
  transform: string;
  width?: string;
  height?: string;
  opacity: number;
  transition: string;
}

const LIQUID_TRANSITION_X =
  "transform 300ms cubic-bezier(0.34, 1.24, 0.64, 1), opacity 160ms ease";
const LIQUID_TRANSITION_Y =
  "transform 300ms cubic-bezier(0.34, 1.2, 0.64, 1), opacity 160ms ease";

function prefersReducedMotion(): boolean {
  return (
    typeof window !== "undefined" &&
    typeof window.matchMedia === "function" &&
    window.matchMedia("(prefers-reduced-motion: reduce)").matches
  );
}

/**
 * Tracks the active item inside a horizontal or vertical nav rail and produces
 * GPU-composited transform styles for a smooth sliding Liquid Glass pill.
 * First measurement snaps without animating; subsequent changes glide smoothly.
 */
export function useSlidingIndicator(
  activeIndex: number,
  orientation: "horizontal" | "vertical" = "horizontal"
) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const itemRefs = useRef<(HTMLElement | null)[]>([]);
  const hasMeasuredRef = useRef(false);

  const [state, setState] = useState<{
    offset: number;
    size: number;
    visible: boolean;
    animate: boolean;
  }>({
    offset: 0,
    size: 0,
    visible: false,
    animate: false,
  });

  const setItemRef = useCallback((index: number) => {
    return (el: HTMLElement | null) => {
      itemRefs.current[index] = el;
    };
  }, []);

  const measure = useCallback(
    (allowAnimate: boolean) => {
      if (activeIndex < 0) {
        setState((prev) => (prev.visible ? { ...prev, visible: false, animate: allowAnimate } : prev));
        return;
      }

      const activeEl = itemRefs.current[activeIndex];
      if (!activeEl) return;

      const offset = orientation === "horizontal" ? activeEl.offsetLeft : activeEl.offsetTop;
      const size = orientation === "horizontal" ? activeEl.offsetWidth : activeEl.offsetHeight;
      if (size === 0) return;

      const shouldAnimate = allowAnimate && hasMeasuredRef.current && !prefersReducedMotion();
      hasMeasuredRef.current = true;

      setState((prev) => {
        if (
          prev.offset === offset &&
          prev.size === size &&
          prev.visible &&
          prev.animate === shouldAnimate
        ) {
          return prev;
        }
        return { offset, size, visible: true, animate: shouldAnimate };
      });
    },
    [activeIndex, orientation]
  );

  useLayoutEffect(() => {
    measure(true);
  }, [measure]);

  useEffect(() => {
    const container = containerRef.current;
    if (!container || typeof ResizeObserver === "undefined") return;

    const ro = new ResizeObserver(() => {
      // Snap cleanly on viewport resize so the pill stays aligned without rubber-banding
      measure(false);
    });
    ro.observe(container);
    return () => ro.disconnect();
  }, [measure]);

  const reducedMotion = prefersReducedMotion();
  const indicatorStyle: SlidingIndicatorStyle =
    orientation === "horizontal"
      ? {
          transform: `translate3d(${state.offset}px, 0, 0)`,
          width: `${state.size}px`,
          opacity: state.visible ? 1 : 0,
          transition: reducedMotion
            ? "none"
            : state.animate
              ? LIQUID_TRANSITION_X
              : "opacity 160ms ease",
        }
      : {
          transform: `translate3d(0, ${state.offset}px, 0)`,
          height: `${state.size}px`,
          opacity: state.visible ? 1 : 0,
          transition: reducedMotion
            ? "none"
            : state.animate
              ? LIQUID_TRANSITION_Y
              : "opacity 160ms ease",
        };

  return { containerRef, setItemRef, indicatorStyle, visible: state.visible };
}
