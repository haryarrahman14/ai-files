import { expect, it } from "vite-plus/test";
import { failure } from "./failures";

it("explains the statuses the API sends, and anything else as unreachable", () => {
  expect(failure(429)).toEqual({
    tag: "Failed",
    content: "Too many messages. Wait a moment, then try again.",
    citations: [],
  });
  expect(failure(503).content).toBe("The model is unavailable. Try again shortly.");
  expect(failure().content).toBe("Can't reach the server. Try again.");
  expect(failure(500).content).toBe("Can't reach the server. Try again.");
});
