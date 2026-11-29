/**
 * Label tombol pengubah sesuai OS (audit 2026-11-11 §6 "Platform hints"):
 * "⌘K" dulu juga tampil di Windows/Linux, padahal pintasannya Ctrl+K.
 * Pintasan sendiri sudah menerima `metaKey || ctrlKey`; hanya teksnya.
 */
export function isApplePlatform(nav: { platform?: string; userAgent?: string } | undefined =
  typeof navigator === "undefined" ? undefined : navigator): boolean {
  if (!nav) return false;
  return /Mac|iPhone|iPad|iPod/i.test(nav.platform || nav.userAgent || "");
}

/** "⌘K" di Apple, "Ctrl+K" di lainnya. */
export function shortcutLabel(key: string, apple = isApplePlatform()): string {
  return apple ? `⌘${key}` : `Ctrl+${key}`;
}
