/** Small presentation helpers shared by the desktop panels. */

/**
 * Render a byte count in the largest unit that keeps it readable.
 *
 * The input is the value the core engine reports; negative or missing values
 * are rendered as an em dash rather than as a misleading number.
 */
export function formatBytes(bytes: number | null | undefined): string {
  if (bytes === null || bytes === undefined || !Number.isFinite(bytes) || bytes < 0) {
    return "—";
  }
  const units = ["B", "KB", "MB", "GB", "TB"] as const;
  let value = bytes;
  let unit = 0;
  while (value >= 1024 && unit < units.length - 1) {
    value /= 1024;
    unit += 1;
  }
  const rounded = unit === 0 ? String(value) : value.toFixed(1);
  return `${rounded} ${units[unit]}`;
}

/**
 * Render an ISO timestamp as a calendar date.
 *
 * The core engine reports UTC timestamps; the date part is shown without a
 * time zone shift so that the value matches what the engine recorded.
 */
export function formatDate(value: string | null | undefined): string {
  if (value === null || value === undefined || value.trim().length === 0) {
    return "—";
  }
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) {
    return value;
  }
  return parsed.toISOString().slice(0, 10);
}
