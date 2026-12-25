import { StatementSuggestions } from "../components/StatementSuggestions";
import { confirmDialog, DataTable, type Column } from "../components/ui";
import { useRef, useState } from "react";
import { Link } from "react-router-dom";
import { closeSteps, type ChecklistFinding } from "../lib/closeChecklist";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, downloadFile, formatDate, formatRupiah } from "../api/client";
import { todayLocalIso } from "../lib/localDate";

interface OcrDraft {
  draft: {
    vendor_name: string;
    bill_number: string | null;
    amount: number;
    ppn_rate: number;
    entry_date: string | null;
    due_date: string | null;
    description: string | null;
  };
  category_suggestions: { account_code: string; account_name: string; matched_keyword: string }[];
}

interface StatementLine {
  id: string;
  tx_date: string;
  description: string | null;
  amount_in: number;
  amount_out: number;
  status: string;
  match_score: number;
  match_reason: string | null;
  suggested_tx_id: string | null;
  suggested_tx_description: string | null;
  matched_tx_id: string | null;
  // Pasangan berupa jurnal kas/bank (pelunasan invoice/bill, payment request, aset).
  suggested_journal_id: string | null;
  matched_journal_id: string | null;
}

interface PredictionRow {
  client_id: string;
  client_name: string;
  risk_score: number;
  risk_basis: string;
  avg_delay_days: number;
  late_ratio: number;
  open_invoices: number;
  outstanding_total: number;
  overdue_total: number;
  priority_score: number;
}

const STATUS_LABEL: Record<string, string> = {
  belum_cocok: "Belum cocok",
  usulan: "Usulan",
  tercocok: "Tercocok",
  diabaikan: "Diabaikan",
};

function riskColor(score: number): string {
  if (score >= 70) return "text-red-600 dark:text-red-400";
  if (score >= 40) return "text-amber-700 dark:text-amber-400";
  return "text-emerald-700 dark:text-emerald-400";
}

function ScanFakturCard() {
  const [result, setResult] = useState<OcrDraft | null>(null);
  const scan = useMutation({
    meta: { errorHandled: true },
    mutationFn: (file: File) => {
      const fd = new FormData();
      fd.append("file", file);
      return api.upload<OcrDraft>("/accounting/ai/ocr-bill", fd);
    },
    onSuccess: setResult,
  });

  return (
    <div className="card space-y-3 p-4">
      <div>
        <h3 className="text-sm font-semibold">📷 Scan Faktur (OCR + Auto-kategori)</h3>
        <p className="text-xs" style={{ color: "var(--text-muted)" }}>
          Foto faktur/nota → draft pembelian + saran COA. Butuh AI dikonfigurasi
          (AI_BASE_URL). Buat bill dari draft lewat tab Pembelian.
        </p>
      </div>
      <input
        type="file"
        accept="image/png,image/jpeg,image/webp"
        className="input text-xs"
        aria-label="Unggah foto faktur"
        onChange={(e) => {
          const f = e.target.files?.[0];
          if (f) scan.mutate(f);
        }}
      />
      {scan.isPending && <p className="text-xs">Membaca faktur…</p>}
      {scan.error && (
        <p className="text-xs text-red-600 dark:text-red-400">{(scan.error as Error).message}</p>
      )}
      {result && (
        <div className="rounded p-3 text-xs" style={{ backgroundColor: "var(--hover)" }}>
          <p className="font-semibold">{result.draft.vendor_name}</p>
          <p>
            DPP Rp{result.draft.amount.toLocaleString("id-ID")} · PPN{" "}
            {(result.draft.ppn_rate * 100).toFixed(0)}%
            {result.draft.bill_number ? ` · No. ${result.draft.bill_number}` : ""}
          </p>
          {result.draft.entry_date && <p>Tanggal: {result.draft.entry_date}</p>}
          {result.category_suggestions.length > 0 && (
            <p className="mt-1">
              Saran COA:{" "}
              {result.category_suggestions
                .map((s) => `${s.account_code} — ${s.account_name}`)
                .join(" · ")}
            </p>
          )}
        </div>
      )}
    </div>
  );
}

