import { useState, type FormEvent } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Plus, Trash2 } from "lucide-react";
import { api, formatDate, formatDateTime } from "../../api/client";
import {
  bandColor,
  fmtNum,
  fmtRatio,
  fmtScore,
  kpiKeys,
  num,
  useKpiReviews,
  type QuarterReview,
} from "../../api/kpi";
import { Badge, Button, confirmDialog, EmptyState, PillTabs, QueryState } from "../../components/ui";
import { errMsg, InlineError, ProgressRing } from "./parts";

const QUARTERS = [1, 2, 3, 4];

/** Review kuartal per departemen: tabel nilai, catatan (yang berjalan baik,
 * kendala, keputusan), tindak lanjut, dan persetujuan skor oleh direksi. */
export function ReviewTab({ periodId }: { periodId: string }) {
  const [quarter, setQuarter] = useState(() => Math.min(4, Math.floor(new Date().getMonth() / 3) + 1));
  const reviews = useKpiReviews(periodId, quarter);
  return (
    <div className="space-y-4">
      <PillTabs
        label="Kuartal"
        tabs={QUARTERS.map((q) => ({ key: String(q), label: `Q${q}` }))}
        value={String(quarter)}
        onChange={(k) => setQuarter(Number(k))}
      />
      <QueryState
        query={reviews}
        isEmpty={(reviews.data ?? []).length === 0}
        empty={<EmptyState title="Belum ada departemen dengan KPI di periode ini" />}
      >
        <div className="space-y-4">
          {(reviews.data ?? []).map((r) => (
            <ReviewCard key={`${r.department_id}-${quarter}-${r.status}`} r={r} periodId={periodId} />
          ))}
        </div>
      </QueryState>
    </div>
  );
}

