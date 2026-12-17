import { useState, type FormEvent } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ExternalLink, Paperclip } from "lucide-react";
import { api } from "../../api/client";
import {
  BAND_LABEL,
  bandColor,
  fmtNum,
  fmtRatio,
  fmtScore,
  kpiKeys,
  MONTHS_SHORT,
  num,
  useKpiBoard,
  useKpiObjective,
  type Band,
  type KpiItem,
  type KpiSettings,
  type Period,
} from "../../api/kpi";
import { Button, Dialog, EmptyState, FormField, QueryState } from "../../components/ui";
import { deptBand } from "./BoardTab";
import { DeptPicker } from "./PlanTab";
import { BandBadge, errMsg, InlineError } from "./parts";

function ratioOf(plan: number, actual: number, direction: "up" | "down"): number {
  if (direction === "up") {
    if (plan <= 0) return actual >= plan ? 1 : 0;
    return actual / plan;
  }
  if (actual <= 0) return 1;
  if (plan <= 0) return 0;
  return plan / actual;
}

export function kpiBand(ratio: number | null, s: KpiSettings): Band | null {
  if (ratio === null) return null;
  const pct = ratio * 100;
  if (pct >= (num(s.kpi_green_min) ?? 100)) return "green";
  if (pct >= (num(s.kpi_yellow_min) ?? 90)) return "yellow";
  return "red";
}

/** Check-in bulanan: tabel KPI × bulan untuk satu departemen. Klik sel bulan
 * yang sudah berjalan untuk mengisi angka aktual. */
export function CheckinTab({
  period,
  settings,
  deptId,
  onDeptChange,
}: {
  period: Period;
  settings: KpiSettings;
  deptId: string | null;
  onDeptChange: (id: string) => void;
}) {
  const board = useKpiBoard(period.id);
  const dept = board.data?.departments.find((d) => d.department_id === deptId) ?? null;
  const objective = useKpiObjective(dept?.objective_id ?? null);
  const [open, setOpen] = useState<{ item: KpiItem; month: number } | null>(null);

  const now = new Date();
  const openUntil = now.getFullYear() > period.year ? 12 : now.getFullYear() < period.year ? 0 : now.getMonth() + 1;
  const o = objective.data;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <DeptPicker periodId={period.id} value={deptId} onChange={onDeptChange} />
        <p className="text-xs text-[var(--text-muted)]">
          Batas check-in: tanggal {settings.checkin_deadline_day} bulan berikutnya. Merah wajib diberi catatan.
        </p>
      </div>
      {!dept ? (
        <EmptyState title="Pilih departemen" />
      ) : !dept.objective_id ? (
        <EmptyState title="KPI departemen ini belum disusun" />
      ) : (
        <QueryState query={objective}>
          {o &&
            (o.status !== "locked" ? (
              <EmptyState
                title="Check-in dibuka setelah KPI dikunci direksi"
                description="Selesaikan pengajuan dan persetujuan di tab Susun KPI dan Persetujuan."
              />
            ) : (
              <div className="card overflow-x-auto p-0">
                <table className="w-full min-w-[960px] text-sm">
                  <thead>
                    <tr className="text-xs text-[var(--text-muted)]">
                      <th className="px-3 py-2 text-left font-medium">KPI</th>
                      {MONTHS_SHORT.map((m) => (
                        <th key={m} className="px-1 py-2 text-center font-medium">
                          {m}
                        </th>
                      ))}
                      <th className="px-3 py-2 text-right font-medium">Tahun berjalan</th>
                    </tr>
                  </thead>
                  <tbody>
                    {o.items.map((it) => {
                      const byMonth = new Map(it.checkins.map((c) => [c.month, c]));
                      return (
                        <tr key={it.id} className="border-t" style={{ borderColor: "var(--border)" }}>
                          <td className="px-3 py-2 align-top">
                            <p className="font-medium">{it.name}</p>
                            <p className="text-xs text-[var(--text-muted)]">
                              {fmtNum(it.weight)}% · target {fmtNum(it.target)} {it.unit} · PIC{" "}
                              {it.pic_name ?? it.pic_label ?? "–"}
                            </p>
                          </td>
                          {MONTHS_SHORT.map((m, idx) => {
                            const month = idx + 1;
                            const c = byMonth.get(month);
                            const editable = it.can_checkin && month <= openUntil;
                            const content = c ? (
                              <>
                                <span className="block font-medium tabular-nums">{fmtNum(c.actual_value)}</span>
                                <span className="block text-[10px] tabular-nums" style={{ color: bandColor(c.band) }}>
                                  {fmtRatio(c.ratio)}
                                  {c.is_late ? " · telat" : ""}
                                </span>
                              </>
                            ) : (
                              <span className="text-xs text-[var(--text-muted)]">{editable ? "Isi" : ""}</span>
                            );
                            const style = {
                              borderColor: c ? bandColor(c.band) : "var(--border)",
                              borderStyle: c ? "solid" : "dashed",
                            } as const;
                            return (
                              <td key={m} className="px-1 py-2 text-center align-top">
                                {editable ? (
                                  <button
                                    type="button"
                                    onClick={() => setOpen({ item: it, month })}
                                    className="h-12 w-16 rounded-md border hover:bg-[var(--hover)]"
                                    style={style}
                                    aria-label={`Check-in ${it.name} ${m}`}
                                  >
                                    {content}
                                  </button>
                                ) : (
                                  <div className="mx-auto flex h-12 w-16 flex-col items-center justify-center rounded-md border" style={style}>
                                    {content}
                                  </div>
                                )}
                              </td>
                            );
                          })}
                          <td className="px-3 py-2 text-right align-top">
                            <p className="font-semibold tabular-nums">{fmtRatio(it.ytd_ratio)}</p>
                            <BandBadge band={it.ytd_band} />
                          </td>
                        </tr>
                      );
                    })}
                    <tr className="border-t" style={{ borderColor: "var(--border)" }}>
                      <td className="px-3 py-2 font-semibold">Skor departemen</td>
                      {o.monthly_scores.map((s, i) => {
                        const v = num(s);
                        return (
                          <td key={i} className="px-1 py-2 text-center font-semibold tabular-nums" style={{ color: bandColor(deptBand(v, settings)) }}>
                            {v === null ? "–" : Math.round(v)}
                          </td>
                        );
                      })}
                      <td className="px-3 py-2 text-right font-semibold tabular-nums" style={{ color: bandColor(o.ytd_band) }}>
                        {fmtScore(o.ytd_score)}
                        <span className="block text-xs font-normal text-[var(--text-muted)]">
                          {fmtNum(o.ytd_coverage)}% bobot sudah ada angka
                        </span>
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
            ))}
        </QueryState>
      )}
      {open && <CheckinDialog item={open.item} month={open.month} settings={settings} onClose={() => setOpen(null)} />}
    </div>
  );
}

