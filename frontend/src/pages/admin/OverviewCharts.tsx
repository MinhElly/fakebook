import { memo, useId, useMemo, useState } from "react";
import type { AdminOverview } from "@/services/adminService";

const numberFormatter = new Intl.NumberFormat("vi-VN");
const formatNumber = (value: number) => numberFormatter.format(value);
const percent = (value: number, total: number) => (total ? Math.round((value / total) * 100) : 0);

const dayLabelCache = new Map<string, string>();
function dayLabel(date: string): string {
  const cached = dayLabelCache.get(date);
  if (cached !== undefined) return cached;
  const formatted = date.split("-").reverse().join("/");
  if (dayLabelCache.size > 256) dayLabelCache.clear();
  dayLabelCache.set(date, formatted);
  return formatted;
}

const COLORS = {
  active: "#0F62FE",
  suspended: "#E11D48",
  processing: "#D97706",
  synced: "#0D9488",
  pending: "#0F62FE",
  retry: "#D97706",
} as const;

const AXIS_TICKS = [4, 3, 2, 1, 0] as const;
const GRID_TICKS = [0, 1, 2, 3, 4] as const;

interface FormattedActivityDay {
  date: string;
  label: string;
  shortLabel: string;
  views: number;
  changes: number;
  total: number;
  viewsText: string;
  changesText: string;
  totalText: string;
  ariaLabel: string;
  tooltipText: string;
  viewsPct: string;
  changesPct: string;
  showTick: boolean;
}

const UserStatusPanel = memo(function UserStatusPanel({
  usersCount,
  userStates,
}: {
  usersCount: number;
  userStates: AdminOverview["user_states"];
}) {
  const headingId = useId();
  const segments = useMemo(() => {
    const items = [
      { label: "Hoạt động", value: userStates.active, color: COLORS.active },
      { label: "Đã khóa", value: userStates.suspended, color: COLORS.suspended },
      { label: "Đang xử lý", value: userStates.processing, color: COLORS.processing },
    ];
    let offset = 0;
    return items.map((item) => {
      const portion = usersCount ? (item.value / usersCount) * 100 : 0;
      const start = offset;
      offset += portion;
      return { ...item, portion, start };
    });
  }, [usersCount, userStates.active, userStates.suspended, userStates.processing]);

  const ariaLabel = useMemo(
    () =>
      `Trạng thái ${formatNumber(usersCount)} người dùng: ${segments
        .map((item) => `${item.label} ${formatNumber(item.value)}`)
        .join(", ")}`,
    [usersCount, segments],
  );

  return (
    <section className="admin-chart-panel" aria-labelledby={headingId}>
      <h2 id={headingId}>Trạng thái người dùng</h2>
      <p className="admin-chart-caption">Cơ cấu tài khoản User hiện tại, không gồm Admin.</p>
      <div className="admin-user-chart">
        <svg viewBox="0 0 200 200" role="img" aria-label={ariaLabel}>
          <circle cx="100" cy="100" r="76" fill="none" stroke="rgba(15, 23, 42, 0.08)" strokeWidth="22" />
          {segments.map(
            (item) =>
              item.portion > 0 && (
                <circle
                  key={item.label}
                  cx="100"
                  cy="100"
                  r="76"
                  fill="none"
                  stroke={item.color}
                  strokeWidth="22"
                  pathLength="100"
                  strokeDasharray={`${item.portion} ${100 - item.portion}`}
                  strokeDashoffset={-item.start}
                  transform="rotate(-90 100 100)"
                />
              ),
          )}
          <text x="100" y="96" textAnchor="middle" className="admin-donut-total">
            {formatNumber(usersCount)}
          </text>
          <text x="100" y="119" textAnchor="middle" className="admin-donut-label">
            người dùng
          </text>
        </svg>
        <ul className="admin-chart-legend">
          {segments.map((item) => (
            <li key={item.label}>
              <span className="admin-chart-swatch" style={{ background: item.color }} />
              <span>{item.label}</span>
              <strong>
                {formatNumber(item.value)} <small>({percent(item.value, usersCount)}%)</small>
              </strong>
            </li>
          ))}
        </ul>
      </div>
      {!usersCount && <p className="admin-chart-caption admin-chart-zero">Chưa có tài khoản người dùng.</p>}
    </section>
  );
});

