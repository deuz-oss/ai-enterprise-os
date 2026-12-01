import { FormEvent, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, Trash2 } from "lucide-react";
import { toast } from "sonner";
import { api } from "../api/client";
import { FormField } from "./ui";

/**
 * Kelola template dokumen (Quotation / Agreement / Job Order) langsung dari UI.
 *
 * Dulu form pembuatan dokumen mewajibkan template, tetapi template hanya bisa
 * dibuat "lewat API" -- alur CRM buntu bagi pengguna biasa (QA dogfood
 * 2026-11-30 ISSUE-009). Komponen ini memakai endpoint CRUD template yang
 * sudah ada (`GET/POST/PATCH <endpoint>`), tidak ada backend baru.
 */

export interface TemplateFieldDraft {
  label: string;
  type: string;
  role?: string;
}

interface TemplateRow {
  id: string;
  name: string;
  field_schema?: { key: string; label: string; type: string; role?: string | null }[];
  footer_text: string | null;
  is_active: boolean;
}

const FIELD_TYPES = [
  { value: "text", label: "Teks" },
  { value: "textarea", label: "Teks panjang" },
  { value: "number", label: "Angka" },
  { value: "date", label: "Tanggal" },
];

/** Peran harga untuk cek margin quotation (backend presales/pricing.py). */
export const PRICING_ROLES = [
  { value: "", label: "— bukan harga —" },
  { value: "headcount", label: "Jumlah tenaga kerja" },
  { value: "base_salary", label: "Gaji pokok" },
  { value: "allowance", label: "Tunjangan" },
  { value: "management_fee_pct", label: "Management fee (%)" },
  { value: "management_fee_amount", label: "Management fee (Rp)" },
  { value: "price_per_head", label: "Harga per orang" },
];

/** Key field dari label: "Gaji Pokok (Rp)" -> "gaji_pokok_rp". Unik dalam satu template. */
export function fieldKeysFromLabels(labels: string[]): string[] {
  const seen = new Map<string, number>();
  return labels.map((label) => {
    const base =
      label
        .toLowerCase()
        .normalize("NFKD")
        .replace(/[^a-z0-9]+/g, "_")
        .replace(/^_+|_+$/g, "") || "field";
    const n = seen.get(base) ?? 0;
    seen.set(base, n + 1);
    return n === 0 ? base : `${base}_${n + 1}`;
  });
}

