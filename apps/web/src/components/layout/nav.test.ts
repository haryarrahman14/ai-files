import { expect, it } from "vite-plus/test";
import { pageOf } from "./nav";

it("highlights the page a path belongs to", () => {
  expect(pageOf("/chat/r1")).toBe("chat");
  expect(pageOf("/")).toBe("chat");
  expect(pageOf("/sources")).toBe("files");
  expect(pageOf("/sources/queue")).toBe("queue");
});
