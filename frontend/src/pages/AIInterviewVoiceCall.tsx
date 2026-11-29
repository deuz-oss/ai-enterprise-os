import { useEffect, useRef, useState } from "react";
import {
  type Participant,
  ParticipantKind,
  type RemoteTrack,
  Room,
  RoomEvent,
  Track,
} from "livekit-client";
import { api, API_URL } from "../api/client";
import { InterviewRoom } from "../components/interview/InterviewRoom";
import {
  type AgentState,
  lastCandidateTurn,
  markDisowned,
  parseAgentState,
  type TranscriptSegment,
  upsertSegment,
} from "../lib/liveTranscript";
import {
  ChunkUploader,
  InterviewVideoRecorder,
  pickRecorderMime,
  sendVideoChunk,
} from "../lib/interviewVideoRecorder";

/** Panggilan suara real-time AI Interview (Fase 2, self-hosted: LiveKit +
 * Whisper + LLM yang sama (core/llm.py) + facebook/mms-tts-ind). Backend
 * cuma mint kredensial + dispatch agent — audio benar-benar mengalir
 * langsung browser↔LiveKit↔agent lewat WebRTC, bukan lewat backend REST.
 *
 * Avatar video PoC (avatar-worker/): bila agen memakai avatar, wajah AI
 * datang dari peserta terpisah yang ditandai atribut resmi LiveKit
 * `lk.publish_on_behalf`. Tanpa avatar (voice-only / fallback) tampilan
 * tile pewawancara menampilkan ikon AI.
 *
 * Tampilan saat tersambung = ruang video call (components/interview/
 * InterviewRoom.tsx): tile pewawancara & kandidat, transkrip langsung kedua
 * pihak, bilah kontrol. Kamera kandidat TIDAK dikirim ke LiveKit/agen --
 * hanya tampil di layar kandidat dan, bila persetujuannya mencakup video
 * (`videoRecording`), direkam di browser lalu diunggah bertahap untuk
 * ditinjau petugas (lib/interviewVideoRecorder.ts). Tidak dinilai AI. */

// Batas tunggu unggahan potongan terakhir setelah panggilan ditutup.
const VIDEO_FLUSH_MS = 60_000;

const ATTRIBUTE_PUBLISH_ON_BEHALF = "lk.publish_on_behalf";

/* Suara latar (TV/orang lain) terbaca sebagai jawaban -- uji browser
 * 2026-10-29: semenit siaran di dekat mikrofon dinilai sebagai jawaban.
 * Tiga lapis: cek ruangan sebelum panggilan, teks "yang kami dengar" +
 * tombol "Bukan suara saya" selama & sesudah panggilan, dan penanda untuk
 * reviewer (backend audio_flags). */

// Transkrip yang dikirim agen LiveKit (room_io): giliran kandidat ditandai
// lk.transcribed_track_id = track mikrofon kandidat sendiri.
const TOPIC_TRANSCRIPTION = "lk.transcription";
const ATTR_TRANSCRIBED_TRACK = "lk.transcribed_track_id";
const ATTR_FINAL = "lk.transcription_final";
const ATTR_SEGMENT_ID = "lk.segment_id";
// Status agen LiveKit Agents: initializing | listening | thinking | speaking.
const ATTR_AGENT_STATE = "lk.agent.state";
// Harus sama dengan DISOWN_RPC_METHOD di agent/main.py.
const DISOWN_RPC = "aeos.disown_last_answer";

// Cek ruangan: kandidat diminta diam CHECK_SECONDS; bila suara di atas
// ROOM_VOICE_RMS terdengar lebih dari ROOM_MAX_VOICED detik, ada suara lain
// di sekitar. Ambang di bawah VOICE_RMS mode rekaman (0.02): siaran di uji
// 2026-10-29 berada di RMS ~0.006-0.045. Belum dikalibrasi dengan banyak
// ruangan sungguhan -- pengaman, bukan detektor pasti.
const CHECK_SECONDS = 5;
const ROOM_VOICE_RMS = 0.012;
const ROOM_MAX_VOICED = 1.0;

type RoomCheck = "ok" | "noisy" | "skipped";

