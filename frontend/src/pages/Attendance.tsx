import { FormEvent, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { EMPLOYEE_LOOKUP_LIMIT, useEmployeeLookup } from "../api/employees";
import { type Column, DataTable, PeriodPicker, PreflightAlert, TruncatedNotice } from "../components/ui";
import { api, downloadFile, formatDate, formatTime } from "../api/client";
import { Calendar, CheckCircle2, XCircle } from "lucide-react";
import { CalloutBlock, PageHeader, PropertiesPanel, PropertyRow } from "../components/workspace";
import { AttendanceImportTriage, type ImportTriage } from "../components/AttendanceImportTriage";
import { ShiftSchedulePanel } from "../components/ShiftSchedulePanel";

interface EmployeeRow {
  id: string;
  employee_no: string;
  full_name: string;
  employment_type: string;
}

interface DailyRecord {
  id: string;
  employee_id: string;
  date: string;
  status: string;
  clock_in: string | null;
  clock_out: string | null;
  clock_in_geo: string | null;
  clock_out_geo: string | null;
  has_clock_in_selfie: boolean;
  has_clock_out_selfie: boolean;
  overtime_hours: number;
  late_minutes?: number;
  anomaly_note?: string | null;
  face_match_score?: number | null;
  source: string;
  notes: string | null;
}

interface SummaryRow {
  id: string;
  employee_id: string;
  year: number;
  month: number;
  present_days: number;
  overtime_hours: number;
  client_approved: boolean;
}

interface ImportResult {
  inserted: number;
  updated: number;
  failed: FailedImportRow[];
}

interface FailedImportRow {
  row: number;
  employee_no: string;
  error: string;
}

// Statis (tidak bergantung state) -> di luar komponen agar referensi stabil.
const failedImportColumns: Column<FailedImportRow>[] = [
  { key: "row", header: "Baris", numeric: true, cell: (f) => f.row },
  { key: "employee_no", header: "No Induk", className: "font-mono", cell: (f) => f.employee_no },
  {
    key: "error",
    header: "Error",
    cell: (f) => <span style={{ color: "var(--danger)" }}>{f.error}</span>,
  },
];

const STATUS_LABELS: Record<string, string> = {
  hadir: "Hadir",
  terlambat: "Terlambat",
  izin: "Izin",
  sakit: "Sakit",
  cuti: "Cuti",
  alpa: "Alpa",
  libur: "Libur",
  dinas_luar: "Dinas Luar",
};

// C2: warna titik kalender per status.
const STATUS_DOT: Record<string, string> = {
  hadir: "#0f7b6c",
  terlambat: "#cb912f",
  izin: "#2383e2",
  sakit: "#9065b0",
  cuti: "#d9730d",
  alpa: "#e03e3e",
  libur: "#9f9f9f",
  dinas_luar: "#5b5bd6",
};

export default function Attendance() {
  const qc = useQueryClient();
  const [period, setPeriod] = useState(() => {
    const now = new Date();
    return { year: now.getFullYear(), month: now.getMonth() + 1 };
  });
  const [view, setView] = useState<"tabel" | "kalender">("tabel");
  const [importResult, setImportResult] = useState<ImportResult | null>(null);
  // Audit 2026-11-11 §15 #3: file diperiksa dulu (pratinjau), baru diterapkan.
  const [triage, setTriage] = useState<{ file: File; result: ImportTriage } | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  const { data: employees, total: employeesTotal, truncated: employeesTruncated } =
    useEmployeeLookup<EmployeeRow>();

  const recordsQuery = useQuery({
    queryKey: ["attendance-records", period],
    queryFn: () =>
      api.getPaged<DailyRecord>(`/attendance/records?year=${period.year}&month=${period.month}`),
  });
  const records = recordsQuery.data?.data;
  const recordsTotal = recordsQuery.data?.total;

  async function openSelfie(recordId: string, which: "in" | "out") {
    const { url } = await api.get<{ url: string }>(
      `/attendance/records/${recordId}/selfie/${which}/download-url`
    );
    window.open(url, "_blank");
  }

  const summariesQuery = useQuery({
    queryKey: ["attendance-summaries", period],
    queryFn: () =>
      api.get<SummaryRow[]>(`/payroll/attendance?year=${period.year}&month=${period.month}`),
  });
  const summaries = summariesQuery.data;

  const upsertRecord = useMutation({
    mutationFn: (body: Record<string, unknown>) => api.post("/attendance/records", body),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["attendance-records"] });
      qc.invalidateQueries({ queryKey: ["attendance-summaries"] });
    },
  });

  const previewCsv = useMutation({
    mutationFn: async (file: File) => {
      const form = new FormData();
      form.append("file", file);
      return { file, result: await api.upload<ImportTriage>("/attendance/import/preview", form) };
    },
    onSuccess: (data) => {
      setImportResult(null);
      setTriage(data);
    },
  });

  const importCsv = useMutation({
    mutationFn: async (file: File) => {
      const form = new FormData();
      form.append("file", file);
      return api.upload<ImportResult>("/attendance/import", form);
    },
    onSuccess: (data) => {
      setImportResult(data);
      setTriage(null);
      if (fileRef.current) fileRef.current.value = "";
      qc.invalidateQueries({ queryKey: ["attendance-records"] });
      qc.invalidateQueries({ queryKey: ["attendance-summaries"] });
      if (fileRef.current) fileRef.current.value = "";
    },
  });

  const validateSummary = useMutation({
    meta: { errorHandled: true },
    mutationFn: ({ id, lane }: { id: string; lane: string }) =>
      api.post(`/attendance/summaries/${id}/validate?lane=${lane}`, {}),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["attendance-summaries"] }),
  });

  function handleManual(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    upsertRecord.mutate({
      employee_id: form.get("employee_id"),
      date: form.get("date"),
      status: form.get("status"),
      clock_in: form.get("clock_in") ? `${form.get("date")} ${form.get("clock_in")}` : null,
      clock_out: form.get("clock_out") ? `${form.get("date")} ${form.get("clock_out")}` : null,
      overtime_hours: Number(form.get("overtime_hours") || 0),
      notes: form.get("notes") || null,
    });
  }

  const empMap = new Map((employees ?? []).map((e) => [e.id, e]));

  // ---------- Tabel (DataTable) ----------
  const nameOf = (id: string) => empMap.get(id)?.full_name ?? id;
  const summaryColumns: Column<SummaryRow>[] = [
    { key: "name", header: "Karyawan", cell: (s) => nameOf(s.employee_id), sortValue: (s) => nameOf(s.employee_id) },
    {
      key: "type",
      header: "Jenis",
      className: "text-xs",
      cell: (s) => empMap.get(s.employee_id)?.employment_type ?? "-",
      sortValue: (s) => empMap.get(s.employee_id)?.employment_type,
    },
    { key: "present", header: "Hadir", numeric: true, cell: (s) => s.present_days, sortValue: (s) => s.present_days },
    { key: "overtime", header: "Lembur", numeric: true, cell: (s) => s.overtime_hours, sortValue: (s) => s.overtime_hours },
    {
      key: "validated",
      header: "Status Validasi",
      // Belum tervalidasi di atas = yang perlu diproses.
      sortValue: (s) => (s.client_approved ? 1 : 0),
      cell: (s) =>
        s.client_approved ? (
          <span className="pill p-green">tervalidasi</span>
        ) : (
          <div className="flex flex-wrap gap-2">
            <button
              onClick={() => validateSummary.mutate({ id: s.id, lane: "hr" })}
              disabled={validateSummary.isPending}
              className="btn-secondary py-1 text-xs"
            >
              Validasi HR
            </button>
            <button
              onClick={() => validateSummary.mutate({ id: s.id, lane: "klien" })}
              disabled={validateSummary.isPending}
              className="btn-secondary py-1 text-xs"
            >
              Approval Klien
            </button>
          </div>
        ),
    },
  ];

  const recordColumns: Column<DailyRecord>[] = [
    {
      key: "date",
      header: "Tanggal",
      className: "whitespace-nowrap text-xs",
      cell: (r) => formatDate(r.date),
      sortValue: (r) => r.date,
    },
    { key: "name", header: "Karyawan", cell: (r) => nameOf(r.employee_id), sortValue: (r) => nameOf(r.employee_id) },
    {
      key: "status",
      header: "Status",
      cell: (r) => (
        <span className="inline-flex flex-wrap items-center gap-1">
          <span className="pill p-gray">
            {STATUS_LABELS[r.status] ?? r.status}
            {r.late_minutes ? ` · ${r.late_minutes} mnt` : ""}
          </span>
          {r.anomaly_note && (
            <span className="pill p-red" title={r.anomaly_note}>
              Perlu dicek
            </span>
          )}
        </span>
      ),
      sortValue: (r) => r.status,
    },
    {
      key: "clock",
      header: "Clock-in/out",
      className: "whitespace-nowrap text-xs",
      cell: (r) => `${r.clock_in ? formatTime(r.clock_in) : "—"} / ${r.clock_out ? formatTime(r.clock_out) : "—"}`,
    },
    { key: "overtime", header: "Lembur", numeric: true, cell: (r) => r.overtime_hours, sortValue: (r) => r.overtime_hours },
    { key: "source", header: "Sumber", className: "text-xs", cell: (r) => r.source, sortValue: (r) => r.source },
    {
      key: "verification",
      header: "Verifikasi",
      className: "text-xs",
      cell: (r) => {
        const hasVerification =
          r.clock_in_geo || r.clock_out_geo || r.has_clock_in_selfie || r.has_clock_out_selfie;
        return (
        hasVerification ? (
                              <div className="flex flex-wrap items-center gap-1.5">
                                {r.clock_in_geo && (
                                  <a
                                    href={`https://www.google.com/maps?q=${r.clock_in_geo}`}
                                    target="_blank"
                                    rel="noreferrer"
                                    className="hover:underline"
                                    style={{ color: "var(--accent)" }}
                                    title={`Lokasi clock-in: ${r.clock_in_geo}`}
                                  >
                                    Lokasi masuk
                                  </a>
                                )}
                                {r.clock_out_geo && (
                                  <a
                                    href={`https://www.google.com/maps?q=${r.clock_out_geo}`}
                                    target="_blank"
                                    rel="noreferrer"
                                    className="hover:underline"
                                    style={{ color: "var(--accent)" }}
                                    title={`Lokasi clock-out: ${r.clock_out_geo}`}
                                  >
                                    Lokasi keluar
                                  </a>
                                )}
                                {r.has_clock_in_selfie && (
                                  <button
                                    type="button"
                                    onClick={() => void openSelfie(r.id, "in")}
                                    className="hover:underline"
                                    style={{ color: "var(--accent)" }}
                                  >
                                    Selfie masuk
                                  </button>
                                )}
                                {r.has_clock_out_selfie && (
                                  <button
                                    type="button"
                                    onClick={() => void openSelfie(r.id, "out")}
                                    className="hover:underline"
                                    style={{ color: "var(--accent)" }}
                                  >
                                    Selfie keluar
                                  </button>
                                )}
                              </div>
                            ) : (
                              <span style={{ color: "var(--text-muted)" }}>—</span>
                            )
        );
      },
    },
  ];

  return (
    <div className="space-y-4">
      <PageHeader icon={Calendar} title="Absensi Harian" subtitle="Record harian clock-in/out, impor mesin fingerprint, dan validasi dua jalur" />

      {employeesTruncated && (
        <PreflightAlert
          title="Data karyawan terpotong"
          summary={`Hanya ${(employees ?? []).length} dari ${employeesTotal} karyawan yang termuat (batas ${EMPLOYEE_LOOKUP_LIMIT}). Karyawan di luar daftar ini tidak bisa dipilih di Input Manual dan namanya tidak tampil di tabel.`}
        />
      )}

      <CalloutBlock tone="info">
        Validasi dua jalur: karyawan <b>internal</b> divalidasi HR, karyawan <b>eksternal</b> divalidasi
        Operations/approval klien. Rekap bulanan adalah artefak agregasi otomatis dari record harian.
      </CalloutBlock>

      <div className="card flex flex-wrap items-center gap-2">
        <PeriodPicker value={period} onChange={setPeriod} label="periode absensi" />
        {/* C2: toggle Tabel / Kalender ala segmented view */}
        <div
          className="flex overflow-hidden rounded text-sm"
          style={{ border: "1px solid var(--border)" }}
        >
          {(["tabel", "kalender"] as const).map((v) => (
            <button
              key={v}
              onClick={() => setView(v)}
              className="px-3 py-1.5 capitalize transition-colors"
              style={{
                backgroundColor: view === v ? "var(--hover)" : "transparent",
                color: view === v ? "var(--text)" : "var(--text-muted)",
                fontWeight: view === v ? 500 : 400,
              }}
            >
              {v === "tabel" ? "▤ " : "◔ "}
              {v}
            </button>
          ))}
        </div>
        <button className="btn-secondary text-xs" onClick={() => downloadFile("/attendance/template")}>
          Unduh Template CSV
        </button>
      </div>

      {/* C2: Kalender bulanan */}
      {view === "kalender" && (
        <div className="card">
          <h2 className="font-semibold" style={{ color: "var(--text)" }}>
            Kalender — {period.month}/{period.year}
          </h2>
          <p className="mt-1 text-xs" style={{ color: "var(--text-muted)" }}>
            Titik warna = status kehadiran per karyawan (arahkan kursor untuk nama).
          </p>
          <div className="mt-3 grid grid-cols-7 gap-1 text-xs">
            {["Sen", "Sel", "Rab", "Kam", "Jum", "Sab", "Min"].map((d) => (
              <div
                key={d}
                className="pb-1 text-center font-semibold"
                style={{ color: "var(--text-muted)" }}
              >
                {d}
              </div>
            ))}
            {(() => {
              const first = new Date(period.year, period.month - 1, 1);
              const offset = (first.getDay() + 6) % 7; // Senin = 0
              const days = new Date(period.year, period.month, 0).getDate();
              const byDate = new Map<string, DailyRecord[]>();
              for (const r of records ?? []) {
                const list = byDate.get(r.date) ?? [];
                list.push(r);
                byDate.set(r.date, list);
              }
              const cells: (number | null)[] = [
                ...Array.from({ length: offset }, () => null),
                ...Array.from({ length: days }, (_, i) => i + 1),
              ];
              return cells.map((day, idx) => {
                if (day === null) return <div key={`pad-${idx}`} />;
                const iso = `${period.year}-${String(period.month).padStart(2, "0")}-${String(day).padStart(2, "0")}`;
                const dayRecords = byDate.get(iso) ?? [];
                const shown = dayRecords.slice(0, 4);
                const extra = dayRecords.length - shown.length;
                return (
                  <div
                    key={iso}
                    className="min-h-[64px] rounded p-1"
                    style={{ border: "1px solid var(--border)" }}
                  >
                    <div className="text-right text-[11px]" style={{ color: "var(--text-muted)" }}>
                      {day}
                    </div>
                    <div className="flex flex-wrap gap-1 px-0.5 pt-0.5">
                      {shown.map((r) => {
                        const emp = empMap.get(r.employee_id);
                        return (
                          <span
                            key={r.id}
                            title={`${emp?.full_name ?? r.employee_id} · ${STATUS_LABELS[r.status] ?? r.status}`}
                            className="inline-block h-2.5 w-2.5 rounded-full"
                            style={{ backgroundColor: STATUS_DOT[r.status] ?? "#9f9f9f" }}
                          />
                        );
                      })}
                      {extra > 0 && (
                        <span style={{ color: "var(--text-muted)" }}>+{extra}</span>
                      )}
                    </div>
                  </div>
                );
              });
            })()}
          </div>
          <div className="mt-3 flex flex-wrap gap-3 text-[11px]">
            {Object.entries(STATUS_DOT).map(([k, c]) => (
              <span key={k} className="flex items-center gap-1" style={{ color: "var(--text-muted)" }}>
                <span className="inline-block h-2 w-2 rounded-full" style={{ backgroundColor: c }} />
                {STATUS_LABELS[k]}
              </span>
            ))}
          </div>
        </div>
      )}

      {/* Rekap bulanan - validasi dua jalur */}
      {view === "tabel" && (
      <div className="card overflow-x-auto p-0">
        <div className="border-b p-4" style={{ borderColor: "var(--border)" }}>
          <h2 className="font-semibold" style={{ color: "var(--text)" }}>
            Rekap Bulanan — {period.month}/{period.year}
          </h2>
          <p className="mt-1 text-xs" style={{ color: "var(--text-muted)" }}>
            Tervalidasi menjadi masukan Saltab. Jalur: internal→HR, eksternal→Ops.
          </p>
        </div>
        <DataTable
          plain
          label={`Rekap validasi ${period.month}/${period.year}`}
          rows={summaries}
          columns={summaryColumns}
          rowKey={(r) => r.id}
          query={summariesQuery}
          defaultSort={{ key: "validated", dir: "asc" }}
          emptyTitle="Belum ada rekap untuk periode ini -- buat record harian dulu."
        />
        {validateSummary.error && (
          <p className="px-4 pb-3 text-sm text-red-600 dark:text-red-400">{(validateSummary.error as Error).message}</p>
        )}
      </div>
      )}

      {/* Record harian */}
      <div className="card">
        <h2 className="font-semibold" style={{ color: "var(--text)" }}>
          Input Manual
        </h2>
        <form onSubmit={handleManual} className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-4">
          <select name="employee_id" required className="input" aria-label="Pilih karyawan">
            {(employees ?? []).map((e) => (
              <option key={e.id} value={e.id}>
                {e.employee_no} · {e.full_name} ({e.employment_type})
              </option>
            ))}
          </select>
          <input name="date" type="date" required className="input" aria-label="Tanggal" />
          <select name="status" defaultValue="hadir" className="input" aria-label="Status kehadiran">
            {Object.entries(STATUS_LABELS).map(([v, l]) => (
              <option key={v} value={v}>
                {l}
              </option>
            ))}
          </select>
          <input name="overtime_hours" type="number" placeholder="Jam lembur" className="input" />
          <input name="clock_in" type="time" className="input" aria-label="Jam masuk" />
          <input name="clock_out" type="time" className="input" aria-label="Jam pulang" />
          <input name="notes" placeholder="Catatan" className="input sm:col-span-2" />
          <button className="btn sm:col-span-2">Simpan Record</button>
        </form>
      </div>

      <div className="card">
        <h2 className="font-semibold" style={{ color: "var(--text)" }}>
          Impor CSV Mesin Fingerprint
        </h2>
        <div className="mt-3 flex flex-wrap items-center gap-2">
          <input ref={fileRef} type="file" accept=".csv" className="input w-auto" aria-label="Unggah CSV mesin fingerprint" />
          <button
            className="btn-secondary"
            onClick={() => {
              const file = fileRef.current?.files?.[0];
              if (file) previewCsv.mutate(file);
            }}
            disabled={previewCsv.isPending}
          >
            {previewCsv.isPending ? "Memeriksa…" : "Periksa File"}
          </button>
        </div>
        {triage && (
          <AttendanceImportTriage
            triage={triage.result}
            applying={importCsv.isPending}
            onApply={() => importCsv.mutate(triage.file)}
            onCancel={() => setTriage(null)}
          />
        )}
        {importResult && (
          <div className="mt-3">
            <PropertiesPanel>
              <PropertyRow icon={CheckCircle2} label="Berhasil">
                {importResult.inserted} baru, {importResult.updated} diperbarui
              </PropertyRow>
              <PropertyRow icon={XCircle} label="Gagal">
                {importResult.failed.length} baris
              </PropertyRow>
            </PropertiesPanel>
            {importResult.failed.length > 0 && (
              <div className="mt-2">
                {/* Jumlah baris gagal tak terbatas (satu file CSV penuh) -> DataTable
                    dengan halaman & header sticky, bukan tabel mentah. */}
                <DataTable
                  plain
                  label="Baris CSV yang gagal diimpor"
                  rows={importResult.failed}
                  columns={failedImportColumns}
                  rowKey={(f) => String(f.row)}
                  pageSize={50}
                  maxHeight="24rem"
                  emptyTitle="Tidak ada baris yang gagal."
                />
              </div>
            )}
          </div>
        )}
      </div>

      <TruncatedNotice
        shown={records?.length}
        total={recordsTotal}
        noun="catatan absensi bulan ini"
        hint="Kalender dan tabel belum mencakup sisanya."
      />
      {view === "tabel" && (
      <DataTable
        label={`Record absensi harian ${period.month}/${period.year}`}
        rows={records}
        columns={recordColumns}
        rowKey={(r) => r.id}
        query={recordsQuery}
        defaultSort={{ key: "date", dir: "desc" }}
        pageSize={50}
        emptyTitle="Belum ada record untuk periode ini."
      />
      )}

      <ShiftSchedulePanel employees={employees ?? []} />
    </div>
  );
}
