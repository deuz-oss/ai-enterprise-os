import { useMe } from "../api/auth";
import { FormEvent, useMemo, useState } from "react";
import { AlertTriangle, Building2, CheckCircle2, XCircle } from "lucide-react";
import { PageHeader } from "../components/workspace";
import {
  type Column,
  confirmDialog,
  DataTable,
  KpiCard,
  type PillTab,
  PillTabs,
  QueryState,
} from "../components/ui";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Navigate } from "react-router-dom";
import { api, formatDate, formatDateTime, formatRupiah } from "../api/client";

interface TenantRow {
  id: string;
  name: string;
  slug: string;
  status: string;
  billing_mode: string;
  created_at: string;
}

interface Provisioned {
  id: string;
  name: string;
  slug: string;
  admin_email: string;
  admin_initial_password: string;
}

interface LicenseRow {
  app_key: string;
  name: string;
  status: string | null;
}

interface BundleRow {
  key: string;
  name: string;
  apps: string[];
  description: string;
  price_model: string;
}

interface UsageLine {
  sku: string;
  label: string;
  metric: string;
  qty?: number;
  qty_invoice?: number;
  qty_faktur?: number;
  rate?: number;
  base?: number;
  amount: number | null;
  note?: string;
}

interface UsageReport {
  period: string;
  billing_mode: string;
  lines: UsageLine[];
  total_known: number;
}

interface BillingTransaction {
  id: string;
  type: string;
  amount: number;
  ref_event: string;
  created_at: string;
}

interface BillingSummary {
  tier: string | null;
  subscription_status: string | null;
  cycle_remaining: number;
  cycle_included: number;
  credit_balance: number;
  state: "normal" | "warning" | "empty";
  recent_transactions: BillingTransaction[];
}

const BILLING_STATE_CLS: Record<string, string> = {
  normal: "pill p-green",
  warning: "pill p-orange",
  empty: "pill p-red",
};

