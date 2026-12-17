import { ApiError, formatDateTime } from "../../api/client";
import {
  ACTION_LABEL,
  BAND_LABEL,
  BAND_TONE,
  bandColor,
  type Activity,
  type Band,
} from "../../api/kpi";
import { Badge } from "../../components/ui";

/** Potongan UI kecil yang dipakai bersama oleh tab-tab KPI. */

export function errMsg(e: unknown, fallback = "Gagal menyimpan"): string {
  return e instanceof ApiError ? e.message : fallback;
}

/** Cincin progres: `value` 0–100 (dipotong), warna mengikuti band. */
export function ProgressRing({
  value,
  band,
  size = 72,
  stroke = 7,
  label,
}: {
  value: number | null;
  band: Band | null;
  size?: number;
  stroke?: number;
  label?: string;
}) {
  const r = (size - stroke) / 2;
  const c = 2 * Math.PI * r;
  const pct = value === null ? 0 : Math.max(0, Math.min(100, value));
  const text = value === null ? "–" : `${Math.round(value)}`;
  return (
    <div
      className="relative shrink-0"
      style={{ width: size, height: size }}
      role="img"
      aria-label={label ?? (value === null ? "Belum ada skor" : `Skor ${text} dari 100`)}
    >
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} aria-hidden="true">
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="var(--border)" strokeWidth={stroke} />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={r}
          fill="none"
          stroke={bandColor(band)}
          strokeWidth={stroke}
          strokeLinecap="round"
          strokeDasharray={c}
          strokeDashoffset={c * (1 - pct / 100)}
          transform={`rotate(-90 ${size / 2} ${size / 2})`}
        />
      </svg>
      <span
        className="absolute inset-0 flex items-center justify-center font-semibold tabular-nums"
        style={{ fontSize: size > 80 ? 22 : 15, color: "var(--text)" }}
      >
        {text}
      </span>
    </div>
  );
}

export function BandBadge({ band }: { band: Band | null }) {
  if (!band) return <Badge tone="neutral">Belum ada angka</Badge>;
  return <Badge tone={BAND_TONE[band]}>{BAND_LABEL[band]}</Badge>;
}

export function BandDot({ band, title }: { band: Band | null; title?: string }) {
  return (
    <span
      className="inline-block h-2.5 w-2.5 shrink-0 rounded-full"
      style={{ backgroundColor: bandColor(band) }}
      title={title ?? (band ? BAND_LABEL[band] : "Belum ada angka")}
      aria-hidden="true"
    />
  );
}

export function ActivityList({ items, showDept = false }: { items: Activity[]; showDept?: boolean }) {
  if (items.length === 0) {
    return <p className="text-sm text-[var(--text-muted)]">Belum ada aktivitas.</p>;
  }
  return (
    <ol className="space-y-2">
      {items.map((a) => (
        <li key={a.id} className="text-sm">
          <span className="font-medium text-[var(--text)]">{a.actor_name ?? "Seseorang"}</span>{" "}
          <span className="text-[var(--text-muted)]">{ACTION_LABEL[a.action] ?? a.action}</span>
          {a.item_name && <span className="text-[var(--text)]"> · {a.item_name}</span>}
          {showDept && a.department_name && (
            <span className="text-[var(--text-muted)]"> · {a.department_name}</span>
          )}
          {a.detail && <p className="mt-0.5 text-xs text-[var(--text-muted)]">“{a.detail}”</p>}
          <p className="text-xs text-[var(--text-muted)]">{formatDateTime(a.created_at)}</p>
        </li>
      ))}
    </ol>
  );
}

export function InlineError({ message }: { message: string | null }) {
  if (!message) return null;
  return (
    <p role="alert" className="text-sm" style={{ color: "var(--danger)" }}>
      {message}
    </p>
  );
}
