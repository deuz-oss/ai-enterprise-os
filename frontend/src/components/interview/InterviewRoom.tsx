import { useEffect, useRef, useState } from "react";
import {
  Bot,
  Captions,
  Mic,
  MicOff,
  PhoneOff,
  Video,
  VideoOff,
} from "lucide-react";
import {
  AGENT_STATE_LABEL,
  type AgentState,
  formatElapsed,
  groupTurns,
  initials,
  type TranscriptSegment,
  type TranscriptTurn,
} from "../../lib/liveTranscript";

/** Ruang AI Interview bergaya video call: tile pewawancara AI & tile
 * kandidat berdampingan, bilah bawah (jam · judul posisi · kontrol), dan
 * panel "Transkrip langsung" berisi gelembung percakapan kedua pihak.
 * Komponen presentasi murni -- koneksi LiveKit, mikrofon, kamera, dan
 * rekaman diurus pemanggil (AIInterviewVoiceCall). Selalu bertema gelap,
 * seperti aplikasi rapat pada umumnya, apa pun tema aplikasinya. */

export interface InterviewRoomProps {
  title: string;
  interviewerName: string;
  candidateName: string;
  /** Elemen <video> avatar diisi pemanggil lewat ref ini (track LiveKit). */
  avatarVideoRef: React.RefObject<HTMLVideoElement>;
  hasAvatarVideo: boolean;
  /** Stream kamera kandidat (null = kamera mati / ditolak). */
  cameraStream: MediaStream | null;
  cameraError: string | null;
  /** Rekaman video kandidat sedang berjalan (ditampilkan sebagai penanda REC). */
  recordingVideo: boolean;
  agentState: AgentState | null;
  candidateSpeaking: boolean;
  micEnabled: boolean;
  segments: TranscriptSegment[];
  /** Giliran kandidat terakhir yang bisa ditandai "Bukan suara saya". */
  disownableKey: string | null;
  disownError: boolean;
  startedAt: number;
  onToggleMic: () => void;
  onToggleCamera: () => void;
  onDisown: () => void;
  onEnd: () => void;
}

function useNow(intervalMs: number) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const id = window.setInterval(() => setNow(Date.now()), intervalMs);
    return () => window.clearInterval(id);
  }, [intervalMs]);
  return now;
}

function NameTag({ name, muted }: { name: string; muted?: boolean }) {
  return (
    <span className="absolute bottom-3 left-3 flex items-center gap-1.5 rounded-md bg-black/60 px-2 py-1 text-xs font-medium text-white">
      {muted && <MicOff className="h-3.5 w-3.5 text-red-400" aria-label="Mikrofon mati" />}
      {name}
    </span>
  );
}

function Tile({
  speaking,
  children,
  label,
}: {
  speaking: boolean;
  children: React.ReactNode;
  label: string;
}) {
  return (
    <div
      role="group"
      aria-label={label}
      className={`relative aspect-video w-full overflow-hidden rounded-2xl bg-neutral-800 ring-2 transition-shadow ${
        speaking ? "ring-emerald-400 shadow-[0_0_0_4px_rgba(52,211,153,0.25)]" : "ring-transparent"
      }`}
    >
      {children}
    </div>
  );
}

function Monogram({ text, speaking, icon }: { text: string; speaking: boolean; icon?: boolean }) {
  return (
    <div className="flex h-full w-full items-center justify-center bg-gradient-to-br from-neutral-700 to-neutral-900">
      <div
        className={`flex h-24 w-24 items-center justify-center rounded-full bg-[var(--accent)] text-3xl font-semibold text-[var(--accent-contrast)] sm:h-28 sm:w-28 ${
          speaking ? "animate-pulse" : ""
        }`}
      >
        {icon ? <Bot className="h-12 w-12" aria-hidden="true" /> : text}
      </div>
    </div>
  );
}

function CameraPreview({ stream }: { stream: MediaStream }) {
  const ref = useRef<HTMLVideoElement>(null);
  useEffect(() => {
    if (ref.current) ref.current.srcObject = stream;
  }, [stream]);
  return (
    <video
      ref={ref}
      autoPlay
      playsInline
      muted
      // Cermin seperti aplikasi rapat; rekaman tetap tidak dicerminkan.
      className="h-full w-full -scale-x-100 object-cover"
      aria-label="Pratinjau kamera Anda"
    />
  );
}