function RekonsiliasiCard() {
  const qc = useQueryClient();
  const fileRef = useRef<HTMLInputElement>(null);
  const lines = useQuery({
    queryKey: ["bank-statement"],
    queryFn: () =>
      api.get<StatementLine[]>(
        "/accounting/cashbank/statement"
      ),
  });
  const invalidate = () =>
    qc.invalidateQueries({ queryKey: ["bank-statement"] });

  const importCsv = useMutation({
    meta: { errorHandled: true },
    mutationFn: (file: File) => {
      const fd = new FormData();
      fd.append("file", file);
      return api.upload<{ inserted: number; failed: unknown[]; duplicates: unknown[] }>(
        "/accounting/cashbank/statement/import",
        fd,
      );
    },
    onSuccess: invalidate,
  });

  const confirm = useMutation({
    mutationFn: (p: { lineId: string; txId?: string; journalId?: string }) =>
      api.post(
        `/accounting/cashbank/statement/${p.lineId}/match`,
        p.journalId ? { journal_entry_id: p.journalId } : { bank_transaction_id: p.txId },
      ),
    onSuccess: invalidate,
  });
  // Baris "belum cocok" yang panel sarannya sedang dibuka.
  const [suggestFor, setSuggestFor] = useState<string | null>(null);
  // Batalkan pencocokan yang keliru (jurnal tidak diubah).
  const unmatch = useMutation({
    mutationFn: (lineId: string) => api.post(`/accounting/cashbank/statement/${lineId}/unmatch`, {}),
    onSuccess: invalidate,
  });
  const ignore = useMutation({
    mutationFn: (lineId: string) =>
      api.post(`/accounting/cashbank/statement/${lineId}/ignore`, {}),
    onSuccess: invalidate,
  });

  const lineColumns: Column<StatementLine>[] = [
    {
      key: "date",
      header: "Tanggal",
      className: "whitespace-nowrap",
      cell: (ln) => formatDate(ln.tx_date),
      sortValue: (ln) => ln.tx_date,
    },
    { key: "desc", header: "Keterangan", className: "max-w-[180px] truncate", cell: (ln) => ln.description ?? "-" },
    {
      key: "in",
      header: "Masuk",
      numeric: true,
      className: "text-emerald-700 dark:text-emerald-400",
      cell: (ln) => (ln.amount_in ? formatRupiah(ln.amount_in) : "—"),
      sortValue: (ln) => ln.amount_in,
    },
    {
      key: "out",
      header: "Keluar",
      numeric: true,
      className: "text-rose-700 dark:text-rose-400",
      cell: (ln) => (ln.amount_out ? formatRupiah(ln.amount_out) : "—"),
      sortValue: (ln) => ln.amount_out,
    },
    {
      key: "status",
      header: "Status",
      sortValue: (ln) => ln.status,
      cell: (ln) => (
        <>
          <span
            className={`badge ${
              ln.status === "usulan"
                ? "bg-amber-100 text-amber-700 dark:bg-amber-500/10 dark:text-amber-400"
                : ln.status === "tercocok"
                  ? "bg-emerald-100 text-emerald-700 dark:bg-emerald-500/10 dark:text-emerald-400"
                  : ""
            }`}
          >
            {STATUS_LABEL[ln.status] ?? ln.status}
            {ln.status === "usulan" && ` ${Math.round(ln.match_score * 100)}%`}
          </span>
          {ln.match_reason && (
            <p className="mt-0.5 max-w-[220px]" style={{ color: "var(--th-color)" }}>
              {ln.match_reason}
            </p>
          )}
        </>
      ),
    },
    {
      key: "aksi",
      header: "Aksi",
      className: "whitespace-nowrap",
      cell: (ln) => (
        <span className="inline-flex flex-wrap items-center gap-2">
          {ln.status === "usulan" && (ln.suggested_tx_id || ln.suggested_journal_id) && (
            <button
              onClick={() =>
                confirm.mutate({
                  lineId: ln.id,
                  txId: ln.suggested_tx_id ?? undefined,
                  journalId: ln.suggested_journal_id ?? undefined,
                })
              }
              disabled={confirm.isPending}
              className="font-medium text-emerald-700 hover:text-emerald-800 dark:text-emerald-400"
            >
              Cocokkan
            </button>
          )}
          {ln.status === "belum_cocok" && (
            <button
              type="button"
              aria-expanded={suggestFor === ln.id}
              onClick={() => setSuggestFor(suggestFor === ln.id ? null : ln.id)}
              className="font-medium text-[var(--accent)] hover:opacity-80"
            >
              Saran…
            </button>
          )}
          {ln.status !== "matched" && ln.status !== "diabaikan" && ln.status !== "tercocok" && (
            <button
              onClick={() => ignore.mutate(ln.id)}
              disabled={ignore.isPending}
              className="font-medium text-[var(--th-color)] hover:text-[var(--text)]"
            >
              Abaikan
            </button>
          )}
          {ln.status === "diabaikan" && (
            <button
              type="button"
              disabled={unmatch.isPending}
              onClick={() => unmatch.mutate(ln.id)}
              className="font-medium text-[var(--accent)] hover:opacity-80"
            >
              Batal abaikan
            </button>
          )}
          {ln.status === "tercocok" && (
            <>
              <span aria-label="sudah dicocokkan">✓</span>
              <button
                type="button"
                disabled={unmatch.isPending}
                onClick={() =>
                  confirmDialog({
                    title: "Lepas pencocokan?",
                    message:
                      "Tautan mutasi ini ke jurnal/transaksinya dilepas dan baris kembali belum cocok. Jurnal tidak diubah.",
                    confirmLabel: "Lepas",
                    onConfirm: () => unmatch.mutate(ln.id),
                  })
                }
                className="font-medium text-[var(--th-color)] hover:text-[var(--text)]"
              >
                Lepas
              </button>
            </>
          )}
        </span>
      ),
    },
  ];

  return (
    <div className="card space-y-3 p-4">
      <div className="flex items-start justify-between gap-2">
        <div>
          <h3 className="text-sm font-semibold">🧾 Rekonsiliasi Bank Cerdas</h3>
          <p className="text-xs" style={{ color: "var(--text-muted)" }}>
            Impor mutasi rekening koran; sistem mengusulkan pasangan transaksi
            secara deterministik dan menjelaskan yang tidak cocok.
          </p>
        </div>
        <button
          onClick={() => void downloadFile("/accounting/cashbank/statement/template")}
          className="whitespace-nowrap text-xs font-medium text-blue-600 hover:text-blue-800"
        >
          Template CSV
        </button>
      </div>

      <input
        ref={fileRef}
        type="file"
        accept=".csv,text/csv"
        className="input text-xs"
        aria-label="Unggah CSV mutasi bank"
        onChange={(e) => {
          const f = e.target.files?.[0];
          if (f) importCsv.mutate(f);
        }}
      />
      {importCsv.isPending && <p className="text-xs">Mengimpor…</p>}
      {importCsv.error && (
        <p className="text-xs text-red-600 dark:text-red-400">{(importCsv.error as Error).message}</p>
      )}
      {importCsv.data && (
        <p className="text-xs" style={{ color: "var(--text-muted)" }}>
          {importCsv.data.inserted} baris diimpor
          {importCsv.data.duplicates.length > 0 &&
            ` · ${importCsv.data.duplicates.length} duplikat dilewati`}
          {importCsv.data.failed.length > 0 && ` · ${importCsv.data.failed.length} gagal`}
        </p>
      )}

      <DataTable
        plain
        label="Baris rekening koran"
        rows={lines.data}
        columns={lineColumns}
        rowKey={(ln) => ln.id}
        query={lines}
        defaultSort={{ key: "date", dir: "desc" }}
        pageSize={50}
        renderExpanded={(ln) =>
          suggestFor === ln.id && ln.status === "belum_cocok" ? (
            <StatementSuggestions lineId={ln.id} onClose={() => setSuggestFor(null)} />
          ) : null
        }
        emptyTitle="Belum ada rekening koran diimpor."
      />
    </div>
  );
}

