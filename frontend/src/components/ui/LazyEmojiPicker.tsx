import { lazy, Suspense, type ComponentProps } from "react";

const EmojiPickerModule = lazy(() => import("emoji-picker-react"));

type EmojiPickerProps = ComponentProps<typeof EmojiPickerModule>;

export default function LazyEmojiPicker(props: EmojiPickerProps) {
  const width = typeof props.width === "number" ? props.width : 300;
  const height = typeof props.height === "number" ? props.height : 320;
  return (
    <Suspense
      fallback={
        <div
          role="status"
          aria-label="Đang tải bảng biểu tượng cảm xúc"
          className="flex items-center justify-center bg-white/90 text-xs text-[#526075]"
          style={{ width, height }}
        >
          Đang tải...
        </div>
      }
    >
      <EmojiPickerModule {...props} />
    </Suspense>
  );
}
