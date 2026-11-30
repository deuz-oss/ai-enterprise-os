import { PayrollRunReview, type RunReview } from "../components/PayrollRunReview";
import { useMe } from "../api/auth";
import { FormEvent, useMemo, useRef, useState } from "react";
import { AlertCircle, Landmark, ShieldAlert, Users } from "lucide-react";
import { CalloutBlock } from "../components/workspace";
import { toast } from "sonner";
import {
  Button,
  type Column,
  confirmDialog,
  confirmToast,
  currentPeriod,
  CurrencyInput,
  DataTable,
  Dialog,
  EmptyState,
  HeaderCanvas,
  KpiCard,
  PeriodPicker,
  PreflightAlert,
  QueryState,
  StatusPill,
} from "../components/ui";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { EMPLOYEE_LOOKUP_LIMIT, useEmployeeLookup } from "../api/employees";
import { api, downloadFile, formatDateTime, formatRupiah, previewFile } from "../api/client";
import { useClientOptions } from "../api/lookups";
import { useTabParam } from "../lib/tabParam";
import {
  nextStep,
  PAYROLL_STEP_KEYS,
  PAYROLL_STEP_PARAM,
  PAYROLL_STEPS,
  prevStep,
  stepSectionClass,
  type PayrollStep,
} from "../lib/payrollSteps";

interface EmployeeRow {
  id: string;
  employee_no: string;
  full_name: string;
  status: string;
  bank_name: string | null;
  bpjs_kesehatan_valid_until: string | null;
  bpjs_ketenagakerjaan_valid_until: string | null;
}

interface AttendanceRow {
  id: string;
  employee_id: string;
  year: number;
  month: number;
  present_days: number;
  overtime_hours: number;
  client_approved: boolean;
}

interface RunRow {
  id: string;
  year: number;
  month: number;
  run_type: "internal" | "proyek";
  client_id: string | null;
  status: string;
  finalized_at: string | null;
  slip_count: number;
}

// Tahapan run payroll, urutan mengikuti `_ALLOWED_TRANSITIONS` di
// backend/app/modules/payroll/service.py. Dulu baris run menampilkan 3-4 link
// teks sejajar (Generate · Kirim · Finalisasi) tanpa tahu langkah mana yang
// berlaku sekarang -- Finalisasi bahkan muncul saat slip belum dibuat (422).
const RUN_STEPS: Record<RunRow["run_type"], string[]> = {
  internal: ["Generate slip", "Finalisasi", "Payment Request"],
  proyek: ["Generate slip", "Approval klien", "Proses finance", "Finalisasi", "Payment Request"],
};

function runStepIndex(r: RunRow): number {
  const hasSlips = r.slip_count > 0;
  if (r.run_type === "internal") {
    if (r.status === "final") return 2;
    return hasSlips || r.status === "finance_processing" ? 1 : 0;
  }
  switch (r.status) {
    case "submitted_to_client":
      return 1;
    case "client_approved":
      return 2;
    case "finance_processing":
      return 3;
    case "final":
      return 4;
    default: // draft / client_rejected
      return hasSlips ? 1 : 0;
  }
}

/** Navigasi langkah Payroll di layar sempit (< md); di desktop tidak tampil. */
function PayrollStepNav({
  step,
  onChange,
  badges,
}: {
  step: PayrollStep;
  onChange: (s: PayrollStep) => void;
  badges: Partial<Record<PayrollStep, number>>;
}) {
  return (
    <nav
      aria-label="Langkah payroll"
      // Tidak sticky: <main> memakai overflow-x-auto sehingga sticky tidak
      // menempel ke viewport; navigasi bawah ("Lanjut") menutup celahnya.
      className="border-b pb-2 md:hidden"
      style={{ borderColor: "var(--border)" }}
    >
      <ol className="grid grid-cols-4 gap-1">
        {PAYROLL_STEPS.map((s, i) => {
          const active = s.key === step;
          const badge = badges[s.key];
          return (
            <li key={s.key}>
              <button
                type="button"
                onClick={() => onChange(s.key)}
                aria-current={active ? "step" : undefined}
                className={`flex min-h-[44px] w-full flex-col items-center justify-center rounded-lg px-1 text-xs font-medium ${
                  active ? "bg-[var(--accent)] text-[var(--accent-contrast)]" : "text-[var(--text-muted)]"
                }`}
              >
                <span>
                  {i + 1}. {s.label}
                  {badge ? (
                    <span className="ml-1 rounded-full bg-[var(--danger)] px-1.5 text-[10px] text-white">
                      {badge}
                    </span>
                  ) : null}
                </span>
              </button>
            </li>
          );
        })}
      </ol>
    </nav>
  );
}

function PayrollStepFooter({ step, onChange }: { step: PayrollStep; onChange: (s: PayrollStep) => void }) {
  const prev = prevStep(step);
  const next = nextStep(step);
  const label = (k: PayrollStep) => PAYROLL_STEPS.find((s) => s.key === k)?.label;
  return (
    <div className="flex items-center justify-between gap-2 md:hidden">
      {prev ? (
        <button type="button" className="btn-secondary min-h-[44px]" onClick={() => onChange(prev)}>
          ← {label(prev)}
        </button>
      ) : (
        <span />
      )}
      {next && (
        <button type="button" className="btn min-h-[44px]" onClick={() => onChange(next)}>
          Lanjut: {label(next)} →
        </button>
      )}
    </div>
  );
}

function RunSteps({ run }: { run: RunRow }) {
  const steps = RUN_STEPS[run.run_type];
  const current = runStepIndex(run);
  return (
    <div className="mt-1 flex items-center gap-1.5" title={steps.join(" → ")}>
      <div className="flex gap-0.5" aria-hidden="true">
        {steps.map((step, i) => (
          <span
            key={step}
            className="h-1.5 w-4 rounded-full"
            style={{ backgroundColor: i <= current ? "var(--accent)" : "var(--border)" }}
          />
        ))}
      </div>
      <span className="text-xs" style={{ color: "var(--th-color)" }}>
        Langkah {current + 1}/{steps.length}: {steps[current]}
      </span>
    </div>
  );
}

interface SlipRow {
  id: string;
  employee_id: string;
  base_salary: number;
  allowance: number;
  overtime_hours: number;
  overtime_amount: number;
  deductions: number;
  gross: number;
  tax_pph21: number;
  net_pay: number;
}

interface BpjsRow {
  employee_id: string;
  full_name: string;
  bpjs_kesehatan_no: string | null;
  bpjs_ketenagakerjaan_no: string | null;
  salary_kesehatan: number;
  breakdown: Record<string, number>;
  employer_total: number;
  employee_total: number;
  grand_total: number;
}

interface BpjsRecap {
  year: number;
  month: number;
  rows: BpjsRow[];
  summary: { employer_total: number; employee_total: number; grand_total: number };
}

interface SaltabComp {
  id: string;
  ctype: "earnings" | "deduction" | "passthrough";
  code: string;
  name: string;
  amount: number;
  source: string;
  notes: string | null;
}

interface SaltabRow {
  payslip_id: string;
  employee_id: string;
  employee_name: string;
  components: SaltabComp[];
  total_earnings: number;
  total_deductions: number;
  total_passthrough: number;
}

