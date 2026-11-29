/**
 * "Kenapa tidak bisa?" -- audit 2026-11-11 §15 #2. Penolakan aturan bisnis
 * yang sering ditemui membawa kode stabil (`X-Error-Code`, lihat backend
 * `app/core/errors.py`). Di sini kode itu dipetakan ke aturannya dan langkah
 * berikutnya, ditampilkan sebagai deskripsi + tombol di toast error.
 * Deterministik: tanpa LLM, tidak mengubah data apa pun.
 */
export interface RejectionHelp {
  /** Aturan yang berlaku, satu-dua kalimat. */
  why: string;
  /** Tombol langkah berikutnya (opsional). */
  next?: { label: string; to: string };
}

const HELP: Record<string, RejectionHelp> = {
  payroll_run_exists: {
    why: "Satu periode hanya boleh punya satu run per jenis (run proyek: satu per klien). Buka run yang sudah ada di daftar run, atau pilih periode lain.",
  },
  invoice_no_payroll: {
    why: "Invoice dihitung dari payroll klien pada periode itu. Jalankan payroll periode tersebut lebih dulu, lalu buat invoice.",
    next: { label: "Buka Payroll", to: "/payroll" },
  },
  invoice_period_exists: {
    why: "Satu klien hanya punya satu invoice per periode. Cari invoice itu di daftar; bila angkanya perlu dikoreksi, ubah selagi masih draft.",
  },
  accounting_period_closed: {
    why: "Jurnal tidak bisa dicatat atau dibalik di periode yang sudah ditutup buku. Catat di periode berjalan, atau minta management/admin membuka kembali periodenya.",
    next: { label: "Periode & Tutup Buku", to: "/accounting?tab=periode" },
  },
  pr_requires_final_run: {
    why: "Payment request gaji hanya bisa dibuat dari payroll yang sudah final, supaya nominal yang dibayar tidak berubah lagi. Finalisasi run-nya dulu.",
    next: { label: "Buka Payroll", to: "/payroll" },
  },
};

export function rejectionHelp(code: string | null | undefined): RejectionHelp | null {
  return (code && HELP[code]) || null;
}

/** Tombol "langkah berikutnya" tidak perlu muncul bila user sudah di halaman itu. */
export function nextStepFor(
  help: RejectionHelp,
  currentPath: string
): RejectionHelp["next"] | undefined {
  if (!help.next) return undefined;
  const targetPath = help.next.to.split("?")[0];
  return targetPath === currentPath && !help.next.to.includes("?") ? undefined : help.next;
}
