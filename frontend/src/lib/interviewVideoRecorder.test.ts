import { describe, expect, it } from "vitest";
import { ChunkUploader, pickRecorderMime, type ChunkSendResult } from "./interviewVideoRecorder";

const blob = (s: string) => new Blob([s], { type: "video/webm" });

describe("ChunkUploader", () => {
  it("mengunggah potongan berurutan dengan nomor seq", async () => {
    const sent: number[] = [];
    const up = new ChunkUploader(async (seq) => {
      sent.push(seq);
      return { ok: true };
    });
    up.push(blob("a"));
    up.push(blob("b"));
    up.push(blob("")); // potongan kosong diabaikan
    up.push(blob("c"));
    expect(await up.flush(1000)).toBe(true);
    expect(sent).toEqual([0, 1, 2]);
    expect(up.uploaded).toBe(3);
  });

  it("mencoba ulang kegagalan sementara", async () => {
    let calls = 0;
    const up = new ChunkUploader(
      async (): Promise<ChunkSendResult> => {
        calls++;
        return calls < 3 ? { ok: false, retry: true } : { ok: true };
      },
      { backoffMs: 1 }
    );
    up.push(blob("a"));
    expect(await up.flush(1000)).toBe(true);
    expect(calls).toBe(3);
  });

  it("menganggap potongan selesai bila server sudah menunggu potongan sesudahnya", async () => {
    const up = new ChunkUploader(async (seq) =>
      seq === 0 ? { ok: false, retry: false, expected: 1 } : { ok: true }
    );
    up.push(blob("a"));
    up.push(blob("b"));
    expect(await up.flush(1000)).toBe(true);
  });

  it("berhenti total pada kegagalan permanen (mis. persetujuan tidak mencakup video)", async () => {
    const sent: number[] = [];
    const up = new ChunkUploader(async (seq) => {
      sent.push(seq);
      return { ok: false, retry: false };
    });
    up.push(blob("a"));
    up.push(blob("b"));
    expect(await up.flush(1000)).toBe(false);
    expect(up.failed).toBe(true);
    up.push(blob("c"));
    expect(sent).toEqual([0]);
  });

  it("berhenti setelah percobaan habis supaya potongan berikutnya tidak melompat", async () => {
    const up = new ChunkUploader(async () => ({ ok: false, retry: true }), {
      maxAttempts: 2,
      backoffMs: 1,
    });
    up.push(blob("a"));
    expect(await up.flush(1000)).toBe(false);
    expect(up.failed).toBe(true);
  });
});

describe("pickRecorderMime", () => {
  it("memilih webm bila didukung, mp4 untuk Safari, null bila tidak ada", () => {
    expect(pickRecorderMime(() => true)).toBe("video/webm;codecs=vp8,opus");
    expect(pickRecorderMime((m) => m === "video/mp4")).toBe("video/mp4");
    expect(pickRecorderMime(() => false)).toBeNull();
  });
});
