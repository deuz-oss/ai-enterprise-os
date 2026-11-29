import { describe, expect, it } from "vitest";
import { isApplePlatform, shortcutLabel } from "./platform";

describe("platform", () => {
  it("mengenali Mac dan iPad", () => {
    expect(isApplePlatform({ platform: "MacIntel" })).toBe(true);
    expect(isApplePlatform({ platform: "", userAgent: "Mozilla/5.0 (iPad; CPU OS 17_0)" })).toBe(true);
    expect(isApplePlatform({ platform: "Win32" })).toBe(false);
    expect(isApplePlatform(undefined)).toBe(false);
  });
  it("label pintasan", () => {
    expect(shortcutLabel("K", true)).toBe("⌘K");
    expect(shortcutLabel("K", false)).toBe("Ctrl+K");
    expect(shortcutLabel("Enter", false)).toBe("Ctrl+Enter");
  });
});