function PrediksiKlienCard() {
  const prediksi = useQuery({
    queryKey: ["payment-prediction"],
    queryFn: () =>
      api.get<{ clients_ranked: PredictionRow[]; summary: { total_outstanding: number; total_overdue: number } }>(
        "/accounting/ai/payment-prediction",
      ),
  });

  const predictionColumns: Column<PredictionRow>[] = [
    { key: "client", header: "Klien", className: "font-medium", cell: (r) => r.client_name, sortValue: (r) => r.client_name },
    {
      key: "risk",
      header: "Risiko",
      numeric: true,
      cell: (r) => <span className={`font-semibold ${riskColor(r.risk_score)}`}>{r.risk_score}/100</span>,
      sortValue: (r) => r.risk_score,
    },
    { key: "basis", header: "Dasar Skor", cell: (r) => <span style={{ color: "var(--th-color)" }}>{r.risk_basis}</span> },
    {
      key: "outstanding",
      header: "Outstanding",
      numeric: true,
      cell: (r) => formatRupiah(r.outstanding_total),
      sortValue: (r) => r.outstanding_total,
    },
    {
      key: "overdue",
      header: "Overdue",
      numeric: true,
      cell: (r) => (
        <span className={r.overdue_total > 0 ? "font-semibold text-red-700 dark:text-red-400" : ""}>
          {formatRupiah(r.overdue_total)}
        </span>
      ),
      sortValue: (r) => r.overdue_total,
    },
    {
      key: "priority",
      header: "Prioritas",
      numeric: true,
      cell: (r) => formatRupiah(r.priority_score),
      sortValue: (r) => r.priority_score,
    },
  ];

  return (
    <div className="card space-y-3 p-4">
      <div>
        <h3 className="text-sm font-semibold">🔮 Prediksi Pembayaran Klien</h3>
        <p className="text-xs" style={{ color: "var(--text-muted)" }}>
          Skor risiko telat bayar dari histori invoice → prioritas collection.
        </p>
      </div>
      <DataTable
        plain
        label="Prioritas penagihan per klien"
        rows={prediksi.data?.clients_ranked}
        columns={predictionColumns}
        rowKey={(r) => r.client_id}
        query={prediksi}
        defaultSort={{ key: "priority", dir: "desc" }}
        emptyTitle="Tidak ada invoice berjalan."
      />
      {prediksi.data && (
        <p className="text-xs" style={{ color: "var(--text-muted)" }}>
          Total outstanding {formatRupiah(prediksi.data.summary.total_outstanding)} · overdue{" "}
          {formatRupiah(prediksi.data.summary.total_overdue)}
        </p>
      )}
    </div>
  );
}