interface SalaryHold {
  id: string;
  employee_id: string;
  held_payslip_id: string;
  released_payslip_id: string | null;
  amount: number;
  reason: string;
  status: "held" | "released";
  held_at: string;
  released_at: string | null;
}

// Preset komponen Saltab tambahan (Bonus/Insentif/THR/dst, gap 2026-09-06) --
// murni bantuan dropdown, backend terima ctype/code/name apa saja.
const SALTAB_COMPONENT_PRESETS: { code: string; name: string; ctype: "earnings" | "deduction" }[] = [
  { code: "bonus", name: "Bonus", ctype: "earnings" },
  { code: "insentif", name: "Insentif", ctype: "earnings" },
  { code: "thr", name: "THR", ctype: "earnings" },
  { code: "kompensasi_uuck", name: "Kompensasi UUCK", ctype: "earnings" },
  { code: "reimbursement", name: "Reimbursement", ctype: "earnings" },
  { code: "perdin", name: "Perjalanan Dinas", ctype: "earnings" },
  { code: "kasbon", name: "Kasbon (Cash Advance)", ctype: "deduction" },
  { code: "lainnya", name: "", ctype: "earnings" },
];

// Kode komponen yang tombol hapusnya TIDAK boleh muncul: hasil `generate_slips`
// (bukan dari "+ Tambah Komponen", walau `source`-nya terlanjur "manual"
// akibat pernah di-override lewat tombol "edit") DAN komponen tahan/cairkan
// gaji (harus lewat alur "Cairkan" di badge, bukan dihapus langsung --
// menghapusnya langsung akan meninggalkan SalaryHold "held" tanpa jejak).
const _CORE_COMPONENT_CODES = new Set([
  "gaji_pokok",
  "tunjangan",
  "lembur",
  "pph21",
  "potongan_lain",
  "admin_bank",
  "bpjs_kesehatan_py",
  "jht_py",
  "jp_py",
  "bpjs_employer",
  "tahan_gaji",
  "pencairan_gaji_ditahan",
]);

/** Badge "gaji tertahan" + tombol cairkan — satu query per karyawan (wajar,
 * jumlah karyawan per run tidak besar), dipakai di dalam baris SaltabTable. */
function HeldSalaryBadge({
  employeeId,
  targetPayslipId,
  runId,
}: {
  employeeId: string;
  targetPayslipId: string;
  runId: string | null;
}) {
  const qc = useQueryClient();
  const { data: holds } = useQuery({
    queryKey: ["salary-holds", employeeId, "held"],
    queryFn: () =>
      api.get<SalaryHold[]>(`/payroll/employees/${employeeId}/holds?status=held`),
  });
  const release = useMutation({
    meta: { errorHandled: true },
    mutationFn: (holdId: string) =>
      api.post(`/payroll/slips/${targetPayslipId}/holds/${holdId}/release`, {}),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["salary-holds", employeeId, "held"] });
      qc.invalidateQueries({ queryKey: ["saltab", runId] });
      qc.invalidateQueries({ queryKey: ["slips", runId] });
    },
  });
  if (!holds || holds.length === 0) return null;
  return (
    <>
      {holds.map((h) => (
        <span key={h.id} className="pill p-yellow inline-flex items-center gap-1">
          Gaji tertahan: {formatRupiah(h.amount)}
          <button
            onClick={() => release.mutate(h.id)}
            disabled={release.isPending}
            className="ml-1 font-medium underline hover:opacity-80"
            title={h.reason}
          >
            Cairkan
          </button>
        </span>
      ))}
      {release.error && (
        <span className="text-red-600 dark:text-red-400">{(release.error as Error).message}</span>
      )}
    </>
  );
}

