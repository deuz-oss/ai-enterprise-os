import { ReminderDraftDialog, type ReminderDraft } from "../components/ReminderDraftDialog";
import { InvoiceReconciliationPanel } from "../components/InvoiceReconciliation";
import { FormEvent, useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { UrlFilterBar } from "../components/UrlFilterBar";
import { AlertTriangle, CheckCircle2, FileWarning, Receipt } from "lucide-react";
import { PageHeader } from "../components/workspace";
import { toast } from "sonner";
import {
  type Column,
  confirmDialog,
  CurrencyInput,
  DataTable,
  KpiCard,
  MONTH_NAMES,
  type PillTab,
  PillTabs,
  TruncatedNotice,
} from "../components/ui";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, downloadFile, formatDate, formatRupiah } from "../api/client";
import { useClientOptions } from "../api/lookups";
import { searchParam, useDebounced } from "../lib/useDebounced";
import { runBulk } from "../lib/selection";

interface InvoiceRow {
  id: string;
  invoice_no: string;
  client_id: string;
  year: number;
  month: number;
  payroll_total: number;
  fee_amount: number;
  ppn_amount: number;
  pph23_amount: number;
  total_due: number;
  status: string;
  issued_date: string | null;
  due_date: string | null;
  paid_at: string | null;
  tax_invoice_no: string | null;
  tax_invoice_status: string | null;
  tax_invoice_date: string | null;
  lawan_npwp: string | null;
  lawan_nama: string | null;
  lawan_alamat: string | null;
  dpp_amount: number | null;
  kode_transaksi: string | null;
  no_seri_faktur: string | null;
  faktur_pengganti_ref: string | null;
  faktur_status_detail: string | null;
  efaktur_nsr: string | null;
  efaktur_qr_url: string | null;
}

interface AgingRow {
  invoice_id: string;
  invoice_no: string;
  client_name: string;
  total_due: number;
  days_overdue: number;
  bucket: string;
}

interface CashFlowRow {
  id: string;
  direction: string;
  category: string;
  amount: number;
  entry_date: string;
}

interface MonthlyFlow {
  year: number;
  month: number;
  inflow: number;
  outflow: number;
  net: number;
}

interface ForecastResult {
  history: MonthlyFlow[];
  projection: MonthlyFlow[];
  pending_receivables: number;
  outlook: string;
  summary: string;
  risks: string[];
  recommendations: string[];
  model: string;
}

const STATUS_LABELS: Record<string, { label: string; cls: string }> = {
  draft: { label: "draft", cls: "pill p-gray" },
  terkirim: { label: "terkirim", cls: "pill p-yellow" },
  dibayar: { label: "dibayar", cls: "pill p-green" },
  dibatalkan: { label: "dibatalkan", cls: "pill p-red" },
};

// Faktur pajak e-Faktur DJP — PRD v3.0 §7 (state machine §11).
const FAKTUR_LABELS: Record<string, { label: string; cls: string }> = {
  belum_buat: { label: "belum dibuat", cls: "pill p-gray" },
  draft: { label: "draft", cls: "pill p-blue" },
  menunggu_approval: { label: "menunggu approval", cls: "pill p-yellow" },
  terkirim_djp: { label: "terkirim DJP", cls: "pill p-indigo" },
  approved: { label: "approved", cls: "pill p-green" },
  ditolak: { label: "ditolak", cls: "pill p-red" },
  dibatalkan: { label: "dibatalkan", cls: "pill p-orange" },
  pengganti: { label: "pengganti", cls: "pill p-violet" },
};

const KODE_TRANSAKSI_OPTIONS = [
  { value: "01", label: "01 · Penyerahan BKP/JKP" },
  { value: "04", label: "04 · DPP Nilai Lain" },
  { value: "09", label: "09 · Aktiva Pasal 16D" },
];

