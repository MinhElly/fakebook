export default function LoadError({
  message = "Không tải được dữ liệu.",
  onRetry,
}: {
  message?: string
  onRetry: () => void
}) {
  return (
    <p
      role="alert"
      className="my-3 rounded-2xl glass-card border-red-200/80 bg-red-50/75 px-4 py-3 text-sm text-[#B42318] flex items-center justify-between gap-3"
    >
      <span>{message}</span>
      <button
        type="button"
        onClick={onRetry}
        className="shrink-0 font-semibold text-[#0F62FE] underline hover:no-underline focus-visible:outline-2 focus-visible:outline-[#0F62FE] rounded"
      >
        Thử lại
      </button>
    </p>
  )
}
