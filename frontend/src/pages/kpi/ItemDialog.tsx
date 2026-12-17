import { useState, type FormEvent } from "react";
import {
  AGGREGATION_LABEL,
  MONTHS_SHORT,
  num,
  type Aggregation,
  type Direction,
  type KpiItem,
  type Person,
} from "../../api/kpi";
import { Button, Dialog, FormField } from "../../components/ui";
import { InlineError } from "./parts";

export interface ItemPayload {
  name: string;
  how_measured: string | null;
  unit: string;
  direction: Direction;
  aggregation: Aggregation;
  weight: number;
  target: number;
  monthly_plan: (number | null)[] | null;
  pic_user_id: string | null;
  pic_label: string | null;
}

/** Form tambah/ubah satu KPI: nama, cara ukur, satuan, arah, cara
 * menghitung tahunan, bobot, target, PIC, dan (opsional) rencana per bulan. */
export function ItemDialog({
  item,
  people,
  saving,
  error,
  onSave,
  onClose,
}: {
  item: KpiItem | null;
  people: Person[];
  saving: boolean;
  error: string | null;
  onSave: (payload: ItemPayload) => void;
  onClose: () => void;
}) {
  const initialPlan = item?.monthly_plan?.map((v) => (num(v) === null ? "" : String(num(v)))) ?? Array(12).fill("");
  const [plan, setPlan] = useState<string[]>(initialPlan);
  const [showPlan, setShowPlan] = useState(initialPlan.some((v) => v !== ""));
  const [localError, setLocalError] = useState<string | null>(null);

  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    const weight = Number(String(f.get("weight") || "").replace(",", "."));
    const target = Number(String(f.get("target") || "").replace(",", "."));
    if (!Number.isFinite(weight) || !Number.isFinite(target)) {
      setLocalError("Bobot dan target harus angka");
      return;
    }
    const monthly = showPlan
      ? plan.map((v) => (v.trim() === "" ? null : Number(v.replace(",", "."))))
      : null;
    if (monthly && monthly.some((v) => v !== null && !Number.isFinite(v))) {
      setLocalError("Rencana bulanan harus angka");
      return;
    }
    const pic = String(f.get("pic_user_id") || "");
    const picLabel = String(f.get("pic_label") || "").trim();
    setLocalError(null);
    onSave({
      name: String(f.get("name") || "").trim(),
      how_measured: String(f.get("how_measured") || "").trim() || null,
      unit: String(f.get("unit") || "").trim() || "%",
      direction: String(f.get("direction")) as Direction,
      aggregation: String(f.get("aggregation")) as Aggregation,
      weight,
      target,
      monthly_plan: monthly && monthly.some((v) => v !== null) ? monthly : null,
      pic_user_id: pic || null,
      pic_label: pic ? null : picLabel || null,
    });
  }

  return (
    <Dialog title={item ? "Ubah KPI" : "Tambah KPI"} onClose={onClose} size="lg">
      <form onSubmit={submit} className="space-y-3">
        <FormField label="Nama KPI" required>
          {(field) => (
            <input {...field} name="name" className="input w-full" defaultValue={item?.name} maxLength={300} required />
          )}
        </FormField>
        <FormField label="Cara mengukur" hint="Rumus atau sumber angka, mis. jumlah posisi terisi ÷ permintaan klien">
          {(field) => (
            <textarea {...field} name="how_measured" className="input w-full" rows={2} defaultValue={item?.how_measured ?? ""} />
          )}
        </FormField>
        <div className="grid gap-3 sm:grid-cols-3">
          <FormField label="Satuan" required>
            {(field) => (
              <input {...field} name="unit" className="input w-full" defaultValue={item?.unit ?? "%"} maxLength={40} required />
            )}
          </FormField>
          <FormField label="Target tahunan" required>
            {(field) => (
              <input
                {...field}
                name="target"
                inputMode="decimal"
                className="input w-full tabular-nums"
                defaultValue={item ? String(num(item.target) ?? "") : ""}
                required
              />
            )}
          </FormField>
          <FormField label="Bobot (%)" required hint="Total semua KPI harus 100">
            {(field) => (
              <input
                {...field}
                name="weight"
                inputMode="decimal"
                className="input w-full tabular-nums"
                defaultValue={item ? String(num(item.weight) ?? "") : ""}
                required
              />
            )}
          </FormField>
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          <FormField label="Arah">
            {(field) => (
              <select {...field} name="direction" className="input w-full" defaultValue={item?.direction ?? "up"}>
                <option value="up">Makin tinggi makin baik</option>
                <option value="down">Makin rendah makin baik (mis. turnover, keluhan)</option>
              </select>
            )}
          </FormField>
          <FormField label="Angka tahunan dihitung dari">
            {(field) => (
              <select {...field} name="aggregation" className="input w-full" defaultValue={item?.aggregation ?? "average"}>
                {(Object.keys(AGGREGATION_LABEL) as Aggregation[]).map((k) => (
                  <option key={k} value={k}>
                    {AGGREGATION_LABEL[k]}
                  </option>
                ))}
              </select>
            )}
          </FormField>
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          <FormField label="PIC (akun Aeos)" hint="Orang ini bisa check-in KPI-nya sendiri">
            {(field) => (
              <select {...field} name="pic_user_id" className="input w-full" defaultValue={item?.pic_user_id ?? ""}>
                <option value="">— Tanpa akun, tulis nama di kanan —</option>
                {people.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.full_name}
                  </option>
                ))}
              </select>
            )}
          </FormField>
          <FormField label="PIC (nama/tim)" hint="Dipakai bila PIC tidak punya akun">
            {(field) => (
              <input {...field} name="pic_label" className="input w-full" defaultValue={item?.pic_label ?? ""} maxLength={120} />
            )}
          </FormField>
        </div>

        <div className="space-y-2">
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={showPlan} onChange={(e) => setShowPlan(e.target.checked)} />
            Isi rencana per bulan (kosongkan = otomatis dari target)
          </label>
          {showPlan && (
            <div className="grid grid-cols-3 gap-2 sm:grid-cols-6">
              {MONTHS_SHORT.map((m, i) => (
                <label key={m} className="text-xs text-[var(--text-muted)]">
                  {m}
                  <input
                    className="input mt-0.5 w-full tabular-nums"
                    inputMode="decimal"
                    value={plan[i]}
                    onChange={(e) => setPlan((p) => p.map((v, j) => (j === i ? e.target.value : v)))}
                  />
                </label>
              ))}
            </div>
          )}
        </div>

        <InlineError message={localError ?? error} />
        <div className="flex justify-end gap-2">
          <Button type="button" variant="secondary" onClick={onClose}>
            Batal
          </Button>
          <Button type="submit" loading={saving}>
            Simpan
          </Button>
        </div>
      </form>
    </Dialog>
  );
}
