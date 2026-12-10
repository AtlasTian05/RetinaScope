import { describe, it, expect } from "vitest";
import { SSEParser, readSSE } from "./sse";
describe("SSE framing", () => {
  it("handles every split boundary, CRLF, comments and multiple events", () => {
    const value =
      ': keepalive\r\nevent: delta\r\ndata: {"text":"眼底"}\r\n\r\nevent: done\ndata: {"answer":"完成"}\n\n';
    for (let boundary = 1; boundary < value.length; boundary++) {
      const output: unknown[] = [];
      const parser = new SSEParser((event) => output.push(event));
      parser.push(value.slice(0, boundary));
      parser.push(value.slice(boundary));
      parser.finish();
      expect(output).toEqual([
        { event: "delta", data: { text: "眼底" } },
        { event: "done", data: { answer: "完成" } },
      ]);
    }
  });
  it("handles UTF-8 split one byte at a time", async () => {
    const bytes = new TextEncoder().encode(
      'event: done\ndata: {"answer":"中文答案"}\n\n',
    );
    const stream = new ReadableStream<Uint8Array>({
      start(controller) {
        for (const byte of bytes) controller.enqueue(new Uint8Array([byte]));
        controller.close();
      },
    });
    const output: unknown[] = [];
    await readSSE(new Response(stream), (event) => output.push(event));
    expect(output).toEqual([{ event: "done", data: { answer: "中文答案" } }]);
  });
  it("rejects invalid data instead of silently completing", () => {
    const parser = new SSEParser(() => {});
    expect(() => parser.push("data: invalid\n\n")).toThrow();
  });
});