function CloseChecklistCard() {
  const now = new Date();
  const [year, setYear] = useState(now.getFullYear());
  const [month, setMonth] = useState(now.getMonth() + 1);
  const checklist = useQuery({
    queryKey: ["close-checklist", year, month],
    queryFn: () =>
      api.get<{
        period: string;
        ready_to_close: boolean;
        errors: number;
        warnings: number;
        findings: ChecklistFinding[];
      }>(`/accounting/ai/close-checklist?year=${year}&month=${month}`),
  });

  return (
    <div className="card space-y-3 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-semibold">✅ Checklist Tutup Buku</h3>
          <p className="text-xs" style={{ color: "var(--text-muted)" }}>
            Deteksi deterministik (tanpa LLM) sebelum periode ditutup.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <input type="number" value={year} onChange={(e) => setYear(Number(e.target.value))} className="input w-20 text-xs" aria-label="Tahun checklist tutup buku" />
          <select value={month} onChange={(e) => setMonth(Number(e.target.value))} className="input w-auto text-xs" aria-label="Bulan checklist tutup buku">
            {Array.from({ length: 12 }, (_, i) => i + 1).map((m) => (
              <option key={m} value={m}>
                {m}
              </option>
            ))}
          </select>
        </div>
      </div>
      {checklist.data && (
        <>
          <span
            className={`badge ${
              checklist.data.ready_to_close
                ? "bg-emerald-100 text-emerald-700 dark:bg-emerald-500/10 dark:text-emerald-400"
                : "bg-amber-100 text-amber-700 dark:bg-amber-500/10 dark:text-amber-400"
            }`}
          >
            {checklist.data.ready_to_close ? "Siap ditutup" : `${checklist.data.errors} error, ${checklist.data.warnings} warning`}
          </span>
          {/* Audit 2026-11-11 §15 #1: langkah berurutan dengan tujuan satu
              klik, bukan daftar temuan. */}
          <ol className="space-y-2 text-sm">
            {closeSteps(checklist.data.findings).map((step, i) => (
              <li key={step.code} className="flex gap-2.5">
                <span
                  className="num flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-xs font-semibold"
                  style={{
                    backgroundColor: step.severity === "error" ? "var(--danger-tint)" : "var(--hover)",
                    color: step.severity === "error" ? "var(--danger)" : "var(--text)",
                  }}
                  aria-hidden="true"
                >
                  {i + 1}
                </span>
                <div className="min-w-0 flex-1">
                  <p className="font-medium">
                    {step.detail}
                    <span className="sr-only">{step.severity === "error" ? " (wajib)" : " (pengingat)"}</span>
                    {step.severity === "error" && (
                      <span className="pill p-red ml-2 text-[10px]" aria-hidden="true">
                        wajib
                      </span>
                    )}
                  </p>
                  <p className="text-xs" style={{ color: "var(--text-muted)" }}>
                    {step.action}
                    {step.items.length > 0 && step.code !== "memorial_unposted" && step.code !== "bank_lines_unreconciled" && (
                      <> ({step.items.slice(0, 5).join(", ")}{step.items.length > 5 ? `, +${step.items.length - 5}` : ""})</>
                    )}
                  </p>
                  {step.to && (
                    <Link to={step.to} className="text-xs font-medium hover:underline" style={{ color: "var(--accent)" }}>
                      {step.linkLabel} →
                    </Link>
                  )}
                </div>
              </li>
            ))}
            {checklist.data.findings.length === 0 && (
              <li style={{ color: "var(--text-muted)" }}>Tidak ada temuan. Periode siap ditutup.</li>
            )}
            {checklist.data.ready_to_close && checklist.data.findings.length > 0 && (
              <li className="text-xs" style={{ color: "var(--text-muted)" }}>
                Tidak ada yang wajib; pengingat di atas boleh diselesaikan sebelum atau sesudah tutup buku.
              </li>
            )}
          </ol>
        </>
      )}
    </div>
  );
}

