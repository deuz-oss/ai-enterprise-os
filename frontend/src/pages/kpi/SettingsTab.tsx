import { useState, type FormEvent } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Plus, Save } from "lucide-react";
import { api } from "../../api/client";
import {
  kpiKeys,
  num,
  useKpiDepartments,
  useKpiPeople,
  type Department,
  type KpiMe,
  type Period,
  type Person,
} from "../../api/kpi";
import { Button, Card, FormField, QueryState } from "../../components/ui";
import { errMsg, InlineError } from "./parts";

/** Pengaturan KPI (admin/management): peran, batas warna & skor, departemen
 * dan head-nya, serta sasaran perusahaan per periode. */
export function SettingsTab({ me, period }: { me: KpiMe; period: Period | null }) {
  const people = useKpiPeople(me.is_admin);
  if (!me.is_admin) {
    const s = me.settings;
    return (
      <Card title="Pengaturan KPI" subtitle="Hanya admin/management yang bisa mengubah">
        <ul className="space-y-1 text-sm">
          <li>Koordinator: {s.coordinator_name ?? "admin/management"}</li>
          <li>Direksi: {s.director_names.length ? s.director_names.join(", ") : "role management/admin"}</li>
          <li>Batas check-in: tanggal {s.checkin_deadline_day} bulan berikutnya</li>
          <li>
            KPI hijau ≥ {num(s.kpi_green_min)}%, kuning ≥ {num(s.kpi_yellow_min)}%; departemen hijau ≥ {num(s.dept_green_min)},
            kuning ≥ {num(s.dept_yellow_min)}
          </li>
        </ul>
      </Card>
    );
  }
  return (
    <div className="grid gap-4 xl:grid-cols-2">
      <QueryState query={people}>
        <RulesForm me={me} people={people.data ?? []} />
      </QueryState>
      <div className="space-y-4">
        {period && <PeriodForm period={period} key={period.id} />}
        <QueryState query={people}>
          <DepartmentsCard people={people.data ?? []} />
        </QueryState>
      </div>
    </div>
  );
}

