import { useState } from "react";

const FACEBOOK_EMOJI_CDN =
  "https://cdn.jsdelivr.net/npm/emoji-datasource-facebook/img/facebook/64/";

interface FacebookEmojiProps {
  unified: string;
  size?: number;
  className?: string;
}

function unifiedToNative(unified: string): string {
  try {
    return String.fromCodePoint(
      ...unified
        .split("-")
        .map((hex) => Number.parseInt(hex, 16))
        .filter((cp) => Number.isFinite(cp)),
    );
  } catch {
    return "";
  }
}

export default function FacebookEmoji({
  unified,
  size = 20,
  className = "",
}: FacebookEmojiProps) {
  const [failed, setFailed] = useState(false);

  if (!unified) return null;

  if (failed) {
    return (
      <span
        aria-hidden="true"
        className={`inline-flex items-center justify-center leading-none select-none ${className}`}
        style={{ width: size, height: size, fontSize: size }}
      >
        {unifiedToNative(unified)}
      </span>
    );
  }

  return (
    <img
      src={`${FACEBOOK_EMOJI_CDN}${unified.toLowerCase()}.png`}
      alt=""
      width={size}
      height={size}
      loading="lazy"
      decoding="async"
      onError={() => setFailed(true)}
      className={`inline-block select-none ${className}`}
      style={{ width: size, height: size, fontSize: size }}
    />
  );
}
