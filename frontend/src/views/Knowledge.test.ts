import { mount, flushPromises } from "@vue/test-utils";
import { createPinia } from "pinia";
import { describe, it, expect, vi, afterEach } from "vitest";
import Knowledge from "./Knowledge.vue";
import { api } from "../lib/api";
vi.mock("../lib/api", () => ({
  api: vi.fn(),
  message: (e: Error) => e.message,
}));
const graph = {
  nodes: [
    {
      id: "a",
      label: "青光眼",
      kind: "disease",
      x: 50,
      y: 50,
      r: 10,
      active: true,
    },
    {
      id: "b",
      label: "眼压",
      kind: "test",
      x: 200,
      y: 60,
      r: 10,
      active: false,
    },
    {
      id: "c",
      label: "年龄",
      kind: "risk",
      x: 300,
      y: 100,
      r: 10,
      active: false,
    },
  ],
  edges: [
    { source: "a", target: "b" },
    { source: "b", target: "c" },
  ],
};
function setup(search?: Promise<unknown>) {
  vi.stubGlobal("matchMedia", (q: string) => ({
    matches: q.includes("reduced-motion"),
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  }));
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      disconnect() {}
    },
  );
  vi.stubGlobal(
    "requestAnimationFrame",
    vi.fn(() => 1),
  );
  vi.stubGlobal("cancelAnimationFrame", vi.fn());
  vi.mocked(api).mockImplementation((path) => {
    if (path.startsWith("/graph")) return Promise.resolve(graph);
    if (path === "/knowledge/search")
      return search ?? Promise.resolve({ results: [] });
    return Promise.resolve({ retrieval: { documents: 8, mode: "lexical" } });
  });
  return mount(Knowledge, { global: { plugins: [createPinia()] } });
}
afterEach(() => {
  vi.unstubAllGlobals();
  vi.clearAllMocks();
});
describe("medical graph view", () => {
  it("shares keyboard/sidebar selection, preserves active tags and scopes the relationship table", async () => {
    const wrapper = setup();
    await flushPromises();
    const node = wrapper.get('[data-node-id="a"]');
    expect(node.attributes("aria-label")).toContain("当前分析标签");
    expect(node.find(".active-ring").exists()).toBe(true);
    await node.trigger("keydown", { key: "Enter" });
    expect(wrapper.get(".graph-detail h2").text()).toBe("青光眼");
    await wrapper.get(".graph-actions button").trigger("click");
    expect(wrapper.findAll(".graph-node")).toHaveLength(2);
    await wrapper.get(".page-heading button").trigger("click");
    expect(wrapper.findAll("tbody tr")).toHaveLength(1);
    await wrapper.get(".neighbor-list button").trigger("click");
    expect(wrapper.get(".graph-detail h2").text()).toBe("眼压");
    await wrapper.get(".graph-actions button:nth-child(2)").trigger("click");
    expect(wrapper.findAll("tbody tr")).toHaveLength(2);
    wrapper.unmount();
  });
  it("does not restore evidence from an obsolete search after clearing the input", async () => {
    let complete!: (value: unknown) => void;
    const wrapper = setup(
      new Promise((resolve) => {
        complete = resolve;
      }),
    );
    await flushPromises();
    await wrapper.get("input").setValue("青光眼");
    await wrapper.get("form").trigger("submit");
    await wrapper.get("input").setValue("");
    complete({
      results: [
        {
          reference: "R1",
          citation_id: "old",
          source: "old.md",
          title: "过期",
          text: "过期",
          score: 1,
        },
      ],
    });
    await flushPromises();
    expect(wrapper.find(".evidence").exists()).toBe(false);
    wrapper.unmount();
  });
  it("aborts graph loading when leaving the view", async () => {
    const wrapper = setup();
    await flushPromises();
    const request = vi
      .mocked(api)
      .mock.calls.find(([path]) => path.startsWith("/graph"));
    const signal = request?.[1]?.signal;
    wrapper.unmount();
    expect(signal?.aborted).toBe(true);
  });
});