interface Anomaly {
  type: string;
  severity: string;
  detail: string;
  vendor?: string;
  amount?: number;
}

function AnomaliesCard() {
  const now = new Date();
  const [year, setYear] = useState(now.getFullYear());
  const [month, setMonth] = useState(now.getMonth() + 1);
  const anomalies = useQuery({
    queryKey: ["ai-anomalies", year, month],
    queryFn: () =>
      api.get<{ period: string; total_anomalies: number; high_severity: number; anomalies: Anomaly[] }>(
        `/accounting/ai/anomalies?year=${year}&month=${month}`
      ),
  });

  return (
    <div className="card space-y-3 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-semibold">🚨 Deteksi Anomali</h3>
          <p className="text-xs" style={{ color: "var(--text-muted)" }}>
            Duplikasi bill, transaksi besar tak wajar, ketidaksesuaian PPN.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <input type="number" value={year} onChange={(e) => setYear(Number(e.target.value))} className="input w-20 text-xs" aria-label="Tahun deteksi anomali" />
          <select value={month} onChange={(e) => setMonth(Number(e.target.value))} className="input w-auto text-xs" aria-label="Bulan deteksi anomali">
            {Array.from({ length: 12 }, (_, i) => i + 1).map((m) => (
              <option key={m} value={m}>
                {m}
              </option>
            ))}
          </select>
        </div>
      </div>
      <ul className="space-y-1.5 text-xs">
        {(anomalies.data?.anomalies ?? []).map((a, i) => (
          <li key={i} className={a.severity === "high" ? "font-medium text-red-600 dark:text-red-400" : "text-amber-700 dark:text-amber-400"}>
            [{a.severity}] {a.detail}
          </li>
        ))}
        {anomalies.data?.anomalies.length === 0 && (
          <li style={{ color: "var(--text-muted)" }}>Tidak ada anomali terdeteksi.</li>
        )}
      </ul>
    </div>
  );
}

