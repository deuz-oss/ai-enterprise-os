import { FormEvent, useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Archive, CheckCircle2, FileEdit, MessagesSquare, ShieldCheck } from "lucide-react";
import { PageHeader } from "../components/workspace";
import { BlacklistBadge, KpiCard } from "../components/ui";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, formatDate } from "../api/client";
import { toast } from "sonner";
import { RecordingPlayer, type SeekRequest } from "../components/RecordingPlayer";
import { CandidateVideoPlayer } from "../components/CandidateVideoPlayer";
import { DialogueTranscript, ReportSummary, ScoreRing } from "../components/interview/InterviewReport";
import { AvatarImageCard, type AiInterviewSettings } from "../components/AvatarImageCard";

interface Question {
  id: string;
  order: number;
  type: string;
  prompt: string;
  options: string[] | null;
  criterion_keys: string[];
  required: boolean;
  /** Fase 4 (suara real-time): kuota pertanyaan susulan & apa yang digali. */
  follow_up_max?: number;
  follow_up_focus?: string | null;
}

/** Pedoman percakapan agen suara: JIKA kondisi -> jawaban baku. */
interface Guideline {
  condition: string;
  response: string;
}

interface BuiltinGuideline extends Guideline {
  key: string | null;
  locked: boolean;
}

interface Criterion {
  key: string;
  label: string;
  weight: number;
  description?: string | null;
}

interface Template {
  id: string;
  job_order_id: string | null;
  title: string;
  objective: string | null;
  /** Info posisi yang boleh dijawab pewawancara AI saat kandidat bertanya. */
  candidate_info?: string | null;
  mode: string;
  status: "draft" | "aktif" | "arsip";
  questions: Question[];
  criteria: Criterion[];
  guidelines: Guideline[];
  /** Kandidat yang pernah diundang; > 0 = pertanyaan/kriteria/mode terkunci. */
  response_count: number;
  created_at: string;
  updated_at: string;
}

interface InterviewResponse {
  id: string;
  template_id: string;
  candidate_id: string;
  job_order_id: string | null;
  status: "diundang" | "berlangsung" | "terkirim" | "dinilai" | "kedaluwarsa";
  answers: {
    question_id: string;
    answer_text: string;
    submitted_at: string;
    audio_object_key?: string;
    transcription?: string;
  }[];
  transcript_text: string | null;
  transcript_clean: string | null;
  transcript_offsets?: (number | null)[];
  has_recording: boolean;
  recording_size_bytes: number | null;
  ai_score_overall: number | null;
  /** Skor AI sebelum disesuaikan reviewer (Fase 5); null = tidak disesuaikan. */
  ai_score_original: number | null;
  ai_score_breakdown: ScoreItem[];
  has_video?: boolean;
  ai_narrative: string | null;
  ai_model: string | null;
  review_status: "menunggu_review" | "disetujui" | "disesuaikan" | "ditolak";
  /** Token tautan kandidat; hanya ada selama undangan masih bisa dipakai. */
  invite_token?: string | null;
  reviewed_by: string | null;
  reviewed_at: string | null;
  review_notes: string | null;
  invited_at: string;
  started_at: string | null;
  submitted_at: string | null;
  expires_at: string | null;
  consent_given_at: string | null;
  consent_version: string | null;
  consent_withdrawn_at: string | null;
  data_purged_at: string | null;
  purge_reason: "retensi" | "penarikan_persetujuan" | "penghapusan_subjek" | null;
  /** Mode suara: cek ruangan pra-panggilan & jawaban "bukan suara saya". */
  audio_flags: AudioFlags | null;
  /** Tahap pipeline kandidat di job order template ini (Fase 5). */
  placement_id: string | null;
  placement_status: string | null;
}

interface AudioFlags {
  room_check?: { result: "ok" | "noisy" | "skipped"; voiced_sec: number | null; at: string };
  disowned?: { text: string; during_call: boolean; at: string }[];
}

/** Suara latar (TV/orang lain) bisa terbaca sebagai jawaban kandidat (uji
 * 2026-10-29). Reviewer diberi tahu supaya skor tidak diterima mentah. */
function AudioFlagsNotice({ flags }: { flags: AudioFlags | null }) {
  const noisy = flags?.room_check?.result === "noisy";
  const disowned = flags?.disowned ?? [];
  if (!noisy && disowned.length === 0) return null;
  return (
    <div className="mt-2 rounded border border-amber-300 bg-amber-50 p-2 text-xs text-amber-900 dark:border-amber-700 dark:bg-amber-950/40 dark:text-amber-200">
      <p className="font-medium">Kemungkinan ada suara latar — dengarkan rekaman sebelum menerima skor.</p>
      <ul className="mt-1 list-disc space-y-1 pl-4">
        {noisy && (
          <li>
            Cek ruangan sebelum panggilan mendeteksi suara lain
            {flags?.room_check?.voiced_sec != null && ` (${flags.room_check.voiced_sec} dtk dari 5 dtk)`}; kandidat
            tetap memulai.
          </li>
        )}
        {disowned.map((d, i) => (
          <li key={i}>
            Kandidat menandai bukan suaranya: <q>{d.text}</q>{" "}
            {d.during_call
              ? "— selama panggilan; pewawancara mengabaikannya dan meminta jawaban ulang."
              : "— setelah panggilan; bagian ini SUDAH ikut dinilai AI."}
          </li>
        ))}
      </ul>
    </div>
  );
}

interface JobOrderLite {
  id: string;
  title: string;
  status: string;
}

interface Calibration {
  scored: number;
  reviewed: number;
  approved: number;
  adjusted: number;
  rejected: number;
  mean_adjustment: number | null;
  unstable: number;
}

const PLACEMENT_LABEL: Record<string, string> = {
  disourcing: "Sourcing",
  screening: "Screening",
  interview_rekruter: "Interview rekruter",
  disubmit: "Disubmit ke klien",
  interview_klien: "Interview klien",
  ojt: "OJT",
  offering: "Offering",
  hired: "Hired",
  onboarded: "Onboarded",
  gagal: "Gagal",
  dibatalkan: "Dibatalkan",
};

interface Candidate {
  id: string;
  full_name: string;
  email: string | null;
  is_blacklisted?: boolean;
}

/** Item breakdown hasil penilaian. Field rubrik (label, evidence,
 * supported, ...) ada sejak Fase 1 roadmap (RUBRIC_VERSION 2026-09-24);
 * hasil lama hanya punya criterion_key/score/reasoning. */
interface ScoreItem {
  criterion_key: string;
  score: number | null;
  reasoning: string;
  label?: string;
  weight?: number;
  evidence?: string[];
  dropped_quotes?: number;
  supported?: boolean;
  rubric_version?: string;
  /** Fase 5: skor tiap run penilaian independen & apakah hasilnya konsisten. */
  score_runs?: (number | null)[];
  stable?: boolean;
  /** Fase 5: asal kutipan (pertanyaan) & detik mulainya di rekaman jawaban. */
  evidence_refs?: {
    quote: string;
    question_id: string | null;
    start: number | null;
    /** "session" = detik di rekaman sesi suara real-time; kosong = rekaman jawaban. */
    source?: "session";
  }[];
}

