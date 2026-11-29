/**
 * Pilihan baris untuk aksi massal di `DataTable` (audit 2026-11-11 §8:
 * "Bulk actions / row selection: Absent"). Disimpan sebagai himpunan kunci
 * baris supaya tetap benar saat tabel diurutkan atau dipaginasi di klien.
 */

/** Kunci terpilih yang masih ada di `rowKeys` (baris yang hilang karena filter/refetch dibuang). */
export function pruneSelection(selected: ReadonlySet<string>, rowKeys: readonly string[]): Set<string> {
  const present = new Set(rowKeys);
  return new Set([...selected].filter((k) => present.has(k)));
}

/** Status kotak "pilih semua": semua, sebagian (indeterminate), atau tidak ada. */
export function selectAllState(
  selected: ReadonlySet<string>,
  rowKeys: readonly string[]
): "all" | "some" | "none" {
  if (rowKeys.length === 0) return "none";
  const count = rowKeys.filter((k) => selected.has(k)).length;
  if (count === 0) return "none";
  return count === rowKeys.length ? "all" : "some";
}

/** Klik "pilih semua": bila semua sudah terpilih -> kosongkan, selain itu pilih semua. */
export function toggleAll(selected: ReadonlySet<string>, rowKeys: readonly string[]): Set<string> {
  return selectAllState(selected, rowKeys) === "all" ? new Set() : new Set(rowKeys);
}

export function toggleOne(selected: ReadonlySet<string>, key: string): Set<string> {
  const next = new Set(selected);
  if (next.has(key)) next.delete(key);
  else next.add(key);
  return next;
}

export interface BulkResult<T> {
  ok: T[];
  failed: { row: T; error: string }[];
}

/**
 * Jalankan `action` per baris BERURUTAN (bukan paralel): aturan per baris di
 * backend tetap berlaku, satu kegagalan tidak membatalkan yang lain, dan
 * server tidak dibanjiri request sekaligus.
 */
export async function runBulk<T>(rows: readonly T[], action: (row: T) => Promise<unknown>): Promise<BulkResult<T>> {
  const result: BulkResult<T> = { ok: [], failed: [] };
  for (const row of rows) {
    try {
      await action(row);
      result.ok.push(row);
    } catch (e) {
      result.failed.push({ row, error: e instanceof Error ? e.message : String(e) });
    }
  }
  return result;
}