function currentPeriod(): string {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`;
}

const STATUS_BADGES: Record<string, string> = {
  aktif: "pill p-green",
  ditangguhkan: "pill p-red",
};

// Mode billing per-tenant — PRD v3.0 §1: internal bypass semua guard lisensi,
// commercial selalu enforce, inherit ikut APP_MODE global (.env).
const BILLING_MODE_LABELS: Record<string, { label: string; cls: string; hint: string }> = {
  inherit: { label: "inherit", cls: "pill p-gray", hint: "ikut APP_MODE global (.env)" },
  internal: { label: "internal", cls: "pill p-blue", hint: "bypass semua guard lisensi" },
  commercial: { label: "commercial", cls: "pill p-orange", hint: "selalu enforce lisensi" },
};

export default function PlatformTenants() {
  const qc = useQueryClient();
  const [provisioned, setProvisioned] = useState<Provisioned | null>(null);

  const me = useMe();
  const tenantsQuery = useQuery({
    queryKey: ["platform-tenants"],
    queryFn: () => api.get<TenantRow[]>("/platform/tenants"),
    enabled: me.data?.role === "platform_admin",
  });
  const tenants = tenantsQuery.data;
  const isLoading = tenantsQuery.isPending;

  const provision = useMutation({
    meta: { errorHandled: true },
    mutationFn: (body: Record<string, unknown>) =>
      api.post<Provisioned>("/platform/tenants", body),
    onSuccess: (data) => {
      setProvisioned(data);
      qc.invalidateQueries({ queryKey: ["platform-tenants"] });
    },
  });

  const toggleStatus = useMutation({
    mutationFn: ({ id, status }: { id: string; status: string }) =>
      api.patch(`/platform/tenants/${id}`, { status }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["platform-tenants"] }),
  });

  const setBillingMode = useMutation({
    mutationFn: ({ id, billingMode }: { id: string; billingMode: string }) =>
      api.patch(`/platform/tenants/${id}/billing-mode`, { billing_mode: billingMode }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["platform-tenants"] }),
  });

  const [expandedId, setExpandedId] = useState<string | null>(null);
  const { data: licenses } = useQuery({
    queryKey: ["licenses", expandedId],
    queryFn: () => api.get<LicenseRow[]>(`/platform/tenants/${expandedId}/licenses`),
    enabled: Boolean(expandedId),
  });
  // 4 bundel komersial Opsi F (CRM & Recruitment, Workforce, Payroll & Finance,
  // Accounting; dulu bermerek "... Cloud") — dari
  // backend (core/apps.py BUNDLE_REGISTRY), bukan hardcode, supaya selalu
  // sinkron dengan definisi resmi.
  const { data: bundles } = useQuery({
    queryKey: ["bundles"],
    queryFn: () => api.get<BundleRow[]>("/platform/bundles"),
    enabled: Boolean(expandedId),
  });

  const setLicense = useMutation({
    mutationFn: ({
      tenantId,
      appKey,
      status,
    }: {
      tenantId: string;
      appKey: string;
      status: string;
    }) =>
      api.patch(`/platform/tenants/${tenantId}/licenses/${appKey}`, { status }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["licenses"] }),
  });

  // Grant/cabut SEMUA app teknis dalam satu bundle sekaligus — mencegah
  // bundle "setengah aktif" (mis. recruitment nyala tanpa sales_crm) yang
  // bisa terjadi kalau app_key diatur satu-satu.
  const setBundle = useMutation({
    mutationFn: ({
      tenantId,
      bundleKey,
      status,
    }: {
      tenantId: string;
      bundleKey: string;
      status: string;
    }) =>
      api.patch(`/platform/tenants/${tenantId}/bundles/${bundleKey}`, { status }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["licenses"] }),
  });

  const [billingExpandedId, setBillingExpandedId] = useState<string | null>(null);
  const { data: billingByTenant } = useQuery({
    queryKey: ["tenant-billing-list", tenants?.map((t) => t.id).join(",")],
    queryFn: async () => {
      const entries = await Promise.all(
        (tenants ?? []).map(async (t) => {
          try {
            return [t.id, await api.get<BillingSummary>(`/platform/tenants/${t.id}/billing-summary`)] as const;
          } catch {
            return [t.id, null] as const;
          }
        })
      );
      return Object.fromEntries(entries) as Record<string, BillingSummary | null>;
    },
    enabled: Boolean(tenants?.length),
  });
  const [statusTab, setStatusTab] = useState("");
  const allTenants = tenants ?? [];
  const filteredTenants = useMemo(
    () => allTenants.filter((t) => !statusTab || t.status === statusTab),
    [allTenants, statusTab]
  );
  const statusTabs: PillTab[] = [
    { key: "", label: "Semua", count: allTenants.length },
    { key: "aktif", label: "Aktif", count: allTenants.filter((t) => t.status === "aktif").length },
    {
      key: "ditangguhkan",
      label: "Ditangguhkan",
      count: allTenants.filter((t) => t.status === "ditangguhkan").length,
    },
  ];
  const criticalBalanceCount = allTenants.filter((t) => {
    const state = billingByTenant?.[t.id]?.state;
    return state === "warning" || state === "empty";
  }).length;
  const billingSummaryQuery = useQuery({
    queryKey: ["tenant-billing", billingExpandedId],
    queryFn: () => api.get<BillingSummary>(`/platform/tenants/${billingExpandedId}/billing-summary`),
    enabled: Boolean(billingExpandedId),
  });
  const billingSummary = billingSummaryQuery.data;
  const overrideSubscription = useMutation({
    mutationFn: ({ tenantId, tier }: { tenantId: string; tier: string }) =>
      api.patch(`/platform/tenants/${tenantId}/subscription`, { tier }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["tenant-billing"] });
      qc.invalidateQueries({ queryKey: ["tenant-billing-list"] });
    },
  });

  const [usageExpandedId, setUsageExpandedId] = useState<string | null>(null);
  const [usagePeriod, setUsagePeriod] = useState<string>(currentPeriod);
  const usageQuery = useQuery({
    queryKey: ["tenant-usage", usageExpandedId, usagePeriod],
    queryFn: () =>
      api.get<UsageReport>(
        `/platform/tenants/${usageExpandedId}/usage?period=${usagePeriod}`
      ),
    enabled: Boolean(usageExpandedId),
  });
  const usage = usageQuery.data;

  if (me.isLoading) return <p className="text-sm" style={{ color: "var(--text-muted)" }}>Memuat...</p>;
  if (me.data?.role !== "platform_admin") return <Navigate to="/" replace />;

  function handleProvision(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    provision.mutate({
      name: form.get("name"),
      slug: form.get("slug"),
      admin_email: form.get("admin_email"),
      admin_full_name: form.get("admin_full_name"),
      admin_password: form.get("admin_password"),
    });
  }

  // ---------- Tabel tenant (DataTable) ----------
  // Panel detail dulu dirender SETELAH semua baris (bukan di bawah tenant
  // yang diklik); kini baris ekspansi tepat di bawah tenantnya.
  function renderTenantPanels(t: TenantRow) {
    if (t.id !== expandedId && t.id !== usageExpandedId && t.id !== billingExpandedId) return null;
    return (
      <div className="space-y-4">
        {t.id === expandedId && (
          <div>
            <p className="mb-2 text-xs font-medium" style={{ color: "var(--warning)" }}>
              Legacy Opsi F — tidak lagi ditegakkan sejak Fase 28 (akses sekarang mengikuti
              status langganan, lihat panel "Billing Opsi G"). Dipertahankan untuk riwayat.
            </p>
            <p className="mb-2 text-xs" style={{ color: "var(--th-color)" }}>
              Lisensi dikelompokkan per bundel komersial Opsi F — pakai tombol bundel
              supaya semua app teknis di dalamnya nyala/mati bersamaan (tidak "setengah
              aktif"), atau atur app satu-satu lewat dropdown bila perlu.
            </p>
            <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
              {(bundles ?? []).map((b) => {
                const rows = (licenses ?? []).filter((lic) => b.apps.includes(lic.app_key));
                const allActive = rows.length > 0 && rows.every((r) => r.status === "aktif");
                return (
                  <div
                    key={b.key}
                    className="rounded-lg border p-2.5"
                    style={{ backgroundColor: "var(--bg-elevated)", borderColor: "var(--border)" }}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-semibold" style={{ color: "var(--text)" }}>
                        {b.name}
                      </span>
                      <div className="flex shrink-0 gap-1.5">
                        <button
                          disabled={setBundle.isPending}
                          onClick={() =>
                            setBundle.mutate({ tenantId: expandedId, bundleKey: b.key, status: "aktif" })
                          }
                          className="cursor-pointer rounded px-2 py-0.5 text-[11px] font-medium disabled:cursor-not-allowed disabled:opacity-50"
                          style={{ color: "var(--accent)", backgroundColor: "var(--accent-tint)" }}
                        >
                          Aktifkan Semua
                        </button>
                        <button
                          disabled={setBundle.isPending || !allActive}
                          onClick={() =>
                            setBundle.mutate({ tenantId: expandedId, bundleKey: b.key, status: "kedaluwarsa" })
                          }
                          className="cursor-pointer rounded px-2 py-0.5 text-[11px] font-medium text-rose-600 dark:text-rose-400 disabled:cursor-not-allowed disabled:opacity-40"
                          style={{ backgroundColor: "rgba(225,29,72,.08)" }}
                        >
                          Cabut Semua
                        </button>
                      </div>
                    </div>
                    <div className="mt-2 space-y-1.5">
                      {rows.map((lic) => (
                        <div key={lic.app_key} className="flex items-center justify-between gap-2">
                          <span className="truncate text-xs" style={{ color: "var(--text-muted)" }}>
                            {lic.name}
                          </span>
                          <select
                            value={lic.status ?? ""}
                            onChange={(e) =>
                              setLicense.mutate({
                                tenantId: expandedId,
                                appKey: lic.app_key,
                                status: e.target.value,
                              })
                            }
                            className="input w-auto py-1 text-xs"
                          >
                            <option value="">—</option>
                            <option value="aktif">aktif</option>
                            <option value="trial">trial</option>
                            <option value="kedaluwarsa">kedaluwarsa</option>
                          </select>
                        </div>
                      ))}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        )}
        {t.id === usageExpandedId && (
          <div>
            <p className="mb-2 text-xs font-medium" style={{ color: "var(--warning)" }}>
              Legacy Opsi F — laporan estimasi lama, bukan sumber tagihan aktif sejak Fase 28.
            </p>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="text-xs font-semibold uppercase tracking-wide" style={{ color: "var(--th-color)" }}>
                Estimasi tagihan — belum menagih, hanya laporan pemakaian
              </p>
              <input
                type="month"
                value={usagePeriod}
                onChange={(e) => setUsagePeriod(e.target.value || currentPeriod())}
                className="input w-auto py-1 text-xs"
                aria-label="Periode"
              />
            </div>
            {/* Pengecualian sengaja dari DataTable: panel ringkas di dalam baris
                ekspansi (latar --hover) -- teks sekunder pakai --th-color, bukan
                --text-muted (gagal AA di --hover). */}
            <div className="mt-2">
              <QueryState query={usageQuery} compact>
                {usage && (
                  <>
                    <div
                      className="overflow-x-auto"
                      role="region"
                      aria-label="Pemakaian per SKU"
                      tabIndex={0}
                    >
                      <table className="w-full">
                        <caption className="sr-only">Estimasi pemakaian per SKU periode {usagePeriod}</caption>
                        <thead>
                          <tr>
                            <th scope="col" className="th">SKU</th>
                            <th scope="col" className="th num">Jumlah</th>
                            <th scope="col" className="th num">Estimasi</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y" style={{ borderColor: "var(--border)" }}>
                          {usage.lines.map((line, idx) => (
                            <tr key={`${line.sku}-${line.metric}-${idx}`}>
                              <th scope="row" className="td text-left font-normal">
                                {line.label}
                              </th>
                              <td className="td num" style={{ color: "var(--th-color)" }}>
                                {line.qty !== undefined
                                  ? line.qty
                                  : line.qty_invoice !== undefined
                                    ? `${line.qty_invoice} inv · ${line.qty_faktur} faktur`
                                    : "—"}
                              </td>
                              <td className="td num font-medium">
                                {line.amount !== null ? formatRupiah(line.amount) : (
                                  <span title={line.note} style={{ color: "var(--th-color)" }}>
                                    belum diketahui
                                  </span>
                                )}
                              </td>
                            </tr>
                          ))}
                          {usage.lines.length === 0 && (
                            <tr>
                              <td colSpan={3} className="td py-8 text-center" style={{ color: "var(--th-color)" }}>
                                Tidak ada SKU berlisensi untuk periode ini.
                              </td>
                            </tr>
                          )}
                        </tbody>
                      </table>
                    </div>
                    <p className="num mt-2 text-sm font-semibold" style={{ color: "var(--text)" }}>
                      Total diketahui: {formatRupiah(usage.total_known)}
                    </p>
                  </>
                )}
              </QueryState>
            </div>
          </div>
        )}
        {t.id === billingExpandedId && (
          <div>
            <QueryState query={billingSummaryQuery} compact>
            {billingSummary && (
              <div className="space-y-3">
                <div className="flex flex-wrap items-center gap-4">
                  <div>
                    <p className="text-xs" style={{ color: "var(--th-color)" }}>
                      Tier saat ini
                    </p>
                    <p className="text-sm font-semibold" style={{ color: "var(--text)" }}>
                      {billingSummary.tier ?? "foundation-only"}
                    </p>
                  </div>
                  <div>
                    <p className="text-xs" style={{ color: "var(--th-color)" }}>
                      Sisa jatah cycle
                    </p>
                    <p className="text-sm font-semibold" style={{ color: "var(--text)" }}>
                      {formatRupiah(billingSummary.cycle_remaining)} /{" "}
                      {formatRupiah(billingSummary.cycle_included)}
                    </p>
                  </div>
                  <div>
                    <p className="text-xs" style={{ color: "var(--th-color)" }}>
                      Saldo top up
                    </p>
                    <p className="text-sm font-semibold" style={{ color: "var(--text)" }}>
                      {formatRupiah(billingSummary.credit_balance)}
                    </p>
                  </div>
                  <div className="ml-auto flex items-center gap-2">
                    <label htmlFor="override_tier" className="text-xs" style={{ color: "var(--th-color)" }}>
                      Override tier manual:
                    </label>
                    <select
                      id="override_tier"
                      defaultValue=""
                      disabled={overrideSubscription.isPending}
                      onChange={(e) => {
                        if (!e.target.value) return;
                        overrideSubscription.mutate({
                          tenantId: billingExpandedId,
                          tier: e.target.value,
                        });
                        e.target.value = "";
                      }}
                      className="input w-auto py-1 text-xs"
                    >
                      <option value="">— pilih tier —</option>
                      <option value="tier1">tier1</option>
                      <option value="tier2">tier2</option>
                      <option value="tier3">tier3</option>
                    </select>
                  </div>
                </div>
                {/* Pengecualian sengaja dari DataTable (lihat panel pemakaian di atas). */}
                <div
                  className="overflow-x-auto"
                  role="region"
                  aria-label="Transaksi billing terakhir"
                  tabIndex={0}
                >
                  <table className="w-full">
                    <caption className="sr-only">Transaksi billing terakhir tenant {t.name}</caption>
                    <thead>
                      <tr>
                        <th scope="col" className="th">Waktu</th>
                        <th scope="col" className="th">Kejadian</th>
                        <th scope="col" className="th num">Jumlah</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y" style={{ borderColor: "var(--border)" }}>
                      {billingSummary.recent_transactions.map((tx) => (
                        <tr key={tx.id}>
                          <td className="td whitespace-nowrap" style={{ color: "var(--th-color)" }}>
                            {formatDateTime(tx.created_at)}
                          </td>
                          <td className="td">{tx.ref_event}</td>
                          <td className="td num">
                            {tx.amount >= 0 ? "+" : ""}
                            {formatRupiah(tx.amount)}
                          </td>
                        </tr>
                      ))}
                      {billingSummary.recent_transactions.length === 0 && (
                        <tr>
                          <td colSpan={3} className="td py-8 text-center" style={{ color: "var(--th-color)" }}>
                            Belum ada transaksi.
                          </td>
                        </tr>
                      )}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
            </QueryState>
          </div>
        )}
      </div>
    );
  }

  const tenantColumns: Column<TenantRow>[] = [
    { key: "name", header: "Nama", className: "font-medium", cell: (t) => t.name, sortValue: (t) => t.name },
    { key: "slug", header: "Slug", className: "font-mono text-xs", cell: (t) => t.slug, sortValue: (t) => t.slug },
    {
      key: "status",
      header: "Status",
      sortValue: (t) => t.status,
      cell: (t) => <span className={`badge border-0 ${STATUS_BADGES[t.status] ?? ""}`}>{t.status}</span>,
    },
    {
      key: "billing_mode",
      header: "Mode Billing",
      cell: (t) => {
        const bm = BILLING_MODE_LABELS[t.billing_mode] ?? BILLING_MODE_LABELS.inherit;
        return (
          <select
            title={bm.hint}
            aria-label={`Mode billing ${t.name}`}
            value={t.billing_mode}
            disabled={setBillingMode.isPending}
            onChange={(e) => setBillingMode.mutate({ id: t.id, billingMode: e.target.value })}
            className={`badge cursor-pointer border-0 ${bm.cls}`}
          >
            {Object.entries(BILLING_MODE_LABELS).map(([value, meta]) => (
              <option key={value} value={value}>
                {meta.label}
              </option>
            ))}
          </select>
        );
      },
    },
    {
      key: "tier",
      header: "Tier & Saldo",
      sortValue: (t) => {
        const tb = billingByTenant?.[t.id];
        return tb ? tb.cycle_remaining + tb.credit_balance : null;
      },
      cell: (t) => {
        const tb = billingByTenant?.[t.id];
        return tb ? (
          <span className={`badge border-0 ${BILLING_STATE_CLS[tb.state]}`}>
            {tb.tier ?? "foundation"} · {formatRupiah(tb.cycle_remaining + tb.credit_balance)}
          </span>
        ) : (
          <span className="text-xs" style={{ color: "var(--th-color)" }}>
            —
          </span>
        );
      },
    },
    {
      key: "created",
      header: "Dibuat",
      className: "whitespace-nowrap text-xs",
      cell: (t) => formatDate(t.created_at),
      sortValue: (t) => t.created_at,
    },
    {
      key: "aksi",
      header: "Aksi",
      cell: (t) => (
        <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
          {t.status === "aktif" ? (
            <button
              className="btn-secondary py-1 text-xs text-rose-700 dark:text-rose-400"
              disabled={toggleStatus.isPending}
              onClick={() =>
                // Menangguhkan = SEMUA user tenant ini langsung gagal login.
                confirmDialog({
                  title: `Tangguhkan tenant ${t.name}?`,
                  message:
                    "Semua user tenant ini tidak bisa login sampai tenant diaktifkan kembali. Data tidak dihapus.",
                  confirmLabel: "Tangguhkan",
                  requireText: t.slug,
                  onConfirm: () => toggleStatus.mutate({ id: t.id, status: "ditangguhkan" }),
                })
              }
            >
              Tangguhkan
            </button>
          ) : (
            <button
              className="btn-secondary py-1 text-xs text-emerald-700 dark:text-emerald-400"
              disabled={toggleStatus.isPending}
              onClick={() => toggleStatus.mutate({ id: t.id, status: "aktif" })}
            >
              Aktifkan
            </button>
          )}
          <button
            className="text-xs font-medium hover:opacity-80"
            style={{ color: "var(--accent)" }}
            aria-expanded={expandedId === t.id}
            onClick={() => setExpandedId(expandedId === t.id ? null : t.id)}
          >
            {expandedId === t.id ? "Tutup Lisensi" : "Lisensi"}
          </button>
          <button
            className="text-xs font-medium hover:opacity-80"
            style={{ color: "var(--accent)" }}
            aria-expanded={usageExpandedId === t.id}
            onClick={() => setUsageExpandedId(usageExpandedId === t.id ? null : t.id)}
          >
            {usageExpandedId === t.id ? "Tutup Tagihan" : "Estimasi Tagihan"}
          </button>
          <button
            className="text-xs font-medium hover:opacity-80"
            style={{ color: "var(--accent)" }}
            aria-expanded={billingExpandedId === t.id}
            onClick={() => setBillingExpandedId(billingExpandedId === t.id ? null : t.id)}
          >
            {billingExpandedId === t.id ? "Tutup Billing" : "Billing Opsi G"}
          </button>
        </div>
      ),
    },
  ];

  return (
    <div className="space-y-4">
      <div>
        <PageHeader icon={Building2} title="Manajemen Tenant" />
        <p className="mt-1 text-sm" style={{ color: "var(--text-muted)" }}>
          Platform SaaS — satu tenant = satu perusahaan outsourcing pelanggan.
        </p>
      </div>

      <form onSubmit={handleProvision} className="card grid grid-cols-1 gap-3 sm:grid-cols-3">
        <input name="name" required placeholder="Nama perusahaan *" className="input" />
        <input
          name="slug"
          required
          pattern="[a-z0-9-]{2,100}"
          title="huruf kecil, angka, tanda minus"
          placeholder="Slug (mis. pt-maju) *"
          className="input"
        />
        <input name="admin_full_name" required placeholder="Nama admin *" className="input" />
        <input
          name="admin_email"
          type="email"
          required
          placeholder="Email admin *"
          className="input"
        />
        <input
          name="admin_password"
          type="text"
          required
          minLength={8}
          placeholder="Password awal admin (min 8) *"
          className="input"
        />
        <button type="submit" disabled={provision.isPending} className="btn">
          {provision.isPending ? "Membuat..." : "+ Provision Tenant"}
        </button>
        {provision.error && (
          <p className="text-sm text-red-600 dark:text-red-400 sm:col-span-3">
            {(provision.error as Error).message}
          </p>
        )}
      </form>

      {provisioned && (
        <div className="card p-green flex items-start gap-3">
          <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0" />
          <div className="flex-1">
            <h2 className="font-semibold">
              Tenant "{provisioned.name}" dibuat
            </h2>
            <p className="mt-2 text-sm" style={{ color: "var(--text-muted)" }}>
              Kredensial admin pertama — tampilkan <b>sekali ini saja</b>, teruskan ke klien:
            </p>
            <div className="mt-2 flex flex-wrap gap-4 font-mono text-sm">
              <span>Email: {provisioned.admin_email}</span>
              <span>Password: {provisioned.admin_initial_password}</span>
            </div>
            <button
              className="btn-secondary mt-3 text-xs"
              onClick={() => setProvisioned(null)}
            >
              Saya sudah menyimpan
            </button>
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <KpiCard label="Total Tenant" value={allTenants.length} icon={Building2} iconTone="info" />
        <KpiCard
          label="Tenant Aktif"
          value={allTenants.filter((t) => t.status === "aktif").length}
          icon={CheckCircle2}
          iconTone="success"
        />
        <KpiCard
          label="Ditangguhkan"
          value={allTenants.filter((t) => t.status === "ditangguhkan").length}
          icon={XCircle}
          iconTone="neutral"
        />
        <KpiCard
          label="Saldo Kritis/Habis"
          value={criticalBalanceCount}
          icon={AlertTriangle}
          iconTone="danger"
          badge={criticalBalanceCount > 0 ? { label: "Perlu Perhatian", tone: "danger" } : undefined}
        />
      </div>

      <PillTabs tabs={statusTabs} value={statusTab} onChange={setStatusTab} />

      <DataTable
        label="Daftar tenant"
        rows={filteredTenants}
        columns={tenantColumns}
        rowKey={(t) => t.id}
        query={tenantsQuery}
        defaultSort={{ key: "name", dir: "asc" }}
        renderExpanded={renderTenantPanels}
        emptyTitle="Tidak ada tenant untuk status ini."
      />

      <p className="text-xs" style={{ color: "var(--text-muted)" }}>
        Menangguhkan tenant langsung memblokir seluruh akun di dalamnya saat login.
      </p>
    </div>
  );
}
