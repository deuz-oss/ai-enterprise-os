import { useEffect, useState } from "react";

/** Nilai yang baru stabil setelah `ms` tanpa perubahan (hindari request per ketukan). */
export function useDebounced<T>(value: T, ms: number): T {
  const [v, setV] = useState(value);
  useEffect(() => {
    const t = window.setTimeout(() => setV(value), ms);
    return () => window.clearTimeout(t);
  }, [value, ms]);
  return v;
}

/** Query string `q` untuk pencarian server-side: rapikan spasi, kosong = tanpa filter. */
export function searchParam(q: string): string {
  const trimmed = q.trim();
  return trimmed ? `q=${encodeURIComponent(trimmed.slice(0, 100))}` : "";
}
