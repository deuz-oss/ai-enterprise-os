import { describe, expect, it } from "vitest";
import { fieldKeysFromLabels } from "./TemplateManager";

describe("fieldKeysFromLabels", () => {
  it("label -> key snake_case unik", () => {
    expect(fieldKeysFromLabels(["Gaji Pokok (Rp)", "Posisi", "Posisi", "!!!"])).toEqual([
      "gaji_pokok_rp",
      "posisi",
      "posisi_2",
      "field",
    ]);
  });
});
