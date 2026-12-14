/**
 * Tanggal kalender lokal pengguna sebagai `YYYY-MM-DD`.
 *
 * `new Date().toISOString().slice(0, 10)` memberi tanggal UTC: di WIB
 * (UTC+7) antara 00.00-06.59 hasilnya masih tanggal kemarin.
 */
export function todayLocalIso(now: Date = new Date()): string {
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, "0");
  const d = String(now.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}
