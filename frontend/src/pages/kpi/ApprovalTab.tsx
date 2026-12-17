import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Lock, RotateCcw, ThumbsUp, Undo2 } from "lucide-react";
import { api, formatDateTime } from "../../api/client";
import {
  fmtNum,
  kpiKeys,
  STATUS_LABEL,
  STATUS_TONE,
  useKpiBoard,
  useKpiObjective,
  type ItemReviewStatus,
  type KpiMe,
  type Objective,
} from "../../api/kpi";
import { Badge, Button, Card, confirmDialog, EmptyState, ProgressStep, QueryState } from "../../components/ui";
import { stepIndex } from "./PlanTab";
import { ActivityList, errMsg, InlineError } from "./parts";

const STEPS = ["Disusun head", "Direview koordinator", "Dikunci direksi"];

/** Antrean persetujuan: koordinator mereview per KPI, direksi mengunci atau
 * membuka kunci. Semua langkah tercatat di riwayat. */
export function ApprovalTab({ periodId, me }: { periodId: string; me: KpiMe }) {
  const board = useKpiBoard(periodId);
  const rows = (board.data?.departments ?? []).filter((d) => d.objective_id && d.status && d.status !== "draft");
  const [selected, setSelected] = useState<string | null>(null);
  const current = selected ?? rows.find((r) => r.status === (me.is_director ? "reviewed" : "submitted"))?.objective_id ?? rows[0]?.objective_id ?? null;
  const objective = useKpiObjective(current);

  const waiting = rows.filter(
    (r) => (me.is_coordinator && r.status === "submitted") || (me.is_director && r.status === "reviewed")
  ).length;

  return (
    <QueryState query={board}>
      {rows.length === 0 ? (
        <EmptyState title="Belum ada KPI yang diajukan" description="KPI muncul di sini setelah head departemen menekan Ajukan." />
      ) : (
        <div className="grid gap-4 lg:grid-cols-[280px_minmax(0,1fr)]">
          <div className="card space-y-1 p-2">
            <p className="px-2 py-1 text-xs text-[var(--text-muted)]">
              {waiting > 0 ? `${waiting} menunggu tindakan Anda` : "Tidak ada yang menunggu Anda"}
            </p>
            {rows.map((r) => (
              <button
                key={r.department_id}
                type="button"
                onClick={() => setSelected(r.objective_id)}
                aria-pressed={current === r.objective_id}
                className={`w-full rounded-md px-2 py-2 text-left text-sm hover:bg-[var(--hover)] ${
                  current === r.objective_id ? "bg-[var(--accent-tint)]" : ""
                }`}
              >
                <p className="font-medium text-[var(--text)]">{r.department_name}</p>
                {r.status && (
                  <Badge tone={STATUS_TONE[r.status]} className="mt-1">
                    {STATUS_LABEL[r.status]}
                  </Badge>
                )}
              </button>
            ))}
          </div>
          <QueryState query={objective}>
            {objective.data && <ApprovalDetail key={objective.data.id + objective.data.status} o={objective.data} />}
          </QueryState>
        </div>
      )}
    </QueryState>
  );
}