export default function Finance() {
  const qc = useQueryClient();
  const [showGenerate, setShowGenerate] = useState(false);
  const [cfYear, setCfYear] = useState(() => new Date().getFullYear());
  const [forecast, setForecast] = useState<ForecastResult | null>(null);
  const [fakturOpenId, setFakturOpenId] = useState<string | null>(null);
  // Rekonsiliasi invoice ↔ absensi disetujui: dihitung on-demand per invoice.
  const [reconOpenId, setReconOpenId] = useState<string | null>(null);
  const [fakturError, setFakturError] = useState<string | null>(null);

  const [clientFilter, setClientFilter] = useState("");
  // Tab/Pill filter (§1.5) menggantikan dropdown status lama -- filtering
  // dilakukan di klien atas SATU hasil fetch (tanpa param status) supaya
  // count di tiap pill selalu mencerminkan keseluruhan data, bukan cuma
  // subset yang kebetulan sedang aktif difilter.
  const [statusTab, setStatusTab] = useState("semua");
  // Filter dari URL (⌘K "Tampilkan daftar: …", AI opportunity #5): status &
  // client mengisi kontrol yang sudah terlihat; overdue=1 = terkirim & lewat
  // jatuh tempo (ditampilkan di baris filter aktif).
  const [searchParams] = useSearchParams();
  const urlOverdue = searchParams.get("overdue") === "1";
  useEffect(() => {
    setStatusTab(searchParams.get("status") ?? "semua");
    setClientFilter(searchParams.get("client") ?? "");
  }, [searchParams]);

  const { data: clients } = useClientOptions();
  const invoicesQuery = useQuery({
    queryKey: ["invoices", clientFilter],
    queryFn: () => {
      const params = new URLSearchParams();
      if (clientFilter) params.set("client_id", clientFilter);
      const qs = params.toString();
      return api.getPaged<InvoiceRow>(`/finance/invoices${qs ? `?${qs}` : ""}`);
    },
  });
  const invoices = invoicesQuery.data?.data;
  const invoicesTotal = invoicesQuery.data?.total;
  // Pencarian invoice di server (nomor invoice/faktur, nama klien). KPI dan
  // hitungan tab tetap dari `invoices` (semua), hanya tabel yang menyempit.
  const [invoiceSearch, setInvoiceSearch] = useState("");
  const invoiceQ = searchParam(useDebounced(invoiceSearch, 300));
  const searchedQuery = useQuery({
    queryKey: ["invoices", clientFilter, invoiceQ],
    enabled: !!invoiceQ,
    queryFn: () => {
      const params = new URLSearchParams(invoiceQ);
      if (clientFilter) params.set("client_id", clientFilter);
      return api.getPaged<InvoiceRow>(`/finance/invoices?${params.toString()}`);
    },
  });
  const tableInvoices = invoiceQ ? searchedQuery.data?.data : invoices;
  const tableTotal = invoiceQ ? searchedQuery.data?.total : invoicesTotal;
  const { data: aging } = useQuery({
    queryKey: ["aging"],
    queryFn: () => api.get<AgingRow[]>("/finance/invoices/aging"),
  });
  const { data: cashflow } = useQuery({
    queryKey: ["cashflow", cfYear],
    queryFn: () => api.get<CashFlowRow[]>(`/finance/cashflow?year=${cfYear}`),
  });

  const filteredInvoices = useMemo(() => {
    // Tanggal LOKAL (sv-SE = YYYY-MM-DD); toISOString memakai UTC.
    const today = new Date().toLocaleDateString("sv-SE");
    return (tableInvoices ?? []).filter(
      (i) =>
        (statusTab === "semua" || i.status === statusTab) &&
        (!urlOverdue || (i.status === "terkirim" && !!i.due_date && i.due_date < today))
    );
  }, [tableInvoices, statusTab, urlOverdue]);
  // ---------- Tabel invoice (DataTable) ----------
  const clientName = (id: string) => clients?.find((c) => c.id === id)?.name ?? "-";
  const sumOf = (key: "payroll_total" | "ppn_amount" | "total_due") =>
    filteredInvoices.reduce((sum, inv) => sum + Number(inv[key]), 0);

  // Dulu sekali klik: status dibayar final (backend menolak perubahan
  // berikutnya, 409) dan memposting jurnal pelunasan otomatis.
  function askMarkPaid(i: InvoiceRow) {
    confirmDialog({
      title: `Tandai ${i.invoice_no} lunas?`,
      message:
        `Invoice ${formatRupiah(Number(i.total_due))} untuk ${clientName(i.client_id)} dicatat sudah dibayar dan jurnal pelunasan diposting. Status lunas tidak bisa diubah kembali.` +
        (i.status === "draft" ? " Catatan: invoice ini masih draft (belum tercatat terkirim ke klien)." : ""),
      confirmLabel: "Tandai Lunas",
      tone: "primary",
      onConfirm: () =>
        updateStatus.mutate(
          { id: i.id, status: "dibayar" },
          {
            onSuccess: () => toast.success(`${i.invoice_no} ditandai lunas`),
            onError: (e) => toast.error(`Gagal: ${(e as Error).message}`),
          }
        ),
    });
  }

  // Aksi massal: tandai lunas beberapa invoice sekaligus (mis. setelah satu
  // transfer gabungan). Tetap PATCH per invoice, jadi jurnal pelunasan dan
  // aturan "lunas final" berlaku sama seperti satu per satu.
  function bulkMarkPaid(selected: InvoiceRow[], clear: () => void) {
    const payable = selected.filter((i) => i.status === "terkirim" || i.status === "draft");
    if (payable.length === 0) {
      return (
        <span className="text-xs" style={{ color: "var(--text-muted)" }}>
          Pilihan ini tidak berisi invoice yang bisa ditandai lunas
        </span>
      );
    }
    const total = payable.reduce((sum, i) => sum + Number(i.total_due), 0);
    const drafts = payable.filter((i) => i.status === "draft").length;
    return (
      <button
        type="button"
        className="btn-primary text-xs"
        disabled={updateStatus.isPending}
        onClick={() =>
          confirmDialog({
            title: `Tandai ${payable.length} invoice lunas?`,
            message:
              `Total ${formatRupiah(total)} dicatat sudah dibayar dan jurnal pelunasan diposting untuk tiap invoice. Status lunas tidak bisa diubah kembali.` +
              (drafts > 0 ? ` ${drafts} di antaranya masih draft (belum tercatat terkirim).` : "") +
              (selected.length > payable.length
                ? ` ${selected.length - payable.length} invoice lain (sudah lunas/batal) dilewati.`
                : ""),
            confirmLabel: `Tandai ${payable.length} Lunas`,
            requireText: payable.length > 1 ? String(payable.length) : undefined,
            tone: "primary",
            onConfirm: async () => {
              const res = await runBulk(payable, (i) =>
                updateStatus.mutateAsync({ id: i.id, status: "dibayar" })
              );
              clear();
              if (res.failed.length === 0) toast.success(`${res.ok.length} invoice ditandai lunas`);
              else
                toast.error(
                  `${res.ok.length} lunas, ${res.failed.length} gagal (${res.failed
                    .map((f) => f.row.invoice_no)
                    .join(", ")}): ${res.failed[0].error}`
                );
            },
          })
        }
      >
        Tandai {payable.length} lunas
      </button>
    );
  }

  function renderFakturCell(i: InvoiceRow) {
    const fakturStatus = i.tax_invoice_status ?? "belum_buat";
    const ft = FAKTUR_LABELS[fakturStatus] ?? FAKTUR_LABELS.belum_buat;
    const isOpen = fakturOpenId === i.id;
    return (
        <div className="flex flex-wrap items-center gap-2">
          <button
            title={i.faktur_status_detail ?? undefined}
            onClick={() => {
              setFakturError(null);
              setFakturOpenId(isOpen ? null : i.id);
            }}
            className={`badge cursor-pointer ${ft.cls}`}
          >
            {i.no_seri_faktur ? `${i.no_seri_faktur} · ` : ""}
            {ft.label}
          </button>
          {(fakturStatus === "belum_buat" || fakturStatus === "draft" || fakturStatus === "ditolak") && (
            <button
              className="btn-secondary px-2 py-1 text-xs"
              disabled={sendTaxInvoice.isPending}
              onClick={() => sendTaxInvoice.mutate(i.id)}
            >
              Kirim ke DJP
            </button>
          )}
          {fakturStatus === "approved" && (
            <button
              className="btn-secondary px-2 py-1 text-xs"
              onClick={() => downloadFile(`/finance/invoices/${i.id}/tax-invoice/pdf`)}
            >
              Unduh PDF
            </button>
          )}
          {fakturStatus === "approved" && i.efaktur_qr_url && (
            <a
              href={i.efaktur_qr_url}
              target="_blank"
              rel="noreferrer"
              className="btn-secondary px-2 py-1 text-xs"
            >
              QR e-Faktur
            </a>
          )}
          {fakturStatus === "approved" && i.tax_invoice_date && (
            <span className="text-xs" style={{ color: "var(--text-muted)" }}>
              {i.tax_invoice_date}
            </span>
          )}
          {i.faktur_pengganti_ref && (
            <span className="pill p-yellow text-[10px]">Pengganti</span>
          )}
          {fakturStatus !== "belum_buat" &&
            fakturStatus !== "dibatalkan" &&
            fakturStatus !== "pengganti" && (
              <button
                className="text-xs"
                style={{ color: "var(--text-muted)" }}
                disabled={cancelTaxInvoice.isPending}
                onClick={() =>
                  confirmDialog({
                    title: `Batalkan faktur pajak ${i.invoice_no}?`,
                    message:
                      "Status faktur pajak menjadi dibatalkan dan tidak bisa diaktifkan lagi. Untuk koreksi, buat faktur pengganti.",
                    confirmLabel: "Batalkan Faktur",
                    requireText: i.invoice_no,
                    onConfirm: () =>
                      cancelTaxInvoice.mutate(i.id, {
                        onSuccess: () => toast.success(`Faktur pajak ${i.invoice_no} dibatalkan`),
                        onError: (e) => toast.error(`Gagal membatalkan: ${(e as Error).message}`),
                      }),
                  })
                }
              >
                Batalkan
              </button>
            )}
        </div>
    );
  }

  function renderFakturForm(i: InvoiceRow) {
    return (
      <form
        onSubmit={(e) => handleSetFaktur(e, i.id)}
        className="grid grid-cols-1 gap-2 py-2 sm:grid-cols-3"
      >
        <input
          name="lawan_nama"
          defaultValue={i.lawan_nama ?? ""}
          placeholder="Nama lawan transaksi"
          required
          className="input"
        />
        <input
          name="lawan_npwp"
          defaultValue={i.lawan_npwp ?? ""}
          placeholder="NPWP lawan (xx.xxx.xxx.x-xxx.xxx)"
          required
          className="input"
        />
        <input
          name="lawan_alamat"
          defaultValue={i.lawan_alamat ?? ""}
          placeholder="Alamat lawan transaksi"
          className="input"
        />
        <CurrencyInput
          name="dpp_amount"
          defaultValue={i.dpp_amount ?? Number(i.total_due)}
          placeholder="DPP"
          aria-label="DPP (rupiah)"
          required
          block
        />
        <select name="kode_transaksi" defaultValue={i.kode_transaksi ?? "01"} className="input">
          {KODE_TRANSAKSI_OPTIONS.map((k) => (
            <option key={k.value} value={k.value}>
              {k.label}
            </option>
          ))}
        </select>
        <input
          name="no_seri_faktur"
          defaultValue={i.no_seri_faktur ?? ""}
          placeholder="No. Seri Faktur (010.001-26.xxxxxxxx)"
          required
          className="input"
        />
        <div className="flex items-center gap-2 sm:col-span-3">
          <button type="submit" disabled={setTaxInvoice.isPending} className="btn">
            Simpan Faktur
          </button>
          <button
            type="button"
            className="btn-secondary"
            onClick={() => setFakturOpenId(null)}
          >
            Batal
          </button>
          {fakturError && <span className="text-xs text-rose-700 dark:text-rose-400">{fakturError}</span>}
        </div>
      </form>
    );
  }

  const invoiceColumns: Column<InvoiceRow>[] = [
    {
      key: "invoice_no",
      header: "No. Invoice",
      className: "font-mono text-xs whitespace-nowrap",
      cell: (i) => i.invoice_no,
      sortValue: (i) => i.invoice_no,
    },
    {
      key: "client",
      header: "Klien",
      cell: (i) => clientName(i.client_id),
      sortValue: (i) => clientName(i.client_id),

      truncate: true,
    },
    {
      key: "period",
      header: "Periode",
      className: "whitespace-nowrap",
      cell: (i) => `${String(i.month).padStart(2, "0")}/${i.year}`,
      sortValue: (i) => i.year * 100 + i.month,
      csvValue: (i) => `${String(i.month).padStart(2, "0")}/${i.year}`,
    },
    {
      key: "payroll_total",
      header: "Payroll",
      numeric: true,
      cell: (i) => formatRupiah(Number(i.payroll_total)),
      sortValue: (i) => Number(i.payroll_total),
      footer: formatRupiah(sumOf("payroll_total")),
    },
    {
      key: "ppn",
      header: "PPN",
      numeric: true,
      cell: (i) => formatRupiah(Number(i.ppn_amount)),
      sortValue: (i) => Number(i.ppn_amount),
      footer: formatRupiah(sumOf("ppn_amount")),
    },
    {
      key: "total_due",
      header: "Total",
      numeric: true,
      className: "font-semibold",
      cell: (i) => formatRupiah(Number(i.total_due)),
      sortValue: (i) => Number(i.total_due),
      footer: formatRupiah(sumOf("total_due")),
    },
    {
      key: "due_date",
      header: "Jatuh Tempo",
      className: "whitespace-nowrap text-xs",
      sortValue: (i) => i.due_date,
      cell: (i) => (
        <>
          {i.issued_date && <div style={{ color: "var(--th-color)" }}>Terbit: {formatDate(i.issued_date)}</div>}
          {formatDate(i.due_date)}
        </>
      ),
    },
    {
      key: "status",
      header: "Status",
      className: "whitespace-nowrap",
      sortValue: (i) => i.status,
      cell: (i) => {
        const st = STATUS_LABELS[i.status] ?? STATUS_LABELS.draft;
        return (
          <>
            <span className={`badge ${st.cls}`}>{st.label}</span>
            {/* Draft juga boleh (sama seperti sebelumnya): UI belum punya aksi
                draft -> terkirim, jadi ini satu-satunya jalan melunasi draft. */}
            {(i.status === "terkirim" || i.status === "draft") && (
              <button
                onClick={() => askMarkPaid(i)}
                disabled={updateStatus.isPending}
                className="btn-secondary ml-1 px-2 py-0.5 text-xs"
              >
                Tandai lunas…
              </button>
            )}
            {i.paid_at && (
              <div className="mt-1 text-xs" style={{ color: "var(--th-color)" }}>
                {formatDate(i.paid_at)}
              </div>
            )}
          </>
        );
      },
    },
    { key: "faktur", header: "Faktur Pajak", cell: renderFakturCell },
    {
      key: "recon",
      header: "Absensi",
      cell: (i) => (
        <button
          type="button"
          className="btn-secondary whitespace-nowrap px-2 py-0.5 text-xs"
          aria-expanded={reconOpenId === i.id}
          onClick={() => setReconOpenId(reconOpenId === i.id ? null : i.id)}
        >
          Cek absensi
        </button>
      ),
    },
  ];

  const statusTabs: PillTab[] = useMemo(() => {
    const all = invoices ?? [];
    return [
      { key: "semua", label: "Semua", count: all.length },
      ...Object.keys(STATUS_LABELS).map((s) => ({
        key: s,
        label: STATUS_LABELS[s].label[0].toUpperCase() + STATUS_LABELS[s].label.slice(1),
        count: all.filter((i) => i.status === s).length,
      })),
    ];
  }, [invoices]);

  // KPI row (§1.3) -- 4 kartu, semua angka dihitung dari `invoices`/`aging`
  // yang sudah di-fetch halaman ini, bukan endpoint baru.
  // Piutang = invoice TERKIRIM belum dibayar. Draft belum ditagihkan ke klien,
  // jadi bukan piutang -- definisi yang sama dipakai backend
  // (`finance/service.py::RECEIVABLE_STATUSES`) untuk aging & Dashboard.
  const outstanding = useMemo(
    () => (invoices ?? []).filter((i) => i.status === "terkirim"),
    [invoices]
  );
  const outstandingTotal = outstanding.reduce((sum, i) => sum + Number(i.total_due), 0);
  const paidInvoices = useMemo(() => (invoices ?? []).filter((i) => i.status === "dibayar"), [invoices]);
  const paidTotal = paidInvoices.reduce((sum, i) => sum + Number(i.total_due), 0);
  const overdueTotal = (aging ?? []).reduce((sum, a) => sum + Number(a.total_due), 0);
  const pendingFaktur = useMemo(
    () =>
      (invoices ?? []).filter((i) => {
        if (i.status === "draft" || i.status === "dibatalkan") return false;
        const fs = i.tax_invoice_status ?? "belum_buat";
        return fs === "belum_buat" || fs === "draft" || fs === "ditolak";
      }),
    [invoices]
  );

  const invalidate = () => {
    qc.invalidateQueries({ queryKey: ["invoices"] });
    qc.invalidateQueries({ queryKey: ["aging"] });
  };

  const generateInvoice = useMutation({
    mutationFn: (body: Record<string, unknown>) =>
      api.post("/finance/invoices/generate", body),
    onSuccess: () => {
      setShowGenerate(false);
      invalidate();
    },
  });
  // Collection assistant (Phase 6 audit): draf email, tidak dikirim otomatis.
  const [reminderDraft, setReminderDraft] = useState<ReminderDraft | null>(null);
  // Tombol pemicu disabled selama draf disusun, jadi <dialog> tidak bisa
  // mengembalikan fokus sendiri -- kembalikan manual saat ditutup.
  const reminderTrigger = useRef<HTMLButtonElement | null>(null);
  const reminder = useMutation({
    mutationFn: (invoiceId: string) => api.post<ReminderDraft>(`/finance/invoices/${invoiceId}/reminder-draft`),
    onSuccess: setReminderDraft,
    onError: (e) => toast.error(`Gagal menyusun draf: ${(e as Error).message}`),
  });
  const updateStatus = useMutation({
    meta: { errorHandled: true },
    mutationFn: ({ id, status }: { id: string; status: string }) =>
      api.patch(`/finance/invoices/${id}`, { status }),
    onSuccess: invalidate,
  });
  const addCashflow = useMutation({
    mutationFn: (body: Record<string, unknown>) => api.post("/finance/cashflow", body),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["cashflow"] }),
  });
  const runForecast = useMutation({
    meta: { errorHandled: true },
    mutationFn: (monthsAhead: number) =>
      api.post<ForecastResult>("/ai/finance/forecast", {
        months_ahead: monthsAhead,
      }),
    onSuccess: (data) => setForecast(data),
  });
  const setTaxInvoice = useMutation({
    mutationFn: ({ id, body }: { id: string; body: Record<string, unknown> }) =>
      api.put(`/finance/invoices/${id}/tax-invoice`, body),
    onSuccess: () => {
      setFakturOpenId(null);
      setFakturError(null);
      invalidate();
    },
    onError: (err: Error) => setFakturError(err.message),
  });
  const sendTaxInvoice = useMutation({
    mutationFn: (id: string) => api.post(`/finance/invoices/${id}/tax-invoice/send`),
    onSuccess: () => {
      setFakturError(null);
      invalidate();
    },
    onError: (err: Error, id) => {
      // Buka panel faktur supaya pesan error (mis. NPWP/no seri belum diisi)
      // sungguhan terlihat — sebelumnya tersimpan di state tapi cuma
      // dirender di dalam panel yang belum tentu terbuka.
      setFakturError(err.message);
      setFakturOpenId(id);
    },
  });
  const cancelTaxInvoice = useMutation({
    meta: { errorHandled: true },
    mutationFn: (id: string) => api.post(`/finance/invoices/${id}/tax-invoice/cancel`),
    onSuccess: invalidate,
  });

  function handleGenerate(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    generateInvoice.mutate({
      client_id: form.get("client_id"),
      year: Number(form.get("year")),
      month: Number(form.get("month")),
      fee_amount: Number(form.get("fee_amount") || 0),
    });
  }

  function handleSetFaktur(e: FormEvent<HTMLFormElement>, invoiceId: string) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    setTaxInvoice.mutate({
      id: invoiceId,
      body: {
        lawan_npwp: form.get("lawan_npwp") || null,
        lawan_nama: form.get("lawan_nama") || null,
        lawan_alamat: form.get("lawan_alamat") || null,
        dpp_amount: Number(form.get("dpp_amount") || 0),
        kode_transaksi: form.get("kode_transaksi") || null,
        no_seri_faktur: form.get("no_seri_faktur") || null,
      },
    });
  }

  function handleCashflow(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const formEl = e.currentTarget;
    const form = new FormData(formEl);
    addCashflow.mutate(
      {
        direction: form.get("direction"),
        category: form.get("category"),
        amount: Number(form.get("amount") || 0),
        entry_date: form.get("entry_date") || null,
      },
      {
        // Dulu isian tetap tinggal setelah tersimpan -- menekan "Catat" sekali
        // lagi mencatat entri yang sama dua kali.
        onSuccess: () => {
          formEl.reset();
          toast.success("Arus kas dicatat");
        },
      }
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <PageHeader icon={Receipt} title="Finance" />
        <button className="btn" onClick={() => setShowGenerate(!showGenerate)}>
          {showGenerate ? "Tutup" : "+ Generate Invoice"}
        </button>
      </div>

      {showGenerate && (
        <form onSubmit={handleGenerate} className="card grid grid-cols-1 gap-3 sm:grid-cols-4">
          <label className="space-y-1 text-xs font-medium" style={{ color: "var(--th-color)" }}>
            <span>Klien</span>
            <select name="client_id" required className="input">
              {(clients ?? []).map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
          </label>
          <label className="space-y-1 text-xs font-medium" style={{ color: "var(--th-color)" }}>
            <span>Bulan payroll</span>
            <select name="month" required defaultValue={new Date().getMonth() + 1} className="input">
              {MONTH_NAMES.map((m, i) => (
                <option key={m} value={i + 1}>
                  {m}
                </option>
              ))}
            </select>
          </label>
          <label className="space-y-1 text-xs font-medium" style={{ color: "var(--th-color)" }}>
            <span>Tahun payroll</span>
            <input name="year" type="number" required defaultValue={new Date().getFullYear()} className="input" />
          </label>
          <label className="space-y-1 text-xs font-medium" style={{ color: "var(--th-color)" }}>
            <span>Fee management (Rp)</span>
            <CurrencyInput name="fee_amount" aria-label="Fee management (rupiah)" block />
          </label>
          <button type="submit" disabled={generateInvoice.isPending} className="btn sm:col-span-4">
            Buat Invoice dari Payroll
          </button>
        </form>
      )}

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <KpiCard
          label="Total Outstanding"
          value={formatRupiah(outstandingTotal)}
          icon={Receipt}
          iconTone="info"
          context={`${outstanding.length} invoice terkirim belum lunas`}
        />
        <KpiCard
          label="Jatuh Tempo"
          value={formatRupiah(overdueTotal)}
          icon={AlertTriangle}
          iconTone="danger"
          context={`${(aging ?? []).length} invoice lewat tempo`}
          badge={(aging ?? []).length > 0 ? { label: "Kritis", tone: "danger" } : undefined}
        />
        <KpiCard
          label="Terbayar"
          value={formatRupiah(paidTotal)}
          icon={CheckCircle2}
          iconTone="success"
          context={`${paidInvoices.length} faktur lunas`}
        />
        <KpiCard
          label="Faktur Pajak Tertunda"
          value={pendingFaktur.length}
          icon={FileWarning}
          iconTone="warning"
          context="Menunggu dikirim ke DJP"
          badge={pendingFaktur.length > 0 ? { label: "Perlu Tindakan", tone: "warning" } : undefined}
        />
      </div>

      <UrlFilterBar labels={urlOverdue ? ["Lewat jatuh tempo"] : []} />

      <div className="flex flex-wrap items-center justify-between gap-2">
        <PillTabs tabs={statusTabs} value={statusTab} onChange={setStatusTab} />
        <div className="flex flex-wrap items-center gap-2">
          <input
            type="search"
            value={invoiceSearch}
            onChange={(e) => setInvoiceSearch(e.target.value)}
            placeholder="Cari no. invoice, faktur, klien…"
            aria-label="Cari invoice"
            maxLength={100}
            className="input w-full sm:w-64"
          />
          <select value={clientFilter} onChange={(e) => setClientFilter(e.target.value)} className="input w-auto" aria-label="Filter klien">
            <option value="">Semua klien</option>
            {(clients ?? []).map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
        </div>
      </div>

      <TruncatedNotice shown={tableInvoices?.length} total={tableTotal} noun="invoice" />
      <DataTable
        label="Daftar invoice"
        exportName="invoice"
        bulkActions={bulkMarkPaid}
        rows={filteredInvoices}
        columns={invoiceColumns}
        rowKey={(i) => i.id}
        query={invoiceQ ? searchedQuery : invoicesQuery}
        defaultSort={{ key: "invoice_no", dir: "desc" }}
        renderExpanded={(i) =>
          fakturOpenId === i.id || reconOpenId === i.id ? (
            <div className="space-y-4">
              {fakturOpenId === i.id && renderFakturForm(i)}
              {reconOpenId === i.id && (
                <InvoiceReconciliationPanel invoiceId={i.id} onClose={() => setReconOpenId(null)} />
              )}
            </div>
          ) : null
        }
        emptyTitle={invoices?.length === 0 ? "Belum ada invoice." : "Tidak ada invoice untuk status ini."}
      />

      {reminderDraft && (
        <ReminderDraftDialog
          draft={reminderDraft}
          onClose={() => {
            setReminderDraft(null);
            reminderTrigger.current?.focus();
          }}
        />
      )}

      <div className="card">
        <h2 className="font-semibold text-rose-700 dark:text-rose-400">Aging — Tagihan Terlambat</h2>
        {(aging ?? []).length === 0 ? (
          <p className="mt-2 text-sm" style={{ color: "var(--text-muted)" }}>Tidak ada tagihan lewat jatuh tempo.</p>
        ) : (
          <ul className="mt-2 space-y-1 text-sm">
            {/* Terlama dulu = prioritas penagihan. */}
            {[...aging!]
              .sort((x, y) => y.days_overdue - x.days_overdue)
              .map((a) => (
                <li
                  key={a.invoice_id}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-rose-50 p-2 dark:bg-rose-500/10"
                >
                  <span>
                    {a.client_name} · {a.invoice_no}
                  </span>
                  <span className="flex items-center gap-3">
                    <span className="font-medium tabular-nums text-rose-700 dark:text-rose-400">
                      {formatRupiah(a.total_due)} · {a.days_overdue} hari ({a.bucket})
                    </span>
                    <button
                      type="button"
                      className="btn-secondary px-2 py-1 text-xs"
                      disabled={reminder.isPending && reminder.variables === a.invoice_id}
                      onClick={(e) => {
                        reminderTrigger.current = e.currentTarget;
                        reminder.mutate(a.invoice_id);
                      }}
                    >
                      {reminder.isPending && reminder.variables === a.invoice_id ? "Menyusun…" : "Draf pengingat"}
                    </button>
                  </span>
                </li>
              ))}
          </ul>
        )}
      </div>

      <div className="card">
        <div className="flex items-center gap-2">
          <h2 className="font-semibold" style={{ color: "var(--text)" }}>Arus Kas</h2>
          <input
            type="number"
            value={cfYear}
            onChange={(e) => setCfYear(Number(e.target.value))}
            className="input w-24"
            aria-label="Tahun arus kas"
          />
        </div>
        <form onSubmit={handleCashflow} className="mt-3 flex flex-wrap gap-2">
          <select name="direction" className="input w-auto" aria-label="Arah arus kas">
            <option value="masuk">Masuk</option>
            <option value="keluar">Keluar</option>
          </select>
          <input name="category" required placeholder="Kategori" className="input w-auto" />
          <CurrencyInput
            name="amount"
            required
            placeholder="Jumlah"
            aria-label="Jumlah arus kas (rupiah)"
            className="input w-40"
          />
          <input name="entry_date" type="date" className="input w-auto" aria-label="Tanggal entri" />
          <button className="btn-secondary">Catat</button>
        </form>
        <ul className="mt-3 space-y-1 text-sm">
          {(cashflow ?? []).slice(0, 10).map((c) => (
            <li key={c.id} className="flex justify-between rounded-lg p-2" style={{ backgroundColor: "var(--hover)" }}>
              <span>
                {c.entry_date} · {c.category}
              </span>
              <span className={c.direction === "masuk" ? "text-emerald-700 dark:text-emerald-400" : "text-rose-700 dark:text-rose-400"}>
                {c.direction === "masuk" ? "+" : "−"} {formatRupiah(Number(c.amount))}
              </span>
            </li>
          ))}
          {cashflow?.length === 0 && (
            <li className="text-sm" style={{ color: "var(--text-muted)" }}>Belum ada catatan arus kas.</li>
          )}
        </ul>
      </div>

      <div className="card">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="font-semibold" style={{ color: "var(--accent)" }}>Forecast Arus Kas (AI)</h2>
          <form
            className="flex gap-2"
            onSubmit={(e) => {
              e.preventDefault();
              const form = new FormData(e.currentTarget);
              runForecast.mutate(Number(form.get("months_ahead")) || 3);
            }}
          >
            <select name="months_ahead" defaultValue="3" className="input w-auto" aria-label="Jangka waktu forecast">
              {[1, 2, 3, 6, 12].map((m) => (
                <option key={m} value={m}>
                  {m} bulan ke depan
                </option>
              ))}
            </select>
            <button className="btn" disabled={runForecast.isPending}>
              {runForecast.isPending ? "AI menganalisis..." : "Hitung Forecast"}
            </button>
          </form>
        </div>
        {runForecast.isPending && (
          <p className="mt-2 text-sm" style={{ color: "var(--text-muted)" }}>AI sedang menganalisis tren arus kas...</p>
        )}
        {runForecast.error && (
          <p className="mt-2 text-sm" role="alert" style={{ color: "var(--danger)" }}>
            {(runForecast.error as Error).message}
          </p>
        )}
        {forecast && !runForecast.isPending && (
          <div className="mt-3 space-y-3">
            <div className="flex flex-wrap items-center gap-2">
              <span
                className={`badge border-0 ${
                  forecast.outlook === "positif"
                    ? "pill p-green"
                    : forecast.outlook === "negatif"
                      ? "pill p-red"
                      : "pill p-yellow"
                }`}
              >
                Outlook: {forecast.outlook}
              </span>
              <span className="text-xs" style={{ color: "var(--text-muted)" }}>
                Piutang belum tertagih: {formatRupiah(forecast.pending_receivables)} · model:{" "}
                {forecast.model}
              </span>
            </div>
            <p className="text-sm" style={{ color: "var(--text-muted)" }}>{forecast.summary}</p>
            {/* Pengecualian sengaja dari DataTable: riwayat + proyeksi dibedakan per
                baris (warna redup vs tint aksen), urutan kronologis tetap. */}
            <div
              className="overflow-x-auto rounded-lg border"
              style={{ borderColor: "var(--border)" }}
              role="region"
              aria-label="Tabel forecast arus kas"
              tabIndex={0}
            >
              <table className="w-full">
                <caption className="sr-only">Arus kas historis dan proyeksi per bulan</caption>
                <thead>
                  <tr>
                    <th scope="col" className="th">Bulan</th>
                    <th scope="col" className="th num">Masuk</th>
                    <th scope="col" className="th num">Keluar</th>
                    <th scope="col" className="th num">Net</th>
                  </tr>
                </thead>
                <tbody className="divide-y" style={{ borderColor: "var(--border)" }}>
                  {/* Warna redup riwayat dipasang di tiap sel: `.td` menyetel warna
                      sendiri, jadi warna di <tr> dulu tidak berefek. */}
                  {forecast.history.map((h) => (
                    <tr key={`h-${h.year}-${h.month}`}>
                      <th
                        scope="row"
                        className="td whitespace-nowrap text-left font-normal"
                        style={{ color: "var(--th-color)" }}
                      >
                        {`${h.year}-${String(h.month).padStart(2, "0")}`}
                      </th>
                      <td className="td num" style={{ color: "var(--th-color)" }}>{formatRupiah(h.inflow)}</td>
                      <td className="td num" style={{ color: "var(--th-color)" }}>{formatRupiah(h.outflow)}</td>
                      <td className="td num" style={{ color: "var(--th-color)" }}>{formatRupiah(h.net)}</td>
                    </tr>
                  ))}
                  {forecast.projection.map((p) => (
                    <tr key={`p-${p.year}-${p.month}`} className="font-medium" style={{ backgroundColor: "var(--accent-tint)" }}>
                      <th scope="row" className="td whitespace-nowrap text-left font-medium">
                        {`${p.year}-${String(p.month).padStart(2, "0")}`} (proyeksi)
                      </th>
                      <td className="td num">{formatRupiah(p.inflow)}</td>
                      <td className="td num">{formatRupiah(p.outflow)}</td>
                      <td
                        className="td num"
                        style={{ color: p.net >= 0 ? "var(--success)" : "var(--danger)" }}
                      >
                        {formatRupiah(p.net)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {(forecast.risks.length > 0 || forecast.recommendations.length > 0) && (
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                {forecast.risks.length > 0 && (
                  <div className="rounded-lg p-3" style={{ backgroundColor: "var(--danger-tint)" }}>
                    <p className="text-xs font-semibold uppercase tracking-wide" style={{ color: "var(--danger)" }}>
                      Risiko
                    </p>
                    <ul className="mt-1 list-disc pl-4 text-xs" style={{ color: "var(--text)" }}>
                      {forecast.risks.map((r, i) => (
                        <li key={i}>{r}</li>
                      ))}
                    </ul>
                  </div>
                )}
                {forecast.recommendations.length > 0 && (
                  <div className="rounded-lg p-3" style={{ backgroundColor: "var(--accent-tint)" }}>
                    <p className="text-xs font-semibold uppercase tracking-wide" style={{ color: "var(--success)" }}>
                      Rekomendasi
                    </p>
                    <ul className="mt-1 list-disc pl-4 text-xs" style={{ color: "var(--text)" }}>
                      {forecast.recommendations.map((r, i) => (
                        <li key={i}>{r}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
