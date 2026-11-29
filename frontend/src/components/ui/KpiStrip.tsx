import type { ReactNode } from "react";

/**
 * Deret KPI ringkas (±56 px) untuk halaman daftar -- audit 2026-11-11 U3 /
 * §7 D: empat `KpiCard` mendorong tabel ke bawah lipatan layar. Di halaman
 * daftar, angka hanya konteks; tabelnya pekerjaan utama. `KpiCard` tetap
 * dipakai di Overview dan halaman ringkasan.
 */
export interface KpiStripItem {
  label: string;
  value: ReactNode;
  /** `warning`/`danger` mewarnai angka -- hanya untuk hal yang perlu ditindak. */
  tone?: "neutral" | "warning" | "danger";
  hint?: string;
}

const TONE_COLOR: Record<NonNullable<KpiStripItem["tone"]>, string> = {
  neutral: "var(--text)",
  warning: "var(--warning)",
  danger: "var(--danger)",
};

export function KpiStrip({ items, label }: { items: KpiStripItem[]; label: string }) {
  return (
    <dl
      aria-label={label}
      className="card flex flex-wrap items-center gap-x-6 gap-y-2 px-4 py-2.5"
    >
      {items.map((item) => (
        <div key={item.label} className="flex items-baseline gap-2" title={item.hint}>
          <dt className="text-xs" style={{ color: "var(--text-muted)" }}>
            {item.label}
          </dt>
          <dd
            className="num text-base font-semibold"
            style={{ color: TONE_COLOR[item.tone ?? "neutral"] }}
          >
            {item.value}
          </dd>
        </div>
      ))}
    </dl>
  );
}