function ApprovalDetail({ o }: { o: Objective }) {
  const qc = useQueryClient();
  const [marks, setMarks] = useState<Record<string, { status: ItemReviewStatus; note: string }>>(() =>
    Object.fromEntries(
      o.items.map((i) => [i.id, { status: i.review_status === "revise" ? "revise" : "approved", note: i.review_note ?? "" }])
    )
  );
  const [note, setNote] = useState("");
  const [error, setError] = useState<string | null>(null);
  const done = () => {
    setError(null);
    qc.invalidateQueries({ queryKey: kpiKeys.all });
  };

  const review = useMutation({
    mutationFn: (decision: "approve" | "return") =>
      api.post(`/kpi/objectives/${o.id}/review`, {
        decision,
        note: note.trim() || null,
        items: o.items.map((i) => ({ item_id: i.id, status: marks[i.id].status, note: marks[i.id].note.trim() || null })),
      }),
    onSuccess: done,
    onError: (e) => setError(errMsg(e)),
  });
  const lock = useMutation({
    mutationFn: () => api.post(`/kpi/objectives/${o.id}/lock`),
    onSuccess: done,
    onError: (e) => setError(errMsg(e)),
  });
  const reopen = useMutation({
    mutationFn: (reason: string) => api.post(`/kpi/objectives/${o.id}/reopen`, { note: reason }),
    onSuccess: done,
    onError: (e) => setError(errMsg(e)),
  });
  const anyRevise = o.items.some((i) => marks[i.id]?.status === "revise");

  return (
    <div className="space-y-4">
      <div className="card space-y-3">
        <ProgressStep steps={STEPS} currentIndex={stepIndex(o)} />
        <div>
          <p className="text-xs text-[var(--text-muted)]">{o.department_name}</p>
          <p className="text-lg font-semibold text-[var(--text)]">{o.title}</p>
          <p className="text-xs text-[var(--text-muted)]">
            {o.submitted_at && `Diajukan ${o.submitted_by_name ?? ""} ${formatDateTime(o.submitted_at)}`}
            {o.reviewed_at && ` · Direview ${o.reviewed_by_name ?? ""} ${formatDateTime(o.reviewed_at)}`}
            {o.locked_at && o.status === "locked" && ` · Dikunci ${o.locked_by_name ?? ""} ${formatDateTime(o.locked_at)}`}
          </p>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[640px] text-sm">
            <thead>
              <tr className="text-left text-xs text-[var(--text-muted)]">
                <th className="py-1 pr-2 font-medium">KPI</th>
                <th className="py-1 pr-2 text-right font-medium">Bobot</th>
                <th className="py-1 pr-2 text-right font-medium">Target</th>
                <th className="py-1 pr-2 font-medium">PIC</th>
                {o.can_review && <th className="py-1 font-medium">Review</th>}
              </tr>
            </thead>
            <tbody>
              {o.items.map((i) => (
                <tr key={i.id} className="border-t align-top" style={{ borderColor: "var(--border)" }}>
                  <td className="py-2 pr-2">
                    <p className="font-medium">{i.name}</p>
                    {i.how_measured && <p className="text-xs text-[var(--text-muted)]">{i.how_measured}</p>}
                    {!o.can_review && i.review_status === "revise" && (
                      <p className="text-xs" style={{ color: "var(--warning)" }}>
                        Perlu revisi{i.review_note ? `: ${i.review_note}` : ""}
                      </p>
                    )}
                  </td>
                  <td className="py-2 pr-2 text-right tabular-nums">{fmtNum(i.weight)}%</td>
                  <td className="py-2 pr-2 text-right tabular-nums">
                    {fmtNum(i.target)} {i.unit}
                  </td>
                  <td className="py-2 pr-2">{i.pic_name ?? i.pic_label ?? "–"}</td>
                  {o.can_review && (
                    <td className="space-y-1 py-2">
                      <select
                        className="input w-full"
                        aria-label={`Hasil review ${i.name}`}
                        value={marks[i.id].status}
                        onChange={(e) =>
                          setMarks((m) => ({ ...m, [i.id]: { ...m[i.id], status: e.target.value as ItemReviewStatus } }))
                        }
                      >
                        <option value="approved">Sudah sesuai</option>
                        <option value="revise">Perlu revisi</option>
                      </select>
                      {marks[i.id].status === "revise" && (
                        <input
                          className="input w-full"
                          placeholder="Apa yang perlu diubah?"
                          aria-label={`Catatan revisi ${i.name}`}
                          value={marks[i.id].note}
                          onChange={(e) => setMarks((m) => ({ ...m, [i.id]: { ...m[i.id], note: e.target.value } }))}
                        />
                      )}
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {o.can_review && (
          <div className="space-y-2">
            <textarea
              className="input w-full"
              rows={2}
              placeholder="Catatan umum untuk head (wajib bila dikembalikan tanpa tanda revisi)"
              aria-label="Catatan review"
              value={note}
              onChange={(e) => setNote(e.target.value)}
            />
            <InlineError message={error} />
            <div className="flex flex-wrap gap-2">
              <Button
                icon={<ThumbsUp className="h-4 w-4" />}
                disabled={anyRevise}
                loading={review.isPending && review.variables === "approve"}
                onClick={() => review.mutate("approve")}
              >
                Setujui, teruskan ke direksi
              </Button>
              <Button
                variant="secondary"
                icon={<Undo2 className="h-4 w-4" />}
                loading={review.isPending && review.variables === "return"}
                onClick={() => review.mutate("return")}
              >
                Kembalikan ke head
              </Button>
            </div>
          </div>
        )}

        {(o.can_lock || o.can_unlock) && (
          <div className="space-y-2">
            <InlineError message={error} />
            <div className="flex flex-wrap gap-2">
              {o.can_lock && (
                <Button
                  icon={<Lock className="h-4 w-4" />}
                  loading={lock.isPending}
                  onClick={() =>
                    confirmDialog({
                      title: `Kunci KPI ${o.department_name}?`,
                      message: "Target jadi final dan check-in bulanan dibuka. Membuka kunci nanti wajib dengan alasan dan tercatat di riwayat.",
                      confirmLabel: "Kunci KPI",
                      onConfirm: () => lock.mutate(),
                    })
                  }
                >
                  Kunci KPI
                </Button>
              )}
              {o.can_unlock && (
                <Button
                  variant="secondary"
                  icon={<RotateCcw className="h-4 w-4" />}
                  loading={reopen.isPending}
                  onClick={() =>
                    confirmDialog({
                      title: o.status === "locked" ? "Buka kunci KPI?" : "Kembalikan ke head?",
                      message: "KPI kembali ke head untuk diubah, lalu diajukan ulang. Check-in yang sudah ada tetap tersimpan.",
                      confirmLabel: o.status === "locked" ? "Buka kunci" : "Kembalikan",
                      tone: "danger",
                      input: {
                        label: "Alasan",
                        placeholder: "Apa yang perlu diubah?",
                        validate: (v) => (v.trim() ? null : "Alasan wajib diisi"),
                      },
                      onConfirm: (reason) => reopen.mutate(reason.trim()),
                    })
                  }
                >
                  {o.status === "locked" ? "Buka kunci" : "Kembalikan ke head"}
                </Button>
              )}
            </div>
          </div>
        )}
      </div>
      <Card title="Riwayat persetujuan">
        <ActivityList items={o.activities.filter((a) => !a.action.startsWith("checkin"))} />
      </Card>
    </div>
  );
}
