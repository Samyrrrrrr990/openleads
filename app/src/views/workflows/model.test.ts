import { describe, expect, it } from "vitest";

import { type GNode, summary } from "./model";

const node = (type: string, params: Record<string, unknown> = {}): GNode => ({ id: "n1", type, params, position: { x: 0, y: 0 } });

describe("summary", () => {
  it("says which signals a Signal trigger listens for", () => {
    expect(summary(node("trigger.signal", { kind: "hiring", match: "sales" }))).toBe("Hiring mentioning sales");
    expect(summary(node("trigger.signal", { kind: "stack" }))).toBe("Stack changes");
    expect(summary(node("trigger.signal", { kind: "launch", match: "careers" }))).toBe("New sites mentioning careers");
    expect(summary(node("trigger.signal", {}))).toBe("Any signal");
  });
});
