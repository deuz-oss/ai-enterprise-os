import { useState } from "react";
import { Loader2, Video } from "lucide-react";
import { api } from "../api/client";

/** Pemutar rekaman video kandidat (kamera) dari ruang AI Interview.
 * Seperti RecordingPlayer: link baru diminta saat tombol diklik, karena
 * link kedaluwarsa 15 menit dan setiap permintaan tercatat di audit log.
 * Video hanya untuk ditinjau manusia -- tidak dipakai penilaian AI. */
export function CandidateVideoPlayer({ responseId }: { responseId: string }) {
  const [state, setState] = useState<"idle" | "loading" | "ready" | "error">("idle");
  const [url, setUrl] = useState("");
  const [error, setError] = useState("");

  async function load() {
    setState("loading");
    try {
      const res = await api.get<{ url: string }>(`/ai-interview/responses/${responseId}/video-url`);
      setUrl(res.url);
      setState("ready");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal memuat video");
      setState("error");
    }
  }

  return (
    <div className="mt-2 rounded-lg border border-[var(--border)] p-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="flex items-center gap-1.5 text-sm font-medium text-[var(--text)]">
          <Video className="h-4 w-4" aria-hidden="true" />
          Rekaman video kandidat
        </p>
        {state !== "ready" && (
          <button
            type="button"
            className="btn-secondary py-1 text-xs"
            onClick={load}
            disabled={state === "loading"}
          >
            {state === "loading" ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : "Putar video"}
          </button>
        )}
      </div>
      <p className="mt-1 text-[11px] text-[var(--text-muted)]">
        Hanya untuk ditinjau petugas. Penampilan & ekspresi kandidat tidak boleh menjadi dasar
        penilaian; skor AI hanya berdasarkan isi jawaban.
      </p>
      {state === "ready" && (
        <video
          src={url}
          controls
          playsInline
          preload="metadata"
          className="mt-2 aspect-video w-full max-w-xl rounded-md bg-black"
          aria-label="Rekaman video kandidat"
        />
      )}
      {state === "error" && <p className="mt-1 text-xs text-red-600 dark:text-red-400">{error}</p>}
    </div>
  );
}