function Bubble({
  turn,
  interviewerName,
  disownable,
  disownError,
  onDisown,
}: {
  turn: TranscriptTurn;
  interviewerName: string;
  disownable: boolean;
  disownError: boolean;
  onDisown: () => void;
}) {
  const mine = turn.speaker === "candidate";
  return (
    <li className={`flex flex-col ${mine ? "items-end" : "items-start"}`}>
      <span className="mb-1 text-[11px] font-medium text-neutral-400">
        {mine ? "Anda" : interviewerName}
      </span>
      <p
        className={`max-w-[85%] rounded-2xl px-3 py-2 text-sm leading-relaxed ${
          mine
            ? "rounded-br-sm bg-[var(--accent)] text-[var(--accent-contrast)]"
            : "rounded-bl-sm bg-neutral-800 text-neutral-100"
        } ${turn.disowned ? "line-through opacity-60" : ""} ${turn.final ? "" : "opacity-80"}`}
      >
        {turn.text}
        {!turn.final && <span className="ml-1 animate-pulse">…</span>}
      </p>
      {turn.disowned && (
        <span className="mt-1 max-w-[85%] text-right text-[11px] text-neutral-400">
          Diabaikan — pewawancara akan meminta Anda menjawab ulang.
          {disownError && " (Catatan tidak terkirim sepenuhnya; tetap jawab ulang.)"}
        </span>
      )}
      {disownable && (
        <button
          type="button"
          onClick={onDisown}
          className="mt-1 text-[11px] font-medium text-neutral-300 underline hover:text-white"
        >
          Bukan suara saya
        </button>
      )}
    </li>
  );
}

function TranscriptPanel({
  segments,
  interviewerName,
  disownableKey,
  disownError,
  onDisown,
  onClose,
}: {
  segments: TranscriptSegment[];
  interviewerName: string;
  disownableKey: string | null;
  disownError: boolean;
  onDisown: () => void;
  onClose: () => void;
}) {
  const turns = groupTurns(segments);
  const endRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    endRef.current?.scrollIntoView?.({ block: "end" });
  }, [segments]);
  return (
    <aside
      aria-label="Transkrip langsung"
      className="flex h-full w-full flex-col rounded-2xl bg-neutral-900 text-neutral-100 lg:w-80"
    >
      <div className="flex items-center justify-between border-b border-neutral-800 px-4 py-3">
        <h2 className="text-sm font-semibold">Transkrip langsung</h2>
        <button
          type="button"
          onClick={onClose}
          className="rounded px-2 text-lg leading-none text-neutral-400 hover:text-white"
          aria-label="Tutup transkrip"
        >
          ×
        </button>
      </div>
      <ol className="flex-1 space-y-3 overflow-y-auto px-4 py-3" aria-live="polite">
        {turns.length === 0 && (
          <li className="text-sm text-neutral-400">Percakapan akan muncul di sini.</li>
        )}
        {turns.map((t) => (
          <Bubble
            key={t.key}
            turn={t}
            interviewerName={interviewerName}
            disownable={t.key === disownableKey}
            disownError={disownError}
            onDisown={onDisown}
          />
        ))}
        <div ref={endRef} />
      </ol>
    </aside>
  );
}

function ControlButton({
  onClick,
  label,
  active,
  danger,
  children,
}: {
  onClick: () => void;
  label: string;
  active?: boolean;
  danger?: boolean;
  children: React.ReactNode;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-label={label}
      title={label}
      aria-pressed={active}
      className={`flex h-11 w-11 items-center justify-center rounded-full transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-white ${
        danger
          ? "bg-red-600 text-white hover:bg-red-500"
          : active === false
            ? "bg-red-500/90 text-white hover:bg-red-500"
            : "bg-neutral-700 text-white hover:bg-neutral-600"
      }`}
    >
      {children}
    </button>
  );
}

