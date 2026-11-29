import { useState } from "react";
import { parseTranscript, scoreTone } from "../../lib/interviewTranscript";

/** Komponen laporan hasil AI Interview untuk tim rekrutmen: cincin skor,
 * ringkasan keseluruhan, dan transkrip percakapan bertimestamp. */

const TONE_COLOR = {
  high: "var(--accent)",
  mid: "var(--warning)",
  low: "var(--danger)",
} as const;

export function ScoreRing({
  score,
  size = 64,
  label,
}: {
  score: number;
  size?: number;
  label: string;
}) {
  const stroke = Math.max(5, Math.round(size / 11));
  const r = (size - stroke) / 2;
  const c = 2 * Math.PI * r;
  const clamped = Math.max(0, Math.min(100, score));
  return (
    <div
      className="relative shrink-0"
      style={{ width: size, height: size }}
      role="meter"
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={clamped}
      aria-label={label}
    >
      <svg width={size} height={size} className="-rotate-90" aria-hidden="true">
        <circle
          cx={size / 2}
          cy={size / 2}
          r={r}
          fill="none"
          stroke="var(--hover)"
          strokeWidth={stroke}
        />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={r}
          fill="none"
          stroke={TONE_COLOR[scoreTone(clamped)]}
          strokeWidth={stroke}
          strokeLinecap="round"
          strokeDasharray={c}
          strokeDashoffset={c * (1 - clamped / 100)}
        />
      </svg>
      <span
        className="absolute inset-0 flex items-center justify-center font-semibold tabular-nums text-[var(--text)]"
        style={{ fontSize: Math.round(size * 0.3) }}
      >
        {Math.round(clamped)}
      </span>
    </div>
  );
}

/** "Ringkasan keseluruhan": skor total (cincin) + narasi AI. */
export function ReportSummary({
  overall,
  original,
  narrative,
}: {
  overall: number | null;
  original: number | null;
  narrative: string | null;
}) {
  if (overall === null && !narrative) return null;
  return (
    <section
      className="mt-3 flex items-start gap-4 rounded-lg p-3"
      style={{
        border: "1px solid var(--border)",
        backgroundColor: "var(--bg-elevated)",
      }}
      aria-label="Ringkasan keseluruhan"
    >
      {overall !== null && (
        <ScoreRing score={overall} size={72} label={`Skor keseluruhan ${overall}`} />
      )}
      <div className="min-w-0">
        <h5 className="text-sm font-semibold text-[var(--text)]">Ringkasan keseluruhan</h5>
        {original !== null && overall !== null && (
          <p className="text-[11px] text-[var(--text-muted)]">
            Disesuaikan reviewer dari skor AI {original}.
          </p>
        )}
        {narrative && <p className="mt-1 text-sm text-[var(--text-muted)]">{narrative}</p>}
      </div>
    </section>
  );
}

function fmt(sec: number): string {
  const s = Math.max(0, Math.floor(sec));
  return `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;
}

/** Transkrip percakapan: baris bertimestamp "[02:15] Kandidat — ...".
 * Klik waktu = putar rekaman sesi dari detik itu. Versi asli (dasar
 * penilaian) vs versi dirapikan AI bisa dipilih seperti sebelumnya. */
export function DialogueTranscript({
  raw,
  clean,
  offsets,
  onSeek,
}: {
  raw: string;
  clean: string | null;
  offsets: (number | null)[];
  onSeek?: (at: number) => void;
}) {
  const [showRaw, setShowRaw] = useState(false);
  const text = showRaw || !clean ? raw : clean;
  const rows = parseTranscript(text, offsets);
  return (
    <details className="mt-2">
      <summary className="cursor-pointer text-xs font-medium text-[var(--accent)]">
        Transkrip percakapan
      </summary>
      {clean && (
        <div className="mt-2 flex flex-wrap items-center gap-2 text-[11px] text-[var(--text-muted)]">
          <span>
            {showRaw
              ? "Versi asli speech-to-text — dasar penilaian & kutipan bukti."
              : "Versi dirapikan AI untuk dibaca (kata pengisi dibuang). Tidak dipakai untuk penilaian."}
          </span>
          <button
            type="button"
            onClick={() => setShowRaw((v) => !v)}
            className="font-medium underline hover:opacity-80"
            style={{ color: "var(--accent)" }}
          >
            {showRaw ? "Tampilkan versi rapi" : "Tampilkan versi asli"}
          </button>
        </div>
      )}
      <ol className="mt-2 space-y-1.5 text-xs">
        {rows.map((row, i) =>
          row.kind === "section" ? (
            <li key={i} className="pt-2 font-semibold text-[var(--text)]">
              {row.title}
            </li>
          ) : (
            <li key={i} className="flex gap-2">
              <span className="w-11 shrink-0 tabular-nums text-[var(--text-muted)]">
                {row.at !== null && onSeek ? (
                  <button
                    type="button"
                    onClick={() => onSeek(row.at!)}
                    className="underline hover:opacity-80"
                    style={{ color: "var(--accent)" }}
                    aria-label={`Putar rekaman dari ${fmt(row.at)}`}
                  >
                    [{fmt(row.at)}]
                  </button>
                ) : row.at !== null ? (
                  `[${fmt(row.at)}]`
                ) : null}
              </span>
              <p className="min-w-0 text-[var(--text-muted)]">
                {row.speaker && (
                  <b className={row.candidate ? "text-[var(--accent)]" : "text-[var(--text)]"}>
                    {row.speaker} —{" "}
                  </b>
                )}
                {row.text}
              </p>
            </li>
          ),
        )}
      </ol>
    </details>
  );
}
