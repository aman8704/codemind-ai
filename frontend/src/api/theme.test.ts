import { describe, expect, it } from "vitest";

import { isDark } from "./theme";

describe("isDark", () => {
  it("honours an explicit choice over the system setting", () => {
    expect(isDark("light", true)).toBe(false);
    expect(isDark("dark", false)).toBe(true);
  });
  it("follows the system when set to system", () => {
    expect(isDark("system", true)).toBe(true);
    expect(isDark("system", false)).toBe(false);
  });
});
