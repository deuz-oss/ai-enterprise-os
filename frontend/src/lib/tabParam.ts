import { useCallback } from "react";
import { useSearchParams } from "react-router-dom";

/**
 * Tab halaman detail disimpan di URL (`?tab=`) -- audit 2026-11-11 U4: reload
 * atau tautan yang dibagikan dulu selalu kembali ke tab pertama.
 *
 * Nilai yang tidak dikenal (tautan lama, salah ketik, tab yang tidak boleh
 * dilihat role ini) jatuh ke `fallback`. Tab default tidak ditulis ke URL
 * supaya alamat dasar tetap bersih. Pergantian tab memakai `replace`, jadi
 * tombol Back tetap keluar dari halaman, bukan menelusuri tab satu per satu.
 */
export const TAB_PARAM = "tab";

export function parseTab<T extends string>(
  raw: string | null,
  allowed: readonly T[],
  fallback: T
): T {
  return raw !== null && (allowed as readonly string[]).includes(raw) ? (raw as T) : fallback;
}

export function nextTabParams<T extends string>(
  current: URLSearchParams,
  tab: T,
  fallback: T,
  param: string = TAB_PARAM
): URLSearchParams {
  const next = new URLSearchParams(current);
  if (tab === fallback) next.delete(param);
  else next.set(param, tab);
  return next;
}

/** `param`: nama query string lain bila halaman sudah memakai `?tab=` (mis. `?langkah=` Payroll). */
export function useTabParam<T extends string>(
  allowed: readonly T[],
  fallback: T,
  param: string = TAB_PARAM
): [T, (tab: T) => void] {
  const [searchParams, setSearchParams] = useSearchParams();
  const tab = parseTab(searchParams.get(param), allowed, fallback);
  const setTab = useCallback(
    (value: T) =>
      setSearchParams((prev) => nextTabParams(prev, value, fallback, param), { replace: true }),
    [setSearchParams, fallback, param]
  );
  return [tab, setTab];
}