function RulesForm({ me, people }: { me: KpiMe; people: Person[] }) {
  const qc = useQueryClient();
  const s = me.settings;
  const [directors, setDirectors] = useState<string[]>(s.director_user_ids);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const save = useMutation({
    mutationFn: (body: Record<string, unknown>) => api.put("/kpi/settings", body),
    onSuccess: () => {
      setError(null);
      setSaved(true);
      qc.invalidateQueries({ queryKey: kpiKeys.all });
    },
    onError: (e) => setError(errMsg(e)),
  });

  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    const n = (k: string) => Number(String(f.get(k) || "").replace(",", "."));
    save.mutate({
      coordinator_user_id: String(f.get("coordinator") || "") || null,
      director_user_ids: directors,
      checkin_deadline_day: n("deadline"),
      kpi_green_min: n("kpi_green"),
      kpi_yellow_min: n("kpi_yellow"),
      dept_green_min: n("dept_green"),
      dept_yellow_min: n("dept_yellow"),
      max_achievement_pct: n("cap"),
      min_kpis: n("min_kpis"),
      max_kpis: n("max_kpis"),
      visibility: String(f.get("visibility")),
    });
  }

  const numInput = (name: string, value: unknown, label: string, hint?: string) => (
    <FormField label={label} hint={hint}>
      {(field) => (
        <input {...field} name={name} inputMode="decimal" className="input w-full tabular-nums" defaultValue={String(num(value as string) ?? "")} required />
      )}
    </FormField>
  );

  return (
    <form onSubmit={submit} className="card space-y-4" onChange={() => setSaved(false)}>
      <div>
        <p className="text-sm font-medium">Peran persetujuan</p>
        <p className="text-xs text-[var(--text-muted)]">Head departemen diatur di daftar departemen.</p>
      </div>
      <FormField label="Koordinator KPI" hint="Mereview pengajuan head. Kosong = semua admin/management.">
        {(field) => (
          <select {...field} name="coordinator" className="input w-full" defaultValue={s.coordinator_user_id ?? ""}>
            <option value="">— Admin/management —</option>
            {people.map((p) => (
              <option key={p.id} value={p.id}>
                {p.full_name}
              </option>
            ))}
          </select>
        )}
      </FormField>
      <fieldset className="space-y-1">
        <legend className="text-sm font-medium">Direksi (mengunci KPI & menyetujui skor kuartal)</legend>
        <p className="text-xs text-[var(--text-muted)]">Tidak dipilih = semua role management/admin.</p>
        <div className="grid max-h-48 grid-cols-1 gap-1 overflow-y-auto sm:grid-cols-2">
          {people.map((p) => (
            <label key={p.id} className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={directors.includes(p.id)}
                onChange={(e) =>
                  setDirectors((d) => (e.target.checked ? [...d, p.id] : d.filter((x) => x !== p.id)))
                }
              />
              {p.full_name}
            </label>
          ))}
        </div>
      </fieldset>

      <div>
        <p className="text-sm font-medium">Aturan skor & warna</p>
        <p className="text-xs text-[var(--text-muted)]">Angka awal mengikuti mockup; ubah bila SPC punya aturan sendiri.</p>
      </div>
      <div className="grid gap-3 sm:grid-cols-2">
        {numInput("kpi_green", s.kpi_green_min, "KPI hijau mulai (% capaian)")}
        {numInput("kpi_yellow", s.kpi_yellow_min, "KPI kuning mulai (% capaian)")}
        {numInput("dept_green", s.dept_green_min, "Departemen hijau mulai (skor)")}
        {numInput("dept_yellow", s.dept_yellow_min, "Departemen kuning mulai (skor)")}
        {numInput("cap", s.max_achievement_pct, "Plafon capaian per KPI (%)", "Capaian di atas ini tidak menambah skor")}
        {numInput("deadline", s.checkin_deadline_day, "Batas check-in (tanggal bulan berikutnya)")}
        {numInput("min_kpis", s.min_kpis, "Jumlah KPI minimal per departemen")}
        {numInput("max_kpis", s.max_kpis, "Jumlah KPI maksimal per departemen")}
      </div>
      <FormField label="Siapa bisa melihat KPI">
        {(field) => (
          <select {...field} name="visibility" className="input w-full" defaultValue={s.visibility}>
            <option value="all">Semua staf melihat semua departemen</option>
            <option value="own">Staf hanya melihat departemen yang ia pimpin atau jadi PIC</option>
          </select>
        )}
      </FormField>
      <InlineError message={error} />
      <div className="flex items-center gap-3">
        <Button type="submit" loading={save.isPending} icon={<Save className="h-4 w-4" />}>
          Simpan pengaturan
        </Button>
        {saved && <span className="text-xs text-[var(--text-muted)]">Tersimpan</span>}
      </div>
    </form>
  );
}

function PeriodForm({ period }: { period: Period }) {
  const qc = useQueryClient();
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const save = useMutation({
    mutationFn: (body: Record<string, unknown>) => api.patch(`/kpi/periods/${period.id}`, body),
    onSuccess: () => {
      setError(null);
      setSaved(true);
      qc.invalidateQueries({ queryKey: kpiKeys.all });
    },
    onError: (e) => setError(errMsg(e)),
  });
  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    save.mutate({
      name: String(f.get("name") || "").trim() || null,
      company_goal: String(f.get("goal") || "").trim() || null,
      submission_deadline: String(f.get("deadline") || "") || null,
      is_closed: f.get("closed") === "on",
    });
  }
  return (
    <form onSubmit={submit} className="card space-y-3" onChange={() => setSaved(false)}>
      <p className="text-sm font-medium">Periode {period.year}</p>
      <FormField label="Nama periode">
        {(field) => <input {...field} name="name" className="input w-full" defaultValue={period.name} maxLength={120} />}
      </FormField>
      <FormField label="Sasaran perusahaan" hint="Tampil di puncak pohon sasaran semua departemen">
        {(field) => <textarea {...field} name="goal" className="input w-full" rows={2} defaultValue={period.company_goal ?? ""} />}
      </FormField>
      <FormField label="Batas pengajuan KPI oleh head">
        {(field) => <input {...field} name="deadline" type="date" className="input" defaultValue={period.submission_deadline ?? ""} />}
      </FormField>
      <label className="flex items-center gap-2 text-sm">
        <input type="checkbox" name="closed" defaultChecked={period.is_closed} />
        Tutup periode (tidak bisa diubah atau check-in lagi)
      </label>
      <InlineError message={error} />
      <div className="flex items-center gap-3">
        <Button type="submit" variant="secondary" loading={save.isPending}>
          Simpan periode
        </Button>
        {saved && <span className="text-xs text-[var(--text-muted)]">Tersimpan</span>}
      </div>
    </form>
  );
}

