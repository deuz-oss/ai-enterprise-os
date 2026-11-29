import { formatRupiah } from "../api/client";

/** Respons `POST /employees/{id}/salary-impact` (backend payroll/pay_change.py). */
export interface SalaryImpact {
  period: string;
  change_percent: number | null;
  ter_category: string;
  lines: { key: string; before: number; after: number; delta: number }[];
  findings: { severity: "warning" | "info"; message: string }[];
  assumptions: string[];
  summary: string | null;
  summary_source: "ai" | "none";
}

export const SALARY_IMPACT_LABELS: Record<string, string> = {
  base_salary: "Gaji pokok",
  pph21: "PPh 21 (TER)",
  bpjs_employee: "BPJS ditanggung karyawan",
  bpjs_employer: "BPJS ditanggung perusahaan",
  bank_fee: "Admin bank",
  take_home: "Take-home karyawan",
  employer_cost: "Biaya perusahaan",
};

function signed(n: number): string {
  if (n === 0) return "–";
  return `${n > 0 ? "+" : "−"}${formatRupiah(Math.abs(n))}`;
}

/**
 * Tinjauan dampak perubahan gaji (audit 2026-11-11 §15 #4) di dalam dialog
 * konfirmasi: angka dari mesin payroll yang sama dengan slip; ringkasan AI
 * hanya merangkum dan diberi label.
 */
export function SalaryImpactPanel({ impact }: { impact: SalaryImpact }) {
  const emphasis = new Set(["take_home", "employer_cost"]);
  return (
    <div className="space-y-2 text-sm">
      <table className="w-full text-xs">
        <caption className="sr-only">Dampak perubahan gaji per bulan</caption>
        <thead>
          <tr style={{ color: "var(--th-color)" }}>
            <th scope="col" className="py-1 text-left font-medium">
              Per bulan
            </th>
            <th scope="col" className="py-1 text-right font-medium">
              Sekarang
            </th>
            <th scope="col" className="py-1 text-right font-medium">
              Baru
            </th>
            <th scope="col" className="py-1 text-right font-medium">
              Selisih
            </th>
          </tr>
        </thead>
        <tbody>
          {impact.lines.map((l) => (
            <tr
              key={l.key}
              className={emphasis.has(l.key) ? "font-semibold" : undefined}
              style={{ borderTop: "1px solid var(--border)" }}
            >
              <th scope="row" className="py-1 text-left font-normal">
                {SALARY_IMPACT_LABELS[l.key] ?? l.key}
              </th>
              <td className="py-1 text-right tabular-nums">{formatRupiah(l.before)}</td>
              <td className="py-1 text-right tabular-nums">{formatRupiah(l.after)}</td>
              <td className="py-1 text-right tabular-nums">{signed(l.delta)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {impact.findings.length > 0 && (
        <ul className="list-disc space-y-1 pl-5">
          {impact.findings.map((f) => (
            <li key={f.message} style={f.severity === "warning" ? { color: "var(--danger)" } : undefined}>
              {f.message}
            </li>
          ))}
        </ul>
      )}
      {impact.summary && (
        <p className="rounded p-2 text-xs" style={{ backgroundColor: "var(--hover)" }}>
          <span className="pill p-gray mr-1">AI</span>
          {impact.summary}
        </p>
      )}
      <details className="text-xs" style={{ color: "var(--text-muted)" }}>
        <summary className="cursor-pointer">Asumsi perhitungan</summary>
        <ul className="mt-1 list-disc pl-5">
          {impact.assumptions.map((a) => (
            <li key={a}>{a}</li>
          ))}
        </ul>
      </details>
    </div>
  );
}
