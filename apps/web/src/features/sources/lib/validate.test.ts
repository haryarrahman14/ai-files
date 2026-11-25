// A quick check in the browser before uploading. The server is the real gate; this only saves a round trip.
import { expect, it } from "vite-plus/test";
import { MAX_BYTES, checkFile } from "./validate";

function file(name: string, size = 1024) {
  const f = new File(["x"], name);
  Object.defineProperty(f, "size", { value: size });
  return f;
}

it("accepts the supported document and image types", () => {
  for (const name of ["a.pdf", "B.DOCX", "c.xlsx", "d.png", "e.jpg", "f.jpeg", "g.webp"]) {
    expect(checkFile(file(name)), name).toBeNull();
  }
});

it("explains why other types are refused", () => {
  for (const name of [
    "a.exe",
    "a.svg",
    "a.docm",
    "a.txt",
    "invoice.pdf.exe",
    "tanpa-ekstensi",
    "a.zip",
  ]) {
    expect(checkFile(file(name)), name).toEqual(expect.any(String));
  }
});

it("refuses files over 20 MB and empty files", () => {
  expect(MAX_BYTES).toBe(20_000_000);
  expect(checkFile(file("a.pdf", MAX_BYTES))).toBeNull();
  expect(checkFile(file("a.pdf", MAX_BYTES + 1))).toEqual(expect.any(String));
  expect(checkFile(file("a.pdf", 0))).toEqual(expect.any(String));
});