/** Ukur suara di sekitar selama CHECK_SECONDS. Suara yang baru muncul di
 * tengah sesi tidak tertangkap di sini (itu tugas tombol "Bukan suara saya"). */
async function measureRoom(
  onLevel: (v: number) => void
): Promise<{ result: RoomCheck; voiced: number }> {
  if (!navigator.mediaDevices?.getUserMedia || typeof AudioContext === "undefined") {
    return { result: "skipped", voiced: 0 };
  }
  // Batasan audio sama dengan default livekit-client -> yang diukur mirip
  // dengan yang nanti sampai ke STT.
  const stream = await navigator.mediaDevices.getUserMedia({
    audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true },
  });
  const ctx = new AudioContext();
  try {
    const analyser = ctx.createAnalyser();
    analyser.fftSize = 1024;
    ctx.createMediaStreamSource(stream).connect(analyser);
    const buf = new Float32Array(analyser.fftSize);
    let voiced = 0;
    const start = performance.now();
    let last = start;
    await new Promise<void>((resolve) => {
      const tick = () => {
        analyser.getFloatTimeDomainData(buf);
        let sum = 0;
        for (const v of buf) sum += v * v;
        const rms = Math.sqrt(sum / buf.length);
        const now = performance.now();
        if (rms > ROOM_VOICE_RMS) voiced += (now - last) / 1000;
        last = now;
        onLevel(Math.min(1, rms * 8));
        if (now - start >= CHECK_SECONDS * 1000) resolve();
        else requestAnimationFrame(tick);
      };
      requestAnimationFrame(tick);
    });
    return {
      result: voiced > ROOM_MAX_VOICED ? "noisy" : "ok",
      voiced: Math.round(voiced * 10) / 10,
    };
  } finally {
    stream.getTracks().forEach((t) => t.stop());
    void ctx.close();
  }
}

/** "Bukan suara saya": catat ke backend (sinyal untuk reviewer). */
async function disownToBackend(token: string, text: string, duringCall: boolean): Promise<boolean> {
  try {
    await api.post(`/ai-interview/session/${token}/voice/disown`, {
      text,
      during_call: duringCall,
    });
    return true;
  } catch {
    return false;
  }
}

/** Setelah panggilan: agen bisa menutup interview tepat setelah giliran
 * terakhir, sebelum kandidat sempat menandainya. Dipasang di layar
 * "terima kasih". Skor sudah dihitung -- catatan ini untuk reviewer. */
export function VoiceLastAnswerCheck({ token, text }: { token: string; text: string }) {
  const [state, setState] = useState<"idle" | "sending" | "done" | "error">("idle");
  return (
    <div className="mt-3 space-y-2 border-t border-[var(--border)] pt-3 text-sm">
      <p className="text-[var(--text-muted)]">Jawaban terakhir yang kami tangkap:</p>
      <blockquote className="rounded border border-[var(--border)] p-2 italic">{text}</blockquote>
      {state === "done" ? (
        <p className="text-[var(--text-muted)]">
          Dicatat: bagian itu bukan suara Anda. Tim rekrutmen akan melihat catatan ini.
        </p>
      ) : (
        <>
          <button
            className="btn-secondary"
            disabled={state === "sending"}
            onClick={async () => {
              setState("sending");
              setState((await disownToBackend(token, text, false)) ? "done" : "error");
            }}
          >
            Bukan suara saya
          </button>
          {state === "error" && (
            <p className="text-red-600 dark:text-red-400">Gagal mengirim, coba lagi.</p>
          )}
        </>
      )}
    </div>
  );
}

function isAvatar(participant: Participant): boolean {
  return Boolean(participant.attributes?.[ATTRIBUTE_PUBLISH_ON_BEHALF]);
}

/** Agen pewawancara (bukan peserta avatar yang menerbitkan video atas namanya). */
function findAgent(room: Room): Participant | undefined {
  return [...room.remoteParticipants.values()].find(
    (p) => p.kind === ParticipantKind.AGENT && !isAvatar(p)
  );
}

interface VoiceSession {
  url: string;
  token: string;
}

type CallState = "idle" | "checking" | "noisy" | "connecting" | "connected" | "ended" | "error";