/** Target putar untuk rekaman sesi suara (bukan rekaman per jawaban). */
const SESSION_TARGET = "__sesi__";

function fmtSec(sec: number): string {
  const s = Math.max(0, Math.floor(sec));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

function ScoreBreakdown({
  items,
  model,
  questions,
  hasSessionRecording,
  onPlayEvidence,
}: {
  items: ScoreItem[];
  model: string | null;
  questions: Question[];
  hasSessionRecording: boolean;
  /** target = id pertanyaan (rekaman jawaban) atau SESSION_TARGET. */
  onPlayEvidence: (target: string, start: number) => void;
}) {
  const isRubric = items.some((b) => b.supported !== undefined);
  const runs = items.find((b) => b.score_runs)?.score_runs?.length ?? 1;
  const questionNo = (qid: string | null) => {
    const idx = questions.findIndex((q) => q.id === qid);
    return idx >= 0 ? `P${idx + 1}` : null;
  };
  const version = items.find((b) => b.rubric_version)?.rubric_version;
  return (
    <div className="mt-3 space-y-2">
      <div className="grid gap-2 md:grid-cols-2">
        {items.map((b) => {
          const unsupported = isRubric && !b.supported;
          return (
            <div
              key={b.criterion_key}
              className="rounded-lg p-3 shadow-sm"
              style={{
                border: "1px solid var(--border)",
                backgroundColor: unsupported ? "var(--bg)" : "var(--bg-elevated)",
              }}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="text-sm font-medium text-[var(--text)]">
                  {b.label ?? b.criterion_key}
                  {b.weight !== undefined && (
                    <span className="ml-1.5 text-xs font-normal text-[var(--text-muted)]">
                      bobot {b.weight}
                    </span>
                  )}
                </p>
                <span className="flex items-center gap-2">
                  {b.stable === false && (
                    <span
                      className="pill p-yellow"
                      title={`Penilaian AI independen memberi hasil berbeda (${(b.score_runs ?? [])
                        .map((x) => x ?? "tanpa bukti")
                        .join(" vs ")}). Periksa jawaban kandidat secara manual.`}
                    >
                      Tidak stabil
                    </span>
                  )}
                  {unsupported ? (
                    <span className="pill p-yellow" title="Tidak ada kutipan jawaban kandidat yang mendukung skor ini">
                      Tanpa bukti — tidak dihitung
                    </span>
                  ) : b.score !== null ? (
                    <ScoreRing score={b.score} size={52} label={`Skor ${b.label ?? b.criterion_key}`} />
                  ) : (
                    <span className="text-sm font-semibold tabular-nums text-[var(--text)]">–</span>
                  )}
                </span>
              </div>
              {b.reasoning && (
                <>
                  <p className="mt-2 text-[11px] font-medium uppercase tracking-wide text-[var(--text-muted)]">
                    Umpan balik
                  </p>
                  <p className="mt-0.5 text-xs text-[var(--text)]">{b.reasoning}</p>
                </>
              )}
              {(b.evidence ?? []).length > 0 && (
                <ul className="mt-2 space-y-1">
                  {b.evidence!.map((q) => {
                    const ref = b.evidence_refs?.find((r) => r.quote === q);
                    const qno = ref ? questionNo(ref.question_id) : null;
                    return (
                      <li
                        key={q}
                        className="flex items-start justify-between gap-2 rounded-r-md py-1 pl-2.5 pr-2 text-xs text-[var(--text)]"
                        style={{ borderLeft: "3px solid var(--accent)", backgroundColor: "var(--accent-tint)" }}
                      >
                        <span>
                          “{q}”
                          {qno && <span className="ml-1.5 text-[11px] text-[var(--text-muted)]">{qno}</span>}
                        </span>
                        {ref &&
                          ref.start !== null &&
                          (ref.source === "session" ? hasSessionRecording : ref.question_id) && (
                          <button
                            type="button"
                            onClick={() =>
                              onPlayEvidence(
                                ref.source === "session" ? SESSION_TARGET : ref.question_id!,
                                ref.start!
                              )
                            }
                            className="shrink-0 font-medium tabular-nums underline hover:opacity-80"
                            style={{ color: "var(--accent)" }}
                            aria-label={`Dengarkan kutipan di ${qno ?? "jawaban"} detik ${fmtSec(ref.start)}`}
                          >
                            ▶ {fmtSec(ref.start)}
                          </button>
                        )}
                      </li>
                    );
                  })}
                </ul>
              )}
              {(b.dropped_quotes ?? 0) > 0 && (
                <p className="mt-1.5 text-[11px] text-[var(--text-muted)]">
                  {b.dropped_quotes} kutipan dari AI dibuang karena tidak ditemukan di jawaban kandidat.
                </p>
              )}
            </div>
          );
        })}
      </div>
      <p className="text-[11px] text-[var(--text-muted)]">
        {isRubric
          ? "Skor total = rata-rata berbobot kriteria yang didukung kutipan jawaban kandidat. "
          : "Hasil penilaian format lama (tanpa kutipan bukti). "}
        {runs > 1 && <>Skor = rata-rata {runs} penilaian independen. </>}
        {model && <>Dinilai oleh {model}</>}
        {version && <> · rubrik {version}</>}
      </p>
    </div>
  );
}

const STATUS_PILL: Record<string, string> = {
  diundang: "p-gray",
  berlangsung: "p-blue",
  terkirim: "p-yellow",
  dinilai: "p-green",
  kedaluwarsa: "p-red",
};

const STATUS_LABEL: Record<string, string> = {
  diundang: "Diundang",
  berlangsung: "Berlangsung",
  terkirim: "Terkirim",
  dinilai: "Dinilai",
  kedaluwarsa: "Kedaluwarsa",
};

const REVIEW_LABEL: Record<string, string> = {
  menunggu_review: "Menunggu review",
  disetujui: "Disetujui",
  disesuaikan: "Disesuaikan",
  ditolak: "Ditolak",
};

/** Tautan sesi kandidat dari origin app yang sedang dipakai petugas. */
export function interviewLink(token: string, origin: string = window.location.origin): string {
  return `${origin}/ai-interview/session/${token}`;
}

async function copyInterviewLink(token: string) {
  const link = interviewLink(token);
  try {
    await navigator.clipboard.writeText(link);
    toast.success("Tautan interview disalin. Kirim ke kandidat lewat kanal resmi.");
  } catch {
    toast.message("Salin tautan ini secara manual:", { description: link, duration: 20000 });
  }
}

const REVIEW_PILL: Record<string, string> = {
  menunggu_review: "p-yellow",
  disetujui: "p-green",
  disesuaikan: "p-blue",
  ditolak: "p-red",
};

/** Fase 4: pedoman percakapan agen suara. Aturan bawaan ditampilkan
 * read-only (sumber: backend) supaya staf tahu apa yang sudah dijaga sistem
 * dan tidak menulis ulang aturan yang sama. */
function GuidelinesEditor({
  value,
  onChange,
}: {
  value: Guideline[];
  onChange: (next: Guideline[]) => void;
}) {
  const { data: builtin } = useQuery({
    queryKey: ["ai-interview-builtin-guidelines"],
    queryFn: () => api.get<BuiltinGuideline[]>("/ai-interview/guidelines/builtin"),
    staleTime: Infinity,
  });
  const update = (idx: number, patch: Partial<Guideline>) =>
    onChange(value.map((g, i) => (i === idx ? { ...g, ...patch } : g)));

  return (
    <div className="space-y-2">
      <div>
        <p className="text-xs font-medium text-[var(--text-muted)]">Pedoman percakapan</p>
        <p className="text-[11px] text-[var(--text-muted)]">
          Jawaban baku saat kandidat menanyakan hal tertentu. Diucapkan AI hampir persis, jadi
          tulis kalimat yang sudah disetujui tim.
        </p>
      </div>
      {value.map((g, idx) => (
        <div key={idx} className="flex flex-wrap items-start gap-2 sm:flex-nowrap">
          <input
            value={g.condition}
            onChange={(e) => update(idx, { condition: e.target.value })}
            placeholder="Jika kandidat… (mis. bertanya soal shift kerja)"
            aria-label={`Kondisi pedoman ${idx + 1}`}
            maxLength={300}
            className="input w-full py-1 text-xs sm:w-2/5"
          />
          <input
            value={g.response}
            onChange={(e) => update(idx, { response: e.target.value })}
            placeholder="Jawab: (mis. Shift kerja 3x8 jam, jadwal diatur supervisor.)"
            aria-label={`Jawaban pedoman ${idx + 1}`}
            maxLength={600}
            className="input min-w-0 flex-1 py-1 text-xs"
          />
          <button
            type="button"
            onClick={() => onChange(value.filter((_, i) => i !== idx))}
            className="text-xs text-red-600 dark:text-red-400"
          >
            Hapus
          </button>
        </div>
      ))}
      <button
        type="button"
        onClick={() => onChange([...value, { condition: "", response: "" }])}
        className="btn-secondary py-1 text-xs"
        disabled={value.length >= 20}
      >
        + Tambah Pedoman
      </button>
      {builtin && builtin.length > 0 && (
        <details className="rounded-md border p-2" style={{ borderColor: "var(--border)" }}>
          <summary className="cursor-pointer text-xs text-[var(--accent)]">
            Aturan bawaan sistem ({builtin.length}) — selalu berlaku
          </summary>
          <ul className="mt-2 space-y-1.5">
            {builtin.map((g) => (
              <li key={g.key ?? g.condition} className="text-[11px] text-[var(--text-muted)]">
                <span
                  className={`pill mr-1.5 ${g.locked ? "p-red" : "p-gray"}`}
                  title={
                    g.locked
                      ? "Tidak bisa dikalahkan pedoman template"
                      : "Pedoman template untuk topik yang sama menggantikan jawaban ini"
                  }
                >
                  {g.locked ? "terkunci" : "default"}
                </span>
                <b className="text-[var(--text)]">Jika</b> {g.condition.toLowerCase()} →{" "}
                {g.response}
              </li>
            ))}
          </ul>
        </details>
      )}
    </div>
  );
}

/** ID pertanyaan unik: angka terbesar + 1. Dulu `q{jumlah+1}` -- hapus q1
 * lalu tambah pertanyaan menghasilkan dua "q2" (jawaban kandidat dipetakan
 * lewat ID). */
function nextQuestionId(qs: Question[]): string {
  const max = qs.reduce((m, q) => {
    const n = Number(/^q(\d+)$/.exec(q.id)?.[1] ?? 0);
    return Math.max(m, n);
  }, 0);
  return `q${max + 1}`;
}

/** Form buat & edit template. `locked` = template sudah dipakai kandidat:
 * pertanyaan, kriteria & mode dikunci backend (409) supaya hasil lama tetap
 * bisa dibandingkan; yang masih boleh: judul, tujuan, pedoman percakapan,
 * dan pengaturan pertanyaan susulan. */
function TemplateForm({
  initial,
  usedCount,
  jobOrders,
  defaultJobOrderId,
  pending,
  error,
  onSubmit,
  onCancel,
  onDuplicate,
}: {
  initial: Template | null;
  usedCount: number;
  jobOrders: JobOrderLite[];
  /** Dari tautan "Mode AI" di halaman Job Order -- template baru langsung terkait. */
  defaultJobOrderId: string | null;
  pending: boolean;
  error: Error | null;
  onSubmit: (body: Record<string, unknown>) => void;
  onCancel: () => void;
  onDuplicate?: () => void;
}) {
  const locked = usedCount > 0;
  const [title, setTitle] = useState(initial?.title ?? "");
  const [objective, setObjective] = useState(initial?.objective ?? "");
  const [candidateInfo, setCandidateInfo] = useState(initial?.candidate_info ?? "");
  // Job order terkait = syarat integrasi pipeline di review (Fase 5).
  const [jobOrderId, setJobOrderId] = useState(
    initial ? (initial.job_order_id ?? "") : (defaultJobOrderId ?? "")
  );
  const [mode, setMode] = useState(initial?.mode ?? "async_text");
  const [questions, setQuestions] = useState<Question[]>(initial?.questions ?? []);
  const [criteria, setCriteria] = useState<Criterion[]>(initial?.criteria ?? []);
  const [guidelines, setGuidelines] = useState<Guideline[]>(initial?.guidelines ?? []);
  const isVoice = mode === "realtime_voice";

  function handleSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    onSubmit({
      title,
      objective: objective || null,
      candidate_info: candidateInfo.trim() || null,
      job_order_id: jobOrderId || null,
      mode,
      // Template terkunci: kirim pertanyaan apa adanya (urutan & isi tidak
      // boleh berubah); selain itu rapikan urutan sesuai tampilan.
      questions: locked
        ? questions
        : questions.filter((q) => q.prompt.trim()).map((q, i) => ({ ...q, order: i + 1 })),
      criteria: locked ? criteria : criteria.filter((c) => c.key.trim() && c.label.trim()),
      // Pedoman hanya dipakai agen suara real-time.
      guidelines: isVoice ? guidelines.filter((g) => g.condition.trim() && g.response.trim()) : [],
    });
  }

  const updateQuestion = (idx: number, patch: Partial<Question>) =>
    setQuestions((qs) => qs.map((item, i) => (i === idx ? { ...item, ...patch } : item)));
  const updateCriterion = (idx: number, patch: Partial<Criterion>) =>
    setCriteria((cs) => cs.map((item, i) => (i === idx ? { ...item, ...patch } : item)));

  return (
    <form onSubmit={handleSubmit} className="card space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="font-semibold text-[var(--text)]">
          {initial ? `Edit template: ${initial.title}` : "Template baru"}
        </h3>
        <button type="button" onClick={onCancel} className="btn-secondary py-1 text-xs">
          Batal
        </button>
      </div>
      {locked && (
        <div
          className="rounded-lg p-3 text-xs text-[var(--text-muted)]"
          style={{ backgroundColor: "var(--accent-tint)" }}
        >
          <p>
            Template ini sudah dipakai <b className="text-[var(--text)]">{usedCount} kandidat</b>.
            Pertanyaan, kriteria, mode, dan job order dikunci supaya hasil yang sudah ada tetap bisa
            dibandingkan. Judul, tujuan, pedoman percakapan, dan pengaturan pertanyaan susulan
            masih bisa diubah.
          </p>
          {onDuplicate && (
            <button
              type="button"
              onClick={onDuplicate}
              className="mt-1.5 font-medium underline hover:opacity-80"
              style={{ color: "var(--accent)" }}
            >
              Duplikat untuk mengubah pertanyaan atau kriteria
            </button>
          )}
        </div>
      )}
      <input
        value={title}
        onChange={(e) => setTitle(e.target.value)}
        required
        placeholder="Judul interview *"
        aria-label="Judul interview"
        className="input w-full"
      />
      <textarea
        value={objective}
        onChange={(e) => setObjective(e.target.value)}
        placeholder="Tujuan penilaian (opsional)"
        aria-label="Tujuan penilaian"
        className="input w-full"
        rows={2}
      />
      <div>
        <label htmlFor="job_order" className="text-xs font-medium text-[var(--text-muted)]">
          Job order (opsional)
        </label>
        <select
          id="job_order"
          value={jobOrderId}
          onChange={(e) => setJobOrderId(e.target.value)}
          disabled={locked}
          className="input mt-1 w-full"
        >
          <option value="">Tanpa job order</option>
          {jobOrders.map((jo) => (
            <option key={jo.id} value={jo.id}>
              {jo.title}
            </option>
          ))}
        </select>
        <p className="mt-1 text-[11px] text-[var(--text-muted)]">
          Dengan job order, reviewer bisa langsung meloloskan atau menggagalkan kandidat di
          pipeline job order itu dari halaman review.
        </p>
      </div>
      <div>
        <label htmlFor="mode" className="text-xs font-medium text-[var(--text-muted)]">
          Mode Interview
        </label>
        <select
          id="mode"
          value={mode}
          onChange={(e) => setMode(e.target.value)}
          disabled={locked}
          className="input mt-1 w-full"
        >
          <option value="async_text">Teks — kandidat ketik jawaban</option>
          <option value="async_recording">
            Rekaman jawaban — kandidat merekam jawaban suara per pertanyaan (butuh STT_BASE_URL)
          </option>
          <option value="realtime_voice">
            Suara real-time — kandidat ngobrol langsung dengan AI (butuh infra LIVEKIT_*
            dikonfigurasi, lihat .env.example)
          </option>
        </select>
      </div>

      <div className="space-y-1">
        <p className="text-xs font-medium text-[var(--text-muted)]">Pertanyaan</p>
        {questions.map((q, idx) => (
          <div key={q.id} className="space-y-1">
            <div className="flex items-center gap-2">
              <input
                value={q.prompt}
                onChange={(e) => updateQuestion(idx, { prompt: e.target.value })}
                placeholder={`Pertanyaan ${idx + 1}`}
                aria-label={`Pertanyaan ${idx + 1}`}
                disabled={locked}
                className="input flex-1 py-1 text-xs"
              />
              <input
                value={q.criterion_keys.join(",")}
                onChange={(e) =>
                  updateQuestion(idx, {
                    criterion_keys: e.target.value
                      .split(",")
                      .map((s) => s.trim())
                      .filter(Boolean),
                  })
                }
                placeholder="kriteria (pisah koma)"
                aria-label={`Kriteria pertanyaan ${idx + 1}`}
                disabled={locked}
                className="input w-40 py-1 text-xs"
              />
              {!locked && (
                <button
                  type="button"
                  onClick={() => setQuestions((qs) => qs.filter((_, i) => i !== idx))}
                  className="text-xs text-red-600 dark:text-red-400"
                >
                  Hapus
                </button>
              )}
            </div>
            {isVoice && (
              <div className="flex flex-wrap items-center gap-2 pl-3 text-[11px] text-[var(--text-muted)]">
                <label htmlFor={`fu-max-${q.id}`}>Pertanyaan susulan maks.</label>
                <select
                  id={`fu-max-${q.id}`}
                  value={q.follow_up_max ?? 1}
                  onChange={(e) => updateQuestion(idx, { follow_up_max: Number(e.target.value) })}
                  className="input w-16 py-0.5 text-xs"
                >
                  {[0, 1, 2, 3].map((n) => (
                    <option key={n} value={n}>
                      {n}
                    </option>
                  ))}
                </select>
                <input
                  value={q.follow_up_focus ?? ""}
                  onChange={(e) => updateQuestion(idx, { follow_up_focus: e.target.value || null })}
                  placeholder="yang digali (mis. hasil terukur, peran pribadi)"
                  aria-label={`Fokus pertanyaan susulan ${idx + 1}`}
                  maxLength={300}
                  disabled={(q.follow_up_max ?? 1) === 0}
                  className="input min-w-0 flex-1 py-0.5 text-xs"
                />
              </div>
            )}
          </div>
        ))}
        {!locked && (
          <button
            type="button"
            onClick={() =>
              setQuestions((qs) => [
                ...qs,
                {
                  id: nextQuestionId(qs),
                  order: qs.length + 1,
                  type: "open_ended",
                  prompt: "",
                  options: null,
                  criterion_keys: [],
                  required: true,
                  follow_up_max: 1,
                  follow_up_focus: null,
                },
              ])
            }
            className="btn-secondary py-1 text-xs"
          >
            + Tambah Pertanyaan
          </button>
        )}
      </div>

      <div className="space-y-1">
        <p className="text-xs font-medium text-[var(--text-muted)]">
          Kriteria Penilaian (kunci harus cocok dengan yang dipakai di pertanyaan di atas)
        </p>
        {criteria.map((c, idx) => (
          <div key={idx} className="flex items-center gap-2">
            <input
              value={c.key}
              onChange={(e) => updateCriterion(idx, { key: e.target.value })}
              placeholder="kunci (mis. komunikasi)"
              aria-label={`Kunci kriteria ${idx + 1}`}
              disabled={locked}
              className="input w-32 py-1 text-xs"
            />
            <input
              value={c.label}
              onChange={(e) => updateCriterion(idx, { label: e.target.value })}
              placeholder="Label"
              aria-label={`Label kriteria ${idx + 1}`}
              disabled={locked}
              className="input flex-1 py-1 text-xs"
            />
            <input
              type="number"
              step="0.1"
              value={c.weight}
              onChange={(e) => updateCriterion(idx, { weight: Number(e.target.value) })}
              aria-label={`Bobot kriteria ${idx + 1}`}
              disabled={locked}
              className="input w-20 py-1 text-xs"
            />
            {!locked && (
              <button
                type="button"
                onClick={() => setCriteria((cs) => cs.filter((_, i) => i !== idx))}
                className="text-xs text-red-600 dark:text-red-400"
              >
                Hapus
              </button>
            )}
          </div>
        ))}
        {!locked && (
          <button
            type="button"
            onClick={() => setCriteria((cs) => [...cs, { key: "", label: "", weight: 1 }])}
            className="btn-secondary py-1 text-xs"
          >
            + Tambah Kriteria
          </button>
        )}
      </div>

      {isVoice && (
        <div>
          <label htmlFor="candidate_info" className="text-xs font-medium text-[var(--text)]">
            Info posisi untuk sesi tanya-jawab kandidat
          </label>
          <p className="text-[11px] text-[var(--text-muted)]">
            Di akhir interview kandidat boleh bertanya. Pewawancara AI hanya menjawab dari info ini
            (mis. lokasi, sistem kerja, kisaran gaji, tahapan seleksi); di luar itu ia menyampaikan
            bahwa tim rekrutmen akan menjawab. Kosongkan bila tidak ada info yang boleh dibagikan.
          </p>
          <textarea
            id="candidate_info"
            value={candidateInfo}
            onChange={(e) => setCandidateInfo(e.target.value)}
            maxLength={4000}
            rows={3}
            placeholder="Contoh: Penempatan di kantor Jakarta Selatan, hybrid 3 hari WFO. Kisaran gaji Rp6–8 juta. Tahap berikutnya: interview dengan user."
            className="input mt-1 w-full"
          />
        </div>
      )}
      {isVoice && <GuidelinesEditor value={guidelines} onChange={setGuidelines} />}

      {error && <p className="text-sm text-red-600 dark:text-red-400">{error.message}</p>}
      <button type="submit" disabled={pending} className="btn w-full">
        {initial ? "Simpan Perubahan" : "Simpan Template (draft)"}
      </button>
    </form>
  );
}

