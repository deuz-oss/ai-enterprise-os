import { useState } from "react";
import { api, formatRupiah } from "../api/client";
import { SalaryImpactPanel, type SalaryImpact } from "./SalaryImpactPanel";
import { describeSalaryChange } from "../lib/salary";
import { confirmDialog } from "./ui/ConfirmDialog";
import { CurrencyInput } from "./ui/CurrencyInput";

/**
 * Edit gaji pokok dengan pengaman (audit 2026-11-11 Top-20 #5).
 *
 * Dulu: `<input type="number">` tanpa label + satu klik Simpan -- salah ketik
 * satu nol langsung tersimpan tanpa pesan. Kini: nominal berformat ribuan,
 * lalu dialog konfirmasi yang menampilkan lama -> baru beserta persentasenya;
 * perubahan besar diberi peringatan. Tidak ada perubahan = tutup tanpa request.
 * Bila `employeeId` diberikan, dialog juga memuat tinjauan dampak ke BPJS,
 * PPh 21, dan take-home (§15 #4); gagal memuat tidak memblokir simpan.
 */
export function SalaryEditForm({
  current,
  pending,
  onSave,
  onUnchanged,
  employeeId,
}: {
  employeeId?: string;
  current: number;
  pending: boolean;
  onSave: (next: number) => void;
  onUnchanged: () => void;
}) {
  const [value, setValue] = useState<number | null>(current);
  const [error, setError] = useState<string | null>(null);
  const [loadingImpact, setLoadingImpact] = useState(false);

  async function loadImpact(next: number): Promise<SalaryImpact | null> {
    if (!employeeId) return null;
    setLoadingImpact(true);
    try {
      return await api.post<SalaryImpact>(`/employees/${employeeId}/salary-impact`, { base_salary: next });
    } catch {
      return null;
    } finally {
      setLoadingImpact(false);
    }
  }

  async function submit() {
    if (value === null) {
      setError("Isi nominal gaji pokok.");
      return;
    }
    if (value === current) {
      onUnchanged();
      return;
    }
    const change = describeSalaryChange(current, value);
    const impact = await loadImpact(value);
    const warn = change.large || (impact?.findings.some((f) => f.severity === "warning") ?? false);
    confirmDialog({
      title: "Ubah gaji pokok?",
      message:
        `${formatRupiah(current)} → ${formatRupiah(value)} per bulan (${change.summary}). ` +
        "Dipakai payroll, BPJS, dan PPh 21 mulai run berikutnya; perubahan dicatat di audit.",
      details:
        change.large || impact || employeeId ? (
          <div className="space-y-2">
            {change.large && (
              <p className="text-sm" style={{ color: "var(--danger)" }}>
                Perubahan ini besar ({change.summary}). Periksa lagi jumlah nolnya sebelum menyimpan.
              </p>
            )}
            {impact ? (
              <SalaryImpactPanel impact={impact} />
            ) : (
              employeeId && (
                <p className="text-xs" style={{ color: "var(--text-muted)" }}>
                  Tinjauan dampak BPJS/PPh 21 tidak bisa dimuat saat ini.
                </p>
              )
            )}
          </div>
        ) : undefined,
      confirmLabel: "Simpan Gaji",
      tone: warn ? "danger" : "primary",
      onConfirm: () => onSave(value),
    });
  }

  return (
    <form
      className="flex flex-wrap items-center gap-2"
      onSubmit={(e) => {
        e.preventDefault();
        void submit();
      }}
    >
      <CurrencyInput
        autoFocus
        value={value}
        onChange={(next) => {
          setValue(next);
          setError(null);
        }}
        aria-label="Gaji pokok per bulan (rupiah)"
        aria-invalid={error ? true : undefined}
        aria-describedby={error ? "salary-edit-error" : undefined}
        className="input w-36 py-1 text-xs"
      />
      <button disabled={pending || loadingImpact} className="btn-secondary py-1 text-xs">
        {loadingImpact ? "Menghitung dampak…" : "Simpan"}
      </button>
      {error && (
        <span id="salary-edit-error" role="alert" className="text-xs" style={{ color: "var(--danger)" }}>
          {error}
        </span>
      )}
    </form>
  );
}