function ReviewCard({ r, periodId }: { r: QuarterReview; periodId: string }) {
  const qc = useQueryClient();
  const base = `/kpi/periods/${periodId}/reviews/${r.department_id}/${r.quarter}`;
  const [notes, setNotes] = useState({
    went_well: r.went_well ?? "",
    obstacles: r.obstacles ?? "",
    decisions: r.decisions ?? "",
  });
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const refresh = () => qc.invalidateQueries({ queryKey: kpiKeys.all });

  const saveNotes = useMutation({
    mutationFn: () => api.put(base, notes),
    onSuccess: () => {
      setError(null);
      setSaved(true);
      refresh();
    },
    onError: (e) => setError(errMsg(e)),
  });
  const approve = useMutation({
    mutationFn: () => api.post(`${base}/approve`),
    onSuccess: refresh,
    onError: (e) => setError(errMsg(e)),
  });
  const addAction = useMutation({
    mutationFn: (body: { title: string; pic_label: string | null; due_date: string | null }) => api.post(`${base}/actions`, body),
    onSuccess: refresh,
    onError: (e) => setError(errMsg(e)),
  });
  const toggleAction = useMutation({
    mutationFn: ({ id, is_done }: { id: string; is_done: boolean }) => api.patch(`/kpi/review-actions/${id}`, { is_done }),
    onSuccess: refresh,
    onError: (e) => setError(errMsg(e)),
  });
  const removeAction = useMutation({
    mutationFn: (id: string) => api.delete(`/kpi/review-actions/${id}`),
    onSuccess: refresh,
    onError: (e) => setError(errMsg(e)),
  });

  const score = num(r.score);
  const prev = num(r.previous_score);
  const delta = score !== null && prev !== null ? score - prev : null;

  function submitAction(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    const f = new FormData(form);
    const title = String(f.get("title") || "").trim();
    if (!title) return;
    addAction.mutate(
      {
        title,
        pic_label: String(f.get("pic_label") || "").trim() || null,
        due_date: String(f.get("due_date") || "") || null,
      },
      { onSuccess: () => form.reset() }
    );
  }

  return (
    <div className="card space-y-4">
      <div className="flex flex-wrap items-start gap-4">
        <ProgressRing value={score} band={r.band} />
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <p className="text-lg font-semibold">{r.department_name}</p>
            {r.status === "approved" ? <Badge tone="success">Skor disetujui</Badge> : <Badge tone="neutral">Belum disetujui</Badge>}
          </div>
          <p className="text-sm text-[var(--text-muted)]">{r.objective_title}</p>
          <p className="mt-1 text-xs tabular-nums text-[var(--text-muted)]">
            Skor Q{r.quarter} {fmtScore(r.score)}
            {delta !== null && (
              <span style={{ color: delta >= 0 ? "var(--success)" : "var(--danger)" }}>
                {" "}
                ({delta >= 0 ? "+" : ""}
                {fmtScore(delta)} dari Q{r.quarter - 1})
              </span>
            )}
            {" · "}
            {fmtNum(r.coverage)}% bobot sudah ada angka
            {r.approved_at && ` · disetujui ${r.approved_by_name ?? ""} ${formatDateTime(r.approved_at)}`}
          </p>
        </div>
        {r.can_approve && (
          <Button
            icon={<CheckCircle2 className="h-4 w-4" />}
            loading={approve.isPending}
            onClick={() =>
              confirmDialog({
                title: `Setujui skor Q${r.quarter} ${r.department_name}?`,
                message: `Skor ${fmtScore(r.live_score)} dibekukan sebagai skor resmi kuartal ini. Catatan review tidak bisa diubah lagi.`,
                confirmLabel: "Setujui skor",
                onConfirm: () => approve.mutate(),
              })
            }
          >
            Setujui skor
          </Button>
        )}
      </div>

      <div className="overflow-x-auto">
        <table className="w-full min-w-[640px] text-sm">
          <thead>
            <tr className="text-left text-xs text-[var(--text-muted)]">
              <th className="py-1 pr-2 font-medium">KPI</th>
              <th className="py-1 pr-2 text-right font-medium">Bobot</th>
              <th className="py-1 pr-2 text-right font-medium">Rencana</th>
              <th className="py-1 pr-2 text-right font-medium">Aktual</th>
              <th className="py-1 pr-2 text-right font-medium">Capaian</th>
              <th className="py-1 text-right font-medium">Nilai</th>
            </tr>
          </thead>
          <tbody>
            {r.rows.map((row) => (
              <tr key={row.item_id} className="border-t" style={{ borderColor: "var(--border)" }}>
                <td className="py-1.5 pr-2">{row.name}</td>
                <td className="py-1.5 pr-2 text-right tabular-nums">{fmtNum(row.weight)}%</td>
                <td className="py-1.5 pr-2 text-right tabular-nums">{fmtNum(row.plan)}</td>
                <td className="py-1.5 pr-2 text-right tabular-nums">{fmtNum(row.actual)}</td>
                <td className="py-1.5 pr-2 text-right font-medium tabular-nums" style={{ color: bandColor(row.band) }}>
                  {fmtRatio(row.ratio)}
                </td>
                <td className="py-1.5 text-right tabular-nums">{fmtScore(row.score)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="grid gap-3 md:grid-cols-3">
        {(
          [
            ["went_well", "Yang berjalan baik"],
            ["obstacles", "Kendala"],
            ["decisions", "Keputusan"],
          ] as const
        ).map(([key, label]) => (
          <label key={key} className="text-sm">
            <span className="font-medium">{label}</span>
            <textarea
              className="input mt-1 w-full"
              rows={4}
              value={notes[key]}
              readOnly={!r.can_edit}
              onChange={(e) => {
                setSaved(false);
                setNotes((n) => ({ ...n, [key]: e.target.value }));
              }}
            />
          </label>
        ))}
      </div>
      {r.can_edit && (
        <div className="flex items-center gap-3">
          <Button variant="secondary" size="sm" loading={saveNotes.isPending} onClick={() => saveNotes.mutate()}>
            Simpan catatan
          </Button>
          {saved && <span className="text-xs text-[var(--text-muted)]">Tersimpan</span>}
        </div>
      )}

      <div className="space-y-2">
        <p className="text-sm font-medium">Tindak lanjut</p>
        {r.actions.length === 0 && <p className="text-sm text-[var(--text-muted)]">Belum ada tindak lanjut.</p>}
        <ul className="space-y-1">
          {r.actions.map((a) => (
            <li key={a.id} className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={a.is_done}
                aria-label={`Tandai selesai: ${a.title}`}
                onChange={(e) => toggleAction.mutate({ id: a.id, is_done: e.target.checked })}
              />
              <span className={a.is_done ? "text-[var(--text-muted)] line-through" : ""}>{a.title}</span>
              <span className="text-xs text-[var(--text-muted)]">
                {a.pic_label ? `· ${a.pic_label}` : ""}
                {a.due_date ? ` · ${formatDate(a.due_date)}` : ""}
              </span>
              {r.can_edit && (
                <button
                  type="button"
                  className="ml-auto text-[var(--text-muted)] hover:text-[var(--danger)]"
                  aria-label={`Hapus tindak lanjut ${a.title}`}
                  onClick={() => removeAction.mutate(a.id)}
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              )}
            </li>
          ))}
        </ul>
        {r.can_edit && (
          <form onSubmit={submitAction} className="flex flex-wrap items-end gap-2">
            <input name="title" className="input min-w-[200px] flex-1" placeholder="Tindak lanjut" aria-label="Tindak lanjut" required />
            <input name="pic_label" className="input w-40" placeholder="PIC" aria-label="PIC tindak lanjut" />
            <input name="due_date" type="date" className="input" aria-label="Tenggat tindak lanjut" />
            <Button type="submit" size="sm" variant="secondary" loading={addAction.isPending} icon={<Plus className="h-4 w-4" />}>
              Tambah
            </Button>
          </form>
        )}
      </div>
      <InlineError message={error} />
    </div>
  );
}