const SyncStatusPanel = memo(function SyncStatusPanel({
  syncStates,
}: {
  syncStates: AdminOverview["sync_states"];
}) {
  const headingId = useId();
  const synchronization = useMemo(
    () => [
      { label: "Đã đồng bộ", value: syncStates.synced, color: COLORS.synced },
      { label: "Chờ đồng bộ", value: syncStates.pending, color: COLORS.pending },
      { label: "Đang thử lại", value: syncStates.retry, color: COLORS.retry },
    ],
    [syncStates.synced, syncStates.pending, syncStates.retry],
  );
  const totalSync = syncStates.synced + syncStates.pending + syncStates.retry;

  return (
    <section className="admin-chart-panel" aria-labelledby={headingId}>
      <h2 id={headingId}>Đồng bộ tài khoản</h2>
      <p className="admin-chart-caption">Trạng thái của {formatNumber(totalSync)} tài khoản Admin và User.</p>
      <div className="admin-sync-summary">
        <strong>{percent(syncStates.synced, totalSync)}%</strong>
        <span>tài khoản đã đồng bộ</span>
      </div>
      <div
        className="admin-sync-track"
        role="img"
        aria-label={synchronization.map((item) => `${item.label}: ${formatNumber(item.value)}`).join(", ")}
      >
        {synchronization.map((item) => (
          <span
            key={item.label}
            style={{ width: `${totalSync ? (item.value / totalSync) * 100 : 0}%`, background: item.color }}
          />
        ))}
      </div>
      <ul className="admin-chart-legend admin-sync-legend">
        {synchronization.map((item) => (
          <li key={item.label}>
            <span className="admin-chart-swatch" style={{ background: item.color }} />
            <span>{item.label}</span>
            <strong>
              {formatNumber(item.value)} <small>({percent(item.value, totalSync)}%)</small>
            </strong>
          </li>
        ))}
      </ul>
      {!totalSync && <p className="admin-chart-caption admin-chart-zero">Chưa có tài khoản để đồng bộ.</p>}
    </section>
  );
});