function ExecutiveSummaryCard() {
  const now = new Date();
  const [year, setYear] = useState(now.getFullYear());
  const [month, setMonth] = useState<number | "">(now.getMonth() + 1);
  const summary = useQuery({
    queryKey: ["exec-summary", year, month],
    queryFn: () =>
      api.get<{
        period: string;
        metrics: { total_revenue: number; total_expense: number; net_income: number; active_clients: number };
        narrative: string;
      }>(`/accounting/ai/executive-summary?year=${year}${month ? `&month=${month}` : ""}`),
    enabled: false,
  });

  return (
    <div className="card space-y-3 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-semibold">📋 Ringkasan Eksekutif</h3>
          <p className="text-xs" style={{ color: "var(--text-muted)" }}>
            Narasi otomatis dari data terverifikasi (LLM opsional).
          </p>
        </div>
        <div className="flex items-center gap-2">
          <input type="number" value={year} onChange={(e) => setYear(Number(e.target.value))} className="input w-20 text-xs" aria-label="Tahun ringkasan eksekutif" />
          <select
            value={month}
            onChange={(e) => setMonth(e.target.value ? Number(e.target.value) : "")}
            className="input w-auto text-xs"
            aria-label="Bulan ringkasan eksekutif"
          >
            <option value="">Setahun</option>
            {Array.from({ length: 12 }, (_, i) => i + 1).map((m) => (
              <option key={m} value={m}>
                {m}
              </option>
            ))}
          </select>
          <button className="btn-secondary py-1 text-xs" disabled={summary.isFetching} onClick={() => summary.refetch()}>
            {summary.isFetching ? "Memuat..." : "Buat Ringkasan"}
          </button>
        </div>
      </div>
      {summary.data && (
        <>
          <p className="whitespace-pre-line text-xs" style={{ color: "var(--text)" }}>{summary.data.narrative}</p>
          <div className="grid grid-cols-2 gap-2 text-xs sm:grid-cols-4">
            <div>
              <p style={{ color: "var(--text-muted)" }}>Pendapatan</p>
              <p className="font-semibold">{formatRupiah(summary.data.metrics.total_revenue)}</p>
            </div>
            <div>
              <p style={{ color: "var(--text-muted)" }}>Beban</p>
              <p className="font-semibold">{formatRupiah(summary.data.metrics.total_expense)}</p>
            </div>
            <div>
              <p style={{ color: "var(--text-muted)" }}>Laba Bersih</p>
              <p className="font-semibold">{formatRupiah(summary.data.metrics.net_income)}</p>
            </div>
            <div>
              <p style={{ color: "var(--text-muted)" }}>Klien Aktif</p>
              <p className="font-semibold">{summary.data.metrics.active_clients}</p>
            </div>
          </div>
        </>
      )}
    </div>
  );
}

