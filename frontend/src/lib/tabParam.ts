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
  fallback: T
): URLSearchParams {
  const next = new URLSearchParams(current);
  if (tab === fallback) next.delete(TAB_PARAM);
  else next.set(TAB_PARAM, tab);
  return next;
}

export function useTabParam<T extends string>(
  allowed: readonly T[],
  fallback: T
): [T, (tab: T) => void] {
  const [searchParams, setSearchParams] = useSearchParams();
  const tab = parseTab(searchParams.get(TAB_PARAM), allowed, fallback);
  const setTab = useCallback(
    (value: T) =>
      setSearchParams((prev) => nextTabParams(prev, value, fallback), { replace: true }),
    [setSearchParams, fallback]
  );
  return [tab, setTab];
}
