import { useState, type FormEvent } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, CircleDashed, Pencil, Plus, Send, Trash2 } from "lucide-react";
import { api } from "../../api/client";
import {
  AGGREGATION_LABEL,
  fmtNum,
  kpiKeys,
  num,
  STATUS_LABEL,
  STATUS_TONE,
  useKpiBoard,
  useKpiObjective,
  useKpiPeople,
  type KpiItem,
  type KpiMe,
  type Objective,
  type Period,
} from "../../api/kpi";
import { Badge, Button, Card, confirmDialog, EmptyState, ProgressStep, QueryState } from "../../components/ui";
import { ItemDialog, type ItemPayload } from "./ItemDialog";
import { ActivityList, errMsg, InlineError } from "./parts";

const STEPS = ["Disusun head", "Direview koordinator", "Dikunci direksi"];

export function stepIndex(o: Objective | null): number {
  if (!o) return 0;
  if (o.status === "submitted") return 1;
  if (o.status === "reviewed") return 2;
  if (o.status === "locked") return 3;
  return 0;
}

export function DeptPicker({
  periodId,
  value,
  onChange,
}: {
  periodId: string;
  value: string | null;
  onChange: (id: string) => void;
}) {
  const board = useKpiBoard(periodId);
  const depts = board.data?.departments ?? [];
  return (
    <label className="flex items-center gap-2 text-sm">
      <span className="text-[var(--text-muted)]">Departemen</span>
      <select className="input" value={value ?? ""} onChange={(e) => onChange(e.target.value)}>
        <option value="" disabled>
          Pilih departemen
        </option>
        {depts.map((d) => (
          <option key={d.department_id} value={d.department_id}>
            {d.department_name}
            {d.is_mine ? " (milik saya)" : ""}
          </option>
        ))}
      </select>
    </label>
  );
}

/** Susun KPI satu departemen: pohon sasaran perusahaan → sasaran
 * departemen → KPI, editor KPI, cek kelengkapan, dan tombol Ajukan. */
export function PlanTab({
  period,
  me,
  deptId,
  onDeptChange,
}: {
  period: Period;
  me: KpiMe;
  deptId: string | null;
  onDeptChange: (id: string) => void;
}) {
  const board = useKpiBoard(period.id);
  const dept = board.data?.departments.find((d) => d.department_id === deptId) ?? null;
  const objective = useKpiObjective(dept?.objective_id ?? null);
  const canCreate =
    !!dept && !dept.objective_id && !period.is_closed && (me.is_admin || me.head_department_ids.includes(dept.department_id));

  return (
    <div className="space-y-4">
      <DeptPicker periodId={period.id} value={deptId} onChange={onDeptChange} />
      {!dept ? (
        <EmptyState title="Pilih departemen" description="Pilih departemen untuk melihat atau menyusun KPI-nya." />
      ) : !dept.objective_id ? (
        canCreate ? (
          <CreateObjective periodId={period.id} deptId={dept.department_id} />
        ) : (
          <EmptyState
            title="Sasaran departemen belum disusun"
            description={`Head ${dept.department_name} (${dept.head_name ?? "belum ditentukan"}) yang menyusunnya.`}
          />
        )
      ) : (
        <QueryState query={objective}>
          {objective.data && <ObjectiveEditor o={objective.data} companyGoal={period.company_goal} me={me} />}
        </QueryState>
      )}
    </div>
  );
}

function useInvalidate() {
  const qc = useQueryClient();
  return () => qc.invalidateQueries({ queryKey: kpiKeys.all });
}

function CreateObjective({ periodId, deptId }: { periodId: string; deptId: string }) {
  const invalidate = useInvalidate();
  const [error, setError] = useState<string | null>(null);
  const create = useMutation({
    mutationFn: (title: string) => api.post<Objective>(`/kpi/periods/${periodId}/objectives`, { department_id: deptId, title }),
    onSuccess: () => invalidate(),
    onError: (e) => setError(errMsg(e)),
  });
  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const title = String(new FormData(e.currentTarget).get("title") || "").trim();
    if (title) create.mutate(title);
  }
  return (
    <form onSubmit={submit} className="card space-y-3">
      <p className="text-sm font-medium">Tulis sasaran departemen untuk tahun ini</p>
      <p className="text-sm text-[var(--text-muted)]">
        Satu kalimat hasil yang ingin dicapai departemen, yang mendukung sasaran perusahaan. Setelah itu tambahkan KPI-nya.
      </p>
      <input name="title" className="input w-full" maxLength={300} required placeholder="mis. Layanan outsourcing yang andal dan tepat waktu" />
      <InlineError message={error} />
      <Button type="submit" loading={create.isPending} icon={<Plus className="h-4 w-4" />}>
        Buat sasaran
      </Button>
    </form>
  );
}

