export const ADMIN_TIME_ZONE = "Asia/Ho_Chi_Minh";
export const ADMIN_TIME_NOTE = "Thời gian theo giờ Việt Nam (GMT+7)";

const formatter = new Intl.DateTimeFormat("en-GB", {
  timeZone: ADMIN_TIME_ZONE,
  day: "2-digit",
  month: "2-digit",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
  second: "2-digit",
  hourCycle: "h23",
});

const FORMAT_CACHE_LIMIT = 512;
const formattedDateCache = new Map<string, string>();

interface DateParts {
  day: string;
  month: string;
  year: string;
  hour: string;
  minute: string;
  second: string;
}

function extractParts(value: unknown): DateParts | null {
  if (value == null || value === "") return null;
  const instant = new Date(typeof value === "number" ? value : String(value));
  if (Number.isNaN(instant.getTime())) return null;

  let day = "";
  let month = "";
  let year = "";
  let hour = "";
  let minute = "";
  let second = "";
  for (const part of formatter.formatToParts(instant)) {
    switch (part.type) {
      case "day": day = part.value; break;
      case "month": month = part.value; break;
      case "year": year = part.value; break;
      case "hour": hour = part.value; break;
      case "minute": minute = part.value; break;
      case "second": second = part.value; break;
    }
  }
  return { day, month, year, hour, minute, second };
}

export function formatAdminDate(value: unknown): string {
  if (value == null || value === "") return "—";
  const cacheKey = typeof value === "number" ? String(value) : String(value);
  const cached = formattedDateCache.get(cacheKey);
  if (cached !== undefined) return cached;

  const p = extractParts(value);
  const formatted = p ? `${p.day}/${p.month}/${p.year} ${p.hour}:${p.minute}:${p.second}` : "—";
  if (formattedDateCache.size >= FORMAT_CACHE_LIMIT) {
    formattedDateCache.clear();
  }
  formattedDateCache.set(cacheKey, formatted);
  return formatted;
}

export function adminFilterDate(value: string | null): string {
  const p = extractParts(value);
  return p ? `${p.year}-${p.month}-${p.day}T${p.hour}:${p.minute}:${p.second}` : "";
}

export function adminFilterInstant(value: string): string {
  // datetime-local contains wall-clock time, explicitly interpreted as Vietnam time.
  return new Date(`${value}+07:00`).toISOString();
}