/** Kamera kandidat: resolusi kecil cukup untuk tile & rekaman, hemat unggahan. */
const CAMERA_CONSTRAINTS: MediaStreamConstraints = {
  video: { width: { ideal: 640 }, height: { ideal: 360 }, facingMode: "user" },
  audio: false,
};

function cameraErrorMessage(err: unknown): string {
  const name = err instanceof Error ? err.name : "";
  return name === "NotAllowedError"
    ? "Kamera tidak diizinkan. Interview tetap berjalan dengan suara saja."
    : "Kamera tidak dapat dinyalakan. Interview tetap berjalan dengan suara saja.";
}

export function AIInterviewVoiceCall({
  token,
  title,
  interviewerName = "Pewawancara AI",
  candidateName = "Anda",
  videoRecording = false,
  onEnded,
}: {
  token: string;
  title: string;
  interviewerName?: string;
  candidateName?: string;
  /** Persetujuan kandidat mencakup rekaman video kamera. */
  videoRecording?: boolean;
  onEnded: (lastHeard: string | null) => void;
}) {
  const [callState, setCallState] = useState<CallState>("idle");
  const [micEnabled, setMicEnabled] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const roomRef = useRef<Room | null>(null);
  // Panggilan pernah benar-benar tersambung (audio mengalir)? Dulu setiap
  // Disconnected dianggap "interview selesai" -- koneksi WebRTC yang gagal
  // (mis. LiveKit Docker mengiklankan IP internal) menampilkan "Terima kasih,
  // jawaban Anda sudah kami terima" padahal kandidat belum bicara sama sekali.
  const connectedRef = useRef(false);
  const audioContainerRef = useRef<HTMLDivElement>(null);
  const videoRef = useRef<HTMLVideoElement>(null);
  const [avatarTrack, setAvatarTrack] = useState<RemoteTrack | null>(null);
  const [level, setLevel] = useState(0);
  const [roomVoiced, setRoomVoiced] = useState(0);
  // Transkrip langsung kedua pihak (segmen per lk.segment_id).
  const [segments, setSegments] = useState<TranscriptSegment[]>([]);
  // Salinan untuk handler LiveKit (closure tidak melihat state terbaru).
  const segmentsRef = useRef<TranscriptSegment[]>([]);
  segmentsRef.current = segments;
  const [disownError, setDisownError] = useState(false);
  const [agentState, setAgentState] = useState<AgentState | null>(null);
  const [candidateSpeaking, setCandidateSpeaking] = useState(false);
  const [startedAt, setStartedAt] = useState(0);
  const [cameraStream, setCameraStream] = useState<MediaStream | null>(null);
  const cameraRef = useRef<MediaStream | null>(null);
  cameraRef.current = cameraStream;
  const [cameraError, setCameraError] = useState<string | null>(null);
  // Kamera "dimatikan" = track dinonaktifkan (bukan dihentikan) supaya
  // rekaman berjalan terus (bingkai hitam) dan kamera bisa dinyalakan lagi.
  const [cameraOn, setCameraOn] = useState(false);
  const recorderRef = useRef<InterviewVideoRecorder | null>(null);
  const [recordingVideo, setRecordingVideo] = useState(false);
  const [savingVideo, setSavingVideo] = useState(false);
  // Track audio pewawancara yang sudah tersubscribe (untuk perekam yang
  // baru mulai setelahnya).
  const remoteAudioRef = useRef<MediaStreamTrack[]>([]);

  // `callState` ikut jadi dependensi: track avatar sering sudah tersubscribe
  // saat startCall masih menunggu izin mikrofon (state "connecting"), ketika
  // <video> belum dirender. Tanpa itu effect tidak jalan ulang setelah
  // <video> muncul -> kotak avatar hitam selamanya.
  useEffect(() => {
    const el = videoRef.current;
    if (!avatarTrack || !el) return;
    avatarTrack.attach(el);
    return () => {
      avatarTrack.detach(el);
    };
  }, [avatarTrack, callState]);

  useEffect(() => {
    return () => {
      roomRef.current?.disconnect();
      cameraRef.current?.getTracks().forEach((t) => t.stop());
    };
  }, []);

  function stopCamera() {
    cameraRef.current?.getTracks().forEach((t) => t.stop());
    setCameraStream(null);
    setCameraOn(false);
  }

  // Mulai merekam begitu panggilan tersambung DAN kamera tersedia (kamera
  // bisa baru diizinkan di tengah panggilan).
  useEffect(() => {
    if (!videoRecording || callState !== "connected" || !cameraStream || recorderRef.current) {
      return;
    }
    const mime = pickRecorderMime();
    const video = cameraStream.getVideoTracks()[0];
    if (!mime || !video) return;
    try {
      const uploader = new ChunkUploader((seq, blob) =>
        sendVideoChunk(API_URL, token, seq, blob, mime)
      );
      const rec = new InterviewVideoRecorder(video, uploader, mime);
      const mic = roomRef.current?.localParticipant.getTrackPublication(Track.Source.Microphone)
        ?.track?.mediaStreamTrack;
      if (mic) rec.addAudio(mic);
      remoteAudioRef.current.forEach((t) => rec.addAudio(t));
      recorderRef.current = rec;
      setRecordingVideo(true);
    } catch {
      // Browser tanpa MediaRecorder/AudioContext: interview tetap jalan.
    }
  }, [videoRecording, callState, cameraStream, token]);

  // Peringatkan bila tab ditutup saat potongan video terakhir diunggah.
  useEffect(() => {
    if (!savingVideo) return;
    const warn = (e: BeforeUnloadEvent) => {
      e.preventDefault();
    };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [savingVideo]);

  async function startCamera() {
    if (!navigator.mediaDevices?.getUserMedia) {
      setCameraError("Browser ini tidak mendukung kamera. Interview tetap berjalan dengan suara saja.");
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia(CAMERA_CONSTRAINTS);
      setCameraError(null);
      setCameraStream(stream);
      setCameraOn(true);
    } catch (err) {
      setCameraError(cameraErrorMessage(err));
    }
  }

  async function checkRoom() {
    setCallState("checking");
    setErrorMsg(null);
    try {
      const { result, voiced } = await measureRoom(setLevel);
      setRoomVoiced(voiced);
      if (result === "noisy") setCallState("noisy");
      else await startCall(result, voiced);
    } catch (err) {
      showStartError(err);
    }
  }

  function showStartError(err: unknown) {
    roomRef.current?.disconnect();
    stopCamera();
    const name = err instanceof Error ? err.name : "";
    setErrorMsg(
      name === "NotAllowedError"
        ? "Akses mikrofon ditolak. Izinkan mikrofon untuk situs ini (ikon gembok di samping alamat), lalu coba lagi."
        : "Panggilan tidak dapat tersambung. Periksa koneksi internet Anda lalu coba lagi; bila tetap gagal, hubungi tim rekrutmen."
    );
    setCallState("error");
  }

  async function startCall(roomCheck: RoomCheck, voiced: number) {
    setCallState("connecting");
    setErrorMsg(null);
    setSegments([]);
    try {
      const session = await api.post<VoiceSession>(`/ai-interview/session/${token}/voice/start`, {
        room_check: roomCheck,
        voiced_sec: voiced,
      });
      // Kamera opsional: ditolak/tidak ada -> interview tetap jalan (suara saja).
      if (!cameraRef.current) await startCamera();
      const room = new Room();
      roomRef.current = room;

      // Elemen <audio> per track, untuk dicabut saat track berhenti.
      const audioEls = new Map<RemoteTrack, HTMLMediaElement>();

      room.on(RoomEvent.TrackSubscribed, (track, _pub, participant) => {
        if (track.kind === Track.Kind.Audio) {
          const el = track.attach();
          audioEls.set(track, el);
          audioContainerRef.current?.appendChild(el);
          remoteAudioRef.current.push(track.mediaStreamTrack);
          recorderRef.current?.addAudio(track.mediaStreamTrack);
        } else if (track.kind === Track.Kind.Video && isAvatar(participant)) {
          setAvatarTrack(track);
        }
      });
      // Avatar keluar (worker mati): agen melanjutkan dengan suara saja,
      // jadi UI kembali ke tampilan panggilan suara.
      room.on(RoomEvent.TrackUnsubscribed, (track) => {
        // livekit-client 2.22 men-detach elemen SEBELUM event ini (jadi
        // track.detach() di sini selalu kosong) tapi tidak mencabutnya dari
        // DOM. Tanpa ini, tiap avatar keluar (fallback di tengah sesi /
        // avatar yatim dihentikan) meninggalkan <audio> kosong -- terlihat
        // saat uji di browser 2026-10-29. Video dicabut oleh effect avatarTrack.
        audioEls.get(track)?.remove();
        audioEls.delete(track);
        setAvatarTrack((cur) => (cur === track ? null : cur));
      });
      room.on(RoomEvent.ParticipantDisconnected, (participant) => {
        if (isAvatar(participant)) setAvatarTrack(null);
      });
      // Status agen (mendengarkan/berpikir/berbicara) dari atribut resmi
      // LiveKit Agents -> label & cincin "sedang bicara" di tile pewawancara.
      const syncAgentState = () => {
        setAgentState(parseAgentState(findAgent(room)?.attributes?.[ATTR_AGENT_STATE]));
      };
      room.on(RoomEvent.ParticipantAttributesChanged, syncAgentState);
      room.on(RoomEvent.ParticipantConnected, syncAgentState);
      room.on(RoomEvent.ActiveSpeakersChanged, (speakers) => {
        setCandidateSpeaking(speakers.some((p) => p.identity === room.localParticipant.identity));
      });
      room.on(RoomEvent.Disconnected, () => {
        if (!connectedRef.current) return; // gagal tersambung -> ditangani catch
        setCallState("ended");
        void finishCall();
      });
      // Transkrip kedua pihak. Giliran kandidat ditandai
      // lk.transcribed_track_id = track mikrofon kandidat sendiri; ucapan
      // pewawancara ditulis bertahap mengikuti audio -> dibaca per potongan.
      room.registerTextStreamHandler(TOPIC_TRANSCRIPTION, async (reader) => {
        const attrs = reader.info.attributes ?? {};
        const id = attrs[ATTR_SEGMENT_ID] || reader.info.id;
        const micSid = room.localParticipant.getTrackPublication(Track.Source.Microphone)?.trackSid;
        const mine = Boolean(micSid) && attrs[ATTR_TRANSCRIBED_TRACK] === micSid;
        if (mine) {
          const text = await reader.readAll();
          const final = attrs[ATTR_FINAL] === "true";
          if (final) setDisownError(false);
          setSegments((cur) => upsertSegment(cur, { id, speaker: "candidate", text, final }));
          return;
        }
        let text = "";
        for await (const chunk of reader) {
          text += chunk;
          const soFar = text;
          setSegments((cur) => upsertSegment(cur, { id, speaker: "ai", text: soFar, final: false }));
        }
        setSegments((cur) => upsertSegment(cur, { id, speaker: "ai", text, final: true }));
      });

      await room.connect(session.url, session.token);
      await room.localParticipant.setMicrophoneEnabled(true);
      connectedRef.current = true;
      syncAgentState();
      setStartedAt(Date.now());
      setCallState("connected");
    } catch (err) {
      showStartError(err);
    }
  }

  /** Tutup perekam & tunggu potongan video terakhir, baru layar terima kasih. */
  async function finishCall() {
    const rec = recorderRef.current;
    recorderRef.current = null;
    setRecordingVideo(false);
    if (rec) {
      setSavingVideo(true);
      await rec.stop(VIDEO_FLUSH_MS).catch(() => false);
      setSavingVideo(false);
    }
    stopCamera();
    onEnded(lastCandidateTurn(segmentsRef.current)?.text ?? null);
  }

  const disownable = lastCandidateTurn(segments);

  async function disownHeard() {
    const room = roomRef.current;
    const current = lastCandidateTurn(segmentsRef.current);
    if (!room || !current) return;
    setSegments((cur) => markDisowned(cur, current.segmentIds));
    // Agen (bukan avatar) yang mengabaikan giliran itu & meminta jawaban ulang.
    const agent = findAgent(room);
    const [saved, told] = await Promise.all([
      disownToBackend(token, current.text, true),
      agent
        ? room.localParticipant
            .performRpc({ destinationIdentity: agent.identity, method: DISOWN_RPC, payload: "" })
            .then(
              () => true,
              () => false
            )
        : Promise.resolve(false),
    ]);
    setDisownError(!saved || !told);
  }

  function endCall() {
    roomRef.current?.disconnect();
  }

  async function toggleMic() {
    const next = !micEnabled;
    await roomRef.current?.localParticipant.setMicrophoneEnabled(next);
    setMicEnabled(next);
  }

  function toggleCamera() {
    const stream = cameraRef.current;
    if (!stream) {
      void startCamera();
      return;
    }
    const next = !cameraOn;
    stream.getVideoTracks().forEach((t) => (t.enabled = next));
    setCameraOn(next);
  }

  if (callState === "connected") {
    return (
      <>
        <div ref={audioContainerRef} className="hidden" />
        <InterviewRoom
          title={title}
          interviewerName={interviewerName}
          candidateName={candidateName}
          avatarVideoRef={videoRef}
          hasAvatarVideo={Boolean(avatarTrack)}
          cameraStream={cameraOn ? cameraStream : null}
          cameraError={cameraError}
          recordingVideo={recordingVideo}
          agentState={agentState}
          candidateSpeaking={candidateSpeaking}
          micEnabled={micEnabled}
          segments={segments}
          disownableKey={disownable?.key ?? null}
          disownError={disownError}
          startedAt={startedAt}
          onToggleMic={toggleMic}
          onToggleCamera={toggleCamera}
          onDisown={disownHeard}
          onEnd={endCall}
        />
      </>
    );
  }

  return (
    <div className="card space-y-4">
      <div ref={audioContainerRef} className="hidden" />

      {callState === "idle" && (
        <>
          <p className="text-sm text-[var(--text-muted)]">
            Ini interview video langsung dengan pewawancara AI. Pastikan mikrofon dan kamera Anda
            aktif dan Anda berada di tempat yang tenang. Selama interview, percakapan tampil
            sebagai transkrip di samping layar.
            {videoRecording
              ? " Video dari kamera Anda direkam untuk ditinjau petugas rekrutmen (tidak dinilai AI); kamera boleh dimatikan kapan saja."
              : " Kamera hanya tampil di layar Anda dan tidak direkam."}{" "}
            Klik tombol di bawah untuk mulai.
          </p>
          <button className="btn w-full" onClick={checkRoom}>
            Mulai Interview
          </button>
        </>
      )}

      {callState === "checking" && (
        <div className="space-y-2" role="status">
          <p className="text-sm">
            Mohon diam sebentar ({CHECK_SECONDS} detik) — kami mengecek suara di sekitar Anda.
          </p>
          <div className="h-2 w-full overflow-hidden rounded bg-[var(--border)]" aria-hidden="true">
            <div
              className="h-full bg-[var(--accent)] transition-[width]"
              style={{ width: `${level * 100}%` }}
            />
          </div>
        </div>
      )}

      {callState === "noisy" && (
        <div className="space-y-3">
          <p className="text-sm text-amber-700 dark:text-amber-400">
            Ada suara lain di sekitar Anda (mis. TV, musik, atau orang lain berbicara). Suara itu bisa
            ikut terbaca sebagai jawaban Anda. Sebaiknya pindah ke tempat yang lebih tenang atau
            matikan sumber suaranya, lalu cek ulang.
          </p>
          <div className="flex gap-2">
            <button className="btn flex-1" onClick={checkRoom}>
              Cek Ulang
            </button>
            <button className="btn-secondary flex-1" onClick={() => startCall("noisy", roomVoiced)}>
              Tetap Mulai
            </button>
          </div>
        </div>
      )}

      {callState === "connecting" && (
        <p className="text-sm text-[var(--text-muted)]">Menyambungkan ke ruang interview...</p>
      )}

      {callState === "ended" && (
        <p className="text-sm text-[var(--text-muted)]" role="status">
          {savingVideo
            ? "Interview selesai. Menyimpan rekaman video... jangan tutup halaman ini."
            : "Interview selesai, memproses hasil..."}
        </p>
      )}

      {callState === "error" && (
        <>
          <p className="text-sm text-red-600 dark:text-red-400">{errorMsg}</p>
          <button className="btn-secondary w-full" onClick={checkRoom}>
            Coba Lagi
          </button>
        </>
      )}
    </div>
  );
}
