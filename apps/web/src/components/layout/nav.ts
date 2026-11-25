// Which page the shell highlights. Chat and Files are both prefixes of other paths, so it is worked out here.
export type AppPage = "chat" | "files" | "queue";

export const pageOf = (pathname: string): AppPage =>
  pathname.startsWith("/sources/queue")
    ? "queue"
    : pathname.startsWith("/sources")
      ? "files"
      : "chat";