export function InterviewRoom(props: InterviewRoomProps) {
  const {
    title,
    interviewerName,
    candidateName,
    avatarVideoRef,
    hasAvatarVideo,
    cameraStream,
    cameraError,
    recordingVideo,
    agentState,
    candidateSpeaking,
    micEnabled,
    segments,
    disownableKey,
    disownError,
    startedAt,
  } = props;
  const now = useNow(1000);
  // Di layar lebar transkrip terbuka sejak awal; di ponsel tertutup supaya
  // wajah pewawancara tidak tertutup.
  const [showTranscript, setShowTranscript] = useState(
    () => typeof window === "undefined" || window.matchMedia?.("(min-width: 1024px)").matches !== false
  );
  const [confirmEnd, setConfirmEnd] = useState(false);
  const aiSpeaking = agentState === "speaking";
  const clock = new Date(now).toLocaleTimeString("id-ID", { hour: "2-digit", minute: "2-digit" });

  return (
    <div
      className="fixed inset-0 z-50 flex flex-col bg-neutral-950 text-white"
      role="region"
      aria-label="Ruang interview"
    >
      <div className="flex min-h-0 flex-1 flex-col gap-3 p-3 sm:p-4 lg:flex-row">
        <div className="flex min-h-0 flex-1 flex-col justify-center gap-3">
          <div className="grid w-full grid-cols-1 gap-3 md:grid-cols-2">
            <Tile speaking={aiSpeaking} label={`Pewawancara: ${interviewerName}`}>
              {/* <video> selalu dirender supaya track avatar bisa ditempel
                  kapan pun datang; disembunyikan selama belum ada. */}
              <video
                ref={avatarVideoRef}
                autoPlay
                playsInline
                muted
                className={`h-full w-full object-cover ${hasAvatarVideo ? "" : "hidden"}`}
                aria-label="Video avatar pewawancara AI"
              />
              {!hasAvatarVideo && <Monogram text="" icon speaking={aiSpeaking} />}
              <NameTag name={`${interviewerName} · AI`} />
              {agentState && (
                <span className="absolute right-3 top-3 rounded-full bg-black/60 px-2.5 py-1 text-[11px] font-medium text-neutral-100">
                  {AGENT_STATE_LABEL[agentState]}
                </span>
              )}
            </Tile>
            <Tile speaking={candidateSpeaking && micEnabled} label={`Anda: ${candidateName}`}>
              {cameraStream ? (
                <CameraPreview stream={cameraStream} />
              ) : (
                <Monogram text={initials(candidateName)} speaking={false} />
              )}
              <NameTag name={candidateName} muted={!micEnabled} />
              {recordingVideo && (
                <span className="absolute right-3 top-3 flex items-center gap-1.5 rounded-full bg-black/60 px-2.5 py-1 text-[11px] font-medium">
                  <span className="h-2 w-2 animate-pulse rounded-full bg-red-500" aria-hidden="true" />
                  Direkam
                </span>
              )}
            </Tile>
          </div>
          <p className="text-center text-xs text-neutral-400">
            {interviewerName} adalah pewawancara AI, bukan orang sungguhan.
            {cameraError && <span className="block text-amber-300">{cameraError}</span>}
          </p>
        </div>
        {showTranscript && (
          <div className="h-[40vh] shrink-0 lg:h-auto">
            <TranscriptPanel
              segments={segments}
              interviewerName={interviewerName}
              disownableKey={disownableKey}
              disownError={disownError}
              onDisown={props.onDisown}
              onClose={() => setShowTranscript(false)}
            />
          </div>
        )}
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3 border-t border-neutral-800 px-4 py-3">
        <p className="min-w-0 truncate text-sm text-neutral-300">
          <span className="tabular-nums">{clock}</span>
          <span className="mx-2 text-neutral-600">|</span>
          <span className="font-medium text-white">{title}</span>
          <span className="ml-2 tabular-nums text-neutral-500">
            {formatElapsed((now - startedAt) / 1000)}
          </span>
        </p>
        {confirmEnd ? (
          <div className="flex items-center gap-2" role="alertdialog" aria-label="Akhiri interview?">
            <span className="text-sm">Akhiri interview sekarang?</span>
            <button
              type="button"
              onClick={props.onEnd}
              className="rounded-full bg-red-600 px-4 py-2 text-sm font-medium hover:bg-red-500"
            >
              Ya, akhiri
            </button>
            <button
              type="button"
              onClick={() => setConfirmEnd(false)}
              className="rounded-full bg-neutral-700 px-4 py-2 text-sm font-medium hover:bg-neutral-600"
            >
              Batal
            </button>
          </div>
        ) : (
          <div className="flex items-center gap-2">
            <ControlButton
              onClick={props.onToggleMic}
              label={micEnabled ? "Matikan mikrofon" : "Nyalakan mikrofon"}
              active={micEnabled}
            >
              {micEnabled ? <Mic className="h-5 w-5" /> : <MicOff className="h-5 w-5" />}
            </ControlButton>
            <ControlButton
              onClick={props.onToggleCamera}
              label={cameraStream ? "Matikan kamera" : "Nyalakan kamera"}
              active={Boolean(cameraStream)}
            >
              {cameraStream ? <Video className="h-5 w-5" /> : <VideoOff className="h-5 w-5" />}
            </ControlButton>
            <ControlButton
              onClick={() => setShowTranscript((v) => !v)}
              label={showTranscript ? "Sembunyikan transkrip" : "Tampilkan transkrip"}
            >
              <Captions className="h-5 w-5" />
            </ControlButton>
            <ControlButton onClick={() => setConfirmEnd(true)} label="Akhiri interview" danger>
              <PhoneOff className="h-5 w-5" />
            </ControlButton>
          </div>
        )}
      </div>
    </div>
  );
}
