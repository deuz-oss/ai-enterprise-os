/**
 * Asisten tutup buku (audit 2026-11-11 §15 #1): temuan `close-checklist`
 * dulu tampil sebagai daftar teks. Di sini tiap kode temuan diberi langkah
 * yang harus dikerjakan dan tujuan satu klik, lalu diurutkan: blocker
 * (error) dulu, kemudian pengingat sesuai urutan kerja bulanan.
 * Deterministik -- tanpa LLM.
 */
export interface ChecklistFinding {
  code: string;
  severity: string;
  detail: string;
  items: string[];
}

export interface CloseStep extends ChecklistFinding {
  action: string;
  to?: string;
  linkLabel?: string;
}

const STEPS: Record<string, { order: number; action: string; to: string; linkLabel: string }> = {
  memorial_unposted: {
    order: 1,
    action: "Periksa lalu posting jurnal memorial, atau hapus yang tidak jadi dipakai.",
    to: "/accounting?tab=jurnal",
    linkLabel: "Buka Jurnal",
  },
  payroll_without_journal: {
    order: 2,
    action: "Jurnal gaji dibuat otomatis saat payroll difinalisasi. Cek run periode ini; bila sudah final, catat jurnalnya manual.",
    to: "/payroll",
    linkLabel: "Buka Payroll",
  },
  invoice_without_journal: {
    order: 3,
    action: "Invoice terbit tanpa jurnal piutang. Catat jurnal penjualan untuk nomor invoice berikut.",
    to: "/finance",
    linkLabel: "Buka Finance",
  },
  pr_without_journal: {
    order: 4,
    action: "Payment request sudah dieksekusi tetapi pembayarannya belum dijurnal.",
    to: "/payment-requests",
    linkLabel: "Buka Payment Requests",
  },
  bank_lines_unreconciled: {
    order: 5,
    action: "Cocokkan mutasi rekening koran dengan transaksi kas/bank, atau tandai diabaikan.",
    to: "/accounting?tab=ai",
    linkLabel: "Buka Rekonsiliasi",
  },
  depreciation_pending: {
    order: 6,
    action: "Jalankan penyusutan aset tetap periode ini.",
    to: "/accounting?tab=assets",
    linkLabel: "Buka Aset Tetap",
  },
};

export function closeSteps(findings: ChecklistFinding[]): CloseStep[] {
  const rank = (f: ChecklistFinding) =>
    (f.severity === "error" ? 0 : 100) + (STEPS[f.code]?.order ?? 50);
  return [...findings]
    .sort((a, b) => rank(a) - rank(b))
    .map((f) => {
      const step = STEPS[f.code];
      return step
        ? { ...f, action: step.action, to: step.to, linkLabel: step.linkLabel }
        : { ...f, action: f.detail };
    });
}
