/** Transkrip sesi AI Interview -> baris laporan.
 *
 * Format dari agent/interview_flow.py::format_transcript: satu baris per
 * ucapan ("Kandidat: ...", "Pewawancara AI: ...") dan baris penanda bagian
 * berawalan "## " (pertanyaan, sesi tanya jawab). `offsets[i]` = detik mulai
 * baris ke-i di rekaman sesi (null = tanpa waktu). */

export type TranscriptRow =
  | { kind: "section"; title: string }
  | { kind: "line"; speaker: string | null; text: string; at: number | null; candidate: boolean };

const SPEAKERS = ["Kandidat (bukan suara kandidat)", "Kandidat", "Pewawancara AI"];

export function parseTranscript(text: string, offsets: (number | null)[] = []): TranscriptRow[] {
  const lines = text.split("\n");
  // Offset hanya bisa dipercaya bila sejajar dengan baris transkrip (versi
  // yang dirapikan AI bisa berbeda jumlah barisnya).
  const aligned = offsets.length === lines.length;
  const rows: TranscriptRow[] = [];
  lines.forEach((raw, i) => {
    const line = raw.trim();
    if (!line) return;
    if (line.startsWith("## ")) {
      rows.push({ kind: "section", title: line.slice(3) });
      return;
    }
    const speaker = SPEAKERS.find((s) => line.startsWith(`${s}:`)) ?? null;
    const body = speaker ? line.slice(speaker.length + 1).trim() : line;
    const at = aligned ? (offsets[i] ?? null) : null;
    rows.push({ kind: "line", speaker, text: body, at, candidate: speaker === "Kandidat" });
  });
  return rows;
}

/** Skor 0-100 -> nada warna cincin (selaras pill: rendah/sedang/tinggi). */
export function scoreTone(score: number): "low" | "mid" | "high" {
  return score >= 75 ? "high" : score >= 50 ? "mid" : "low";
}
