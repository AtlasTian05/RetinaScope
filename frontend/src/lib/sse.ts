export interface StreamEvent {
  event: string;
  data: Record<string, unknown>;
}
/** Incremental parser: CRLF, split UTF-8, comments and multiline data. */
export class SSEParser {
  private buffer = "";
  private event = "message";
  private data: string[] = [];
  constructor(private emit: (event: StreamEvent) => void) {}
  push(text: string) {
    this.buffer += text;
    let index: number;
    while ((index = this.buffer.indexOf("\n")) >= 0) {
      const line = this.buffer.slice(0, index).replace(/\r$/, "");
      this.buffer = this.buffer.slice(index + 1);
      if (!line) {
        this.dispatch();
        continue;
      }
      if (line.startsWith(":")) continue;
      const separator = line.indexOf(":");
      const field = separator < 0 ? line : line.slice(0, separator);
      const value = (separator < 0 ? "" : line.slice(separator + 1)).replace(
        /^ /,
        "",
      );
      if (field === "event") this.event = value;
      if (field === "data") this.data.push(value);
    }
  }
  private dispatch() {
    if (this.data.length)
      this.emit({ event: this.event, data: JSON.parse(this.data.join("\n")) });
    this.data = [];
    this.event = "message";
  }
  finish() {
    if (this.buffer) this.push("\n");
    this.dispatch();
  }
}
export async function readSSE(
  response: Response,
  emit: (event: StreamEvent) => void,
) {
  if (!response.body) throw new Error("响应为空");
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  const parser = new SSEParser(emit);
  let completed = false;
  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      parser.push(decoder.decode(value, { stream: true }));
    }
    parser.push(decoder.decode());
    parser.finish();
    completed = true;
  } finally {
    if (!completed) await reader.cancel().catch(() => {});
    reader.releaseLock();
  }
}