export default function AIInterview() {
  const qc = useQueryClient();
  // Fase 21 item 3 — deep-link dari tombol "Jadwalkan Interview" terunifikasi
  // di JobOrderDetail.tsx (mode AI): kandidat sudah terpilih begitu halaman
  // ini dibuka, recruiter tinggal pilih template.
  const [searchParams] = useSearchParams();
  // null = form tertutup; { template: null } = buat baru; selain itu = edit.
  const [formState, setFormState] = useState<{ template: Template | null } | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [candidateIds, setCandidateIds] = useState<string[]>(() => {
    const preselected = searchParams.get("candidate_id");
    return preselected ? [preselected] : [];
  });
  const [reviewingId, setReviewingId] = useState<string | null>(null);
  // Klik kutipan bukti -> putar rekaman jawaban terkait di detik kutipan.
  const [evidenceSeek, setEvidenceSeek] = useState<
    ({ responseId: string; questionId: string } & SeekRequest) | null
  >(null);

  const { data: templates } = useQuery({
    queryKey: ["ai-interview-templates"],
    queryFn: () => api.get<Template[]>("/ai-interview/templates"),
  });
  const { data: candidates } = useQuery({
    queryKey: ["candidates-lite"],
    queryFn: () => api.get<Candidate[]>("/recruitment/candidates"),
  });
  const { data: jobOrders } = useQuery({
    queryKey: ["job-orders-lite"],
    queryFn: () => api.get<JobOrderLite[]>("/recruitment/job-orders"),
  });
  const jobOrderTitle = (id: string | null) =>
    id ? (jobOrders?.find((jo) => jo.id === id)?.title ?? null) : null;
  // Dari tombol "Mode AI" di halaman Job Order: pilih otomatis template aktif
  // untuk job order itu (sekali), dan jadikan default template baru.
  const linkedJobOrderId = searchParams.get("job_order_id");
  const [autoSelected, setAutoSelected] = useState(false);
  useEffect(() => {
    if (autoSelected || !linkedJobOrderId || !templates) return;
    const match = templates.find(
      (t) => t.job_order_id === linkedJobOrderId && t.status === "aktif"
    );
    if (match) setSelectedId(match.id);
    setAutoSelected(true);
  }, [autoSelected, linkedJobOrderId, templates]);
  const selected = templates?.find((t) => t.id === selectedId) ?? null;
  const allTemplates = templates ?? [];
  const aktifCount = allTemplates.filter((t) => t.status === "aktif").length;
  const draftCount = allTemplates.filter((t) => t.status === "draft").length;
  const arsipCount = allTemplates.filter((t) => t.status === "arsip").length;
  // Fase 0 roadmap: masa retensi data interview (UU PDP), per tenant.
  const { data: interviewSettings } = useQuery({
    queryKey: ["ai-interview-settings"],
    queryFn: () => api.get<AiInterviewSettings>("/ai-interview/settings"),
  });
  const [editingRetention, setEditingRetention] = useState(false);
  const saveRetention = useMutation({
    meta: { errorHandled: true },
    mutationFn: (retention_days: number) =>
      api.put<AiInterviewSettings>("/ai-interview/settings", { retention_days }),
    onSuccess: () => {
      setEditingRetention(false);
      qc.invalidateQueries({ queryKey: ["ai-interview-settings"] });
    },
  });
  const { data: responses } = useQuery({
    queryKey: ["ai-interview-responses", selectedId],
    queryFn: () => api.get<InterviewResponse[]>(`/ai-interview/responses?template_id=${selectedId}`),
    enabled: Boolean(selectedId),
  });
  const { data: calibration } = useQuery({
    queryKey: ["ai-interview-calibration", selectedId],
    queryFn: () => api.get<Calibration>(`/ai-interview/templates/${selectedId}/calibration`),
    enabled: Boolean(selectedId),
  });
  const candidateName = (id: string) => candidates?.find((c) => c.id === id)?.full_name ?? id;

  const invalidateTemplates = () => qc.invalidateQueries({ queryKey: ["ai-interview-templates"] });
  const invalidateResponses = () => {
    qc.invalidateQueries({ queryKey: ["ai-interview-responses", selectedId] });
    qc.invalidateQueries({ queryKey: ["ai-interview-calibration", selectedId] });
  };

  const createTemplate = useMutation({
    meta: { errorHandled: true },
    mutationFn: (body: Record<string, unknown>) =>
      api.post<Template>("/ai-interview/templates", body),
    onSuccess: (created) => {
      setFormState(null);
      setSelectedId(created.id);
      invalidateTemplates();
    },
  });

  const updateTemplate = useMutation({
    meta: { errorHandled: true },
    mutationFn: ({ id, body }: { id: string; body: Record<string, unknown> }) =>
      api.patch<Template>(`/ai-interview/templates/${id}`, body),
    onSuccess: () => {
      setFormState(null);
      invalidateTemplates();
    },
  });

  // Duplikat = cara mengubah pertanyaan/kriteria template yang sudah dipakai:
  // salinan draft langsung dibuka di form edit.
  const duplicateTemplate = useMutation({
    mutationFn: (id: string) => api.post<Template>(`/ai-interview/templates/${id}/duplicate`),
    onSuccess: (copy) => {
      updateTemplate.reset();
      setSelectedId(copy.id);
      setFormState({ template: copy });
      invalidateTemplates();
    },
  });

  const archiveTemplate = useMutation({
    mutationFn: (id: string) => api.patch(`/ai-interview/templates/${id}`, { status: "arsip" }),
    onSuccess: invalidateTemplates,
  });

  const activateTemplate = useMutation({
    mutationFn: (id: string) => api.patch(`/ai-interview/templates/${id}`, { status: "aktif" }),
    onSuccess: invalidateTemplates,
  });

  const inviteCandidates = useMutation({
    mutationFn: () =>
      api.post<{ invited: { email_sent: boolean }[]; skipped: { reason: string }[] }>(
        `/ai-interview/templates/${selectedId}/invite`,
        { candidate_ids: candidateIds, expires_in_hours: 72 }
      ),
    onSuccess: (res) => {
      setCandidateIds([]);
      invalidateResponses();
      const notEmailed = res.invited.filter((i) => !i.email_sent).length;
      if (notEmailed > 0) {
        toast.warning(
          `${notEmailed} undangan tidak terkirim lewat email (email belum diatur / kandidat tanpa email). ` +
            'Pakai "Salin tautan" di daftar Response Kandidat.',
          { duration: 10000 }
        );
      } else if (res.invited.length > 0) {
        toast.success(`${res.invited.length} kandidat diundang lewat email.`);
      }
      for (const s of res.skipped) toast.error(s.reason);
    },
  });

  const reviewResponse = useMutation({
    mutationFn: ({ id, body }: { id: string; body: Record<string, unknown> }) =>
      api.post(`/ai-interview/responses/${id}/review`, body),
    onSuccess: () => {
      setReviewingId(null);
      invalidateResponses();
    },
  });

  const scoreResponse = useMutation({
    mutationFn: (id: string) => api.post(`/ai-interview/responses/${id}/score`),
    onSuccess: invalidateResponses,
  });

  function handleReview(e: FormEvent<HTMLFormElement>, responseId: string) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    const reviewStatus = String(form.get("review_status"));
    const body: Record<string, unknown> = {
      review_status: reviewStatus,
      review_notes: form.get("review_notes") || null,
    };
    if (reviewStatus === "disesuaikan") {
      const overall = form.get("ai_score_overall");
      if (overall) body.ai_score_overall = Number(overall);
    }
    // Fase 5: keputusan pipeline terpisah & eksplisit (kosong = tidak diubah).
    const placementStatus = String(form.get("placement_status") ?? "");
    if (placementStatus) {
      body.placement_status = placementStatus;
      body.placement_note = form.get("placement_note") || null;
    }
    reviewResponse.mutate({ id: responseId, body });
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <PageHeader icon={MessagesSquare} title="AI Interview" />
        <button
          className="btn"
          onClick={() => {
            createTemplate.reset();
            setFormState(formState ? null : { template: null });
          }}
        >
          {formState ? "Tutup" : "+ Template Baru"}
        </button>
      </div>

      {/* KPI row -- pola yang sudah dipakai lintas modul lain, sebelumnya
          belum diterapkan di halaman ini (DES-013, audit desain 2026-09-15). */}
      <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
        <KpiCard label="Total Template" value={allTemplates.length} icon={MessagesSquare} iconTone="info" />
        <KpiCard label="Aktif" value={aktifCount} icon={CheckCircle2} iconTone="success" />
        <KpiCard label="Draft" value={draftCount} icon={FileEdit} iconTone="neutral" />
        <KpiCard label="Arsip" value={arsipCount} icon={Archive} iconTone="neutral" />
      </div>

      <div className="card flex flex-wrap items-start justify-between gap-3">
        <div className="flex min-w-0 items-start gap-2.5">
          <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0" style={{ color: "var(--accent)" }} />
          <div className="min-w-0">
            <p className="text-sm font-medium text-[var(--text)]">Privasi & kepatuhan data</p>
            <p className="text-xs text-[var(--text-muted)]">
              Kandidat wajib menyetujui pemrosesan data sebelum interview dan bisa menariknya kapan
              saja. Jawaban, transkrip, dan hasil AI dihapus otomatis{" "}
              <b className="text-[var(--text)]">{interviewSettings?.retention_days ?? 180} hari</b>{" "}
              setelah interview dikirim. AI hanya menilai isi jawaban, tidak menilai emosi, nada
              suara, aksen, wajah, atau cara bicara. Rekaman video kandidat hanya untuk ditinjau
              petugas.
            </p>
          </div>
        </div>
        {editingRetention ? (
          <form
            className="flex flex-wrap items-center gap-2"
            onSubmit={(e) => {
              e.preventDefault();
              const days = Number(new FormData(e.currentTarget).get("retention_days"));
              saveRetention.mutate(days);
            }}
          >
            <label htmlFor="retention_days" className="text-xs text-[var(--text-muted)]">
              Retensi (30–730 hari)
            </label>
            <input
              id="retention_days"
              name="retention_days"
              type="number"
              min={30}
              max={730}
              required
              defaultValue={interviewSettings?.retention_days ?? 180}
              className="input w-24 py-1 text-sm"
            />
            <button className="btn py-1 text-xs" disabled={saveRetention.isPending}>
              Simpan
            </button>
            <button
              type="button"
              className="btn-secondary py-1 text-xs"
              onClick={() => setEditingRetention(false)}
            >
              Batal
            </button>
            {saveRetention.error && (
              <p className="w-full text-xs text-red-600 dark:text-red-400">
                {(saveRetention.error as Error).message}
              </p>
            )}
          </form>
        ) : (
          <button
            type="button"
            className="btn-secondary py-1 text-xs"
            onClick={() => setEditingRetention(true)}
            title="Hanya role management yang dapat mengubah masa retensi"
          >
            Ubah retensi
          </button>
        )}
      </div>

      <AvatarImageCard settings={interviewSettings} />

      {linkedJobOrderId &&
        !formState &&
        templates &&
        !templates.some((t) => t.job_order_id === linkedJobOrderId && t.status === "aktif") && (
          <div className="card flex flex-wrap items-center justify-between gap-2 text-sm">
            <p className="text-[var(--text-muted)]">
              Belum ada template aktif untuk job order{" "}
              <b className="text-[var(--text)]">
                {jobOrderTitle(linkedJobOrderId) ?? "ini"}
              </b>
              . Buat dulu supaya hasil interview terhubung ke pipeline job order.
            </p>
            <button
              className="btn py-1 text-xs"
              onClick={() => {
                createTemplate.reset();
                setFormState({ template: null });
              }}
            >
              Buat template untuk job order ini
            </button>
          </div>
        )}

      {formState && (
        <TemplateForm
          key={formState.template?.id ?? "baru"}
          initial={formState.template}
          usedCount={formState.template?.response_count ?? 0}
          jobOrders={jobOrders ?? []}
          defaultJobOrderId={linkedJobOrderId}
          pending={createTemplate.isPending || updateTemplate.isPending}
          error={(formState.template ? updateTemplate.error : createTemplate.error) as Error | null}
          onCancel={() => setFormState(null)}
          onDuplicate={
            formState.template
              ? () => duplicateTemplate.mutate(formState.template!.id)
              : undefined
          }
          onSubmit={(body) =>
            formState.template
              ? updateTemplate.mutate({ id: formState.template.id, body })
              : createTemplate.mutate(body)
          }
        />
      )}

      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        <div className="card space-y-2 p-0 md:col-span-1">
          {(templates ?? []).map((t) => (
            <button
              key={t.id}
              onClick={() => setSelectedId(t.id === selectedId ? null : t.id)}
              className="flex w-full items-center justify-between border-b p-3 text-left transition-colors hover:bg-[var(--hover)]"
              style={{
                borderColor: "var(--border)",
                backgroundColor: selectedId === t.id ? "var(--accent-tint)" : undefined,
              }}
            >
              <div>
                <p className="text-sm font-medium text-[var(--text)]">{t.title}</p>
                <p className="text-xs text-[var(--text-muted)]">
                  {t.questions.length} pertanyaan
                  {jobOrderTitle(t.job_order_id) && <> · {jobOrderTitle(t.job_order_id)}</>}
                </p>
              </div>
              <span className={`pill ${t.status === "aktif" ? "p-green" : "p-gray"}`}>{t.status}</span>
            </button>
          ))}
          {templates?.length === 0 && (
            <p className="p-4 text-sm text-[var(--text-muted)]">Belum ada template.</p>
          )}
        </div>

        {selected && (
          <div className="space-y-4 md:col-span-2">
            <div className="card space-y-3">
              <div className="flex items-center justify-between">
                <div>
                  <h3 className="font-semibold text-[var(--text)]">{selected.title}</h3>
                  {selected.objective && (
                    <p className="text-sm text-[var(--text-muted)]">{selected.objective}</p>
                  )}
                </div>
                <div className="flex flex-wrap justify-end gap-2">
                  {selected.status === "draft" && (
                    <button
                      className="btn-secondary py-1 text-xs"
                      disabled={activateTemplate.isPending}
                      onClick={() => activateTemplate.mutate(selected.id)}
                    >
                      Aktifkan
                    </button>
                  )}
                  <button
                    className="btn-secondary py-1 text-xs"
                    onClick={() => {
                      updateTemplate.reset();
                      setFormState({ template: selected });
                    }}
                  >
                    Edit
                  </button>
                  <button
                    className="btn-secondary py-1 text-xs"
                    disabled={duplicateTemplate.isPending}
                    onClick={() => duplicateTemplate.mutate(selected.id)}
                  >
                    Duplikat
                  </button>
                  {selected.status !== "arsip" && (
                    <button
                      className="btn-secondary py-1 text-xs"
                      disabled={archiveTemplate.isPending}
                      onClick={() => archiveTemplate.mutate(selected.id)}
                      title="Template arsip tidak bisa dipakai mengundang kandidat baru"
                    >
                      Arsipkan
                    </button>
                  )}
                </div>
              </div>
              {selected.response_count > 0 && (
                <p className="text-xs text-[var(--text-muted)]">
                  Dipakai {selected.response_count} kandidat — pertanyaan & kriteria terkunci.
                </p>
              )}

              {selected.status === "aktif" && (
                <div className="space-y-2 rounded-lg border p-3" style={{ borderColor: "var(--border)" }}>
                  <p className="text-xs font-medium text-[var(--text-muted)]">Undang Kandidat</p>
                  <div className="max-h-40 space-y-1 overflow-y-auto">
                    {/* Kandidat yang datanya dihapus (UU PDP) tidak boleh diundang lagi. */}
                    {(candidates ?? [])
                      .filter((c) => c.full_name !== "(dihapus atas permintaan)")
                      .map((c) => (
                        <label key={c.id} className="flex items-center gap-2 text-sm text-[var(--text)]">
                          <input
                            type="checkbox"
                            checked={candidateIds.includes(c.id)}
                            onChange={(e) =>
                              setCandidateIds((ids) =>
                                e.target.checked ? [...ids, c.id] : ids.filter((id) => id !== c.id)
                              )
                            }
                          />
                          {c.full_name} {c.email ? `(${c.email})` : "(tanpa email)"}
                          {c.is_blacklisted && <BlacklistBadge size="sm" />}
                        </label>
                      ))}
                  </div>
                  <button
                    className="btn"
                    disabled={candidateIds.length === 0 || inviteCandidates.isPending}
                    onClick={() => inviteCandidates.mutate()}
                  >
                    Undang {candidateIds.length || ""} Kandidat
                  </button>
                </div>
              )}

              {calibration && calibration.scored > 0 && (
                <div
                  className="rounded-lg border p-3 text-xs text-[var(--text-muted)]"
                  style={{ borderColor: "var(--border)" }}
                >
                  <p className="mb-1 font-medium text-[var(--text)]">Kalibrasi skor AI</p>
                  <p>
                    {calibration.reviewed} dari {calibration.scored} hasil sudah direview:{" "}
                    {calibration.approved} disetujui, {calibration.adjusted} disesuaikan
                    {calibration.mean_adjustment !== null && (
                      <> (rata-rata dikoreksi {calibration.mean_adjustment} poin)</>
                    )}
                    , {calibration.rejected} ditolak.
                    {calibration.unstable > 0 && (
                      <> {calibration.unstable} hasil punya kriteria dengan penilaian AI tidak stabil.</>
                    )}
                  </p>
                  {calibration.reviewed >= 5 &&
                    (calibration.adjusted + calibration.rejected) / calibration.reviewed > 0.4 && (
                      <p className="mt-1 text-amber-700 dark:text-amber-400">
                        Reviewer sering mengoreksi skor AI untuk template ini — pertimbangkan
                        memperjelas deskripsi kriteria.
                      </p>
                    )}
                </div>
              )}
            </div>

            <div className="card space-y-3 p-0">
              <h4 className="p-3 pb-0 font-medium text-[var(--text)]">Response Kandidat</h4>
              {(responses ?? []).map((r) => (
                <div key={r.id} className="border-t p-3" style={{ borderColor: "var(--border)" }}>
                  <div className="flex items-center justify-between">
                    <div>
                      <p className="text-sm font-medium text-[var(--text)]">
                        {candidateName(r.candidate_id)}
                      </p>
                      <div className="mt-1 flex gap-2">
                        <span className={`pill ${STATUS_PILL[r.status]}`}>{STATUS_LABEL[r.status] ?? r.status}</span>
                        {(r.status === "terkirim" || r.status === "dinilai") && (
                          <span className={`pill ${REVIEW_PILL[r.review_status]}`}>
                            {REVIEW_LABEL[r.review_status] ?? r.review_status}
                          </span>
                        )}
                        {r.ai_score_overall !== null ? (
                          <span
                            className="pill p-blue"
                            title={
                              r.ai_score_original !== null
                                ? `Skor AI ${r.ai_score_original}, disesuaikan reviewer`
                                : undefined
                            }
                          >
                            Skor {r.ai_score_overall}
                            {r.ai_score_original !== null && ` (AI ${r.ai_score_original})`}
                          </span>
                        ) : (
                          r.status === "dinilai" &&
                          !r.data_purged_at && (
                            <span
                              className="pill p-yellow"
                              title="Tidak ada kriteria yang didukung kutipan jawaban kandidat"
                            >
                              Bukti tidak cukup
                            </span>
                          )
                        )}
                        {r.consent_withdrawn_at ? (
                          <span className="pill p-red">Persetujuan ditarik</span>
                        ) : r.consent_given_at ? (
                          <span className="pill p-green" title={`Versi ketentuan ${r.consent_version ?? "-"}`}>
                            Menyetujui data
                          </span>
                        ) : (
                          <span className="pill p-gray">Belum menyetujui</span>
                        )}
                        {r.placement_status && (
                          <span className="pill p-gray" title="Tahap kandidat di pipeline job order">
                            Pipeline: {PLACEMENT_LABEL[r.placement_status] ?? r.placement_status}
                          </span>
                        )}
                      </div>
                    </div>
                    <div className="flex gap-2">
                      {r.invite_token && (
                        <button
                          type="button"
                          className="btn-secondary py-1 text-xs"
                          title={interviewLink(r.invite_token)}
                          onClick={() => void copyInterviewLink(r.invite_token as string)}
                        >
                          Salin tautan
                        </button>
                      )}
                      {!r.data_purged_at && (r.status === "terkirim" || r.status === "dinilai") && (
                        <button
                          className="btn-secondary py-1 text-xs"
                          disabled={scoreResponse.isPending}
                          onClick={() => scoreResponse.mutate(r.id)}
                        >
                          {r.status === "dinilai" ? "Nilai Ulang" : "Nilai"}
                        </button>
                      )}
                      {!r.data_purged_at && (r.status === "terkirim" || r.status === "dinilai") && (
                        <button
                          className="btn-secondary py-1 text-xs"
                          onClick={() => setReviewingId(reviewingId === r.id ? null : r.id)}
                        >
                          Review
                        </button>
                      )}
                    </div>
                  </div>

                  {r.data_purged_at && (
                    <p className="mt-2 text-xs text-[var(--text-muted)]">
                      {r.purge_reason === "penarikan_persetujuan"
                        ? "Kandidat menarik persetujuan"
                        : r.purge_reason === "penghapusan_subjek"
                          ? "Data kandidat dihapus atas permintaannya"
                          : "Masa retensi berakhir"}{" "}
                      — jawaban, transkrip, dan hasil AI dihapus pada{" "}
                      {formatDate(r.data_purged_at)}.
                    </p>
                  )}
                  {!r.data_purged_at && <AudioFlagsNotice flags={r.audio_flags} />}
                  {!r.data_purged_at && (
                    <ReportSummary
                      overall={r.ai_score_overall}
                      original={r.ai_score_original}
                      narrative={r.ai_narrative}
                    />
                  )}
                  {r.has_recording && !r.data_purged_at && (
                    <RecordingPlayer
                      responseId={r.id}
                      seek={
                        evidenceSeek?.responseId === r.id &&
                        evidenceSeek.questionId === SESSION_TARGET
                          ? evidenceSeek
                          : null
                      }
                    />
                  )}
                  {r.has_video && !r.data_purged_at && <CandidateVideoPlayer responseId={r.id} />}
                  {r.transcript_text && (
                    <DialogueTranscript
                      raw={r.transcript_text}
                      clean={r.transcript_clean}
                      offsets={r.transcript_offsets ?? []}
                      onSeek={
                        r.has_recording
                          ? (at) =>
                              setEvidenceSeek({
                                responseId: r.id,
                                questionId: SESSION_TARGET,
                                at: Math.max(0, at - 0.5),
                                nonce: Date.now(),
                              })
                          : undefined
                      }
                    />
                  )}
                  {r.answers.length > 0 && (
                    <details
                      className="mt-1"
                      open={
                        evidenceSeek?.responseId === r.id &&
                        evidenceSeek.questionId !== SESSION_TARGET
                          ? true
                          : undefined
                      }
                    >
                      <summary className="cursor-pointer text-xs text-[var(--accent)]">
                        Lihat jawaban kandidat
                      </summary>
                      <dl className="mt-2 space-y-2">
                        {r.answers.map((a) => (
                          <div key={a.question_id}>
                            <dt className="text-xs font-medium text-[var(--text)]">
                              {selected?.questions.find((q) => q.id === a.question_id)?.prompt ??
                                a.question_id}
                            </dt>
                            <dd className="mt-0.5 whitespace-pre-line text-xs text-[var(--text-muted)]">
                              {a.answer_text}
                            </dd>
                            {a.audio_object_key && !r.data_purged_at && (
                              <dd>
                                <RecordingPlayer
                                  responseId={r.id}
                                  urlPath={`/ai-interview/responses/${r.id}/answers/${a.question_id}/audio-url`}
                                  title="Rekaman jawaban (transkrip di atas = dasar penilaian)"
                                  seek={
                                    evidenceSeek?.responseId === r.id &&
                                    evidenceSeek.questionId === a.question_id
                                      ? evidenceSeek
                                      : null
                                  }
                                />
                              </dd>
                            )}
                          </div>
                        ))}
                      </dl>
                    </details>
                  )}
                  {r.ai_score_breakdown.length > 0 && (
                    <ScoreBreakdown
                      items={r.ai_score_breakdown}
                      model={r.ai_model}
                      questions={selected.questions}
                      hasSessionRecording={r.has_recording && !r.data_purged_at}
                      onPlayEvidence={(target, start) =>
                        setEvidenceSeek({
                          responseId: r.id,
                          questionId: target,
                          // Titik nol rekaman sesi bisa meleset < 1 dtk: mulai sedikit lebih awal.
                          at: target === SESSION_TARGET ? Math.max(0, start - 0.5) : start,
                          nonce: Date.now(),
                        })
                      }
                    />
                  )}

                  {reviewingId === r.id && (
                    <form
                      onSubmit={(e) => handleReview(e, r.id)}
                      className="mt-2 space-y-2 rounded-lg border p-2"
                      style={{ borderColor: "var(--border)" }}
                    >
                      <select name="review_status" className="input w-full py-1 text-xs" required>
                        <option value="disetujui">Setujui</option>
                        <option value="disesuaikan">Sesuaikan (override skor)</option>
                        <option value="ditolak">Tolak</option>
                      </select>
                      <input
                        name="ai_score_overall"
                        type="number"
                        min={0}
                        max={100}
                        placeholder="Skor override (kalau disesuaikan)"
                        className="input w-full py-1 text-xs"
                      />
                      <textarea
                        name="review_notes"
                        placeholder="Catatan review"
                        className="input w-full py-1 text-xs"
                        rows={2}
                      />
                      {r.placement_id ? (
                        <fieldset className="space-y-1">
                          <label
                            htmlFor={`placement-${r.id}`}
                            className="text-[11px] text-[var(--text-muted)]"
                          >
                            Keputusan pipeline (tahap sekarang:{" "}
                            {PLACEMENT_LABEL[r.placement_status ?? ""] ?? r.placement_status})
                          </label>
                          <select
                            id={`placement-${r.id}`}
                            name="placement_status"
                            defaultValue=""
                            className="input w-full py-1 text-xs"
                          >
                            <option value="">Tidak mengubah pipeline</option>
                            <option value="disubmit">Lanjut — submit ke klien</option>
                            <option value="interview_klien">Lanjut — interview klien</option>
                            <option value="gagal">Tidak lolos</option>
                          </select>
                          <input
                            name="placement_note"
                            maxLength={1000}
                            placeholder="Alasan (dicatat di pipeline bila tidak lolos)"
                            className="input w-full py-1 text-xs"
                          />
                        </fieldset>
                      ) : (
                        <p className="text-[11px] text-[var(--text-muted)]">
                          Kandidat belum ada di pipeline job order template ini — keputusan
                          lanjut/gagal dilakukan di Recruitment.
                        </p>
                      )}
                      <button type="submit" disabled={reviewResponse.isPending} className="btn py-1 text-xs">
                        Simpan Review
                      </button>
                    </form>
                  )}
                </div>
              ))}
              {responses?.length === 0 && (
                <p className="p-3 text-sm text-[var(--text-muted)]">Belum ada kandidat diundang.</p>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
