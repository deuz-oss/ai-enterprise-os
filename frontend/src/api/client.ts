export const API_URL = import.meta.env.VITE_API_URL ?? "/api/v1";

const TOKEN_KEY = "aeos_token";

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string) {
  localStorage.setItem(TOKEN_KEY, token);
}

export function clearToken() {
  localStorage.removeItem(TOKEN_KEY);
}

export class ApiError extends Error {
  status: number;
  /** Kode error stabil dari header `X-Error-Code` (mis. `subscription_past_due`,
   * `metered_blocked`); null bila backend tidak mengirimnya. */
  code: string | null;
  constructor(status: number, message: string, code: string | null = null) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

/**
 * Ubah `detail` respons error jadi kalimat yang bisa dibaca.
 *
 * FastAPI mengirim `detail` berupa string untuk HTTPException, tapi berupa
 * DAFTAR objek untuk gagal validasi 422 (`[{loc, msg, ...}]`). Dulu daftar itu
 * di-`String()` begitu saja sehingga user membaca "[object Object]" (audit
 * 2026-11-11 Top-20 #3). Bagian `loc` pertama ("body"/"query"/"path") dibuang;
 * sisanya nama field.
 */
export function formatErrorDetail(detail: unknown, fallback: string): string {
  if (typeof detail === "string") return detail || fallback;
  if (Array.isArray(detail)) {
    const parts = detail
      .map((item) => {
        if (typeof item === "string") return item;
        if (!item || typeof item !== "object") return "";
        const { loc, msg, type } = item as { loc?: unknown; msg?: unknown; type?: unknown };
        const field = Array.isArray(loc) ? loc.slice(1).join(".") : "";
        const message = typeof msg === "string" ? msg.replace(/^(Value|Assertion) error,\s*/, "") : "";
        // Validator buatan backend (`raise ValueError("...")`) sudah berupa
        // kalimat siap tampil berbahasa Indonesia -- jangan diberi prefix
        // nama field teknis ("end_date: Value error, ...").
        if (type === "value_error" || type === "assertion_error") return message || field;
        return field && message ? `${field}: ${message}` : message || field;
      })
      .filter(Boolean);
    return parts.length ? parts.join("; ") : fallback;
  }
  if (detail && typeof detail === "object") {
    const message = (detail as { message?: unknown }).message;
    if (typeof message === "string" && message) return message;
  }
  return fallback;
}

/** Langganan menunggak (403 `subscription_past_due`): semua modul terkunci,
 * jadi arahkan ke halaman Pembayaran -- kecuali sudah di sana (Layout tetap
 * memanggil endpoint ber-guard langganan di /billing; tanpa pengecualian ini
 * terjadi loop redirect). 402 `metered_blocked` sengaja TIDAK ditangani
 * global: `detail`-nya sudah pesan siap tampil dan menjadi `message` ApiError
 * yang ditampilkan pemanggil. */
function handleSubscriptionPastDue() {
  const { pathname } = window.location;
  if (pathname.startsWith("/billing") || pathname.startsWith("/sandbox/billing") || pathname.startsWith("/login")) {
    return;
  }
  window.location.assign("/billing");
}

/** Path internal yang aman dipakai sebagai tujuan setelah login (`?next=`):
 * harus relatif ke app ini -- tolak `//evil.com` / URL absolut (open redirect). */
export function safeNextPath(next: string | null): string | null {
  if (!next || !next.startsWith("/") || next.startsWith("//") || next.startsWith("/login")) {
    return null;
  }
  return next;
}

/** Sesi ditolak backend (token kedaluwarsa/dicabut). Dulu token cuma dihapus
 * tanpa pindah halaman, sehingga user tetap melihat halaman dengan KPI nol dan
 * tombol aksi aktif (audit 2026-10-08 §14). Hard navigation sengaja dipakai
 * supaya cache query milik sesi lama ikut terbuang. */
function handleSessionExpired() {
  clearToken();
  const { pathname, search } = window.location;
  if (pathname.startsWith("/login")) return;
  const next = encodeURIComponent(pathname + search);
  window.location.replace(`/login?expired=1&next=${next}`);
}

async function rawRequest(path: string, options: RequestInit = {}): Promise<{ resp: Response; data: unknown }> {
  const headers: Record<string, string> = {};
  const token = getToken();
  if (token) headers["Authorization"] = `Bearer ${token}`;
  if (options.body && !(options.body instanceof FormData)) {
    headers["Content-Type"] = "application/json";
  }
  const resp = await fetch(`${API_URL}${path}`, { ...options, headers });
  const data = resp.status === 204 ? undefined : await resp.json().catch(() => null);
  if (!resp.ok) {
    // Tanpa token (mis. portal publik ber-token URL) 401 bukan berarti sesi habis.
    if (resp.status === 401) {
      if (token) handleSessionExpired();
      else clearToken();
    }
    const fallback = resp.statusText || `Permintaan gagal (${resp.status})`;
    const detail =
      data && typeof data === "object" && "detail" in data
        ? formatErrorDetail((data as Record<string, unknown>).detail, fallback)
        : fallback;
    const code = resp.headers.get("x-error-code");
    if (resp.status === 403 && code === "subscription_past_due" && token) handleSubscriptionPastDue();
    throw new ApiError(resp.status, detail, code);
  }
  return { resp, data };
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const { data } = await rawRequest(path, options);
  return data as T;
}

export interface PagedResult<T> {
  data: T[];
  total: number;
}

/** Untuk list endpoint yang kirim header `X-Total-Count` (lihat backend Batch 1c:
 * `limit`/`offset` di /candidates dan /job-orders). Total fallback ke panjang
 * array kalau header tidak ada (endpoint lama belum dipaginasi). */
async function requestPaged<T>(path: string): Promise<PagedResult<T>> {
  const { resp, data } = await rawRequest(path);
  const totalHeader = resp.headers.get("x-total-count");
  const rows = (data as T[]) ?? [];
  return { data: rows, total: totalHeader ? parseInt(totalHeader, 10) : rows.length };
}

export interface CursorResult<T> {
  data: T[];
  hasMore: boolean;
}

/** Untuk list endpoint cursor-paginated yang kirim header `X-Has-More`
 * (mis. `GET /chat/channels/{id}/messages?before_id=...`) — beda dari
 * `getPaged` yang berbasis offset+total count. */
async function requestCursor<T>(path: string): Promise<CursorResult<T>> {
  const { resp, data } = await rawRequest(path);
  const rows = (data as T[]) ?? [];
  return { data: rows, hasMore: resp.headers.get("x-has-more") === "true" };
}

export const api = {
  get: <T>(path: string) => request<T>(path),
  getPaged: <T>(path: string) => requestPaged<T>(path),
  getCursor: <T>(path: string) => requestCursor<T>(path),
  post: <T>(path: string, body?: unknown) =>
    request<T>(path, { method: "POST", body: body !== undefined ? JSON.stringify(body) : undefined }),
  patch: <T>(path: string, body: unknown) =>
    request<T>(path, { method: "PATCH", body: JSON.stringify(body) }),
  put: <T>(path: string, body: unknown) =>
    request<T>(path, { method: "PUT", body: JSON.stringify(body) }),
  delete: <T>(path: string) => request<T>(path, { method: "DELETE" }),
  // Content-Type sengaja tidak diset untuk FormData (browser menambah boundary).
  upload: <T>(path: string, formData: FormData, method: "POST" | "PUT" = "POST") =>
    request<T>(path, { method, body: formData }),
};

/** Ambil file dengan header auth, kembalikan object URL untuk dirender inline
 * (mis. <iframe>) -- beda dari downloadFile yang langsung memicu unduhan
 * paksa. Pemanggil wajib URL.revokeObjectURL() setelah selesai dipakai. */
export async function previewFile(path: string): Promise<string> {
  const headers: Record<string, string> = {};
  const token = getToken();
  if (token) headers["Authorization"] = `Bearer ${token}`;
  const resp = await fetch(`${API_URL}${path}`, { headers });
  if (!resp.ok) throw new ApiError(resp.status, `Gagal memuat pratinjau (${resp.status})`);
  const blob = await resp.blob();
  return URL.createObjectURL(blob);
}

/** Unduh file (mis. CSV ekspor BPJS) dengan header auth lalu simpan via browser.
 * `fallbackName` dipakai bila header Content-Disposition tidak terbaca. */
export async function downloadFile(path: string, fallbackName = "unduhan.csv"): Promise<void> {
  const headers: Record<string, string> = {};
  const token = getToken();
  if (token) headers["Authorization"] = `Bearer ${token}`;
  const resp = await fetch(`${API_URL}${path}`, { headers });
  if (!resp.ok) {
    // Tampilkan `detail` backend bila ada (mis. 409 kwitansi: identitas penjual belum diatur).
    const body = (await resp.json().catch(() => null)) as { detail?: unknown } | null;
    const detail = body && typeof body.detail === "string" ? body.detail : `Gagal mengunduh (${resp.status})`;
    throw new ApiError(resp.status, detail, resp.headers.get("x-error-code"));
  }
  const disposition = resp.headers.get("content-disposition") ?? "";
  const match = /filename="?([^";]+)"?/.exec(disposition);
  const blob = await resp.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = match?.[1] ?? fallbackName;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export function formatRupiah(value: number | null | undefined): string {
  if (value === null || value === undefined) return "-";
  return new Intl.NumberFormat("id-ID", {
    style: "currency",
    currency: "IDR",
    maximumFractionDigits: 0,
  }).format(value);
}

