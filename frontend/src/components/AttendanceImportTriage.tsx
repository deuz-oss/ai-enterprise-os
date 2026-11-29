import { DataTable, type Column } from "./ui";

/** Respons `POST /attendance/import/preview` (backend attendance/triage.py). */
export interface TriageIssue {
  code: string;
  severity: "error" | "warning" | "info";
  message: string;
}
export interface TriageRow {
  row: number;
  employee_no: string;
  employee_name: string | null;
  date: string | null;
  action: "insert" | "update" | "skip";
  issues: TriageIssue[];
}
export interface ImportTriage {
  total_rows: number;
  would_insert: number;
  would_update: number;
  errors: number;
  warnings: number;
  issue_counts: { code: string; severity: TriageIssue["severity"]; label: string; count: number }[];
  rows: TriageRow[];
  rows_truncated: boolean;
  summary: string | null;
  summary_source: "ai" | "none";
}

const SEVERITY_STYLE: Record<TriageIssue["severity"], { cls: string; label: string }> = {
  error: { cls: "pill p-red", label: "Gagal" },
  warning: { cls: "pill p-yellow", label: "Periksa" },
  info: { cls: "pill p-gray", label: "Info" },
};

const ACTION_LABEL: Record<TriageRow["action"], string> = {
  insert: "Baru",
  update: "Menimpa",
  skip: "Dilewati",
};

/** Tingkat terberat dalam satu baris (untuk urutan & lencana). */
export function worstSeverity(issues: TriageIssue[]): TriageIssue["severity"] {
  if (issues.some((i) => i.severity === "error")) return "error";
  if (issues.some((i) => i.severity === "warning")) return "warning";
  return "info";
}

const columns: Column<TriageRow>[] = [
  {
    key: "row",
    header: "Baris",
    numeric: true,
    cell: (r) => r.row,
    sortValue: (r) => r.row,
  },
  {
    key: "employee",
    header: "Karyawan",
    cell: (r) => (r.employee_name ? `${r.employee_no} · ${r.employee_name}` : r.employee_no),
    sortValue: (r) => r.employee_name ?? r.employee_no,
    truncate: true,
  },
  { key: "date", header: "Tanggal", cell: (r) => r.date ?? "-", sortValue: (r) => r.date },
  { key: "action", header: "Aksi", cell: (r) => ACTION_LABEL[r.action], sortValue: (r) => r.action },
  {
    key: "issues",
    header: "Temuan",
    cell: (r) => (
      <ul className="space-y-0.5">
        {r.issues.map((i) => (
          <li key={i.code + i.message} className="flex items-start gap-1.5">
            <span className={`${SEVERITY_STYLE[i.severity].cls} shrink-0 text-[10px]`}>
              {SEVERITY_STYLE[i.severity].label}
            </span>
            <span>{i.message}</span>
          </li>
        ))}
      </ul>
    ),
    sortValue: (r) => ({ error: 0, warning: 1, info: 2 })[worstSeverity(r.issues)],
    csvValue: (r) => r.issues.map((i) => i.message).join(" | "),
  },
];

/**
 * Triase impor absensi (audit 2026-11-11 §15 #3): hasil pratinjau sebelum
 * CSV diterapkan. Angka & temuan deterministik dari backend; ringkasan AI
 * (bila ada) hanya merangkum dan diberi label.
 */
export function AttendanceImportTriage({
  triage,
  applying,
  onApply,
  onCancel,
}: {
  triage: ImportTriage;
  applying: boolean;
  onApply: () => void;
  onCancel: () => void;
}) {
  const applicable = triage.would_insert + triage.would_update;
  return (
    <section className="mt-3 space-y-3" aria-labelledby="triage-title">
      <h3 id="triage-title" className="text-sm font-semibold" style={{ color: "var(--text)" }}>
        Pratinjau impor: {triage.total_rows} baris
      </h3>
      <p className="text-sm" style={{ color: "var(--text-muted)" }}>
        {triage.would_insert} record baru, {triage.would_update} menimpa record yang ada,{" "}
        {triage.errors} gagal dibaca (dilewati). {triage.warnings} baris perlu diperiksa.
      </p>
      {triage.issue_counts.length > 0 && (
        <ul className="flex flex-wrap gap-1.5" aria-label="Ringkasan temuan">
          {triage.issue_counts.map((c) => (
            <li key={c.code} className={`${SEVERITY_STYLE[c.severity].cls} text-xs`}>
              {c.label}: {c.count}
            </li>
          ))}
        </ul>
      )}
      {triage.summary && (
        <p className="rounded p-2 text-xs" style={{ backgroundColor: "var(--hover)" }}>
          <span className="pill p-gray mr-1">AI</span>
          {triage.summary}
        </p>
      )}
      {triage.rows.length > 0 && (
        <DataTable
          plain
          label="Baris impor yang perlu diperiksa"
          exportName="triase-impor-absensi"
          rows={triage.rows}
          columns={columns}
          rowKey={(r) => String(r.row)}
          defaultSort={{ key: "issues", dir: "asc" }}
          pageSize={50}
          maxHeight="24rem"
          emptyTitle="Tidak ada temuan."
        />
      )}
      {triage.rows_truncated && (
        <p className="text-xs" style={{ color: "var(--text-muted)" }}>
          Hanya 500 baris bertemuan pertama yang ditampilkan.
        </p>
      )}
      <div className="flex flex-wrap items-center gap-2">
        <button type="button" className="btn" disabled={applying || applicable === 0} onClick={onApply}>
          {applying ? "Menerapkan…" : `Terapkan ${applicable} baris`}
        </button>
        <button type="button" className="btn-secondary" onClick={onCancel} disabled={applying}>
          Batal, perbaiki file dulu
        </button>
        {triage.warnings > 0 && (
          <span className="text-xs" style={{ color: "var(--warning)" }}>
            Baris yang perlu diperiksa tetap ikut diterapkan bila Anda lanjut.
          </span>
        )}
      </div>
    </section>
  );
}