function AskReportCard() {
  const [question, setQuestion] = useState("");
  const ask = useMutation({
    meta: { errorHandled: true },
    mutationFn: () =>
      api.post<{ question: string; answer: string; context: string[] }>("/accounting/ai/ask", {
        question,
        year: new Date().getFullYear(),
      }),
  });

  return (
    <div className="card space-y-3 p-4">
      <div>
        <h3 className="text-sm font-semibold">💬 Tanya Laporan</h3>
        <p className="text-xs" style={{ color: "var(--text-muted)" }}>
          Tanya soal laba rugi, neraca, margin klien, atau saldo -- kata kunci: "laba rugi",
          "neraca", "klien", "saldo".
        </p>
      </div>
      <form
        className="flex gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          if (question.trim()) ask.mutate();
        }}
      >
        <input
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Contoh: bagaimana laba rugi tahun ini?"
          className="input flex-1 text-xs"
        />
        <button type="submit" disabled={ask.isPending || !question.trim()} className="btn-secondary text-xs">
          Tanya
        </button>
      </form>
      {ask.error && <p className="text-xs text-red-600 dark:text-red-400">{(ask.error as Error).message}</p>}
      {ask.data && (
        <p className="whitespace-pre-line rounded p-2 text-xs" style={{ backgroundColor: "var(--hover)" }}>
          {ask.data.answer}
        </p>
      )}
    </div>
  );
}

interface LedgerLine {
  entry_id: string;
  entry_date: string;
  description: string;
  reference: string | null;
  debit: number;
  credit: number;
  balance: number;
}

function LedgerCard() {
  const [accountCode, setAccountCode] = useState("");
  const [activeCode, setActiveCode] = useState("");
  const now = new Date();
  const [year, setYear] = useState(now.getFullYear());
  const ledger = useQuery({
    queryKey: ["ledger", activeCode, year],
    queryFn: () =>
      api.get<{ account: string; account_name: string; year: number; opening_balance: number; lines: LedgerLine[] }>(
        `/accounting/ledger/${activeCode}?year=${year}`
      ),
    enabled: !!activeCode,
  });

  // Tanpa sortValue: saldo berjalan hanya bermakna dalam urutan tanggal.
  const ledgerColumns: Column<LedgerLine>[] = [
    { key: "date", header: "Tanggal", className: "whitespace-nowrap", cell: (l) => formatDate(l.entry_date) },
    { key: "desc", header: "Keterangan", className: "max-w-[220px] truncate", cell: (l) => l.description },
    { key: "debit", header: "Debit", numeric: true, cell: (l) => (l.debit > 0 ? formatRupiah(l.debit) : "-") },
    { key: "credit", header: "Kredit", numeric: true, cell: (l) => (l.credit > 0 ? formatRupiah(l.credit) : "-") },
    { key: "balance", header: "Saldo", numeric: true, className: "font-medium", cell: (l) => formatRupiah(l.balance) },
  ];

  return (
    <div className="card space-y-3 p-4">
      <div>
        <h3 className="text-sm font-semibold">📖 Buku Besar per Akun</h3>
        <p className="text-xs" style={{ color: "var(--text-muted)" }}>
          Mutasi jurnal posted + saldo berjalan untuk satu kode akun.
        </p>
      </div>
      <div className="flex gap-2">
        <input
          value={accountCode}
          onChange={(e) => setAccountCode(e.target.value)}
          placeholder="Kode akun (mis. 1-1100)"
          className="input text-xs"
        />
        <input type="number" value={year} onChange={(e) => setYear(Number(e.target.value))} className="input w-20 text-xs" aria-label="Tahun buku besar" />
        <button
          className="btn-secondary text-xs"
          disabled={!accountCode}
          onClick={() => setActiveCode(accountCode)}
        >
          Tampilkan
        </button>
      </div>
      {ledger.error && <p className="text-xs text-red-600 dark:text-red-400">{(ledger.error as Error).message}</p>}
      {ledger.data && (
        <p className="text-xs" style={{ color: "var(--text-muted)" }}>
          Saldo awal {ledger.data.year}: {formatRupiah(ledger.data.opening_balance)}
        </p>
      )}
      {ledger.data && (
        <DataTable
          plain
          label={`Buku besar ${ledger.data.account} ${ledger.data.account_name}`}
          rows={ledger.data.lines}
          columns={ledgerColumns}
          rowKey={(l) => l.entry_id}
          emptyTitle="Tidak ada mutasi tahun ini."
        />
      )}
    </div>
  );
}

