/** Rekaman video kandidat di ruang AI Interview (persetujuan 2026-11-29.1).
 *
 * Direkam di browser kandidat: video kamera + campuran suara kandidat dan
 * pewawancara AI, sehingga reviewer memutar interview utuh dari sisi
 * kandidat. Rekaman dipotong tiap CHUNK_MS dan setiap potongan langsung
 * diunggah berurutan (`/video/chunk?seq=N`) -- tab yang tertutup di tengah
 * jalan hanya kehilangan potongan terakhir, bukan seluruh rekaman. Video
 * TIDAK dikirim ke agen/LiveKit dan tidak dinilai AI. */

export const CHUNK_MS = 10_000;
const VIDEO_BITS_PER_SECOND = 600_000;
const MIME_CANDIDATES = ["video/webm;codecs=vp8,opus", "video/webm", "video/mp4"];

/** Hasil satu unggahan potongan. `expected` = potongan yang ditunggu server
 * (409 urutan), dipakai untuk melewati potongan yang ternyata sudah masuk. */
export type ChunkSendResult = { ok: true } | { ok: false; retry: boolean; expected?: number };

/** Antrean unggah berurutan dengan percobaan ulang. Murni (fungsi kirim
 * disuntikkan) supaya bisa dites tanpa jaringan. */
export class ChunkUploader {
  private queue: { seq: number; blob: Blob }[] = [];
  private nextSeq = 0;
  private running: Promise<void> | null = null;
  /** Potongan yang gagal permanen (mis. 403/413) -- rekaman dihentikan. */
  failed = false;
  uploaded = 0;

  constructor(
    private send: (seq: number, blob: Blob) => Promise<ChunkSendResult>,
    private opts: { maxAttempts?: number; backoffMs?: number } = {}
  ) {}

  get pending(): number {
    return this.queue.length;
  }

  push(blob: Blob): void {
    if (this.failed || blob.size === 0) return;
    this.queue.push({ seq: this.nextSeq++, blob });
    this.kick();
  }

  private kick(): void {
    if (this.running) return;
    this.running = this.drain().finally(() => {
      this.running = null;
      // Potongan yang masuk tepat saat drain selesai tidak boleh tertinggal.
      if (this.queue.length && !this.failed) this.kick();
    });
  }

  private async drain(): Promise<void> {
    const maxAttempts = this.opts.maxAttempts ?? 4;
    const backoff = this.opts.backoffMs ?? 1500;
    while (this.queue.length && !this.failed) {
      const item = this.queue[0];
      let done = false;
      for (let attempt = 1; attempt <= maxAttempts && !done; attempt++) {
        let res: ChunkSendResult;
        try {
          res = await this.send(item.seq, item.blob);
        } catch {
          res = { ok: false, retry: true };
        }
        if (res.ok || (res.expected !== undefined && res.expected > item.seq)) {
          done = true;
        } else if (!res.retry) {
          this.failed = true;
          return;
        } else if (attempt < maxAttempts) {
          await new Promise((r) => setTimeout(r, backoff * attempt));
        }
      }
      if (!done) {
        // Jaringan terus gagal: hentikan supaya potongan berikutnya tidak
        // ditolak server sebagai "tidak berurutan".
        this.failed = true;
        return;
      }
      this.queue.shift();
      this.uploaded++;
    }
  }

  /** Tunggu antrean kosong, maksimal `timeoutMs`. true = semua terkirim. */
  async flush(timeoutMs: number): Promise<boolean> {
    const deadline = Date.now() + timeoutMs;
    while ((this.running || this.queue.length) && !this.failed && Date.now() < deadline) {
      await Promise.race([
        this.running ?? Promise.resolve(),
        new Promise((r) => setTimeout(r, 250)),
      ]);
    }
    return this.queue.length === 0 && !this.failed;
  }
}

export function pickRecorderMime(
  isSupported: (mime: string) => boolean = (m) =>
    typeof MediaRecorder !== "undefined" && MediaRecorder.isTypeSupported(m)
): string | null {
  return MIME_CANDIDATES.find((m) => isSupported(m)) ?? null;
}

export async function sendVideoChunk(
  apiUrl: string,
  token: string,
  seq: number,
  blob: Blob,
  mime: string
): Promise<ChunkSendResult> {
  const res = await fetch(`${apiUrl}/ai-interview/session/${token}/video/chunk?seq=${seq}`, {
    method: "POST",
    body: blob,
    headers: { "Content-Type": blob.type || mime },
  });
  if (res.ok) return { ok: true };
  if (res.status === 409) {
    const body = await res.json().catch(() => ({}));
    const expected = body?.detail?.expected_seq;
    return typeof expected === "number"
      ? { ok: false, retry: false, expected }
      : { ok: false, retry: false };
  }
  // 429/5xx = sementara; 4xx lain (persetujuan, ukuran) = permanen.
  return { ok: false, retry: res.status === 429 || res.status >= 500 };
}

/** Perekam: video kamera + campuran audio (mikrofon & suara pewawancara). */
export class InterviewVideoRecorder {
  private ctx: AudioContext;
  private dest: MediaStreamAudioDestinationNode;
  private recorder: MediaRecorder;
  private sources = new Map<string, MediaStreamAudioSourceNode>();
  private stopped: Promise<void>;

  constructor(
    videoTrack: MediaStreamTrack,
    private uploader: ChunkUploader,
    mime: string
  ) {
    this.ctx = new AudioContext();
    this.dest = this.ctx.createMediaStreamDestination();
    const stream = new MediaStream([videoTrack, ...this.dest.stream.getAudioTracks()]);
    this.recorder = new MediaRecorder(stream, {
      mimeType: mime,
      videoBitsPerSecond: VIDEO_BITS_PER_SECOND,
    });
    this.recorder.ondataavailable = (e) => this.uploader.push(e.data);
    this.stopped = new Promise((resolve) => {
      this.recorder.onstop = () => resolve();
    });
    void this.ctx.resume();
    this.recorder.start(CHUNK_MS);
  }

  /** Tambah sumber suara (mikrofon kandidat / track audio pewawancara). */
  addAudio(track: MediaStreamTrack): void {
    if (this.sources.has(track.id) || track.kind !== "audio") return;
    const node = this.ctx.createMediaStreamSource(new MediaStream([track]));
    node.connect(this.dest);
    this.sources.set(track.id, node);
  }

  /** Hentikan rekaman, lalu tunggu potongan terakhir terunggah. */
  async stop(flushTimeoutMs: number): Promise<boolean> {
    if (this.recorder.state !== "inactive") this.recorder.stop();
    await this.stopped;
    this.sources.forEach((n) => n.disconnect());
    void this.ctx.close();
    return this.uploader.flush(flushTimeoutMs);
  }
}
