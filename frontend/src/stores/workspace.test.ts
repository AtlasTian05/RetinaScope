import { beforeEach, afterEach, describe, expect, it, vi } from "vitest";
import { createPinia, setActivePinia } from "pinia";
import { headers, setApiKey } from "../lib/api";
import { useWorkspace } from "./workspace";

describe("connection state", () => {
  beforeEach(() => {
    setActivePinia(createPinia());
    setApiKey("working");
  });
  afterEach(() => {
    vi.unstubAllGlobals();
    setApiKey("");
  });
  it("validates a candidate before committing and keeps the working connection on failure", async () => {
    const fetch = vi
      .fn()
      .mockResolvedValueOnce(new Response(JSON.stringify({ old: true })))
      .mockResolvedValueOnce(
        new Response('{"detail":"invalid"}', { status: 401 }),
      )
      .mockResolvedValueOnce(new Response(JSON.stringify({ next: true })));
    vi.stubGlobal("fetch", fetch);
    const store = useWorkspace();
    await store.refresh();
    const previous = store.capabilities;
    await expect(store.connect("bad")).rejects.toThrow("invalid");
    expect(store.capabilities).toBe(previous);
    expect(headers()).toMatchObject({ "X-API-Key": "working" });
    expect(fetch.mock.calls[1][1].headers).toMatchObject({
      "X-API-Key": "bad",
    });
    await store.connect("valid");
    expect(headers()).toMatchObject({ "X-API-Key": "valid" });
    expect(store.capabilities).toEqual({ next: true });
  });
  it("clears stale capabilities on real refresh failure", async () => {
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValueOnce(new Response("{}"))
        .mockRejectedValueOnce(Error("offline")),
    );
    const store = useWorkspace();
    await store.refresh();
    await expect(store.refresh()).rejects.toThrow("offline");
    expect(store.capabilities).toBeNull();
  });
});
