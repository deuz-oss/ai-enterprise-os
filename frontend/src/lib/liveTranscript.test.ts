import { describe, expect, it } from "vitest";
import {
  formatElapsed,
  groupTurns,
  initials,
  lastCandidateTurn,
  markDisowned,
  parseAgentState,
  upsertSegment,
  type TranscriptSegment,
} from "./liveTranscript";

describe("upsertSegment", () => {
  it("menambah segmen baru dan merapikan spasi", () => {
    const out = upsertSegment([], { id: "a", speaker: "ai", text: "  Halo,\n Budi ", final: false });
    expect(out).toEqual([{ id: "a", speaker: "ai", text: "Halo, Budi", final: false }]);
  });

  it("mengganti teks sementara kandidat dengan teks final di segmen yang sama", () => {
    let s = upsertSegment([], { id: "c1", speaker: "candidate", text: "saya kerja", final: false });
    s = upsertSegment(s, { id: "c1", speaker: "candidate", text: "Saya bekerja di Jakarta", final: true });
    expect(s).toHaveLength(1);
    expect(s[0]).toMatchObject({ text: "Saya bekerja di Jakarta", final: true });
  });

  it("mengabaikan segmen baru yang kosong, tapi stream penutup kosong tidak menghapus teks", () => {
    expect(upsertSegment([], { id: "x", speaker: "ai", text: "  ", final: true })).toEqual([]);
    const s = upsertSegment([], { id: "a", speaker: "ai", text: "Baik.", final: false });
    expect(upsertSegment(s, { id: "a", speaker: "ai", text: "", final: true })[0]).toMatchObject({
      text: "Baik.",
      final: true,
    });
  });
});

describe("groupTurns", () => {
  it("menggabungkan segmen berurutan dari pembicara yang sama menjadi satu gelembung", () => {
    const segs: TranscriptSegment[] = [
      { id: "a1", speaker: "ai", text: "Ceritakan tentang Anda.", final: true },
      { id: "c1", speaker: "candidate", text: "Saya Budi.", final: true },
      { id: "c2", speaker: "candidate", text: "Lulusan teknik.", final: false },
      { id: "a2", speaker: "ai", text: "Terima kasih.", final: true },
    ];
    const turns = groupTurns(segs);
    expect(turns.map((t) => [t.speaker, t.text, t.final])).toEqual([
      ["ai", "Ceritakan tentang Anda.", true],
      ["candidate", "Saya Budi. Lulusan teknik.", false],
      ["ai", "Terima kasih.", true],
    ]);
    expect(turns[1].segmentIds).toEqual(["c1", "c2"]);
  });

  it("memisahkan giliran yang ditandai bukan suara kandidat", () => {
    const segs: TranscriptSegment[] = [
      { id: "c1", speaker: "candidate", text: "suara TV", final: true, disowned: true },
      { id: "c2", speaker: "candidate", text: "Jawaban saya", final: true },
    ];
    expect(groupTurns(segs).map((t) => t.disowned)).toEqual([true, false]);
  });
});

describe("lastCandidateTurn", () => {
  it("mengambil giliran kandidat terakhir yang final walau pewawancara sudah bicara lagi", () => {
    const segs: TranscriptSegment[] = [
      { id: "c1", speaker: "candidate", text: "Jawaban satu", final: true },
      { id: "a1", speaker: "ai", text: "Baik.", final: false },
    ];
    expect(lastCandidateTurn(segs)?.text).toBe("Jawaban satu");
  });

  it("tidak menghitung teks sementara", () => {
    const segs: TranscriptSegment[] = [
      { id: "c1", speaker: "candidate", text: "Final", final: true },
      { id: "c2", speaker: "candidate", text: "masih bicara", final: false },
    ];
    expect(lastCandidateTurn(segs)?.text).toBe("Final");
  });

  it("tidak mundur ke jawaban lama setelah giliran terakhir ditandai", () => {
    let segs: TranscriptSegment[] = [
      { id: "c1", speaker: "candidate", text: "Jawaban asli", final: true },
      { id: "a1", speaker: "ai", text: "Lanjut.", final: true },
      { id: "c2", speaker: "candidate", text: "suara TV", final: true },
    ];
    const last = lastCandidateTurn(segs)!;
    segs = markDisowned(segs, last.segmentIds);
    expect(lastCandidateTurn(segs)).toBeNull();
  });

  it("null bila kandidat belum bicara", () => {
    expect(lastCandidateTurn([{ id: "a", speaker: "ai", text: "Halo", final: true }])).toBeNull();
  });
});

describe("util kecil", () => {
  it("parseAgentState hanya menerima status yang dikenal", () => {
    expect(parseAgentState("speaking")).toBe("speaking");
    expect(parseAgentState("bogus")).toBeNull();
    expect(parseAgentState(undefined)).toBeNull();
  });

  it("formatElapsed", () => {
    expect(formatElapsed(0)).toBe("0:00");
    expect(formatElapsed(125.9)).toBe("2:05");
    expect(formatElapsed(3725)).toBe("1:02:05");
  });

  it("initials", () => {
    expect(initials("Sari Dewi Wulandari")).toBe("SW");
    expect(initials("anda")).toBe("A");
    expect(initials("  ")).toBe("?");
  });
});
