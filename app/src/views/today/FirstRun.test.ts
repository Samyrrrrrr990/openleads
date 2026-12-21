import { describe, expect, it } from "vitest";

import { firstRequest, siteOf } from "./FirstRun";

describe("the first box", () => {
  it("reads a website however it's pasted", () => {
    expect(siteOf("https://www.Acme.com/pricing?x=1")).toBe("acme.com");
    expect(siteOf("app.acme.io")).toBe("app.acme.io");
    expect(siteOf("dentists")).toBe("");
    expect(siteOf("dentists in St. Louis")).toBe("");
  });
  it("turns either answer into a request", () => {
    expect(firstRequest("acme.com", "")).toBe("find customers for acme.com");
    expect(firstRequest("acme.com", " Austin ")).toBe("find customers for acme.com in Austin");
    expect(firstRequest("dentists", "Austin")).toBe("find dentists in Austin");
    expect(firstRequest("dentists in Austin", "")).toBe("find dentists in Austin");
    expect(firstRequest("dentists in Austin", "Dallas")).toBe("dentists in Austin".replace(/^/, "find "));
    expect(firstRequest("find gyms", "")).toBe("find gyms");
  });
});
