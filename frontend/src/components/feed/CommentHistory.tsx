import { useEffect, useRef, useState } from "react"
import {
  getCommentHistory,
  type CommentRevision,
} from "@/services/commentService"
import { HistorySkeleton } from "@/components/ui/Skeleton"
import LoadError from "@/components/ui/LoadError"
import IconButton, { CloseIcon } from "@/components/ui/IconButton"

export default function CommentHistory({
  id,
  onClose,
}: {
  id: string
  onClose: () => void
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  const generation = useRef(0)
  const pending = useRef(false)
  const [rows, setRows] = useState<CommentRevision[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(false)
  const [more, setMore] = useState(false)

  async function load(before?: number) {
    if (pending.current) return
    pending.current = true
    const request = generation.current
    setLoading(true)
    setError(false)

    try {
      const data = await getCommentHistory(id, before)
      if (request !== generation.current) return
      setRows((prev) => (before === undefined ? data : [...prev, ...data]))
      setMore(data.length === 20)
    } catch {
      if (request === generation.current) setError(true)
    } finally {
      if (request === generation.current) {
        pending.current = false
        setLoading(false)
      }
    }
  }

  useEffect(() => {
    dialog.current?.showModal()
    generation.current++
    pending.current = false
    setRows([])
    setMore(false)
    void load()
    return () => {
      generation.current++
      pending.current = false
    }
  }, [id])

  return (
    <dialog
      ref={dialog}
      onCancel={onClose}
      onClose={onClose}
      aria-labelledby="comment-history-title"
      className="m-auto max-h-[85dvh] w-[min(560px,95vw)] overflow-hidden glass-modal rounded-3xl p-0 text-[#0F172A] backdrop:bg-slate-900/35 backdrop:backdrop-blur-xs open:flex open:flex-col animate-glass-modal"
    >
      <header className="flex shrink-0 items-center justify-between gap-3 border-b glass-divider px-5 py-4">
        <h2 id="comment-history-title" className="text-lg font-bold tracking-[-0.02em]">
          Lịch sử chỉnh sửa bình luận
        </h2>
        <IconButton
          autoFocus
          size="sm"
          variant="orb"
          onClick={onClose}
          aria-label="Đóng lịch sử"
        >
          <CloseIcon className="w-4 h-4" />
        </IconButton>
      </header>
      <div className="min-h-0 overflow-y-auto overscroll-contain custom-scrollbar px-5 pb-5">
        <div aria-busy={loading}>
          {rows.map((row) => (
            <article
              key={row.revision}
              className="mt-3 border-t glass-divider py-3 first:border-t-0"
            >
              <p className="text-xs font-medium text-[#526075]">
                {row.revision === 0
                  ? "Bản gốc được ghi nhận"
                  : `Lần chỉnh sửa ${row.revision}`}{" "}
                ·{" "}
                {row.editedAt
                  ? new Date(row.editedAt).toLocaleString("vi-VN")
                  : "Không xác định thời gian"}
              </p>
              <p className="mt-2 whitespace-pre-wrap break-words text-sm text-[#0F172A]">
                {row.content}
              </p>
            </article>
          ))}
        </div>
        {loading && <HistorySkeleton />}
        {error && (
          <LoadError
            message="Không tải được lịch sử bình luận."
            onRetry={() => void load(rows.at(-1)?.revision)}
          />
        )}
        {!loading && !error && rows.length === 0 && (
          <p className="py-5 text-sm text-[#526075]">
            Bình luận chưa có lịch sử chỉnh sửa được ghi nhận.
          </p>
        )}
        {more && !loading && !error && (
          <button
            type="button"
            onClick={() => void load(rows.at(-1)?.revision)}
            className="mt-2 min-h-9 px-3.5 py-1.5 rounded-xl glass-btn-soft text-sm font-semibold"
          >
            Xem thêm
          </button>
        )}
      </div>
    </dialog>
  )
}
