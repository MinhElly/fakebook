import { memo, useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { useSearchParams } from "react-router";
import axios from "axios";
import api from "@/services/apis";
import {
  adminBase,
  listAdmin,
  detailAdmin,
  changeAdmin,
  type AdminOverview,
  type AdminArea,
  type AdminRow,
  type AdminPage as PageData,
} from "@/services/adminService";
import AdminAttachment from "./AdminAttachment";
import AdminSkeleton from "./AdminSkeleton";
import OverviewCharts from "./OverviewCharts";
import {
  ADMIN_TIME_NOTE,
  formatAdminDate as formatDate,
  adminFilterDate as localDate,
  adminFilterInstant,
} from "./adminTime";

const numberFormatter = new Intl.NumberFormat("vi-VN");

const AREA_NAMES: Record<AdminArea | "overview", string> = {
  overview: "Tổng quan",
  users: "Người dùng",
  admins: "Quản trị viên",
  posts: "Bài viết",
  comments: "Bình luận",
  audit: "Nhật ký quản trị",
};

const AREA_DESCRIPTIONS: Record<AdminArea | "overview", string> = {
  overview: "Quản lý từ dữ liệu hiện tại của hệ thống.",
  users: "Quản lý từ dữ liệu hiện tại của hệ thống.",
  admins: "Danh sách quản trị viên riêng, chỉ xem.",
  posts: "Danh sách hiển thị metadata. Mở chi tiết sẽ ghi nhật ký truy cập.",
  comments: "Danh sách hiển thị metadata. Mở chi tiết sẽ ghi nhật ký truy cập.",
  audit: "Quản lý từ dữ liệu hiện tại của hệ thống.",
};

const VALUE_LABELS: Record<string, string> = {
  ACTIVE: "Hoạt động",
  SUSPENDED: "Đã khóa",
  UNLOCK_PENDING: "Đang mở khóa",
  ROLE_PENDING: "Đang đổi quyền",
  SYNCED: "Đã đồng bộ",
  PENDING: "Chờ đồng bộ",
  RETRY: "Đang thử lại",
  VISIBLE: "Hiển thị",
  HIDDEN: "Đã ẩn",
  DELETED: "Đã xóa",
  USER: "Người dùng",
  ADMIN: "Quản trị viên",
  true: "Có",
  false: "Không",
};

const BADGE_COLUMNS = new Set(["status", "sync_state", "moderation_visibility", "community_archived"]);

const BADGE_TONES: Record<string, string> = {
  ACTIVE: "active",
  VISIBLE: "active",
  SYNCED: "synced",
  SUSPENDED: "danger",
  DELETED: "danger",
  HIDDEN: "danger",
  UNLOCK_PENDING: "warn",
  ROLE_PENDING: "warn",
  PENDING: "warn",
  RETRY: "warn",
  true: "warn",
  false: "neutral",
};

const COLUMNS_BY_AREA: Record<AdminArea | "overview", readonly [string, string][]> = {
  overview: [],
  audit: [
    ["occurred_at", "Thời gian"],
    ["actor", "Người thực hiện"],
    ["target", "Đối tượng"],
    ["action", "Hành động"],
    ["reason", "Lý do"],
    ["before_state", "Trước"],
    ["after_state", "Sau"],
    ["request_id", "Mã yêu cầu"],
  ],
  users: [
    ["username", "Tài khoản"],
    ["display_name", "Tên hiển thị"],
    ["email", "Email"],
    ["last_seen_at", "Online lần cuối (GMT+7)"],
    ["status", "Trạng thái"],
    ["sync_state", "Đồng bộ tài khoản"],
  ],
  admins: [
    ["username", "Tài khoản"],
    ["display_name", "Tên hiển thị"],
    ["email", "Email"],
    ["last_seen_at", "Online lần cuối (GMT+7)"],
    ["status", "Trạng thái"],
    ["sync_state", "Đồng bộ tài khoản"],
  ],
  posts: [
    ["id", "ID nội dung"],
    ["author_id", "Tác giả"],
    ["created_at", "Ngày tạo"],
    ["status", "Trạng thái"],
    ["moderation_visibility", "Kiểm duyệt"],
    ["community_archived", "Lưu trữ Admin"],
  ],
  comments: [
    ["id", "ID nội dung"],
    ["author_id", "Tác giả"],
    ["created_at", "Ngày tạo"],
    ["status", "Trạng thái"],
    ["moderation_visibility", "Kiểm duyệt"],
    ["community_archived", "Lưu trữ Admin"],
  ],
};

const DETAIL_FIELD_LABELS: Record<string, string> = {
  content: "Nội dung",
  status: "Trạng thái",
  subject: "ID tài khoản",
  username: "Tài khoản",
  display_name: "Tên hiển thị",
  email: "Email",
  last_seen_at: "Online lần cuối (GMT+7)",
  account_kind: "Loại tài khoản",
  sync_attempts: "Số lần thử đồng bộ",
  author_id: "Tác giả",
  id: "ID",
  version: "Phiên bản",
  sync_state: "Đồng bộ tài khoản",
  moderation_visibility: "Kiểm duyệt",
  community_archived: "Lưu trữ Admin",
  created_at: "Ngày tạo",
  updated_at: "Cập nhật",
  post_id: "Bài viết",
  parent_comment_id: "Bình luận cha",
  effective_hidden: "Ẩn theo nhánh",
};

const ACTION_LABELS: Record<string, string> = {
  suspend: "Khóa",
  unlock: "Mở khóa",
  restore: "Khôi phục",
  hide: "Ẩn",
};

const METRIC_ITEMS = [
  ["users", "Người dùng", "default"],
  ["admins", "Quản trị viên", "default"],
  ["suspended", "User bị hạn chế", "danger"],
  ["pending", "Chờ đồng bộ", "warn"],
] as const;

const RANGE_OPTIONS = [7, 30] as const;

interface PendingAction {
  row: AdminRow;
  action: string;
  label: string;
  key: string;
}

function formatText(value: unknown): string {
  return value == null ? "—" : VALUE_LABELS[String(value)] || String(value);
}

function formatFailure(error: unknown): string {
  if (axios.isAxiosError(error) && error.response?.status === 409) {
    return "Dữ liệu đã thay đổi hoặc yêu cầu trước đang đồng bộ. Tải lại trước khi thao tác.";
  }
  if (axios.isAxiosError(error) && error.response?.status === 403) {
    return "Bạn không còn quyền thực hiện thao tác này. Vui lòng đăng nhập lại.";
  }
  return "Không thể tải hoặc cập nhật dữ liệu. Vui lòng thử lại.";
}

function renderCellContent(key: string, value: unknown) {
  if (key === "last_seen_at" && !value) {
    return <span className="admin-muted-cell">Chưa ghi nhận</span>;
  }
  if (key.endsWith("_at")) {
    return formatDate(value);
  }
  const label = formatText(value);
  if (BADGE_COLUMNS.has(key) && value != null) {
    const tone = BADGE_TONES[String(value)] || "neutral";
    return <span className={`admin-badge admin-badge--${tone}`}>{label}</span>;
  }
  return label;
}

const AdminMetricsStrip = memo(function AdminMetricsStrip({ overview }: { overview: AdminOverview }) {
  return (
    <dl className="admin-metrics">
      {METRIC_ITEMS.map(([key, label, tone]) => {
        const value = overview[key];
        const hasSignal = tone !== "default" && value > 0;
        return (
          <div key={key} className={hasSignal ? `admin-metric--${tone}` : undefined}>
            <dt>
              {hasSignal && <span className={`admin-metric-dot admin-metric-dot--${tone}`} aria-hidden="true" />}
              {label}
            </dt>
            <dd>{numberFormatter.format(value)}</dd>
          </div>
        );
      })}
    </dl>
  );
});

const AdminFilterBar = memo(function AdminFilterBar({
  area,
  query,
  onSubmit,
}: {
  area: AdminArea;
  query: string;
  onSubmit: (event: FormEvent<HTMLFormElement>) => void;
}) {
  const params = new URLSearchParams(query);
  return (
    <form key={`${area}:${query}`} className="admin-filters" onSubmit={onSubmit}>
      <label>
        {area === "audit" ? "Người thực hiện" : "Tìm kiếm"}
        <input
          name={area === "audit" ? "actor" : "q"}
          defaultValue={params.get(area === "audit" ? "actor" : "q") || ""}
          placeholder={area === "users" || area === "admins" ? "Tài khoản, tên, email hoặc ID" : "Nhập ID"}
        />
      </label>

      {area === "audit" ? (
        <>
          <label>
            Đối tượng
            <input name="target" defaultValue={params.get("target") || ""} />
          </label>
          <label>
            Hành động
            <input name="action" defaultValue={params.get("action") || ""} />
          </label>
          <label>
            Từ thời điểm (GMT+7)
            <input type="datetime-local" step="1" name="from" defaultValue={localDate(params.get("from"))} />
          </label>
          <label>
            Đến thời điểm (GMT+7)
            <input type="datetime-local" step="1" name="to" defaultValue={localDate(params.get("to"))} />
          </label>
        </>
      ) : (
        <label>
          Trạng thái
          <select name="status" defaultValue={params.get("status") || ""}>
            <option value="">Tất cả</option>
            <option value="ACTIVE">Hoạt động</option>
            {area === "users" || area === "admins" ? (
              <>
                <option value="SUSPENDED">Đã khóa</option>
                <option value="UNLOCK_PENDING">Đang mở khóa</option>
              </>
            ) : (
              <option value="DELETED">Đã xóa</option>
            )}
          </select>
        </label>
      )}

      {(area === "posts" || area === "comments") && (
        <>
          <label>
            Kiểm duyệt
            <select name="visibility" defaultValue={params.get("visibility") || ""}>
              <option value="">Tất cả</option>
              <option value="VISIBLE">Hiển thị</option>
              <option value="HIDDEN">Đã ẩn</option>
            </select>
          </label>
          <label>
            Lưu trữ Admin
            <select name="archived" defaultValue={params.get("archived") || ""}>
              <option value="">Tất cả</option>
              <option value="true">Có</option>
              <option value="false">Không</option>
            </select>
          </label>
        </>
      )}

      <button className="admin-primary" type="submit">
        Áp dụng
      </button>
    </form>
  );
});

const AdminDataTable = memo(function AdminDataTable({
  area,
  data,
  page,
  columns,
  onShowDetail,
  onOpenConfirm,
  onPageChange,
}: {
  area: AdminArea;
  data: PageData;
  page: number;
  columns: readonly [string, string][];
  onShowDetail: (row: AdminRow) => void;
  onOpenConfirm: (row: AdminRow, action: string, label: string) => void;
  onPageChange: (nextPage: number) => void;
}) {
  const showActions = area !== "audit" && area !== "admins";

  return (
    <section aria-label={AREA_NAMES[area]}>
      <p className="admin-count">{numberFormatter.format(data.total)} kết quả</p>

      {data.items.length === 0 ? (
        <div className="admin-empty">
          <h2>Không có kết quả phù hợp</h2>
          <p>Thử thay đổi bộ lọc hoặc tải lại để lấy dữ liệu mới nhất.</p>
        </div>
      ) : (
        <div className="admin-table-wrap">
          <table>
            <thead>
              <tr>
                {columns.map(([key, label]) => (
                  <th key={key} scope="col">
                    {label}
                  </th>
                ))}
                {showActions && <th scope="col">Thao tác</th>}
              </tr>
            </thead>
            <tbody>
              {data.items.map((row) => {
                const id = String(row.id || row.subject || row.event_id);
                const action =
                  area === "users"
                    ? row.status === "ACTIVE"
                      ? "suspend"
                      : "unlock"
                    : row.moderation_visibility === "HIDDEN"
                      ? "restore"
                      : "hide";
                const label = ACTION_LABELS[action];
                const isDestructive = action === "suspend" || action === "hide";
                const actionDisabled =
                  area === "users"
                    ? row.sync_state !== "SYNCED"
                    : action === "restore" && (row.community_archived === true || row.status !== "ACTIVE");

                return (
                  <tr key={id}>
                    {columns.map(([key]) => (
                      <td
                        key={key}
                        className={
                          key.includes("id") || key === "subject" || key === "actor" || key === "target"
                            ? "admin-id"
                            : key.endsWith("_at")
                              ? "admin-date"
                              : undefined
                        }
                      >
                        {renderCellContent(key, row[key])}
                      </td>
                    ))}
                    {showActions && (
                      <td>
                        <div className="admin-row-actions">
                          <button type="button" className="admin-btn-soft" onClick={() => onShowDetail(row)}>
                            Chi tiết
                          </button>
                          <button
                            type="button"
                            className={isDestructive ? "admin-btn-danger" : "admin-btn-secondary"}
                            disabled={actionDisabled}
                            onClick={() => onOpenConfirm(row, action, label)}
                          >
                            {label}
                          </button>
                        </div>
                      </td>
                    )}
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      <nav className="admin-pagination" aria-label="Phân trang">
        <button
          type="button"
          className="admin-btn-secondary"
          disabled={page === 0}
          onClick={() => onPageChange(page - 1)}
        >
          Trước
        </button>
        <span className="admin-page-indicator">Trang {page + 1}</span>
        <button
          type="button"
          className="admin-btn-secondary"
          disabled={(page + 1) * data.size >= data.total}
          onClick={() => onPageChange(page + 1)}
        >
          Sau
        </button>
      </nav>
    </section>
  );
});

const AdminDetailDialog = memo(function AdminDetailDialog({
  dialogRef,
  area,
  detailTarget,
  detailLoading,
  detailError,
  detail,
  onClose,
  onRetry,
}: {
  dialogRef: React.RefObject<HTMLDialogElement | null>;
  area: AdminArea | "overview";
  detailTarget: AdminRow | null;
  detailLoading: boolean;
  detailError: string;
  detail: AdminRow | null;
  onClose: () => void;
  onRetry: (row: AdminRow) => void;
}) {
  return (
    <dialog
      ref={dialogRef}
      className="admin-dialog admin-detail-dialog"
      aria-labelledby="admin-detail-title"
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
      onClick={(event) => {
        if (event.target !== event.currentTarget) return;
        const rect = event.currentTarget.getBoundingClientRect();
        if (
          event.clientX < rect.left ||
          event.clientX > rect.right ||
          event.clientY < rect.top ||
          event.clientY > rect.bottom
        ) {
          onClose();
        }
      }}
    >
      <div className="admin-detail-heading">
        <div>
          <h2 id="admin-detail-title">
            {area === "users"
              ? "Chi tiết người dùng"
              : area === "posts"
                ? "Chi tiết bài viết"
                : "Chi tiết bình luận"}
          </h2>
          <p>
            {detailLoading
              ? "Đang ghi nhật ký truy cập và tải dữ liệu…"
              : detail
                ? "Lượt xem chi tiết đã được ghi nhật ký."
                : "Chưa tải được dữ liệu chi tiết."}
          </p>
        </div>
        <button type="button" className="admin-btn-secondary" onClick={onClose} autoFocus aria-label="Đóng chi tiết">
          Đóng
        </button>
      </div>

      {detailLoading ? (
        <AdminSkeleton kind="detail" />
      ) : detailError ? (
        <div className="admin-error" role="alert">
          <span>{detailError}</span>
          <button type="button" className="admin-btn-secondary" onClick={() => detailTarget && onRetry(detailTarget)}>
            Thử lại
          </button>
        </div>
      ) : (
        detail && (
          <div className="admin-detail">
            <dl>
              {Object.entries(detail)
                .filter(([key]) => key !== "media_ids")
                .map(([key, value]) => (
                  <div key={key}>
                    <dt>{DETAIL_FIELD_LABELS[key] || key}</dt>
                    <dd className={key.includes("id") || key === "subject" ? "admin-id" : undefined}>
                      {renderCellContent(key, value)}
                    </dd>
                  </div>
                ))}
            </dl>
            {Array.isArray(detail.media_ids) &&
              detail.media_ids.map((id, index) => <AdminAttachment key={String(id)} id={String(id)} index={index} />)}
          </div>
        )
      )}
    </dialog>
  );
});

const AdminConfirmDialog = memo(function AdminConfirmDialog({
  dialogRef,
  area,
  pending,
  saving,
  error,
  onClose,
  onSubmit,
}: {
  dialogRef: React.RefObject<HTMLDialogElement | null>;
  area: AdminArea | "overview";
  pending: PendingAction | null;
  saving: boolean;
  error: string;
  onClose: () => void;
  onSubmit: (reason: string) => void;
}) {
  const [reason, setReason] = useState("");

  useEffect(() => {
    setReason("");
  }, [pending]);

  const isDestructive = pending?.action === "suspend" || pending?.action === "hide";

  function handleFormSubmit(event: FormEvent) {
    event.preventDefault();
    if (!pending || saving || !reason.trim()) return;
    onSubmit(reason.trim());
  }

  return (
    <dialog
      ref={dialogRef}
      className="admin-dialog"
      onCancel={(event) => {
        if (saving) event.preventDefault();
        else onClose();
      }}
      aria-labelledby="admin-confirm-title"
    >
      <form onSubmit={handleFormSubmit}>
        <h2 id="admin-confirm-title">
          {pending?.label} {area === "users" ? "tài khoản" : "nội dung"}
        </h2>
        <p>Thao tác sẽ được ghi nhật ký cùng tài khoản của bạn.</p>
        <label>
          Lý do
          <textarea
            required
            maxLength={1000}
            value={reason}
            onChange={(event) => setReason(event.target.value)}
            placeholder="Nhập lý do kiểm duyệt để lưu vào nhật ký..."
            autoFocus
            disabled={saving}
          />
        </label>
        {error && (
          <p className="admin-error" role="alert">
            {error}
          </p>
        )}
        <div className="admin-dialog-actions">
          <button type="button" className="admin-btn-secondary" onClick={onClose} disabled={saving}>
            Hủy
          </button>
          <button
            className={isDestructive ? "admin-primary admin-primary--danger" : "admin-primary"}
            type="submit"
            disabled={saving || !reason.trim()}
          >
            {saving ? "Đang lưu…" : `Xác nhận ${pending?.label.toLowerCase() || ""}`}
          </button>
        </div>
      </form>
    </dialog>
  );
});

export default function AdminPage({ area }: { area: AdminArea | "overview" }) {
  const [params, setParams] = useSearchParams();
  const [data, setData] = useState<PageData | null>(null);
  const [overview, setOverview] = useState<AdminOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [revision, setRevision] = useState(0);
  const [detail, setDetail] = useState<AdminRow | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailTarget, setDetailTarget] = useState<AdminRow | null>(null);
  const [detailError, setDetailError] = useState("");
  const [pending, setPending] = useState<PendingAction | null>(null);
  const [saving, setSaving] = useState(false);

  const dialog = useRef<HTMLDialogElement>(null);
  const detailDialog = useRef<HTMLDialogElement>(null);
  const detailRequest = useRef<AbortController | null>(null);

  const query = params.toString();
  const page = Math.max(0, Number(params.get("page")) || 0);
  const selectedDays = params.get("days") === "30" ? 30 : 7;
  const columns = COLUMNS_BY_AREA[area];

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError("");
    setData(null);
    setOverview(null);
    setDetail(null);
    detailRequest.current?.abort();
    setDetailLoading(false);
    setDetailTarget(null);
    setDetailError("");
    detailDialog.current?.close();

    const request =
      area === "overview"
        ? api
            .get(adminBase("overview"), {
              signal: controller.signal,
              params: { days: new URLSearchParams(query).get("days") === "30" ? 30 : 7 },
            })
            .then((response) => {
              if (!controller.signal.aborted) setOverview(response.data);
            })
        : listAdmin(area, new URLSearchParams(query), controller.signal).then(setData);

    void request
      .catch((cause) => {
        if (!controller.signal.aborted) setError(formatFailure(cause));
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });

    return () => {
      controller.abort();
      detailRequest.current?.abort();
    };
  }, [area, query, revision]);

  useEffect(() => {
    if (pending) dialog.current?.showModal();
  }, [pending]);

  useEffect(() => {
    if (detailTarget && !detailDialog.current?.open) detailDialog.current?.showModal();
  }, [detailTarget]);

  useEffect(() => {
    if (!detailTarget && !pending) return;
    const previous = document.documentElement.style.overflow;
    document.documentElement.style.overflow = "hidden";
    return () => {
      document.documentElement.style.overflow = previous;
    };
  }, [detailTarget, pending]);

  const handleFilter = useCallback(
    (event: FormEvent<HTMLFormElement>) => {
      event.preventDefault();
      const next = new URLSearchParams();
      new FormData(event.currentTarget).forEach((value, key) => {
        const trimmed = String(value).trim();
        if (trimmed) {
          next.set(key, key === "from" || key === "to" ? adminFilterInstant(trimmed) : trimmed);
        }
      });
      setParams(next);
    },
    [setParams],
  );

  const showDetail = useCallback(
    async (row: AdminRow) => {
      if (area === "overview" || area === "audit" || area === "admins") return;
      detailRequest.current?.abort();
      const controller = new AbortController();
      detailRequest.current = controller;
      setDetailTarget(row);
      setDetailLoading(true);
      setDetail(null);
      setDetailError("");
      try {
        const result = await detailAdmin(area, String(row.id || row.subject), controller.signal);
        if (!controller.signal.aborted) setDetail(result);
      } catch (cause) {
        if (!controller.signal.aborted) setDetailError(formatFailure(cause));
      } finally {
        if (!controller.signal.aborted) setDetailLoading(false);
      }
    },
    [area],
  );

  const closeDetail = useCallback(() => {
    detailRequest.current?.abort();
    detailDialog.current?.close();
    setDetailTarget(null);
    setDetail(null);
    setDetailLoading(false);
    setDetailError("");
  }, []);

  const closeDialog = useCallback(() => {
    dialog.current?.close();
    setPending(null);
  }, []);

  const openConfirm = useCallback((row: AdminRow, action: string, label: string) => {
    setError("");
    setPending({ row, action, label, key: crypto.randomUUID() });
  }, []);

  const handleConfirmSubmit = useCallback(
    async (trimmedReason: string) => {
      if (!pending || saving || !trimmedReason || area === "overview") return;
      setSaving(true);
      setError("");
      try {
        await changeAdmin(
          area,
          String(pending.row.id || pending.row.subject),
          pending.action,
          trimmedReason,
          Number(pending.row.version),
          pending.key,
        );
        closeDialog();
        setNotice("Đã ghi nhận thao tác. Các thay đổi tài khoản được đồng bộ với dịch vụ đăng nhập.");
        setRevision((value) => value + 1);
      } catch (cause) {
        setError(formatFailure(cause));
      } finally {
        setSaving(false);
      }
    },
    [pending, saving, area, closeDialog],
  );

  const handlePageChange = useCallback(
    (nextPage: number) => {
      setParams((prev) => {
        const next = new URLSearchParams(prev);
        next.set("page", String(nextPage));
        return next;
      });
    },
    [setParams],
  );

  const handleRangeChange = useCallback(
    (days: 7 | 30) => {
      setParams((prev) => {
        const next = new URLSearchParams(prev);
        next.set("days", String(days));
        return next;
      });
    },
    [setParams],
  );

  const handleReload = useCallback(() => {
    setRevision((value) => value + 1);
  }, []);

  return (
    <>
      <div className="admin-page-heading">
        <div>
          <h1>{AREA_NAMES[area]}</h1>
          <p>{AREA_DESCRIPTIONS[area]}</p>
        </div>
        <button type="button" className="admin-btn-secondary admin-reload-btn" onClick={handleReload} disabled={loading}>
          <svg className="admin-btn-icon" fill="none" stroke="currentColor" strokeWidth={2} viewBox="0 0 24 24" aria-hidden="true">
            <path strokeLinecap="round" strokeLinejoin="round" d="M16.023 9.348h4.992V4.356m-1.158 10.67A8.25 8.25 0 1 1 18.8 6.45l2.215 2.898" />
          </svg>
          <span>Tải lại</span>
        </button>
      </div>

      <div className="admin-meta-bar">
        <p className="admin-time-note">{ADMIN_TIME_NOTE}</p>
        {area === "overview" && (
          <div className="admin-range" role="group" aria-label="Khoảng thời gian hoạt động quản trị">
            <span>Hoạt động trong</span>
            <div className="admin-range-pills glass-pill-rail">
              {RANGE_OPTIONS.map((days) => (
                <button
                  key={days}
                  type="button"
                  aria-pressed={selectedDays === days}
                  disabled={loading}
                  onClick={() => handleRangeChange(days)}
                >
                  {days} ngày
                </button>
              ))}
            </div>
          </div>
        )}
      </div>

      {notice && (
        <p className="admin-success" role="status">
          {notice}
        </p>
      )}
      {overview?.directory_ready === 0 && (
        <p className="admin-error" role="status">
          Danh mục tài khoản chưa đồng bộ đầy đủ. Ứng dụng cộng đồng đang tạm khóa cho đến khi hoàn tất backfill.
        </p>
      )}
      {error && (
        <div className="admin-error" role="alert">
          <span>{error}</span>
          <button type="button" className="admin-btn-secondary" onClick={handleReload}>
            Thử lại
          </button>
        </div>
      )}

      {area !== "overview" && <AdminFilterBar area={area} query={query} onSubmit={handleFilter} />}

      {loading ? (
        <AdminSkeleton
          kind={area === "overview" ? "overview" : "table"}
          columns={columns.length + (area === "audit" || area === "admins" ? 0 : 1)}
        />
      ) : area === "overview" && overview ? (
        <>
          <AdminMetricsStrip overview={overview} />
          <OverviewCharts data={overview} />
        </>
      ) : (
        data &&
        area !== "overview" && (
          <AdminDataTable
            area={area}
            data={data}
            page={page}
            columns={columns}
            onShowDetail={showDetail}
            onOpenConfirm={openConfirm}
            onPageChange={handlePageChange}
          />
        )
      )}

      <AdminDetailDialog
        dialogRef={detailDialog}
        area={area}
        detailTarget={detailTarget}
        detailLoading={detailLoading}
        detailError={detailError}
        detail={detail}
        onClose={closeDetail}
        onRetry={showDetail}
      />

      <AdminConfirmDialog
        dialogRef={dialog}
        area={area}
        pending={pending}
        saving={saving}
        error={error}
        onClose={closeDialog}
        onSubmit={handleConfirmSubmit}
      />
    </>
  );
}
