import { AlertTriangle, CalendarClock } from "lucide-react";
import { formatDate } from "../../api/client";
import {
  fmtRatio,
  fmtScore,
  MONTHS_SHORT,
  num,
  STATUS_LABEL,
  STATUS_TONE,
  useKpiBoard,
  bandColor,
  type Band,
  type KpiSettings,
} from "../../api/kpi";
import { Badge, Card, EmptyState, QueryState } from "../../components/ui";
import { ActivityList, BandDot, ProgressRing } from "./parts";

export function deptBand(score: number | null, s: KpiSettings): Band | null {
  if (score === null) return null;
  if (score >= (num(s.dept_green_min) ?? 95)) return "green";
  if (score >= (num(s.dept_yellow_min) ?? 85)) return "yellow";
  return "red";
}

/** Papan sasaran + dashboard: skor perusahaan, kartu per departemen,
 * linimasa bulanan, KPI merah, dan aktivitas terbaru. */
export function BoardTab({
  periodId,
  settings,
  onOpenDept,
}: {
  periodId: string;
  settings: KpiSettings;
  onOpenDept: (deptId: string) => void;
}) {
  const board = useKpiBoard(periodId);
  const b = board.data;

  return (
    <QueryState query={board}>
      {b && (
        <div className="space-y-4">
          <div className="grid gap-4 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
            <div className="card flex flex-wrap items-center gap-5">
              <ProgressRing
                value={num(b.company_score)}
                band={b.company_band}
                size={112}
                stroke={10}
                label={`Skor perusahaan ${fmtScore(b.company_score)}`}
              />
              <div className="min-w-0 flex-1 space-y-2">
                <p className="text-xs font-medium uppercase tracking-wide text-[var(--text-muted)]">
                  Sasaran perusahaan {b.period.year}
                </p>
                <p className="text-lg font-semibold text-[var(--text)]">
                  {b.period.company_goal || "Sasaran perusahaan belum diisi"}
                </p>
                <p className="text-sm text-[var(--text-muted)]">
                  Skor perusahaan = rata-rata skor departemen sepanjang tahun berjalan.
                </p>
                <div className="flex flex-wrap gap-3 text-sm tabular-nums">
                  <span className="flex items-center gap-1.5">
                    <BandDot band="green" /> {b.band_counts.green} sesuai target
                  </span>
                  <span className="flex items-center gap-1.5">
                    <BandDot band="yellow" /> {b.band_counts.yellow} perlu perhatian
                  </span>
                  <span className="flex items-center gap-1.5">
                    <BandDot band="red" /> {b.band_counts.red} di bawah target
                  </span>
                  <span className="flex items-center gap-1.5">
                    <BandDot band={null} /> {b.band_counts.none} belum ada angka
                  </span>
                </div>
              </div>
            </div>
            <div className="card space-y-2">
              <p className="flex items-center gap-2 text-sm font-medium">
                <CalendarClock className="h-4 w-4 text-[var(--accent)]" aria-hidden="true" />
                Check-in bulanan
              </p>
              {b.checkin_deadline ? (
                <p className="text-sm text-[var(--text)]">
                  Angka bulan lalu ditutup <strong>{formatDate(b.checkin_deadline)}</strong>.
                </p>
              ) : (
                <p className="text-sm text-[var(--text-muted)]">
                  Check-in dibuka mulai bulan pertama periode, paling lambat tanggal{" "}
                  {settings.checkin_deadline_day} bulan berikutnya.
                </p>
              )}
              <p className="text-sm text-[var(--text-muted)]">
                {b.departments.reduce((n, d) => n + d.missing_checkins, 0)} check-in yang sudah lewat batas
                belum terisi.
              </p>
            </div>
          </div>

          {b.departments.length === 0 ? (
            <EmptyState
              title="Belum ada departemen"
              description="Admin bisa menambah departemen dan head-nya di tab Pengaturan."
            />
          ) : (
            <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
              {b.departments.map((d) => (
                <button
                  key={d.department_id}
                  type="button"
                  onClick={() => onOpenDept(d.department_id)}
                  className="card flex cursor-pointer items-start gap-4 text-left transition-colors hover:bg-[var(--hover)]"
                  style={d.is_mine ? { borderColor: "var(--accent)" } : undefined}
                >
                  <ProgressRing value={num(d.ytd_score)} band={d.ytd_band} />
                  <div className="min-w-0 flex-1 space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <p className="font-semibold text-[var(--text)]">{d.department_name}</p>
                      {d.is_mine && <Badge tone="accent">Milik saya</Badge>}
                    </div>
                    <p className="text-xs text-[var(--text-muted)]">Head: {d.head_name ?? "belum ditentukan"}</p>
                    <p className="line-clamp-2 text-sm text-[var(--text)]">
                      {d.objective_title ?? "Sasaran belum disusun"}
                    </p>
                    <div className="flex flex-wrap items-center gap-2 pt-1">
                      {d.status ? (
                        <Badge tone={STATUS_TONE[d.status]}>{STATUS_LABEL[d.status]}</Badge>
                      ) : (
                        <Badge tone="neutral">Belum mulai</Badge>
                      )}
                      <span className="text-xs tabular-nums text-[var(--text-muted)]">{d.kpi_count} KPI</span>
                      {d.missing_checkins > 0 && (
                        <span className="text-xs" style={{ color: "var(--warning)" }}>
                          {d.missing_checkins} check-in terlambat
                        </span>
                      )}
                    </div>
                  </div>
                </button>
              ))}
            </div>
          )}

          <Card title="Linimasa skor bulanan" subtitle="Skor tiap departemen per bulan; kotak kosong berarti belum ada check-in.">
            <div className="overflow-x-auto">
              <table className="w-full min-w-[720px] text-sm">
                <thead>
                  <tr className="text-xs text-[var(--text-muted)]">
                    <th className="py-1 pr-3 text-left font-medium">Departemen</th>
                    {MONTHS_SHORT.map((m) => (
                      <th key={m} className="px-1 py-1 text-center font-medium">
                        {m}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {[
                    ...b.departments.map((d) => ({ key: d.department_id, name: d.department_name, scores: d.monthly_scores })),
                    { key: "company", name: "Perusahaan", scores: b.company_monthly },
                  ].map((row) => (
                    <tr key={row.key} className="border-t" style={{ borderColor: "var(--border)" }}>
                      <td className={`py-1.5 pr-3 ${row.key === "company" ? "font-semibold" : ""}`}>{row.name}</td>
                      {row.scores.map((s, i) => {
                        const v = num(s);
                        const band = deptBand(v, settings);
                        return (
                          <td key={i} className="px-1 py-1.5 text-center">
                            <span
                              className="inline-flex h-7 w-11 items-center justify-center rounded-md text-xs font-medium tabular-nums"
                              style={
                                band
                                  ? { backgroundColor: `color-mix(in srgb, ${bandColor(band)} 16%, transparent)`, color: bandColor(band) }
                                  : { border: "1px dashed var(--border)", color: "var(--text-muted)" }
                              }
                              title={v === null ? `${MONTHS_SHORT[i]}: belum ada check-in` : `${MONTHS_SHORT[i]}: ${fmtScore(v)}`}
                            >
                              {v === null ? "" : Math.round(v)}
                            </span>
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>

          <div className="grid gap-4 lg:grid-cols-2">
            <Card title="KPI di bawah target" subtitle="Dari check-in terakhir tiap KPI">
              {b.red_items.length === 0 ? (
                <p className="text-sm text-[var(--text-muted)]">Tidak ada KPI merah saat ini.</p>
              ) : (
                <ul className="space-y-2">
                  {b.red_items.map((r) => (
                    <li key={r.item_id} className="flex items-start gap-2 text-sm">
                      <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" style={{ color: "var(--danger)" }} aria-hidden="true" />
                      <div className="min-w-0">
                        <p className="font-medium text-[var(--text)]">
                          {r.name}{" "}
                          <span className="tabular-nums" style={{ color: "var(--danger)" }}>
                            {fmtRatio(r.ratio)}
                          </span>
                        </p>
                        <p className="text-xs text-[var(--text-muted)]">
                          {r.department_name}
                          {r.pic_name ? ` · PIC ${r.pic_name}` : ""}
                          {r.month ? ` · ${MONTHS_SHORT[r.month - 1]}` : ""}
                        </p>
                        {r.note && <p className="text-xs text-[var(--text)]">{r.note}</p>}
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
            <Card title="Aktivitas terbaru">
              <ActivityList items={b.activities} showDept />
            </Card>
          </div>
        </div>
      )}
    </QueryState>
  );
}