const ActivityDataTable = memo(function ActivityDataTable({
  rows,
}: {
  rows: FormattedActivityDay[];
}) {
  return (
    <details className="admin-chart-data">
      <summary>Xem bảng số liệu hoạt động</summary>
      <div className="admin-table-wrap">
        <table>
          <caption className="sr-only">Hoạt động quản trị theo ngày, giờ Việt Nam GMT+7</caption>
          <thead>
            <tr>
              <th scope="col">Ngày (GMT+7)</th>
              <th scope="col">Xem chi tiết/tệp</th>
              <th scope="col">Thay đổi quản trị</th>
              <th scope="col">Tổng</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((day) => (
              <tr key={day.date}>
                <th scope="row">{day.label}</th>
                <td className="admin-num">{day.viewsText}</td>
                <td className="admin-num">{day.changesText}</td>
                <td className="admin-num">{day.totalText}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  );
});

const ActivityBars = memo(function ActivityBars({
  rows,
  days,
  ceiling,
  tooltipId,
  onSelect,
}: {
  rows: FormattedActivityDay[];
  days: number;
  ceiling: number;
  tooltipId: string;
  onSelect: (index: number | null) => void;
}) {
  const axisLabels = useMemo(
    () => AXIS_TICKS.map((tick) => formatNumber((ceiling * tick) / 4)),
    [ceiling],
  );

  return (
    <div className="admin-activity-plot">
      <div className="admin-chart-axis" aria-hidden="true">
        {axisLabels.map((label, idx) => (
          <span key={idx}>{label}</span>
        ))}
      </div>
      <div
        className="admin-chart-bars"
        style={{ gridTemplateColumns: `repeat(${rows.length || days}, minmax(0, 1fr))` }}
      >
        <div className="admin-chart-grid" aria-hidden="true">
          {GRID_TICKS.map((tick) => (
            <span key={tick} />
          ))}
        </div>
        {rows.map((day, index) => (
          <button
            key={day.date}
            type="button"
            className="admin-chart-bar"
            aria-label={day.ariaLabel}
            aria-describedby={tooltipId}
            onFocus={() => onSelect(index)}
            onBlur={() => onSelect(null)}
            onMouseEnter={() => onSelect(index)}
            onMouseLeave={() => onSelect(null)}
          >
            <span className="admin-bar-stack" aria-hidden="true">
              <span className="admin-bar-seg-changes" style={{ height: day.changesPct, background: COLORS.synced }} />
              <span className="admin-bar-seg-views" style={{ height: day.viewsPct, background: COLORS.active }} />
            </span>
            {day.showTick && (
              <span className="admin-chart-tick" aria-hidden="true">
                {day.shortLabel}
              </span>
            )}
          </button>
        ))}
      </div>
    </div>
  );
});

const ActivityInteractiveArea = memo(function ActivityInteractiveArea({
  rows,
  days,
  ceiling,
  tooltipId,
}: {
  rows: FormattedActivityDay[];
  days: number;
  ceiling: number;
  tooltipId: string;
}) {
  const [focused, setFocused] = useState<number | null>(null);
  const activeRow = focused == null ? null : rows[focused] ?? null;

  return (
    <>
      <ActivityBars
        rows={rows}
        days={days}
        ceiling={ceiling}
        tooltipId={tooltipId}
        onSelect={setFocused}
      />
      <p id={tooltipId} className="admin-chart-tooltip" role="status">
        {activeRow ? activeRow.tooltipText : "Di chuột hoặc dùng phím Tab trên cột để xem số liệu."}
      </p>
    </>
  );
});

const ActivityChart = memo(function ActivityChart({
  days,
  activity,
}: {
  days: 7 | 30;
  activity: AdminOverview["activity"];
}) {
  const id = useId();

  const { rows, maximum, ceiling } = useMemo(() => {
    let maxVal = 0;
    for (let i = 0; i < activity.length; i++) {
      const total = activity[i].views + activity[i].changes;
      if (total > maxVal) maxVal = total;
    }
    const ceilVal = Math.max(1, Math.ceil(maxVal / 4)) * 4;
    const step = Math.ceil(days / 5);
    const lastIdx = activity.length - 1;
    const formatted: FormattedActivityDay[] = activity.map((day, index) => {
      const label = dayLabel(day.date);
      const viewsText = formatNumber(day.views);
      const changesText = formatNumber(day.changes);
      const total = day.views + day.changes;
      return {
        date: day.date,
        label,
        shortLabel: label.slice(0, 5),
        views: day.views,
        changes: day.changes,
        total,
        viewsText,
        changesText,
        totalText: formatNumber(total),
        ariaLabel: `${label}: Xem chi tiết/tệp ${day.views}, Thay đổi quản trị ${day.changes}`,
        tooltipText: `${label} · Xem chi tiết/tệp: ${viewsText} · Thay đổi quản trị: ${changesText}`,
        viewsPct: `${(day.views / ceilVal) * 100}%`,
        changesPct: `${(day.changes / ceilVal) * 100}%`,
        showTick: index === 0 || index === lastIdx || index % step === 0,
      };
    });
    return { rows: formatted, maximum: maxVal, ceiling: ceilVal };
  }, [activity, days]);

  return (
    <section className="admin-chart-panel admin-activity-panel" aria-labelledby={`${id}-title`}>
      <div className="admin-chart-heading">
        <div>
          <h2 id={`${id}-title`}>Hoạt động quản trị</h2>
          <p className="admin-chart-caption">{days} ngày gần nhất · GMT+7</p>
        </div>
        <div className="admin-chart-series">
          <span>
            <i className="admin-chart-swatch" style={{ background: COLORS.active }} />
            Xem chi tiết/tệp
          </span>
          <span>
            <i className="admin-chart-swatch" style={{ background: COLORS.synced }} />
            Thay đổi quản trị
          </span>
        </div>
      </div>

      {maximum === 0 && (
        <p className="admin-chart-empty">Chưa có hoạt động quản trị trong khoảng thời gian này.</p>
      )}

      <ActivityInteractiveArea
        rows={rows}
        days={days}
        ceiling={ceiling}
        tooltipId={`${id}-tooltip`}
      />

      <p className="admin-chart-caption">Sự kiện từ dịch vụ khác có thể cập nhật trễ qua Kafka.</p>
      <ActivityDataTable rows={rows} />
    </section>
  );
});

function OverviewCharts({ data }: { data: AdminOverview }) {
  return (
    <div className="admin-charts">
      <UserStatusPanel usersCount={data.users} userStates={data.user_states} />
      <SyncStatusPanel syncStates={data.sync_states} />
      <ActivityChart days={data.days} activity={data.activity} />
    </div>
  );
}

export default memo(OverviewCharts);