function SaltabTable({ runId }: { runId: string | null }) {
  const qc = useQueryClient();
  const [editing, setEditing] = useState<string | null>(null);
  const [addingComponentFor, setAddingComponentFor] = useState<string | null>(null);
  const [holdingFor, setHoldingFor] = useState<string | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const saltabQuery = useQuery({
    queryKey: ["saltab", runId],
    queryFn: () => api.get<SaltabRow[]>(`/payroll/runs/${runId}/saltab`),
    enabled: Boolean(runId),
  });
  const rows = saltabQuery.data;
  const saveAmount = useMutation({
    meta: { errorHandled: true },
    mutationFn: ({ id, amount }: { id: string; amount: number }) =>
      api.patch(`/payroll/saltab/components/${id}`, { amount }),
    onSuccess: () => {
      setEditing(null);
      qc.invalidateQueries({ queryKey: ["saltab", runId] });
      qc.invalidateQueries({ queryKey: ["slips", runId] });
    },
  });
  const addComponent = useMutation({
    meta: { errorHandled: true },
    mutationFn: ({
      payslipId,
      ctype,
      code,
      name,
      amount,
    }: {
      payslipId: string;
      ctype: string;
      code: string;
      name: string;
      amount: number;
    }) => api.post(`/payroll/slips/${payslipId}/components`, { ctype, code, name, amount }),
    onSuccess: () => {
      setAddingComponentFor(null);
      qc.invalidateQueries({ queryKey: ["saltab", runId] });
      qc.invalidateQueries({ queryKey: ["slips", runId] });
    },
  });
  const deleteComponent = useMutation({
    meta: { errorHandled: true },
    mutationFn: (componentId: string) =>
      api.delete(`/payroll/saltab/components/${componentId}`),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["saltab", runId] });
      qc.invalidateQueries({ queryKey: ["slips", runId] });
    },
  });
  const createHold = useMutation({
    meta: { errorHandled: true },
    mutationFn: ({
      payslipId,
      amount,
      reason,
    }: {
      payslipId: string;
      amount: number;
      reason: string;
    }) => api.post(`/payroll/slips/${payslipId}/holds`, { amount, reason }),
    onSuccess: () => {
      setHoldingFor(null);
      qc.invalidateQueries({ queryKey: ["saltab", runId] });
      qc.invalidateQueries({ queryKey: ["slips", runId] });
      qc.invalidateQueries({ queryKey: ["salary-holds"] });
    },
  });
  const sendPayslip = useMutation({
    meta: { errorHandled: true },
    mutationFn: (employeeId: string) =>
      api.post(`/payroll/runs/${runId}/employees/${employeeId}/send-payslip-email`),
  });
  const previewPayslip = useMutation({
    meta: { errorHandled: true },
    mutationFn: (employeeId: string) =>
      previewFile(`/payroll/runs/${runId}/employees/${employeeId}/payslip/pdf`),
    onSuccess: setPreviewUrl,
  });
  function closePreview() {
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setPreviewUrl(null);
  }
  const err = (saveAmount.error ??
    addComponent.error ??
    deleteComponent.error ??
    createHold.error ??
    previewPayslip.error ??
    sendPayslip.error) as Error | null;

  if (!runId)
    return (
      <p className="p-4 text-sm" style={{ color: "var(--text-muted)" }}>
        Pilih payroll run (klik "Lihat Slip") untuk melihat grid Saltab.
      </p>
    );
  // Dulu cuma teks "Memuat..." dan error query tidak dirender sama sekali
  // (grid kosong terbaca "belum ada slip").
  if (saltabQuery.isPending || saltabQuery.isError)
    return (
      <div className="px-4">
        <QueryState query={saltabQuery} compact>
          {null}
        </QueryState>
      </div>
    );

  return (
    <>
    <div className="divide-y" style={{ borderColor: "var(--border)" }}>
      {(rows ?? []).map((row) => (
        <div key={row.payslip_id} className="px-4 py-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-1.5">
              <p className="text-sm font-medium" style={{ color: "var(--text)" }}>{row.employee_name}</p>
              <HeldSalaryBadge
                employeeId={row.employee_id}
                targetPayslipId={row.payslip_id}
                runId={runId}
              />
            </div>
            <div className="flex items-center gap-2">
              <button
                onClick={() =>
                  setAddingComponentFor(addingComponentFor === row.payslip_id ? null : row.payslip_id)
                }
                className="cursor-pointer text-xs font-medium hover:opacity-80"
                style={{ color: "var(--accent)" }}
              >
                + Tambah Komponen
              </button>
              <button
                onClick={() => setHoldingFor(holdingFor === row.payslip_id ? null : row.payslip_id)}
                className="cursor-pointer text-xs font-medium hover:opacity-80"
                style={{ color: "var(--accent)" }}
              >
                Tahan Gaji
              </button>
              <button
                onClick={() =>
                  downloadFile(`/payroll/runs/${runId}/bukti-potong/${row.employee_id}/pdf`)
                }
                className="cursor-pointer text-xs font-medium hover:opacity-80"
                style={{ color: "var(--accent)" }}
                title="Unduh Bukti Potong PPh 21 karyawan ini"
              >
                Bukti Potong PPh 21
              </button>
              <button
                onClick={() => previewPayslip.mutate(row.employee_id)}
                disabled={previewPayslip.isPending}
                className="cursor-pointer text-xs font-medium hover:opacity-80"
                style={{ color: "var(--accent)" }}
                title="Pratinjau slip gaji karyawan ini"
              >
                Preview Slip Gaji
              </button>
              <button
                onClick={() =>
                  confirmDialog({
                    title: "Kirim slip gaji via email?",
                    message: `Slip gaji ${row.employee_name} akan dikirim ke email karyawan. Email yang sudah terkirim tidak bisa ditarik kembali.`,
                    confirmLabel: "Kirim Email",
                    tone: "primary",
                    onConfirm: () =>
                      sendPayslip.mutate(row.employee_id, {
                        onSuccess: () => toast.success(`Slip gaji ${row.employee_name} terkirim`),
                      }),
                  })
                }
                disabled={sendPayslip.isPending}
                className="cursor-pointer text-xs font-medium hover:opacity-80"
                style={{ color: "var(--accent)" }}
                title="Kirim payslip ke email karyawan ini"
              >
                Kirim Payslip
              </button>
            </div>
          </div>
          {/* Pengecualian sengaja dari DataTable: grid per karyawan dengan edit
              nominal inline. Lebar kolom tetap (w-40/w-32) melebar di 390px ->
              area gulir yang bisa difokus. */}
          <div
            className="mt-1 overflow-x-auto"
            role="region"
            aria-label={`Komponen gaji ${row.employee_name}`}
            tabIndex={0}
          >
          <table className="w-full text-xs">
            <caption className="sr-only">Komponen gaji {row.employee_name}</caption>
            {/* Header hanya untuk screen reader -- tampilan grid tetap ringkas. */}
            <thead className="sr-only">
              <tr>
                <th scope="col">Komponen</th>
                <th scope="col">Jenis</th>
                <th scope="col">Nominal</th>
                <th scope="col">Aksi</th>
              </tr>
            </thead>
            <tbody>
              {row.components.map((c) => (
                <tr key={c.id}>
                  <th
                    scope="row"
                    className="py-0.5 pr-2 text-left font-normal capitalize"
                    style={{ color: "var(--th-color)" }}
                  >
                    {c.name}
                    {c.source === "manual" && (
                      <span className="ml-1 pill p-indigo">manual</span>
                    )}
                  </th>
                  <td className="py-0.5 pr-2 text-xs uppercase" style={{ color: "var(--th-color)" }}>
                    {c.ctype}
                  </td>
                  <td className="num w-40 py-0.5">
                    {editing === c.id ? null : formatRupiah(c.amount)}
                  </td>
                  <td className="w-32 py-0.5 pl-2 text-right">
                    {editing === c.id ? (
                      <form
                        className="flex justify-end gap-1"
                        onSubmit={(e) => {
                          e.preventDefault();
                          const f = new FormData(e.currentTarget);
                          saveAmount.mutate({
                            id: c.id,
                            amount: Number(f.get("amount") || 0),
                          });
                        }}
                      >
                        <CurrencyInput
                          name="amount"
                          defaultValue={c.amount}
                          aria-label={`Nominal ${c.name} (rupiah)`}
                          className="input w-28 px-1 py-0.5 text-right"
                        />
                        <button className="btn-secondary px-1.5 py-0.5" aria-label="Simpan nominal">
                          ✓
                        </button>
                      </form>
                    ) : (
                      <span className="inline-flex gap-2">
                        {/* Nominal tahan/cairkan wajib sama dgn data SalaryHold -- backend menolak (409). */}
                        {c.code !== "tahan_gaji" && c.code !== "pencairan_gaji_ditahan" && (
                          <button
                            onClick={() => setEditing(c.id)}
                            style={{ color: "var(--accent)" }}
                            className="hover:opacity-80"
                            title="Override manual"
                            aria-label={`Ubah ${c.name}`}
                          >
                            edit
                          </button>
                        )}
                        {c.source === "manual" && !_CORE_COMPONENT_CODES.has(c.code) && (
                          <button
                            onClick={() =>
                              confirmToast(`Hapus komponen "${c.name}"?`, () =>
                                deleteComponent.mutate(c.id)
                              )
                            }
                            disabled={deleteComponent.isPending}
                            className="hover:underline"
                            style={{ color: "var(--danger)" }}
                            aria-label={`Hapus ${c.name}`}
                          >
                            hapus
                          </button>
                        )}
                      </span>
                    )}
                  </td>
                </tr>
              ))}
              <tr className="font-semibold">
                <th scope="row" className="pt-1 text-left">THP</th>
                <td />
                <td className="num pt-1">
                  {formatRupiah(row.total_earnings - row.total_deductions)}
                </td>
                <td />
              </tr>
              {row.total_passthrough > 0 && (
                <tr style={{ color: "var(--th-color)" }}>
                  <th scope="row" className="pr-2 text-left font-normal" colSpan={2}>
                    + BPJS perusahaan (pass-through, ditagih ke klien)
                  </th>
                  <td className="num">{formatRupiah(row.total_passthrough)}</td>
                  <td />
                </tr>
              )}
            </tbody>
          </table>
          </div>

          {addingComponentFor === row.payslip_id && (
            <form
              className="mt-2 flex flex-wrap items-end gap-2 rounded-lg p-2"
              style={{ backgroundColor: "var(--hover)" }}
              onSubmit={(e) => {
                e.preventDefault();
                const f = new FormData(e.currentTarget);
                const presetCode = String(f.get("preset") || "");
                const preset = SALTAB_COMPONENT_PRESETS.find((p) => p.code === presetCode);
                if (!preset) return;
                const name = presetCode === "lainnya" ? String(f.get("custom_name") || "") : preset.name;
                if (!name) return;
                addComponent.mutate({
                  payslipId: row.payslip_id,
                  ctype: String(f.get("ctype") || preset.ctype),
                  code: presetCode,
                  name,
                  amount: Number(f.get("amount") || 0),
                });
              }}
            >
              <select name="preset" defaultValue="" required className="input py-1 text-xs">
                <option value="" disabled>
                  -- Pilih komponen --
                </option>
                {SALTAB_COMPONENT_PRESETS.map((p) => (
                  <option key={p.code} value={p.code}>
                    {p.code === "lainnya" ? "Lainnya (nama bebas)" : p.name}
                  </option>
                ))}
              </select>
              <input
                name="custom_name"
                placeholder="Nama komponen (kalau pilih Lainnya)"
                className="input py-1 text-xs"
              />
              <select name="ctype" defaultValue="earnings" className="input py-1 text-xs">
                <option value="earnings">Earnings (menambah THP)</option>
                <option value="deduction">Deduction (mengurangi THP)</option>
              </select>
              <CurrencyInput
                name="amount"
                required
                placeholder="Nominal"
                aria-label="Nominal komponen (rupiah)"
                className="input w-32 py-1 text-xs"
              />
              <Button size="sm" type="submit" loading={addComponent.isPending}>
                Tambah
              </Button>
              <button
                type="button"
                onClick={() => setAddingComponentFor(null)}
                className="text-xs"
                style={{ color: "var(--th-color)" }}
              >
                Batal
              </button>
            </form>
          )}

          {holdingFor === row.payslip_id && (
            <form
              className="mt-2 flex flex-wrap items-end gap-2 rounded-lg p-2"
              style={{ backgroundColor: "var(--hover)" }}
              onSubmit={(e) => {
                e.preventDefault();
                const f = new FormData(e.currentTarget);
                createHold.mutate({
                  payslipId: row.payslip_id,
                  amount: Number(f.get("amount") || 0),
                  reason: String(f.get("reason") || ""),
                });
              }}
            >
              <CurrencyInput
                name="amount"
                required
                placeholder="Nominal ditahan"
                aria-label="Nominal gaji ditahan (rupiah)"
                className="input w-32 py-1 text-xs"
              />
              <input
                name="reason"
                required
                placeholder="Alasan (mis. menunggu pengembalian aset)"
                className="input flex-1 py-1 text-xs"
              />
              <Button size="sm" type="submit" loading={createHold.isPending}>
                Tahan
              </Button>
              <button
                type="button"
                onClick={() => setHoldingFor(null)}
                className="text-xs"
                style={{ color: "var(--th-color)" }}
              >
                Batal
              </button>
            </form>
          )}
        </div>
      ))}
      {rows?.length === 0 && <EmptyState title="Belum ada slip pada run ini." compact />}
      {err && (
        <p className="px-4 pb-3 text-sm" role="alert" style={{ color: "var(--danger)" }}>
          {err.message}
        </p>
      )}
    </div>
    {previewUrl && (
      <Dialog title="Preview Slip Gaji" onClose={closePreview} size="lg" bodyClassName="p-0">
        <iframe src={previewUrl} title="Preview Slip Gaji" className="block h-[75vh] w-full" />
      </Dialog>
    )}
    </>
  );
}

