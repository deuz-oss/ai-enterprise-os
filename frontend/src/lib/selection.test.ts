import { describe, expect, it } from "vitest";
import { pruneSelection, runBulk, selectAllState, toggleAll, toggleOne } from "./selection";

describe("selection", () => {
  const keys = ["a", "b", "c"];

  it("status pilih semua: none / some / all", () => {
    expect(selectAllState(new Set(), keys)).toBe("none");
    expect(selectAllState(new Set(["a"]), keys)).toBe("some");
    expect(selectAllState(new Set(keys), keys)).toBe("all");
    expect(selectAllState(new Set(["a"]), [])).toBe("none");
  });

  it("pilih semua lalu klik lagi mengosongkan", () => {
    const all = toggleAll(new Set(["a"]), keys);
    expect([...all].sort()).toEqual(keys);
    expect(toggleAll(all, keys).size).toBe(0);
  });

  it("toggleOne menambah dan menghapus", () => {
    const s = toggleOne(new Set(), "b");
    expect(s.has("b")).toBe(true);
    expect(toggleOne(s, "b").has("b")).toBe(false);
  });

  it("baris yang hilang dari tabel dibuang dari pilihan", () => {
    expect([...pruneSelection(new Set(["a", "x"]), keys)]).toEqual(["a"]);
  });

  it("runBulk berurutan, kegagalan tidak menghentikan baris lain", async () => {
    const order: string[] = [];
    const res = await runBulk(keys, async (k) => {
      order.push(k);
      if (k === "b") throw new Error("ditolak");
    });
    expect(order).toEqual(keys);
    expect(res.ok).toEqual(["a", "c"]);
    expect(res.failed).toEqual([{ row: "b", error: "ditolak" }]);
  });
});