// ---------- Tanggal ----------
// Satu format tanggal untuk seluruh app (audit 2026-10-08 §8): dulu campur
// "17/8/2026", "17/8/2026, 14.05.00", dan ISO mentah "2026-08-17".

type DateInput = string | Date | null | undefined;

/** "YYYY-MM-DD" (kolom DATE dari API) diparse sebagai tanggal LOKAL -- `new
 * Date("2026-08-17")` dibaca sebagai tengah malam UTC dan bisa mundur sehari
 * di zona waktu negatif. Datetime lengkap (ada jam) diparse apa adanya. */
function toDate(value: string | Date): Date | null {
  if (value instanceof Date) return Number.isNaN(value.getTime()) ? null : value;
  const dateOnly = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
  const d = dateOnly
    ? new Date(Number(dateOnly[1]), Number(dateOnly[2]) - 1, Number(dateOnly[3]))
    : new Date(value);
  return Number.isNaN(d.getTime()) ? null : d;
}

function formatWith(value: DateInput, options: Intl.DateTimeFormatOptions): string {
  if (value === null || value === undefined || value === "") return "-";
  const d = toDate(value);
  return d ? new Intl.DateTimeFormat("id-ID", options).format(d) : String(value);
}

/** "17 Agu 2026" */
export function formatDate(value: DateInput): string {
  return formatWith(value, { day: "numeric", month: "short", year: "numeric" });
}

