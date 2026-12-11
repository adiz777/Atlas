import type { JSX } from "react";

import type { ContentPackResponse } from "@atlas/api-contracts";

import { formatDate } from "../lib/format";
import { isPackInstalled, needsDownload, toneForPackState } from "../lib/pack";
import { Badge } from "../components/Badge";
import { Button } from "../components/Button";
import { Card } from "../components/Card";
import { ErrorState } from "../components/ErrorState";
import { LicenceBadge } from "../components/LicenceBadge";
import { SizeLabel } from "../components/SizeLabel";
import { Spinner } from "../components/Spinner";

/** The properties of {@link PackDetailScreen}. */
export interface PackDetailScreenProps {
  /** The pack as the core engine reports it. */
  readonly pack: ContentPackResponse | null;
  /** Whether the pack is still being read. */
  readonly loading: boolean;
  /** The failure message, when the pack could not be read. */
  readonly error: string | null;
  /** The failure message of the last action. */
  readonly actionError: string | null;
  /** Whether an action is in flight. */
  readonly busy: boolean;
  /** Open the download confirmation. */
  readonly onDownload: () => void;
  /** Postpone the decision to download. */
  readonly onDefer: () => void;
  /** Remove the installed pack. */
  readonly onRemove: () => void;
  /** Close the detail view. */
  readonly onClose: () => void;
}

/** The detail of one content pack. */
export function PackDetailScreen({
  pack,
  loading,
  error,
  actionError,
  busy,
  onDownload,
  onDefer,
  onRemove,
  onClose,
}: PackDetailScreenProps): JSX.Element {
  if (error !== null) {
    return (
      <Card title="Content pack" className="pack-detail">
        <ErrorState title="The pack could not be read" message={error} />
      </Card>
    );
  }

  if (loading && pack === null) {
    return (
      <Card title="Content pack" className="pack-detail">
        <Spinner label="Loading the pack…" />
      </Card>
    );
  }

  if (pack === null) {
    return (
      <Card title="Content pack" className="pack-detail">
        <p className="panel__empty">Choose a pack from the catalogue to see its details.</p>
      </Card>
    );
  }

  const name = pack.name ?? pack.pack_id ?? "Content pack";
  const installed = isPackInstalled(pack.state);
  const downloadable = needsDownload(pack.state);

  return (
    <Card
      title={name}
      subtitle={pack.description ?? undefined}
      className="pack-detail"
      ariaLabel={`Details of ${name}`}
    >
      <div className="pack-detail__meta">
        <Badge tone={toneForPackState(pack.state)}>{pack.state ?? "unknown"}</Badge>
        {pack.pack_id === null || pack.pack_id === undefined ? null : (
          <code className="pack-detail__id">{pack.pack_id}</code>
        )}
      </div>

      {actionError === null ? null : (
        <p className="panel__error" role="alert">
          {actionError}
        </p>
      )}

      <dl className="pack-detail__facts">
        <div className="pack-detail__fact">
          <dt>Version</dt>
          <dd>{pack.version ?? "—"}</dd>
        </div>
        <div className="pack-detail__fact">
          <dt>Installed version</dt>
          <dd>{pack.installed_version ?? "—"}</dd>
        </div>
        <div className="pack-detail__fact">
          <dt>Download size</dt>
          <dd>
            <SizeLabel bytes={pack.size_estimate} label="Estimated" />
          </dd>
        </div>
        <div className="pack-detail__fact">
          <dt>Installed size</dt>
          <dd>
            <SizeLabel bytes={pack.size_actual} label="Actual" tone="muted" />
          </dd>
        </div>
        <div className="pack-detail__fact">
          <dt>Licence</dt>
          <dd>
            <LicenceBadge
              license={pack.license}
              category={pack.license_category}
              attributionRequired={pack.attribution_required}
            />
          </dd>
        </div>
        <div className="pack-detail__fact">
          <dt>Released</dt>
          <dd>{formatDate(pack.release_date)}</dd>
        </div>
        <div className="pack-detail__fact">
          <dt>Dependencies</dt>
          <dd>
            {pack.dependencies === null ||
            pack.dependencies === undefined ||
            pack.dependencies.length === 0
              ? "—"
              : pack.dependencies.join(", ")}
          </dd>
        </div>
        <div className="pack-detail__fact">
          <dt>Confirmed</dt>
          <dd>{formatDate(pack.confirmed_at)}</dd>
        </div>
      </dl>

      {pack.attribution_required === true && pack.attribution !== null && pack.attribution !== undefined ? (
        <p className="pack-detail__attribution">
          <span className="pack-detail__attribution-label">Attribution</span>
          {pack.attribution}
        </p>
      ) : null}

      {pack.cuisines === null || pack.cuisines === undefined || pack.cuisines.length === 0 ? null : (
        <>
          <p className="pack-detail__section-title">Cuisines</p>
          <ul className="pack-card__cuisines">
            {pack.cuisines.map((cuisine) => (
              <li className="tag" key={cuisine}>
                {cuisine}
              </li>
            ))}
          </ul>
        </>
      )}

      <div className="pack-detail__actions">
        {downloadable ? (
          <Button variant="primary" onClick={onDownload} busy={busy}>
            Download
          </Button>
        ) : null}
        {pack.state === "discovered" ? (
          <Button variant="secondary" onClick={onDefer} disabled={busy}>
            Decide later
          </Button>
        ) : null}
        {installed ? (
          <Button variant="danger" onClick={onRemove} disabled={busy}>
            Remove
          </Button>
        ) : null}
        <Button variant="ghost" onClick={onClose} disabled={busy}>
          Close
        </Button>
      </div>
    </Card>
  );
}