function DepartmentsCard({ people }: { people: Person[] }) {
  const qc = useQueryClient();
  const depts = useKpiDepartments();
  const [error, setError] = useState<string | null>(null);
  const refresh = () => {
    setError(null);
    qc.invalidateQueries({ queryKey: kpiKeys.all });
  };
  const seed = useMutation({
    mutationFn: () => api.post("/kpi/departments/defaults"),
    onSuccess: refresh,
    onError: (e) => setError(errMsg(e)),
  });
  const create = useMutation({
    mutationFn: (body: { name: string; head_user_id: string | null; sort_order: number }) => api.post("/kpi/departments", body),
    onSuccess: refresh,
    onError: (e) => setError(errMsg(e)),
  });
  const update = useMutation({
    mutationFn: (d: Department) =>
      api.put(`/kpi/departments/${d.id}`, {
        name: d.name,
        head_user_id: d.head_user_id,
        sort_order: d.sort_order,
        is_active: d.is_active,
      }),
    onSuccess: refresh,
    onError: (e) => setError(errMsg(e)),
  });

  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    const f = new FormData(form);
    const name = String(f.get("name") || "").trim();
    if (!name) return;
    create.mutate(
      { name, head_user_id: String(f.get("head") || "") || null, sort_order: (depts.data ?? []).length },
      { onSuccess: () => form.reset() }
    );
  }

  return (
    <Card title="Departemen & head" subtitle="Head menyusun, mengajukan, dan check-in KPI departemennya">
      <QueryState query={depts}>
        <div className="space-y-3">
          {(depts.data ?? []).length === 0 && (
            <div className="space-y-2">
              <p className="text-sm text-[var(--text-muted)]">Belum ada departemen.</p>
              <Button variant="secondary" size="sm" loading={seed.isPending} onClick={() => seed.mutate()}>
                Isi 5 departemen contoh dari mockup
              </Button>
            </div>
          )}
          <ul className="space-y-2">
            {(depts.data ?? []).map((d) => (
              <li key={d.id} className="flex flex-wrap items-center gap-2">
                <span className={`min-w-[140px] flex-1 text-sm font-medium ${d.is_active ? "" : "text-[var(--text-muted)] line-through"}`}>
                  {d.name}
                </span>
                <select
                  className="input"
                  aria-label={`Head ${d.name}`}
                  value={d.head_user_id ?? ""}
                  onChange={(e) => update.mutate({ ...d, head_user_id: e.target.value || null })}
                >
                  <option value="">— Belum ada head —</option>
                  {people.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.full_name}
                    </option>
                  ))}
                </select>
                <label className="flex items-center gap-1 text-xs text-[var(--text-muted)]">
                  <input
                    type="checkbox"
                    checked={d.is_active}
                    onChange={(e) => update.mutate({ ...d, is_active: e.target.checked })}
                  />
                  Aktif
                </label>
              </li>
            ))}
          </ul>
          <form onSubmit={submit} className="flex flex-wrap items-end gap-2 border-t pt-3" style={{ borderColor: "var(--border)" }}>
            <input name="name" className="input min-w-[160px] flex-1" placeholder="Nama departemen" aria-label="Nama departemen baru" maxLength={120} required />
            <select name="head" className="input" aria-label="Head departemen baru" defaultValue="">
              <option value="">— Head —</option>
              {people.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.full_name}
                </option>
              ))}
            </select>
            <Button type="submit" size="sm" variant="secondary" loading={create.isPending} icon={<Plus className="h-4 w-4" />}>
              Tambah
            </Button>
          </form>
          <InlineError message={error} />
        </div>
      </QueryState>
    </Card>
  );
}
