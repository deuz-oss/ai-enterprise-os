import { PreflightAlert } from "./PreflightAlert";

/**
 * Peringatan bila list server-side terpotong (`X-Total-Count` > baris yang
 * termuat) -- audit 2026-11-11 §8: lookup dan list ber-`limit` dulu terpotong
 * diam-diam. Tidak merender apa pun bila semua baris termuat.
 */
export function TruncatedNotice({
  shown,
  total,
  noun,
  hint = "Persempit filter untuk melihat sisanya.",
}: {
  shown: number | undefined;
  total: number | undefined;
  /** Kata benda jamak dalam kalimat, mis. "invoice", "entri jurnal". */
  noun: string;
  hint?: string;
}) {
  if (shown === undefined || total === undefined || total <= shown) return null;
  return (
    <PreflightAlert
      title="Daftar terpotong"
      summary={`Menampilkan ${shown.toLocaleString("id-ID")} dari ${total.toLocaleString("id-ID")} ${noun}; total, jumlah per status, dan pencarian di halaman ini hanya mencakup yang termuat. ${hint}`}
    />
  );
}
