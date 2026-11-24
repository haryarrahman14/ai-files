// The chat answer arrives as server-sent events; readEvents turns the byte stream into parsed events.
import { expect, it } from "vite-plus/test";
import { readEvents } from "./stream";

const WIRE =
  'event: token\ndata: "Refund diproses "\n\n' +
  'event: token\ndata: "7 hari kerja — tanpa biaya 🙂"\n\n' +
  'event: done\ndata: {"id":"m1","grounded":true,"citations":[{"source_id":"s1","name":"FAQ.docx","page":null}]}\n\n';

const EVENTS = [
  { event: "token", data: "Refund diproses " },
  { event: "token", data: "7 hari kerja — tanpa biaya 🙂" },
  {
    event: "done",
    data: {
      id: "m1",
      grounded: true,
      citations: [{ source_id: "s1", name: "FAQ.docx", page: null }],
    },
  },
];

function body(chunks: Uint8Array[]) {
  return new ReadableStream<Uint8Array>({
    start(controller) {
      for (const chunk of chunks) controller.enqueue(chunk);
      controller.close();
    },
  });
}

async function collect(chunks: Uint8Array[]) {
  const events = [];
  for await (const event of readEvents(body(chunks))) events.push(event);
  return events;
}

const bytes = (text: string) => new TextEncoder().encode(text);

it("reads every event in order", async () => {
  expect(await collect([bytes(WIRE)])).toEqual(EVENTS);
});

it("joins events that arrive split at any byte, even inside one character", async () => {
  const all = bytes(WIRE);
  for (const size of [1, 2, 3, 7]) {
    const chunks = [];
    for (let i = 0; i < all.length; i += size) chunks.push(all.slice(i, i + size));
    expect(await collect(chunks)).toEqual(EVENTS);
  }
});

it("keeps line breaks that are part of a token", async () => {
  expect(await collect([bytes('event: token\ndata: "baris 1\\nbaris 2"\n\n')])).toEqual([
    { event: "token", data: "baris 1\nbaris 2" },
  ]);
});

it("drops an event that was cut off before it finished", async () => {
  expect(
    await collect([bytes('event: token\ndata: "utuh"\n\nevent: token\ndata: "terpot')]),
  ).toEqual([{ event: "token", data: "utuh" }]);
});
