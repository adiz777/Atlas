import type { JSX } from "react";

import { formatBytes } from "../lib/format";

/** The properties of {@link SizeLabel}. */
export interface SizeLabelProps {
  /** The number of bytes, or `null` when the value is unknown. */
  readonly bytes: number | null | undefined;
  /** The label of the measurement, for example `Estimated`. */
  readonly label: string;
  /** The tone of the value. */
  readonly tone?: "default" | "muted";
}

/**
 * One measured size.
 *
 * The label is part of the accessible name, so a screen reader reads
 * "Estimated 12.4 MB" rather than two unrelated fragments.
 */
export function SizeLabel({
  bytes,
  label,
  tone = "default",
}: SizeLabelProps): JSX.Element {
  return (
    <span className={`size size--${tone}`}>
      <span className="size__label">{label}</span>
      <span className="size__value">{formatBytes(bytes)}</span>
    </span>
  );
}
