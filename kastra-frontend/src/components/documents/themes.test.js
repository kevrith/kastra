import { describe, expect, it } from "vitest";
import { contrast } from "../../utils/contrast";
import { THEMES } from "./themes";

describe("document themes", () => {
  it("has the three existing themes", () => {
    expect(Object.keys(THEMES)).toEqual(expect.arrayContaining(["classic", "executive", "vivid"]));
  });

  describe.each(Object.entries(THEMES))("%s", (_id, theme) => {
    it("lists the colour pairs it relies on", () => {
      expect(theme.pairs.length).toBeGreaterThan(3);
    });

    it.each(theme.pairs)("text %s on %s is readable (>= %s:1) - %s", (fg, bg, min) => {
      expect(contrast(fg, bg)).toBeGreaterThanOrEqual(min);
    });
  });
});