function ObjectiveEditor({ o, companyGoal, me }: { o: Objective; companyGoal: string | null; me: KpiMe }) {
  const invalidate = useInvalidate();
  const people = useKpiPeople(o.can_edit);
  const [editing, setEditing] = useState<KpiItem | "new" | null>(null);
  const [itemError, setItemError] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [titleDraft, setTitleDraft] = useState<string | null>(null);

  const onDone = () => {
    setError(null);
    invalidate();
  };
  const saveItem = useMutation({
    mutationFn: (p: ItemPayload) =>
      editing === "new" || editing === null
        ? api.post(`/kpi/objectives/${o.id}/items`, p)
        : api.patch(`/kpi/items/${editing.id}`, p),
    onSuccess: () => {
      setEditing(null);
      setItemError(null);
      invalidate();
    },
    onError: (e) => setItemError(errMsg(e)),
  });
  const deleteItem = useMutation({
    mutationFn: (id: string) => api.delete(`/kpi/items/${id}`),
    onSuccess: onDone,
    onError: (e) => setError(errMsg(e, "Gagal menghapus")),
  });
  const saveTitle = useMutation({
    mutationFn: (title: string) => api.patch(`/kpi/objectives/${o.id}`, { title }),
    onSuccess: () => {
      setTitleDraft(null);
      onDone();
    },
    onError: (e) => setError(errMsg(e)),
  });
  const submit = useMutation({
    mutationFn: () => api.post(`/kpi/objectives/${o.id}/submit`),
    onSuccess: onDone,
    onError: (e) => setError(errMsg(e, "Gagal mengajukan")),
  });

  const allOk = o.checks.every((c) => c.ok);
  const isHead = me.head_department_ids.includes(o.department_id);

  return (
    <div className="grid gap-4 xl:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
      <div className="space-y-4">
        <div className="card space-y-3">
          <ProgressStep steps={STEPS} currentIndex={stepIndex(o)} />
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone={STATUS_TONE[o.status]}>{STATUS_LABEL[o.status]}</Badge>
            <span className="text-xs text-[var(--text-muted)]">Head: {o.head_name ?? "belum ditentukan"}</span>
          </div>
          {o.status === "returned" && o.return_note && (
            <div className="rounded-md border p-3 text-sm" style={{ borderColor: "var(--warning)" }}>
              <p className="font-medium" style={{ color: "var(--warning)" }}>
                Catatan perbaikan
              </p>
              <p className="text-[var(--text)]">{o.return_note}</p>
            </div>
          )}
        </div>

        {/* Pohon: sasaran perusahaan → sasaran departemen → KPI */}
        <div className="card space-y-3">
          <div>
            <p className="text-xs font-medium uppercase tracking-wide text-[var(--text-muted)]">Sasaran perusahaan</p>
            <p className="text-sm text-[var(--text)]">{companyGoal || "Belum diisi"}</p>
          </div>
          <div className="ml-3 border-l-2 pl-4" style={{ borderColor: "var(--accent)" }}>
            <p className="text-xs font-medium uppercase tracking-wide text-[var(--text-muted)]">
              Sasaran {o.department_name}
            </p>
            {titleDraft !== null ? (
              <form
                className="mt-1 flex gap-2"
                onSubmit={(e) => {
                  e.preventDefault();
                  if (titleDraft.trim()) saveTitle.mutate(titleDraft.trim());
                }}
              >
                <input className="input flex-1" value={titleDraft} maxLength={300} onChange={(e) => setTitleDraft(e.target.value)} />
                <Button type="submit" size="sm" loading={saveTitle.isPending}>
                  Simpan
                </Button>
                <Button type="button" size="sm" variant="secondary" onClick={() => setTitleDraft(null)}>
                  Batal
                </Button>
              </form>
            ) : (
              <div className="flex items-start gap-2">
                <p className="font-semibold text-[var(--text)]">{o.title}</p>
                {o.can_edit && (
                  <button
                    type="button"
                    className="text-[var(--text-muted)] hover:text-[var(--text)]"
                    aria-label="Ubah sasaran"
                    onClick={() => setTitleDraft(o.title)}
                  >
                    <Pencil className="h-4 w-4" />
                  </button>
                )}
              </div>
            )}

            <ul className="mt-3 space-y-2">
              {o.items.map((it) => (
                <li key={it.id} className="ml-3 rounded-md border p-3" style={{ borderColor: "var(--border)" }}>
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div className="min-w-0">
                      <p className="font-medium text-[var(--text)]">{it.name}</p>
                      <p className="text-xs text-[var(--text-muted)]">
                        Target {fmtNum(it.target)} {it.unit} · {it.direction === "down" ? "makin rendah makin baik" : "makin tinggi makin baik"} ·{" "}
                        {AGGREGATION_LABEL[it.aggregation].toLowerCase()} · PIC {it.pic_name ?? it.pic_label ?? "–"}
                      </p>
                      {it.how_measured && <p className="mt-1 text-xs text-[var(--text)]">{it.how_measured}</p>}
                      {it.review_status === "revise" && (
                        <p className="mt-1 text-xs" style={{ color: "var(--warning)" }}>
                          Perlu revisi{it.review_note ? `: ${it.review_note}` : ""}
                        </p>
                      )}
                    </div>
                    <div className="flex items-center gap-2">
                      <span className="rounded-md bg-[var(--hover)] px-2 py-0.5 text-sm font-semibold tabular-nums">
                        {fmtNum(it.weight)}%
                      </span>
                      {o.can_edit && (
                        <>
                          <button
                            type="button"
                            className="text-[var(--text-muted)] hover:text-[var(--text)]"
                            aria-label={`Ubah ${it.name}`}
                            onClick={() => setEditing(it)}
                          >
                            <Pencil className="h-4 w-4" />
                          </button>
                          <button
                            type="button"
                            className="text-[var(--text-muted)] hover:text-[var(--danger)]"
                            aria-label={`Hapus ${it.name}`}
                            onClick={() =>
                              confirmDialog({
                                title: "Hapus KPI ini?",
                                message: `${it.name} akan dihapus dari sasaran ini.`,
                                confirmLabel: "Hapus",
                                tone: "danger",
                                onConfirm: () => deleteItem.mutate(it.id),
                              })
                            }
                          >
                            <Trash2 className="h-4 w-4" />
                          </button>
                        </>
                      )}
                    </div>
                  </div>
                </li>
              ))}
            </ul>
            {o.can_edit && (
              <div className="ml-3 mt-3">
                <Button variant="secondary" size="sm" icon={<Plus className="h-4 w-4" />} onClick={() => setEditing("new")}>
                  Tambah KPI
                </Button>
              </div>
            )}
          </div>
        </div>
      </div>

      <div className="space-y-4">
        <Card title="Cek sebelum diajukan" subtitle={`Total bobot ${fmtNum(o.total_weight)}%`}>
          <ul className="space-y-1.5">
            {o.checks.map((c) => (
              <li key={c.key} className="flex items-start gap-2 text-sm">
                {c.ok ? (
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" style={{ color: "var(--success)" }} aria-hidden="true" />
                ) : (
                  <CircleDashed className="mt-0.5 h-4 w-4 shrink-0 text-[var(--text-muted)]" aria-hidden="true" />
                )}
                <span className={c.ok ? "text-[var(--text)]" : "text-[var(--text-muted)]"}>{c.label}</span>
                <span className="sr-only">{c.ok ? "(sudah)" : "(belum)"}</span>
              </li>
            ))}
          </ul>
          {o.can_submit && (
            <div className="mt-3 space-y-2">
              <InlineError message={error} />
              <Button
                disabled={!allOk}
                loading={submit.isPending}
                icon={<Send className="h-4 w-4" />}
                onClick={() => submit.mutate()}
              >
                Ajukan ke koordinator
              </Button>
              {!allOk && <p className="text-xs text-[var(--text-muted)]">Lengkapi semua cek di atas dulu.</p>}
              {!isHead && me.is_admin && (
                <p className="text-xs text-[var(--text-muted)]">Anda mengajukan sebagai admin, bukan head departemen ini.</p>
              )}
            </div>
          )}
          {!o.can_submit && error && <InlineError message={error} />}
        </Card>
        <Card title="Riwayat">
          <ActivityList items={o.activities} />
        </Card>
      </div>

      {editing && (
        <ItemDialog
          item={editing === "new" ? null : editing}
          people={people.data ?? []}
          saving={saveItem.isPending}
          error={itemError}
          onSave={(p) => saveItem.mutate(p)}
          onClose={() => {
            setEditing(null);
            setItemError(null);
          }}
        />
      )}
    </div>
  );
}

export function weightTotal(items: KpiItem[]): number {
  return items.reduce((n, i) => n + (num(i.weight) ?? 0), 0);
}
