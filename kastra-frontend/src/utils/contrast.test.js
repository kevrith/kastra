import { describe, expect, it } from "vitest";
import { contrast } from "./contrast";

describe("contrast", () => {
  it("is 21:1 for black on white and 1:1 for a colour on itself", () => {
    expect(contrast("#000000", "#ffffff")).toBeCloseTo(21, 1);
    expect(contrast("#7A35FF", "#7A35FF")).toBeCloseTo(1, 5);
  });

  it("matches the ratios measured for the saved palettes", () => {
    expect(contrast("#0B132B", "#39FF88")).toBeCloseTo(13.9, 1);
    expect(contrast("#6B352A", "#FFF1A6")).toBeCloseTo(8.5, 1);
    expect(contrast("#18251D", "#B7FF72")).toBeCloseTo(13.3, 1);
  });

  it("does not care which colour is the text", () => {
    expect(contrast("#ffffff", "#7A35FF")).toBeCloseTo(contrast("#7A35FF", "#ffffff"), 10);
  });
});