interface BalanceSheetRow {
  account_code: string;
  account_name: string;
  amount: number;
}

function BalanceSheetCard() {
  const [asOf, setAsOf] = useState(() => todayLocalIso());
  const [activeAsOf, setActiveAsOf] = useState("");
  const bs = useQuery({
    queryKey: ["balance-sheet", activeAsOf],
    queryFn: () =>
      api.get<{
        as_of: string;
        assets: { rows: BalanceSheetRow[]; total: number };
        liabilities: { rows: BalanceSheetRow[]; total: number };
        equity: { rows: BalanceSheetRow[]; total: number };
        net_income: number;
      }>(`/accounting/reports/balance-sheet?as_of=${activeAsOf}`),
    enabled: !!activeAsOf,
  });

  function Section({ title, rows, total }: { title: string; rows: BalanceSheetRow[]; total: number }) {
    return (
      <div>
        <h4 className="text-xs font-semibold" style={{ color: "var(--text)" }}>{title}</h4>
        <ul className="mt-1 space-y-0.5 text-xs">
          {rows.map((r) => (
            <li key={r.account_code} className="flex justify-between">
              <span style={{ color: "var(--text-muted)" }}>{r.account_name}</span>
              <span>{formatRupiah(r.amount)}</span>
            </li>
          ))}
        </ul>
        <div className="mt-1 flex justify-between border-t pt-1 text-xs font-semibold" style={{ borderColor: "var(--border)" }}>
          <span>Total {title}</span>
          <span>{formatRupiah(total)}</span>
        </div>
      </div>
    );
  }

  return (
    <div className="card space-y-3 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-semibold">⚖️ Neraca</h3>
          <p className="text-xs" style={{ color: "var(--text-muted)" }}>Posisi keuangan per tanggal.</p>
        </div>
        <div className="flex items-center gap-2">
          <input type="date" value={asOf} onChange={(e) => setAsOf(e.target.value)} className="input text-xs" aria-label="Per tanggal (Neraca)" />
          <button className="btn-secondary text-xs" onClick={() => setActiveAsOf(asOf)}>
            Tampilkan
          </button>
        </div>
      </div>
      {bs.data && (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <Section title="Aset" rows={bs.data.assets.rows} total={bs.data.assets.total} />
          <Section title="Liabilitas" rows={bs.data.liabilities.rows} total={bs.data.liabilities.total} />
          <Section title="Ekuitas" rows={bs.data.equity.rows} total={bs.data.equity.total} />
        </div>
      )}
    </div>
  );
}

export default function AccountingAi() {
  return (
    <div className="space-y-4">
      <ScanFakturCard />
      <RekonsiliasiCard />
      <PrediksiKlienCard />
      <CloseChecklistCard />
      <AnomaliesCard />
      <ExecutiveSummaryCard />
      <AskReportCard />
      <BalanceSheetCard />
      <LedgerCard />
    </div>
  );
}
