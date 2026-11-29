/**
 * Alur Payroll per langkah di layar sempit (audit 2026-11-11 §10: di 390 px
 * `/payroll` setinggi 2.971 px, semua bagian ditumpuk dalam satu gulir).
 * Di `md` ke atas semua bagian tetap tampil seperti biasa; di bawahnya hanya
 * langkah aktif yang tampil, dengan navigasi langkah dan tombol "Lanjut".
 */
export const PAYROLL_STEPS = [
  { key: "siapkan", label: "Siapkan", hint: "Anomali & absensi" },
  { key: "run", label: "Run", hint: "Buat & proses run" },
  { key: "slip", label: "Slip", hint: "Slip gaji & Saltab" },
  { key: "laporan", label: "Laporan", hint: "BPJS & kesiapan" },
] as const;

export type PayrollStep = (typeof PAYROLL_STEPS)[number]["key"];
export const PAYROLL_STEP_KEYS: readonly PayrollStep[] = PAYROLL_STEPS.map((s) => s.key);
export const PAYROLL_STEP_PARAM = "langkah";

/** Kelas pembungkus bagian: langkah lain disembunyikan hanya di bawah `md`. */
export function stepSectionClass(section: PayrollStep, current: PayrollStep): string {
  return section === current ? "space-y-4" : "hidden space-y-4 md:block";
}

export function nextStep(current: PayrollStep): PayrollStep | null {
  const i = PAYROLL_STEP_KEYS.indexOf(current);
  return i >= 0 && i < PAYROLL_STEP_KEYS.length - 1 ? PAYROLL_STEP_KEYS[i + 1] : null;
}

export function prevStep(current: PayrollStep): PayrollStep | null {
  const i = PAYROLL_STEP_KEYS.indexOf(current);
  return i > 0 ? PAYROLL_STEP_KEYS[i - 1] : null;
}
