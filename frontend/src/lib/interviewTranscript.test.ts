import { describe, expect, it } from "vitest";
import { parseTranscript, scoreTone } from "./interviewTranscript";

const RAW = [
  "Pewawancara AI: Halo Budi, saya Sari.",
  "## Pertanyaan 1: Apa beda tuple dan list?",
  "Pewawancara AI: Apa beda tuple dan list?",
  "Kandidat: Tuple immutable, list mutable.",
  "Kandidat (bukan suara kandidat): suara TV",
  "## Sesi tanya jawab kandidat",
  "Kandidat: Berapa kisaran gajinya?",
].join("\n");

describe("parseTranscript", () => {
  it("memisahkan penanda bagian, pembicara, dan waktu per baris", () => {
    const rows = parseTranscript(RAW, [0, null, 4.2, 9, 15, null, 70.5]);
    expect(rows[0]).toEqual({
      kind: "line",
      speaker: "Pewawancara AI",
      text: "Halo Budi, saya Sari.",
      at: 0,
      candidate: false,
    });
    expect(rows[1]).toEqual({ kind: "section", title: "Pertanyaan 1: Apa beda tuple dan list?" });
    expect(rows[3]).toMatchObject({ speaker: "Kandidat", candidate: true, at: 9 });
    expect(rows[4]).toMatchObject({ speaker: "Kandidat (bukan suara kandidat)", candidate: false });
    expect(rows[5]).toEqual({ kind: "section", title: "Sesi tanya jawab kandidat" });
    expect(rows[6]).toMatchObject({ text: "Berapa kisaran gajinya?", at: 70.5 });
  });

  it("mengabaikan offset yang tidak sejajar (mis. versi transkrip dirapikan)", () => {
    const rows = parseTranscript(RAW, [0, 1]);
    expect(rows.every((r) => r.kind === "section" || r.at === null)).toBe(true);
  });

  it("baris tanpa label pembicara tetap tampil", () => {
    expect(parseTranscript("teks lama\n\n")).toEqual([
      { kind: "line", speaker: null, text: "teks lama", at: null, candidate: false },
    ]);
  });
});

describe("scoreTone", () => {
  it("ambang tinggi/sedang/rendah", () => {
    expect(scoreTone(85)).toBe("high");
    expect(scoreTone(75)).toBe("high");
    expect(scoreTone(60)).toBe("mid");
    expect(scoreTone(10)).toBe("low");
  });
});
