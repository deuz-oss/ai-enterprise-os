/**
 * Ekspor CSV dari baris yang sudah termuat di tabel (audit 2026-11-11 §8:
 * Karyawan, Klien, dan Invoice belum punya ekspor daftar).
 *
 * - Pemisah koma + BOM UTF-8 supaya Excel membaca huruf non-ASCII dengan benar.
 * - Sel yang diawali `= + - @` (atau tab/CR) diberi awalan `'` supaya tidak
 *   dieksekusi sebagai rumus saat dibuka di spreadsheet (CSV injection).
 *   Angka negatif murni tetap angka.
 */
export type CsvValue = string | number | boolean | null | undefined;

const FORMULA_START = /^[=+\-@\t\r]/;

export function csvCell(value: CsvValue): string {
  if (value === null || value === undefined) return "";
  if (typeof value === "number") return Number.isFinite(value) ? String(value) : "";
  let text = typeof value === "boolean" ? (value ? "Ya" : "Tidak") : value;
  if (FORMULA_START.test(text) && !/^-?\d+([.,]\d+)?$/.test(text)) text = `'${text}`;
  return /[",\n\r]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
}

export function toCsv(header: string[], rows: CsvValue[][]): string {
  return [header, ...rows].map((r) => r.map(csvCell).join(",")).join("\r\n");
}

export function downloadCsv(fileName: string, header: string[], rows: CsvValue[][]): void {
  const blob = new Blob(["﻿" + toCsv(header, rows)], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = fileName.endsWith(".csv") ? fileName : `${fileName}.csv`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}
