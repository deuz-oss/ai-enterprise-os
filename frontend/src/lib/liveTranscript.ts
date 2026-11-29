/** Transkrip langsung ruang AI Interview (suara real-time).
 *
 * Agen LiveKit mengirim transkrip lewat text stream `lk.transcription`:
 * satu segmen per `lk.segment_id`. Giliran kandidat datang sebagai beberapa
 * stream sementara lalu satu stream final dengan segmen yang sama; ucapan
 * pewawancara datang sebagai satu stream yang ditulis bertahap mengikuti
 * audio. Modul ini murni (tanpa LiveKit) supaya bisa dites: segmen
 * di-upsert berdasarkan id, lalu dikelompokkan menjadi gelembung per giliran
 * bicara untuk panel "Transkrip langsung". */

export type Speaker = "ai" | "candidate";

export interface TranscriptSegment {
  id: string;
  speaker: Speaker;
  text: string;
  /** Teks segmen sudah final (kandidat: hasil STT final; AI: stream selesai). */
  final: boolean;
  /** Kandidat menandai giliran ini "Bukan suara saya". */
  disowned?: boolean;
}

export interface TranscriptTurn {
  key: string;
  speaker: Speaker;
  text: string;
  /** Semua segmen di giliran ini sudah final. */
  final: boolean;
  disowned: boolean;
  segmentIds: string[];
}

/** Tambah segmen baru atau ganti teks segmen dengan id yang sama.
 * Segmen tanpa teks diabaikan (kecuali menutup segmen yang sudah ada). */
export function upsertSegment(
  segments: TranscriptSegment[],
  next: Omit<TranscriptSegment, "disowned">
): TranscriptSegment[] {
  const text = next.text.replace(/\s+/g, " ").trim();
  const idx = segments.findIndex((s) => s.id === next.id);
  if (idx === -1) {
    if (!text) return segments;
    return [...segments, { ...next, text }];
  }
  const cur = segments[idx];
  const updated: TranscriptSegment = {
    ...cur,
    // Stream penutup AI kadang kosong: jangan hapus teks yang sudah tampil.
    text: text || cur.text,
    final: next.final,
  };
  const out = segments.slice();
  out[idx] = updated;
  return out;
}

/** Segmen berurutan dari pembicara yang sama = satu gelembung. Satu
 * giliran kandidat sering dipotong VAD menjadi beberapa segmen. */
export function groupTurns(segments: TranscriptSegment[]): TranscriptTurn[] {
  const turns: TranscriptTurn[] = [];
  for (const s of segments) {
    const last = turns[turns.length - 1];
    if (last && last.speaker === s.speaker && Boolean(s.disowned) === last.disowned) {
      last.text = `${last.text} ${s.text}`;
      last.final = last.final && s.final;
      last.segmentIds.push(s.id);
    } else {
      turns.push({
        key: s.id,
        speaker: s.speaker,
        text: s.text,
        final: s.final,
        disowned: Boolean(s.disowned),
        segmentIds: [s.id],
      });
    }
  }
  return turns;
}

/** Giliran kandidat TERAKHIR yang teksnya final -- yang bisa ditandai
 * "Bukan suara saya". Hanya segmen final yang dihitung: teks sementara bisa
 * masih berubah dan belum masuk riwayat agen. Giliran yang sudah ditandai
 * tidak dikembalikan (dan tidak mundur ke giliran sebelumnya), sama dengan
 * `last_candidate_turn` di agent/interview_flow.py. */
export function lastCandidateTurn(segments: TranscriptSegment[]): TranscriptTurn | null {
  const finals = segments.filter((s) => s.speaker === "ai" || s.final);
  const turns = groupTurns(finals);
  for (let i = turns.length - 1; i >= 0; i--) {
    const t = turns[i];
    if (t.speaker !== "candidate") continue;
    return t.disowned ? null : t;
  }
  return null;
}

export function markDisowned(segments: TranscriptSegment[], ids: string[]): TranscriptSegment[] {
  const set = new Set(ids);
  return segments.map((s) => (set.has(s.id) ? { ...s, disowned: true } : s));
}

/** Status agen dari atribut peserta LiveKit `lk.agent.state`. */
export type AgentState = "initializing" | "listening" | "thinking" | "speaking";

export function parseAgentState(value: string | undefined): AgentState | null {
  return value === "initializing" ||
    value === "listening" ||
    value === "thinking" ||
    value === "speaking"
    ? value
    : null;
}

export const AGENT_STATE_LABEL: Record<AgentState, string> = {
  initializing: "Bersiap",
  listening: "Mendengarkan",
  thinking: "Berpikir",
  speaking: "Berbicara",
};

/** "12:05" untuk durasi panggilan. */
export function formatElapsed(totalSeconds: number): string {
  const s = Math.max(0, Math.floor(totalSeconds));
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const sec = String(s % 60).padStart(2, "0");
  return h > 0 ? `${h}:${String(m).padStart(2, "0")}:${sec}` : `${m}:${sec}`;
}

/** Inisial untuk tile tanpa video: "Sari Wulandari" -> "SW". */
export function initials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return "?";
  return (parts[0][0] + (parts.length > 1 ? parts[parts.length - 1][0] : "")).toUpperCase();
}