export default function Payroll() {
  const qc = useQueryClient();
  // Dulu hardcode { year: 2026, month: 8 } -- halaman selalu terbuka di Agustus 2026.
  const [period, setPeriod] = useState(currentPeriod);
  const [selectedRunId, setSelectedRunId] = useState<string | null>(null);
  // Audit 2026-11-11 Phase 4: alur per langkah di layar sempit (?langkah=).
  const [step, setStepRaw] = useTabParam<PayrollStep>(PAYROLL_STEP_KEYS, "siapkan", PAYROLL_STEP_PARAM);
  const setStep = (s: PayrollStep) => {
    setStepRaw(s);
    window.scrollTo({ top: 0 });
  };
  const [runType, setRunType] = useState<"internal" | "proyek">("internal");
  const [createClientId, setCreateClientId] = useState("");
  const [clientLink, setClientLink] = useState<{ link: string; expires: string } | null>(null);

  const { data: clients } = useClientOptions();

  const {
    data: employees,
    total: employeesTotal,
    truncated: employeesTruncated,
  } = useEmployeeLookup<EmployeeRow>();
  const attendanceQuery = useQuery({
    queryKey: ["attendance", period],
    queryFn: () =>
      api.get<AttendanceRow[]>(
        `/payroll/attendance?year=${period.year}&month=${period.month}`
      ),
  });
  const attendance = attendanceQuery.data;
  const runsQuery = useQuery({
    queryKey: ["runs"],
    queryFn: () => api.get<RunRow[]>("/payroll/runs"),
  });
  const runs = runsQuery.data;
  // Query key "me" sama dengan Layout.tsx/Dashboard.tsx -- react-query
  // dedupe otomatis, cuma baca cache yang sama untuk sapaan nama (DES-004).
  const { data: me } = useMe();
  const slipsQuery = useQuery({
    queryKey: ["slips", selectedRunId],
    queryFn: () => api.get<SlipRow[]>(`/payroll/runs/${selectedRunId}/slips`),
    enabled: Boolean(selectedRunId),
  });
  const slips = slipsQuery.data;
  const bpjsQuery = useQuery({
    queryKey: ["bpjs", period],
    queryFn: () =>
      api.get<BpjsRecap>(`/bpjs/contributions/${period.year}/${period.month}`),
  });
  const bpjsRecap = bpjsQuery.data;
  const bpjsColumns: Column<BpjsRow>[] = [
    {
      key: "name",
      header: "Karyawan",
      className: "font-medium",
      cell: (r) => r.full_name,
      sortValue: (r) => r.full_name,
      footer: "Total",
    },
    {
      key: "no_tk",
      header: "No BPJS TK",
      className: "font-mono text-xs",
      cell: (r) => r.bpjs_ketenagakerjaan_no ?? "-",
    },
    {
      key: "salary",
      header: "Gaji Kes (cap)",
      numeric: true,
      cell: (r) => formatRupiah(r.salary_kesehatan),
      sortValue: (r) => r.salary_kesehatan,
    },
    {
      key: "employer",
      header: "Iuran Perusahaan",
      numeric: true,
      cell: (r) => formatRupiah(r.employer_total),
      sortValue: (r) => r.employer_total,
      footer: formatRupiah(bpjsRecap?.summary.employer_total ?? 0),
    },
    {
      key: "employee",
      header: "Potongan Karyawan",
      numeric: true,
      className: "text-rose-700 dark:text-rose-400",
      cell: (r) => `-${formatRupiah(r.employee_total)}`,
      sortValue: (r) => r.employee_total,
      footer: `-${formatRupiah(bpjsRecap?.summary.employee_total ?? 0)}`,
    },
    {
      key: "total",
      header: "Total",
      numeric: true,
      className: "font-semibold",
      cell: (r) => formatRupiah(r.grand_total),
      sortValue: (r) => r.grand_total,
      footer: formatRupiah(bpjsRecap?.summary.grand_total ?? 0),
    },
  ];

  // Sinyal anomali NYATA (bukan 3 contoh ilustratif di spec -- PPh21 salah
  // hitung/NPWP kedaluwarsa/NIK duplikat tidak punya data pendukung di
  // backend, dikonfirmasi lewat investigasi & keputusan eksplisit sebelum
  // implementasi ini). Semua dihitung dari data yang SUDAH di-fetch di atas.
  const [alertDismissed, setAlertDismissed] = useState(false);
  const infoCardsRef = useRef<HTMLDivElement>(null);
  const activeEmployees = (employees ?? []).filter((e) => e.status === "aktif");
  const today = new Date();
  const missingBankEmployees = activeEmployees.filter((e) => !e.bank_name);
  const expiredBpjsEmployees = activeEmployees.filter((e) => {
    const kes = e.bpjs_kesehatan_valid_until ? new Date(e.bpjs_kesehatan_valid_until) : null;
    const tk = e.bpjs_ketenagakerjaan_valid_until ? new Date(e.bpjs_ketenagakerjaan_valid_until) : null;
    return (kes !== null && kes < today) || (tk !== null && tk < today);
  });
  const negativeNetPaySlips = (slips ?? []).filter((s) => Number(s.net_pay) < 0);
  const totalAnomalies = missingBankEmployees.length + expiredBpjsEmployees.length + negativeNetPaySlips.length;

  const invalidateAll = () => {
    qc.invalidateQueries({ queryKey: ["attendance"] });
    qc.invalidateQueries({ queryKey: ["runs"] });
    qc.invalidateQueries({ queryKey: ["slips"] });
  };

  const upsertAttendance = useMutation({
    mutationFn: (body: Record<string, unknown>) => api.post("/payroll/attendance", body),
    onSuccess: invalidateAll,
  });
  const approveAttendance = useMutation({
    mutationFn: ({ id, approved }: { id: string; approved: boolean }) =>
      api.patch(`/payroll/attendance/${id}/client-approval?approved=${approved}`, {}),
    onSuccess: invalidateAll,
  });
  const createRun = useMutation({
    mutationFn: (body: Record<string, unknown>) => api.post("/payroll/runs", body),
    onSuccess: invalidateAll,
  });
  const generateSlips = useMutation({
    mutationFn: (runId: string) =>
      api.post(`/payroll/runs/${runId}/generate`, {
        allowance: 0,
        deductions: 0,
        overtime_rate: 50000,
      }),
    onSuccess: invalidateAll,
  });
  const finalizeRun = useMutation({
    meta: { errorHandled: true },
    mutationFn: (runId: string) => api.post(`/payroll/runs/${runId}/finalize`, {}),
    onSuccess: invalidateAll,
  });
  // Finalisasi tidak bisa dibatalkan (tidak ada reopen di backend) dan memposting
  // jurnal otomatis -- wajib dialog modal + ketik periode, bukan klik langsung.
  /** Satu tombol untuk langkah berikutnya run ini (lihat RUN_STEPS). */
  function renderNextAction(r: RunRow) {
    const editable = r.status === "draft" || (r.run_type === "proyek" && r.status === "client_rejected");
    if (editable && r.slip_count === 0) {
      return (
        <Button size="sm" disabled={generateSlips.isPending} onClick={() => generateSlips.mutate(r.id)}>
          Generate Slip
        </Button>
      );
    }
    if (editable && r.run_type === "proyek") {
      return (
        <Button
          size="sm"
          disabled={submitToClient.isPending}
          onClick={() =>
            submitToClient.mutate(r.id, {
              onSuccess: (d) => setClientLink({ link: d.link, expires: d.expires_at }),
            })
          }
        >
          {r.status === "client_rejected" ? "Kirim Ulang ke Klien" : "Kirim ke Klien"}
        </Button>
      );
    }
    if ((editable && r.run_type === "internal") || r.status === "finance_processing") {
      return (
        <Button
          size="sm"
          variant="danger"
          disabled={finalizeRun.isPending || reviewingRunId === r.id}
          onClick={() => askFinalize(r)}
        >
          {reviewingRunId === r.id ? "Meninjau…" : "Finalisasi…"}
        </Button>
      );
    }
    if (r.status === "client_approved") {
      return (
        <Button size="sm" disabled={startProcessing.isPending} onClick={() => startProcessing.mutate(r.id)}>
          Mulai Proses Finance
        </Button>
      );
    }
    if (r.status === "submitted_to_client") {
      return (
        <span className="text-xs" style={{ color: "var(--th-color)" }}>
          Menunggu keputusan klien
        </span>
      );
    }
    if (r.status === "final") {
      return (
        <Button
          size="sm"
          variant="secondary"
          disabled={createPr.isPending}
          title="Ajukan Payment Request pembayaran gaji"
          onClick={() =>
            createPr.mutate(
              { payroll_run_id: r.id, pr_type: r.run_type },
              { onSuccess: () => window.location.assign("/payment-requests") }
            )
          }
        >
          + Payment Request
        </Button>
      );
    }
    return null;
  }

  // Tinjauan dulu (Phase 6 audit): dialog Finalisasi menampilkan perubahan
  // dibanding run final sebelumnya. Gagal memuat tinjauan tidak memblokir.
  const [reviewingRunId, setReviewingRunId] = useState<string | null>(null);
  async function askFinalize(r: RunRow) {
    const period = `${r.month}/${r.year}`;
    setReviewingRunId(r.id);
    let review: RunReview | null = null;
    try {
      review = await api.get<RunReview>(`/payroll/runs/${r.id}/review`);
    } catch {
      review = null;
    } finally {
      setReviewingRunId(null);
    }
    confirmDialog({
      title: `Finalisasi payroll ${period}?`,
      message:
        "Run akan dikunci, slip gaji tidak bisa diubah lagi, dan jurnal payroll diposting otomatis ke akuntansi. Tindakan ini tidak bisa dibatalkan.",
      details: review ? (
        <PayrollRunReview review={review} />
      ) : (
        <p className="text-sm" style={{ color: "var(--th-color)" }}>
          Tinjauan otomatis gagal dimuat -- periksa slip secara manual sebelum melanjutkan.
        </p>
      ),
      confirmLabel: "Finalisasi & Kunci",
      requireText: period,
      onConfirm: () =>
        finalizeRun.mutate(r.id, {
          onSuccess: () => toast.success(`Payroll ${period} difinalisasi`),
          onError: (e) => toast.error(`Gagal finalisasi: ${(e as Error).message}`),
        }),
    });
  }
  const submitToClient = useMutation({
    mutationFn: (runId: string) =>
      api.post<{ status: string; expires_at: string; link: string }>(
        `/payroll/runs/${runId}/submit-to-client`,
        { days: 14 }
      ),
    onSuccess: (data) => {
      setClientLink({ link: data.link, expires: data.expires_at });
      invalidateAll();
    },
  });
  const startProcessing = useMutation({
    mutationFn: (runId: string) => api.post(`/payroll/runs/${runId}/start-processing`, {}),
    onSuccess: invalidateAll,
  });
  const createPr = useMutation({
    mutationFn: (body: Record<string, unknown>) =>
      api.post<{ pr_number: string }>("/payment-requests", body),
  });
  const [showSendSaltab, setShowSendSaltab] = useState(false);
  const sendSaltabToClient = useMutation({
    meta: { errorHandled: true },
    mutationFn: ({ runId, recipientEmail }: { runId: string; recipientEmail: string }) =>
      api.post(`/payroll/runs/${runId}/send-to-client`, { recipient_email: recipientEmail }),
    onSuccess: () => setShowSendSaltab(false),
  });

  function handleAttendance(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    upsertAttendance.mutate({
      employee_id: form.get("employee_id"),
      year: period.year,
      month: period.month,
      present_days: Number(form.get("present_days") || 0),
      overtime_hours: Number(form.get("overtime_hours") || 0),
    });
  }

  // ---------- Tabel (DataTable) ----------
  const employeeName = (id: string) => employees?.find((e) => e.id === id)?.full_name ?? "-";
  const attendanceColumns: Column<AttendanceRow>[] = [
    {
      key: "name",
      header: "Karyawan",
      cell: (a) => employeeName(a.employee_id),
      sortValue: (a) => employeeName(a.employee_id),
    },
    { key: "present", header: "Hadir", numeric: true, cell: (a) => a.present_days, sortValue: (a) => a.present_days },
    {
      key: "overtime",
      header: "Lembur",
      numeric: true,
      cell: (a) => a.overtime_hours,
      sortValue: (a) => a.overtime_hours,
    },
    {
      key: "approval",
      header: "Approval Klien",
      sortValue: (a) => (a.client_approved ? 1 : 0),
      cell: (a) =>
        a.client_approved ? (
          <span className="pill p-green">disetujui</span>
        ) : (
          <button
            onClick={() => approveAttendance.mutate({ id: a.id, approved: true })}
            disabled={approveAttendance.isPending}
            className="btn-secondary text-xs"
          >
            Setujui
          </button>
        ),
    },
  ];

  const runColumns: Column<RunRow>[] = [
    {
      key: "period",
      header: "Periode",
      className: "font-medium",
      cell: (r) => `${String(r.month).padStart(2, "0")}/${r.year}`,
      sortValue: (r) => r.year * 100 + r.month,
    },
    {
      key: "type",
      header: "Jenis / Klien",
      className: "text-xs",
      cell: (r) =>
        r.run_type === "proyek"
          ? `Proyek · ${clients?.find((c) => c.id === r.client_id)?.name ?? "klien"}`
          : "Internal",
    },
    {
      key: "status",
      header: "Status",
      cell: (r) => (
        <>
          <StatusPill domain="payroll_run" status={r.status} />
          <RunSteps run={r} />
        </>
      ),
    },
    {
      key: "aksi",
      header: "Aksi",
      cell: (r) => (
        <div className="flex flex-wrap items-center gap-2">
          {renderNextAction(r)}
          <button
            onClick={() => {
              setSelectedRunId(r.id);
              // Di layar sempit slip ada di langkah berikutnya; di desktop
              // `?langkah=` tidak berpengaruh pada tampilan.
              if (window.matchMedia("(max-width: 767px)").matches) setStep("slip");
            }}
            className="btn-ghost text-xs"
            title="Lihat slip gaji & grid Saltab run ini"
          >
            Lihat Slip
          </button>
          {r.slip_count > 0 &&
            (r.status === "draft" || (r.run_type === "proyek" && r.status === "client_rejected")) && (
              <button
                onClick={() => generateSlips.mutate(r.id)}
                disabled={generateSlips.isPending}
                className="btn-ghost text-xs"
                title="Hanya menambah slip untuk karyawan aktif yang belum punya slip; slip yang sudah ada tidak diubah."
              >
                Generate lagi
              </button>
            )}
        </div>
      ),
    },
  ];

  const slipSum = (key: "base_salary" | "gross" | "tax_pph21" | "net_pay") =>
    (slips ?? []).reduce((sum, s) => sum + Number(s[key]), 0);
  const slipColumns: Column<SlipRow>[] = [
    {
      key: "name",
      header: "Karyawan",
      cell: (s) => employeeName(s.employee_id),
      sortValue: (s) => employeeName(s.employee_id),
      footer: "Total",
    },
    {
      key: "base",
      header: "Gaji Pokok",
      numeric: true,
      cell: (s) => formatRupiah(Number(s.base_salary)),
      sortValue: (s) => Number(s.base_salary),
      footer: formatRupiah(slipSum("base_salary")),
    },
    {
      key: "overtime",
      header: "Lembur",
      numeric: true,
      cell: (s) => (s.overtime_hours > 0 ? formatRupiah(Number(s.overtime_amount)) : "-"),
      sortValue: (s) => Number(s.overtime_amount),
    },
    {
      key: "gross",
      header: "Bruto",
      numeric: true,
      cell: (s) => formatRupiah(Number(s.gross)),
      sortValue: (s) => Number(s.gross),
      footer: formatRupiah(slipSum("gross")),
    },
    {
      key: "tax",
      header: "PPh21 (TER)",
      numeric: true,
      className: "text-rose-700 dark:text-rose-400",
      cell: (s) => `-${formatRupiah(Number(s.tax_pph21))}`,
      sortValue: (s) => Number(s.tax_pph21),
      footer: `-${formatRupiah(slipSum("tax_pph21"))}`,
    },
    {
      key: "net",
      header: "Diterima",
      numeric: true,
      className: "font-semibold",
      sortValue: (s) => Number(s.net_pay),
      footer: formatRupiah(slipSum("net_pay")),
      cell: (s) =>
        Number(s.net_pay) < 0 ? (
          <>
            <span className="text-amber-700 dark:text-amber-400">{formatRupiah(Number(s.net_pay))}*</span>
            <div className="text-[11px] font-normal text-amber-700 dark:text-amber-400">(Net Pay Negatif)</div>
          </>
        ) : (
          <span className="text-emerald-700 dark:text-emerald-400">{formatRupiah(Number(s.net_pay))}</span>
        ),
    },
  ];

  return (
    <div className="space-y-4">
      <HeaderCanvas
        name={me?.full_name?.split(" ")[0]}
        headline="Payroll"
        subtext={`${activeEmployees.length} karyawan aktif · ${runs?.length ?? 0} run tercatat`}
        showRangePicker={false}
        actions={
        // flex-wrap: di 390 px pemilih jenis & tombol Run Payroll dulu
        // terdorong keluar layar (terpotong oleh overflow-x halaman).
        <div className="flex flex-wrap items-center gap-2">
          <PeriodPicker value={period} onChange={setPeriod} label="periode payroll" />
          <select
            value={runType}
            onChange={(e) => setRunType(e.target.value as "internal" | "proyek")}
            className="input w-auto"
            title="Jenis payroll"
            aria-label="Jenis payroll"
          >
            <option value="internal">Internal</option>
            <option value="proyek">Proyek (per klien)</option>
          </select>
          {runType === "proyek" && (
            <select
              onChange={(e) => setCreateClientId(e.target.value)}
              defaultValue=""
              className="input w-auto"
              title="Klien"
            >
              <option value="">-- pilih klien --</option>
              {(clients ?? []).map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
          )}
          <button
            className="btn"
            onClick={() => {
              const anomalies = [
                missingBankEmployees.length > 0 && `${missingBankEmployees.length} karyawan rekening bank kosong`,
                expiredBpjsEmployees.length > 0 && `${expiredBpjsEmployees.length} karyawan BPJS kedaluwarsa`,
                negativeNetPaySlips.length > 0 && `${negativeNetPaySlips.length} slip net pay negatif`,
                employeesTruncated &&
                  `Daftar karyawan terpotong (${(employees ?? []).length} dari ${employeesTotal}), jumlah karyawan aktif di atas belum lengkap`,
              ].filter((v): v is string => Boolean(v));
              const clientName =
                runType === "proyek"
                  ? (clients ?? []).find((c) => c.id === createClientId)?.name
                  : undefined;
              // Audit 2026-11-11 U7: membuat run berdampak ke slip, BPJS & jurnal,
              // jadi dikonfirmasi lewat modal, bukan toast di pojok layar.
              confirmDialog({
                title: `Jalankan payroll ${period.month}/${period.year}?`,
                message:
                  `Run ${runType === "proyek" ? `proyek${clientName ? ` untuk ${clientName}` : ""}` : "internal"} ` +
                  `akan dibuat untuk ${activeEmployees.length} karyawan aktif dan slip gaji dihitung. ` +
                  "Run masih draft sampai difinalisasi, jadi angka masih bisa dikoreksi.",
                confirmLabel: "Run Payroll",
                tone: "primary",
                details:
                  anomalies.length > 0 ? (
                    <div className="text-sm">
                      <p className="font-medium" style={{ color: "var(--warning)" }}>
                        Perlu perhatian:
                      </p>
                      <ul className="mt-1 list-disc pl-5">
                        {anomalies.map((a) => (
                          <li key={a}>{a}</li>
                        ))}
                      </ul>
                    </div>
                  ) : undefined,
                onConfirm: () =>
                  createRun.mutate({
                    year: period.year,
                    month: period.month,
                    run_type: runType,
                    ...(runType === "proyek" ? { client_id: createClientId || undefined } : {}),
                  }),
              });
            }}
          >
            + Run Payroll
          </button>
        </div>
        }
      />

      <PayrollStepNav
        step={step}
        onChange={setStep}
        badges={{ siapkan: totalAnomalies || undefined, slip: negativeNetPaySlips.length || undefined }}
      />

      <div className={stepSectionClass("siapkan", step)}>
      {employeesTruncated && (
        <PreflightAlert
          title="Data karyawan terpotong"
          summary={`Hanya ${(employees ?? []).length} dari ${employeesTotal} karyawan yang termuat (batas ${EMPLOYEE_LOOKUP_LIMIT}). Jumlah karyawan aktif & pemeriksaan anomali di halaman ini belum mencakup semua karyawan.`}
        />
      )}

      {totalAnomalies > 0 && !alertDismissed && (
        <PreflightAlert
          title="Perlu Perhatian Sebelum Proses Payroll"
          summary={[
            missingBankEmployees.length > 0 && `${missingBankEmployees.length} karyawan rekening bank kosong`,
            expiredBpjsEmployees.length > 0 && `${expiredBpjsEmployees.length} karyawan BPJS kedaluwarsa`,
            negativeNetPaySlips.length > 0 && `${negativeNetPaySlips.length} slip net pay negatif`,
          ]
            .filter((v): v is string => Boolean(v))
            .join(", ")}
          actionLabel={`Lihat ${totalAnomalies} Kasus`}
          onAction={() => {
            setStepRaw("laporan");
            // Tunggu langkah Laporan tampil (layar sempit) sebelum menggulir.
            window.setTimeout(
              () => infoCardsRef.current?.scrollIntoView({ behavior: "smooth", block: "start" }),
              0
            );
          }}
          onDismiss={() => setAlertDismissed(true)}
        />
      )}

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <KpiCard label="Karyawan Aktif" value={activeEmployees.length} icon={Users} iconTone="info" />
        <KpiCard
          label="Absensi Tercatat"
          value={(attendance ?? []).length}
          icon={Users}
          iconTone="neutral"
          context={`dari ${activeEmployees.length} karyawan aktif`}
        />
        <KpiCard
          label="Total Iuran BPJS"
          value={formatRupiah(bpjsRecap?.summary.grand_total ?? 0)}
          icon={ShieldAlert}
          iconTone="accent"
          context={`Periode ${period.month}/${period.year}`}
        />
        <KpiCard
          label="Anomali Terdeteksi"
          value={totalAnomalies}
          icon={AlertCircle}
          iconTone="danger"
          badge={totalAnomalies > 0 ? { label: "Perlu Tindakan", tone: "danger" } : undefined}
        />
      </div>

      <div className="card">
        <h2 className="font-semibold" style={{ color: "var(--text)" }}>
          Absensi & Lembur — {period.month}/{period.year} (approval klien)
        </h2>
        <form onSubmit={handleAttendance} className="mt-3 flex flex-wrap items-center gap-2">
          <select name="employee_id" required className="input w-auto" aria-label="Pilih karyawan">
            {(employees ?? [])
              .filter((e) => e.status === "aktif")
              .map((e) => (
                <option key={e.id} value={e.id}>
                  {e.employee_no} · {e.full_name}
                </option>
              ))}
          </select>
          <input name="present_days" type="number" min={0} placeholder="Hari hadir" aria-label="Hari hadir" className="input w-28" />
          <input name="overtime_hours" type="number" min={0} placeholder="Jam lembur" aria-label="Jam lembur" className="input w-28" />
          <button className="btn-secondary">Simpan Rekap</button>
        </form>
        <div className="mt-3">
          <DataTable
            plain
            label={`Rekap absensi ${period.month}/${period.year}`}
            rows={attendance}
            columns={attendanceColumns}
            rowKey={(a) => a.id}
            query={attendanceQuery}
            defaultSort={{ key: "name", dir: "asc" }}
            emptyTitle="Belum ada rekap absensi untuk periode ini."
          />
        </div>
      </div>

      </div>

      <div className={stepSectionClass("run", step)}>
      {clientLink && (
        <CalloutBlock tone="success">
          <p className="font-medium">Link approval klien aktif</p>
          <div className="mt-1 flex flex-wrap items-center gap-2">
            <code className="rounded px-2 py-0.5 text-xs" style={{ backgroundColor: "var(--hover)", border: "1px solid var(--border)" }}>{clientLink.link}</code>
            <button
              className="btn-secondary py-0.5 text-xs"
              onClick={() => navigator.clipboard.writeText(window.location.origin + clientLink.link)}
            >
              Salin URL
            </button>
            <span className="text-xs">berlaku s.d. {formatDateTime(clientLink.expires)}</span>
          </div>
        </CalloutBlock>
      )}

      <DataTable
        label="Payroll run"
        rows={runs}
        columns={runColumns}
        rowKey={(r) => r.id}
        query={runsQuery}
        defaultSort={{ key: "period", dir: "desc" }}
        isRowSelected={(r) => r.id === selectedRunId}
        emptyTitle="Belum ada payroll run."
        emptyDescription="Pilih periode & jenis di atas lalu tekan + Run Payroll."
      />
      </div>

      <div className={stepSectionClass("slip", step)}>
      {!selectedRunId && (
        <p className="card text-sm md:hidden" style={{ color: "var(--text-muted)" }}>
          Belum ada run dipilih. Buka langkah Run lalu tekan &quot;Lihat Slip&quot; pada salah satu run.
        </p>
      )}

      {selectedRunId && (
        <section className="space-y-2" aria-labelledby="slips-title">
          <h2 id="slips-title" className="font-semibold" style={{ color: "var(--text)" }}>
            Slip Gaji
          </h2>
          <DataTable
            label="Slip gaji run terpilih"
            rows={slips}
            columns={slipColumns}
            rowKey={(s) => s.id}
            query={slipsQuery}
            defaultSort={{ key: "name", dir: "asc" }}
            emptyTitle='Belum ada slip. Tekan "Generate Slip" pada run ini.'
          />
        </section>
      )}

      <div className="card p-0">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b p-4" style={{ borderColor: "var(--border)" }}>
          <h2 className="font-semibold" style={{ color: "var(--text)" }}>
            Saltab (Grid Komponen) — Run terpilih
          </h2>
          {selectedRunId && (
            <div className="flex flex-wrap items-center gap-1.5">
              <button
                className="btn-secondary text-xs"
                onClick={() => downloadFile(`/payroll/runs/${selectedRunId}/saltab/export`)}
                title="CSV ; delimiter"
              >
                CSV
              </button>
              <button
                className="btn-secondary text-xs"
                onClick={() => downloadFile(`/payroll/runs/${selectedRunId}/saltab/export-excel`)}
              >
                Excel
              </button>
              <button
                className="btn-secondary text-xs"
                onClick={() => downloadFile(`/payroll/runs/${selectedRunId}/saltab/export-pdf`)}
              >
                PDF
              </button>
              <button
                className="btn-secondary text-xs"
                onClick={() => setShowSendSaltab(!showSendSaltab)}
                title="Kirim Saltab manual ke email klien"
              >
                {showSendSaltab ? "Batal" : "Kirim ke Klien"}
              </button>
            </div>
          )}
        </div>
        {showSendSaltab && selectedRunId && (
          <form
            className="flex flex-wrap items-center gap-2 border-b p-4"
            style={{ borderColor: "var(--border)" }}
            onSubmit={(e) => {
              e.preventDefault();
              const form = new FormData(e.currentTarget);
              const recipientEmail = String(form.get("recipient_email") || "").trim();
              if (recipientEmail) {
                sendSaltabToClient.mutate({ runId: selectedRunId, recipientEmail });
              }
            }}
          >
            <input
              name="recipient_email"
              type="email"
              required
              placeholder="Email PIC klien"
              className="input w-64"
            />
            <button className="btn text-xs" disabled={sendSaltabToClient.isPending}>
              {sendSaltabToClient.isPending ? "Mengirim..." : "Kirim"}
            </button>
            {sendSaltabToClient.isSuccess && (
              <span className="text-xs text-emerald-700 dark:text-emerald-400">Terkirim.</span>
            )}
            {sendSaltabToClient.error && (
              <span className="text-xs text-red-600 dark:text-red-400">
                {(sendSaltabToClient.error as Error).message}
              </span>
            )}
          </form>
        )}
        <SaltabTable runId={selectedRunId} />
      </div>
      </div>

      <div className={stepSectionClass("laporan", step)}>

      <section className="space-y-2" aria-labelledby="bpjs-recap-title">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 id="bpjs-recap-title" className="font-semibold" style={{ color: "var(--text)" }}>
            Rekap Iuran BPJS — {period.year}-{String(period.month).padStart(2, "0")}
          </h2>
          <div className="flex gap-2">
            <button
              className="btn-secondary text-xs"
              onClick={() =>
                downloadFile(`/bpjs/contributions/${period.year}/${period.month}/export`)
              }
            >
              Unduh CSV Iuran
            </button>
            <button
              className="btn-secondary text-xs"
              onClick={() => downloadFile("/bpjs/enrollments/export")}
            >
              Unduh Data Peserta
            </button>
          </div>
        </div>
        <DataTable
          label={`Rekap iuran BPJS ${period.month}/${period.year}`}
          rows={bpjsRecap?.rows}
          columns={bpjsColumns}
          rowKey={(r) => r.employee_id}
          query={bpjsQuery}
          defaultSort={{ key: "name", dir: "asc" }}
          emptyTitle="Tidak ada karyawan aktif."
        />
      </section>

      {/* Kartu Info Baris Bawah (§1.7) -- kesiapan rekening & kepatuhan BPJS
          dari data karyawan yang sudah di-fetch, bukan jadwal cut-off
          fiktif (tidak ada konsep itu di backend Payroll). */}
      <div ref={infoCardsRef} className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <div className="card">
          <div className="flex items-center gap-2">
            <Landmark className="h-4 w-4" style={{ color: "var(--text-muted)" }} />
            <h3 className="text-sm font-semibold" style={{ color: "var(--text)" }}>Kesiapan Rekening</h3>
            {missingBankEmployees.length > 0 && <span className="pill p-red ml-auto">{missingBankEmployees.length} kosong</span>}
          </div>
          <p className="mt-1.5 text-xs" style={{ color: "var(--text-muted)" }}>
            {missingBankEmployees.length === 0
              ? "Semua karyawan aktif sudah punya rekening bank terdaftar."
              : `${missingBankEmployees.slice(0, 3).map((e) => e.full_name).join(", ")}${
                  missingBankEmployees.length > 3 ? ` +${missingBankEmployees.length - 3} lagi` : ""
                } belum punya rekening bank.`}
          </p>
        </div>
        <div className="card">
          <div className="flex items-center gap-2">
            <ShieldAlert className="h-4 w-4" style={{ color: "var(--text-muted)" }} />
            <h3 className="text-sm font-semibold" style={{ color: "var(--text)" }}>Kepatuhan BPJS</h3>
            {expiredBpjsEmployees.length > 0 && <span className="pill p-red ml-auto">{expiredBpjsEmployees.length} kedaluwarsa</span>}
          </div>
          <p className="mt-1.5 text-xs" style={{ color: "var(--text-muted)" }}>
            {expiredBpjsEmployees.length === 0
              ? "Tidak ada BPJS kedaluwarsa pada karyawan aktif."
              : `${expiredBpjsEmployees.slice(0, 3).map((e) => e.full_name).join(", ")}${
                  expiredBpjsEmployees.length > 3 ? ` +${expiredBpjsEmployees.length - 3} lagi` : ""
                } BPJS-nya sudah kedaluwarsa.`}
          </p>
        </div>
        <div className="card">
          <div className="flex items-center gap-2">
            <AlertCircle className="h-4 w-4" style={{ color: "var(--text-muted)" }} />
            <h3 className="text-sm font-semibold" style={{ color: "var(--text)" }}>Slip Bermasalah</h3>
            {negativeNetPaySlips.length > 0 && <span className="pill p-red ml-auto">{negativeNetPaySlips.length} negatif</span>}
          </div>
          <p className="mt-1.5 text-xs" style={{ color: "var(--text-muted)" }}>
            {!selectedRunId
              ? "Pilih run (\"Lihat Slip\") untuk memeriksa net pay."
              : negativeNetPaySlips.length === 0
                ? "Tidak ada slip dengan net pay negatif pada run ini."
                : `${negativeNetPaySlips.length} slip pada run ini punya net pay negatif -- lihat tabel Slip Gaji di atas.`}
          </p>
        </div>
      </div>
      </div>

      <PayrollStepFooter step={step} onChange={setStep} />
    </div>
  );
}