function CheckinDialog({
  item,
  month,
  settings,
  onClose,
}: {
  item: KpiItem;
  month: number;
  settings: KpiSettings;
  onClose: () => void;
}) {
  const qc = useQueryClient();
  const existing = item.checkins.find((c) => c.month === month);
  const plan = num(existing?.plan_value ?? item.plans[month - 1]) ?? 0;
  const [actual, setActual] = useState(existing ? String(num(existing.actual_value)) : "");
  const [error, setError] = useState<string | null>(null);
  const actualNum = actual.trim() === "" ? null : Number(actual.replace(",", "."));
  const ratio = actualNum === null || !Number.isFinite(actualNum) ? null : ratioOf(plan, actualNum, item.direction);
  const band = kpiBand(ratio, settings);

  const save = useMutation({
    mutationFn: (body: { actual_value: number; note: string | null; evidence_url: string | null }) =>
      api.put(`/kpi/items/${item.id}/checkins/${month}`, body),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: kpiKeys.all });
      onClose();
    },
    onError: (e) => setError(errMsg(e)),
  });

  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    if (actualNum === null || !Number.isFinite(actualNum)) {
      setError("Isi angka aktual");
      return;
    }
    const note = String(f.get("note") || "").trim();
    if (band === "red" && !note) {
      setError("Status merah: tulis penyebab dan rencana perbaikan");
      return;
    }
    save.mutate({
      actual_value: actualNum,
      note: note || null,
      evidence_url: String(f.get("evidence_url") || "").trim() || null,
    });
  }

  return (
    <Dialog
      title={`Check-in ${MONTHS_SHORT[month - 1]}: ${item.name}`}
      description={`Rencana bulan ini ${fmtNum(plan)} ${item.unit} · ${item.direction === "down" ? "makin rendah makin baik" : "makin tinggi makin baik"}`}
      onClose={onClose}
    >
      <form onSubmit={submit} className="space-y-3">
        <FormField label={`Aktual (${item.unit})`} required>
          {(field) => (
            <input
              {...field}
              className="input w-full tabular-nums"
              inputMode="decimal"
              value={actual}
              onChange={(e) => setActual(e.target.value)}
              autoFocus
            />
          )}
        </FormField>
        <div className="flex items-center gap-3 rounded-md border p-3" style={{ borderColor: bandColor(band) }}>
          <span className="text-2xl font-semibold tabular-nums" style={{ color: bandColor(band) }}>
            {ratio === null ? "–" : `${Math.round(ratio * 100)}%`}
          </span>
          <span className="text-sm text-[var(--text-muted)]">
            {band ? BAND_LABEL[band] : "Status dihitung otomatis dari rencana dan aktual"}
          </span>
        </div>
        <FormField label="Catatan" required={band === "red"} hint={band === "red" ? "Penyebab dan rencana perbaikan" : undefined}>
          {(field) => <textarea {...field} name="note" className="input w-full" rows={3} defaultValue={existing?.note ?? ""} />}
        </FormField>
        <FormField label="Tautan bukti" hint="Tautan Google Drive, laporan, atau dokumen pendukung (https://…)">
          {(field) => (
            <div className="flex items-center gap-2">
              <Paperclip className="h-4 w-4 shrink-0 text-[var(--text-muted)]" aria-hidden="true" />
              <input
                {...field}
                name="evidence_url"
                type="url"
                className="input w-full"
                placeholder="https://"
                defaultValue={existing?.evidence_url ?? ""}
              />
              {existing?.evidence_url && (
                <a href={existing.evidence_url} target="_blank" rel="noreferrer noopener" aria-label="Buka bukti">
                  <ExternalLink className="h-4 w-4" />
                </a>
              )}
            </div>
          )}
        </FormField>
        {existing && (
          <p className="text-xs text-[var(--text-muted)]">
            Terakhir diisi {existing.submitted_by_name ?? "–"}
            {existing.is_late ? " · terlambat" : ""}. Perubahan tercatat di riwayat.
          </p>
        )}
        <InlineError message={error} />
        <div className="flex justify-end gap-2">
          <Button type="button" variant="secondary" onClick={onClose}>
            Batal
          </Button>
          <Button type="submit" loading={save.isPending}>
            Simpan check-in
          </Button>
        </div>
      </form>
    </Dialog>
  );
}