export function TemplateManager({
  endpoint,
  queryKey,
  noun,
  withFields = true,
  withPricingRoles = false,
  starter,
}: {
  /** mis. "/quotation-templates" */
  endpoint: string;
  /** Query key daftar template aktif yang dipakai form dokumen, ikut di-invalidate. */
  queryKey: string;
  /** "quotation", "agreement", ... untuk teks UI. */
  noun: string;
  withFields?: boolean;
  withPricingRoles?: boolean;
  /** Contoh field siap pakai (tombol "Isi contoh"). */
  starter?: TemplateFieldDraft[];
}) {
  const qc = useQueryClient();
  const [open, setOpen] = useState(false);
  const [creating, setCreating] = useState(false);
  const [fields, setFields] = useState<TemplateFieldDraft[]>([{ label: "", type: "text" }]);

  const all = useQuery({
    queryKey: [queryKey, "all"],
    queryFn: () => api.get<TemplateRow[]>(endpoint),
    enabled: open,
  });

  const invalidate = () => {
    void qc.invalidateQueries({ queryKey: [queryKey] });
  };

  const create = useMutation({
    mutationFn: (body: Record<string, unknown>) => api.post<TemplateRow>(endpoint, body),
    onSuccess: (row) => {
      toast.success(`Template "${row.name}" dibuat`);
      setCreating(false);
      setFields([{ label: "", type: "text" }]);
      invalidate();
    },
  });

  const toggleActive = useMutation({
    mutationFn: ({ id, is_active }: { id: string; is_active: boolean }) =>
      api.patch(`${endpoint}/${id}`, { is_active }),
    onSuccess: invalidate,
  });

  function updateField(idx: number, patch: Partial<TemplateFieldDraft>) {
    setFields((prev) => prev.map((f, i) => (i === idx ? { ...f, ...patch } : f)));
  }

  function handleCreate(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    const body: Record<string, unknown> = {
      name: String(form.get("name") ?? "").trim(),
      footer_text: String(form.get("footer_text") ?? "").trim() || null,
    };
    if (withFields) {
      const filled = fields.filter((f) => f.label.trim());
      if (filled.length === 0) {
        toast.error("Tambahkan minimal satu field.");
        return;
      }
      const keys = fieldKeysFromLabels(filled.map((f) => f.label.trim()));
      body.field_schema = filled.map((f, i) => ({
        key: keys[i],
        label: f.label.trim(),
        type: f.type,
        ...(withPricingRoles && f.role ? { role: f.role } : {}),
      }));
    }
    create.mutate(body);
  }

  return (
    <div className="card">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="font-semibold" style={{ color: "var(--text)" }}>
            Template {noun}
          </h2>
          <p className="text-xs" style={{ color: "var(--text-muted)" }}>
            Template menentukan field yang diisi saat membuat {noun} baru.
          </p>
        </div>
        <button type="button" className="btn-secondary text-sm" onClick={() => setOpen((v) => !v)}>
          {open ? "Tutup" : "Kelola template"}
        </button>
      </div>

      {open && (
        <div className="mt-3 space-y-3">
          {(all.data ?? []).length > 0 ? (
            <ul className="divide-y rounded-lg border" style={{ borderColor: "var(--border)" }}>
              {(all.data ?? []).map((t) => (
                <li key={t.id} className="flex flex-wrap items-center justify-between gap-2 px-3 py-2 text-sm">
                  <span style={{ color: "var(--text)" }}>
                    <span className="font-medium">{t.name}</span>
                    {t.field_schema && (
                      <span className="ml-2 text-xs" style={{ color: "var(--text-muted)" }}>
                        {t.field_schema.length} field
                      </span>
                    )}
                    {!t.is_active && <span className="pill p-gray ml-2 text-[10px]">nonaktif</span>}
                  </span>
                  <button
                    type="button"
                    className="btn-secondary py-0.5 text-xs"
                    disabled={toggleActive.isPending}
                    onClick={() => toggleActive.mutate({ id: t.id, is_active: !t.is_active })}
                  >
                    {t.is_active ? "Nonaktifkan" : "Aktifkan"}
                  </button>
                </li>
              ))}
            </ul>
          ) : (
            !all.isLoading && (
              <p className="text-xs" style={{ color: "var(--text-muted)" }}>
                Belum ada template {noun}.
              </p>
            )
          )}

          {!creating ? (
            <button type="button" className="btn text-sm" onClick={() => setCreating(true)}>
              + Template Baru
            </button>
          ) : (
            <form onSubmit={handleCreate} className="space-y-3 rounded-lg border p-3" style={{ borderColor: "var(--border)" }}>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <FormField label="Nama template" required>
                  {(f) => <input {...f} name="name" className="input" placeholder={`mis. ${noun} standar outsourcing`} />}
                </FormField>
                <FormField label="Teks footer" hint="Opsional, tampil di bagian bawah PDF.">
                  {(f) => <input {...f} name="footer_text" className="input" />}
                </FormField>
              </div>

              {withFields && (
                <fieldset className="space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <legend className="text-sm font-medium" style={{ color: "var(--text)" }}>
                      Field yang diisi
                    </legend>
                    {starter && (
                      <button type="button" className="btn-secondary py-0.5 text-xs" onClick={() => setFields(starter)}>
                        Isi contoh
                      </button>
                    )}
                  </div>
                  {fields.map((f, idx) => (
                    <div key={idx} className="flex flex-wrap items-center gap-2">
                      <input
                        aria-label={`Label field ${idx + 1}`}
                        value={f.label}
                        onChange={(e) => updateField(idx, { label: e.target.value })}
                        placeholder="Label, mis. Posisi"
                        className="input min-w-[12rem] flex-1"
                      />
                      <select
                        aria-label={`Jenis field ${idx + 1}`}
                        value={f.type}
                        onChange={(e) => updateField(idx, { type: e.target.value })}
                        className="input w-auto"
                      >
                        {FIELD_TYPES.map((t) => (
                          <option key={t.value} value={t.value}>
                            {t.label}
                          </option>
                        ))}
                      </select>
                      {withPricingRoles && (
                        <select
                          aria-label={`Peran harga field ${idx + 1}`}
                          value={f.role ?? ""}
                          onChange={(e) => updateField(idx, { role: e.target.value || undefined })}
                          className="input w-auto"
                        >
                          {PRICING_ROLES.map((r) => (
                            <option key={r.value} value={r.value}>
                              {r.label}
                            </option>
                          ))}
                        </select>
                      )}
                      <button
                        type="button"
                        aria-label={`Hapus field ${idx + 1}`}
                        className="btn-secondary px-2 py-1"
                        disabled={fields.length === 1}
                        onClick={() => setFields((prev) => prev.filter((_, i) => i !== idx))}
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  ))}
                  <button
                    type="button"
                    className="btn-secondary inline-flex items-center gap-1 py-1 text-xs"
                    onClick={() => setFields((prev) => [...prev, { label: "", type: "text" }])}
                  >
                    <Plus className="h-3.5 w-3.5" /> Tambah field
                  </button>
                </fieldset>
              )}

              <div className="flex gap-2">
                <button type="submit" className="btn" disabled={create.isPending}>
                  Simpan Template
                </button>
                <button type="button" className="btn-secondary" onClick={() => setCreating(false)}>
                  Batal
                </button>
              </div>
            </form>
          )}
        </div>
      )}
    </div>
  );
}
