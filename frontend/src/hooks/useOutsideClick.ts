import { useEffect, useRef, type RefObject } from "react";

export function useOutsideClick(ref: RefObject<HTMLElement | null>, cb: () => void, enabled = true) {
  const cbRef = useRef(cb);
  cbRef.current = cb;

  useEffect(() => {
    if (!enabled) return;
    function handler(e: MouseEvent) {
      if (ref.current && !ref.current.contains(e.target as Node)) cbRef.current();
    }
    document.addEventListener("mousedown", handler);
    return () => document.removeEventListener("mousedown", handler);
  }, [ref, enabled]);
}
