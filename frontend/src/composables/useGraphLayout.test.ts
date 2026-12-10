import { mount } from "@vue/test-utils";
import { defineComponent, ref, nextTick } from "vue";
import { describe, it, expect, vi, afterEach } from "vitest";
import { useGraphLayout } from "./useGraphLayout";
import type { MedicalGraph } from "../types";
const data: MedicalGraph = {
  nodes: [
    {
      id: "a",
      label: "疾病",
      kind: "disease",
      x: 0,
      y: 0,
      r: 8,
      active: false,
    },
    { id: "b", label: "检查", kind: "test", x: 200, y: 0, r: 8, active: false },
  ],
  edges: [{ source: "a", target: "b" }],
};
afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});
function setup(reduced = true) {
  const remove = vi.fn(),
    disconnect = vi.fn(),
    request = vi.fn(() => 12),
    cancel = vi.fn();
  vi.stubGlobal("matchMedia", () => ({
    matches: reduced,
    addEventListener: vi.fn(),
    removeEventListener: remove,
  }));
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      disconnect = disconnect;
    },
  );
  vi.stubGlobal("requestAnimationFrame", request);
  vi.stubGlobal("cancelAnimationFrame", cancel);
  const enabled = ref(true);
  let graph!: ReturnType<typeof useGraphLayout>;
  const wrapper = mount(
    defineComponent({
      setup() {
        graph = useGraphLayout(ref(null), enabled);
        return () => null;
      },
    }),
  );
  return { graph, enabled, wrapper, remove, disconnect, request, cancel };
}
describe("bounded force lifecycle", () => {
  it("settles reduced-motion layout without animation and does not mutate API data", () => {
    const { graph, wrapper, request } = setup();
    graph.setGraph(data);
    expect(graph.moving.value).toBe(false);
    expect(request).not.toHaveBeenCalled();
    expect(data.nodes[0].x).toBe(0);
    expect(data.edges[0].source).toBe("a");
    expect(
      graph.nodes.value.every(
        (n) => Number.isFinite(n.x) && Number.isFinite(n.y),
      ),
    ).toBe(true);
    const initial = graph.nodes.value.map((n) => [n.x, n.y]);
    graph.dragNode("a", { x: 90, y: 80 });
    expect(graph.nodes.value[0].fx).toBe(90);
    graph.release("a");
    expect(graph.nodes.value[0].fx).toBeNull();
    graph.reset();
    expect(graph.nodes.value.map((n) => [n.x, n.y])).toEqual(initial);
    graph.setScope(new Set(["a"]));
    expect(graph.nodes.value).toHaveLength(1);
    wrapper.unmount();
  });
  it("cancels live frames, media handlers and resize observers on unmount", () => {
    const { graph, wrapper, request, cancel, remove, disconnect } =
      setup(false);
    graph.setGraph(data);
    expect(request).toHaveBeenCalled();
    wrapper.unmount();
    expect(cancel).toHaveBeenCalledWith(12);
    expect(remove).toHaveBeenCalled();
    expect(disconnect).toHaveBeenCalled();
  });
  it("stops live motion while in table mode or while the document is hidden", async () => {
    const { graph, enabled, wrapper } = setup(false);
    graph.setGraph(data);
    expect(graph.moving.value).toBe(true);
    enabled.value = false;
    await nextTick();
    expect(graph.moving.value).toBe(false);
    enabled.value = true;
    await nextTick();
    expect(graph.moving.value).toBe(true);
    vi.spyOn(document, "hidden", "get").mockReturnValue(true);
    document.dispatchEvent(new Event("visibilitychange"));
    expect(graph.moving.value).toBe(false);
    wrapper.unmount();
  });
});