/** "17 Agu 2026, 14.05" */
export function formatDateTime(value: DateInput): string {
  return formatWith(value, {
    day: "numeric",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

/** "14.05" */
export function formatTime(value: DateInput): string {
  return formatWith(value, { hour: "2-digit", minute: "2-digit" });
}

// ---------- Input nominal ----------

/**
 * Baca nominal rupiah yang diketik user. Menerima format Indonesia
 * ("1.500.000,50"), format Inggris ("1,500,000.00"), dan angka polos
 * ("1500000"); awalan "Rp" & spasi diabaikan. Hasil dibulatkan ke rupiah.
 * Kosong -> 0. Format yang tidak bisa dibaca dengan pasti -> null (penanya
 * wajib menolak, bukan menebak). Dulu dialog Lepas Aset membuang semua
 * non-digit sehingga "1.500.000,50" terbaca 150.000.050 (cek gap 2026-10-09).
 */
export function parseRupiahInput(raw: string): number | null {
  const s = raw.replace(/rp/gi, "").replace(/\s/g, "");
  if (s === "") return 0;
  let normalized: string | null = null;
  if (/^\d{1,3}(\.\d{3})+(,\d{1,2})?$/.test(s) || /^\d+,\d{1,2}$/.test(s)) {
    normalized = s.replace(/\./g, "").replace(",", "."); // Indonesia
  } else if (/^\d{1,3}(,\d{3})+(\.\d{1,2})?$/.test(s) || /^\d+\.\d{1,2}$/.test(s)) {
    normalized = s.replace(/,/g, ""); // Inggris
  } else if (/^\d+$/.test(s)) {
    normalized = s;
  }
  if (normalized === null) return null;
  const value = Number(normalized);
  return Number.isFinite(value) ? Math.round(value) : null;
}

// Fase 46 -- multi-currency (Lead.currency), dipakai selain formatRupiah
// yang tetap IDR-only untuk modul lain (payroll/finance/accounting).
export function formatCurrency(
  value: number | null | undefined,
  currency: string | null | undefined
): string {
  if (value === null || value === undefined) return "-";
  if (!currency || currency === "IDR") return formatRupiah(value);
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency,
    maximumFractionDigits: 2,
  }).format(value);
}
