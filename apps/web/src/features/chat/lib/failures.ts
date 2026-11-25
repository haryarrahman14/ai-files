// What the thread says when an answer can't be had, by the HTTP status (0: no response at all).
const FAILURES: Record<number, string> = {
  404: "This room no longer exists.",
  422: "Couldn't process that message. Try a shorter one.",
  429: "Too many messages. Wait a moment, then try again.",
  503: "The model is unavailable. Try again shortly.",
};

export const failure = (status = 0) => ({
  tag: "Failed",
  content: FAILURES[status] ?? "Can't reach the server. Try again.",
  citations: [],
});
