import {
  ref,
  shallowRef,
  triggerRef,
  onMounted,
  onBeforeUnmount,
  watch,
  type Ref,
} from "vue";
import {
  forceSimulation,
  forceLink,
  forceManyBody,
  forceCollide,
  forceX,
  forceY,
  type Simulation,
  type SimulationNodeDatum,
} from "d3-force";
import type { GraphNode, MedicalGraph } from "../types";
import {
  fitCamera,
  scopedEdges,
  zoomCamera,
  type Camera,
  type Point,
} from "../lib/graph";
export interface LayoutNode extends GraphNode, SimulationNodeDatum {
  x: number;
  y: number;
}

export function useGraphLayout(
  host: Ref<HTMLElement | null>,
  enabled: Ref<boolean>,
) {
  const nodes = shallowRef<LayoutNode[]>([]);
  const camera = ref<Camera>({ x: 0, y: 0, k: 1 });
  const size = ref({ width: 800, height: 570 });
  const moving = ref(false),
    framing = ref(false),
    reduced = ref(false);
  let all: LayoutNode[] = [],
    edges: MedicalGraph["edges"] = [],
    scope = new Set<string>();
  let simulation: Simulation<LayoutNode, undefined> | undefined;
  let layoutFrame = 0,
    cameraFrame = 0,
    autoFit = true,
    disposed = false;
  let observer: ResizeObserver | undefined,
    preference: MediaQueryList | undefined;
  const seeds = new Map<string, Point>();
  function cancelCamera() {
    cancelAnimationFrame(cameraFrame);
    cameraFrame = 0;
    framing.value = false;
  }
  function stop() {
    cancelAnimationFrame(layoutFrame);
    layoutFrame = 0;
    cancelCamera();
    simulation?.stop();
    moving.value = false;
  }
  function setCamera(target: Camera, animate = true) {
    cancelCamera();
    if (reduced.value || !animate || !enabled.value) {
      camera.value = target;
      return;
    }
    framing.value = true;
    const start = { ...camera.value },
      time = performance.now();
    function frame(now: number) {
      if (disposed) return;
      const progress = Math.min(1, (now - time) / 320),
        t = 1 - (1 - progress) ** 3;
      camera.value = {
        x: start.x + (target.x - start.x) * t,
        y: start.y + (target.y - start.y) * t,
        k: start.k + (target.k - start.k) * t,
      };
      if (progress < 1) cameraFrame = requestAnimationFrame(frame);
      else {
        cameraFrame = 0;
        framing.value = false;
      }
    }
    cameraFrame = requestAnimationFrame(frame);
  }
  function fit(animate = true) {
    setCamera(
      fitCamera(nodes.value, size.value.width, size.value.height),
      animate,
    );
  }
  function settle() {
    if (!simulation || !enabled.value || document.hidden || disposed) return;
    cancelAnimationFrame(layoutFrame);
    if (reduced.value) {
      simulation.tick(110);
      triggerRef(nodes);
      moving.value = false;
      if (autoFit) fit(false);
      return;
    }
    moving.value = true;
    function frame() {
      if (!simulation || disposed) return;
      simulation.tick();
      triggerRef(nodes);
      if (simulation.alpha() > 0.008)
        layoutFrame = requestAnimationFrame(frame);
      else {
        layoutFrame = 0;
        moving.value = false;
        if (autoFit) fit();
      }
    }
    layoutFrame = requestAnimationFrame(frame);
  }
  function rebuild(animate = false) {
    stop();
    nodes.value = all.filter((n) => scope.has(n.id));
    const links = scopedEdges(edges, scope).map((e) => ({ ...e }));
    const framingScale = fitCamera(
      nodes.value,
      size.value.width,
      size.value.height,
    ).k;
    simulation = forceSimulation(nodes.value)
      .stop()
      .alphaDecay(0.075)
      .force(
        "link",
        forceLink<LayoutNode, { source: string; target: string }>(links)
          .id((n) => n.id)
          .distance(145)
          .strength(0.28),
      )
      .force("charge", forceManyBody().strength(-650))
      .force(
        "collision",
        forceCollide<LayoutNode>()
          .radius((n) => Math.max(32, n.label.length * 5.5 + 12) / framingScale)
          .iterations(3),
      )
      .force("x", forceX<LayoutNode>((n) => seeds.get(n.id)!.x).strength(0.018))
      .force(
        "y",
        forceY<LayoutNode>((n) => seeds.get(n.id)!.y).strength(0.018),
      );
    simulation.tick(reduced.value ? 110 : 8);
    triggerRef(nodes);
    if (autoFit) fit(animate);
    settle();
  }
  function setGraph(data: MedicalGraph, ids?: Set<string>) {
    stop();
    seeds.clear();
    all = data.nodes.map((n) => {
      seeds.set(n.id, { x: n.x, y: n.y });
      return { ...n };
    });
    edges = data.edges.map((e) => ({ ...e }));
    scope = ids ?? new Set(all.map((n) => n.id));
    autoFit = true;
    rebuild();
  }
  function setScope(ids: Set<string>) {
    const previous = scope;
    const byId = new Map(all.map((node) => [node.id, node]));
    // Reveal only real neighbors, starting new glyphs near an already visible parent.
    for (const [index, node] of all.entries()) {
      if (previous.has(node.id) || !ids.has(node.id)) continue;
      const link = edges.find(
        (edge) =>
          (edge.source === node.id && previous.has(edge.target)) ||
          (edge.target === node.id && previous.has(edge.source)),
      );
      const parent =
        link && byId.get(link.source === node.id ? link.target : link.source);
      if (parent) {
        node.x = parent.x + Math.cos(index * 2.4) * 45;
        node.y = parent.y + Math.sin(index * 2.4) * 45;
        node.vx = node.vy = 0;
      }
    }
    scope = new Set(ids);
    autoFit = true;
    rebuild(true);
  }
  function reset() {
    for (const n of all) {
      Object.assign(n, seeds.get(n.id));
      n.vx = n.vy = 0;
      n.fx = n.fy = null;
    }
    autoFit = true;
    rebuild();
  }
  function manual() {
    cancelCamera();
    autoFit = false;
  }
  function zoom(
    factor: number,
    point = { x: size.value.width / 2, y: size.value.height / 2 },
  ) {
    manual();
    camera.value = zoomCamera(camera.value, point, factor);
  }
  function dragNode(id: string, point: Point) {
    manual();
    const node = all.find((n) => n.id === id);
    if (!node) return;
    node.fx = node.x = point.x;
    node.fy = node.y = point.y;
    triggerRef(nodes);
    simulation?.alpha(0.45);
    settle();
  }
  function release(id: string) {
    const node = all.find((n) => n.id === id);
    if (node) node.fx = node.fy = null;
    simulation?.alpha(0.3);
    settle();
  }
  function visibility() {
    if (document.hidden) stop();
    else settle();
  }
  function motionChange() {
    reduced.value = preference?.matches ?? false;
    if (reduced.value) {
      stop();
      simulation?.alpha(1);
      settle();
    }
  }
  watch(enabled, (value) => {
    if (value) {
      if (autoFit) fit(false);
      settle();
    } else stop();
  });
  onMounted(() => {
    preference = window.matchMedia("(prefers-reduced-motion: reduce)");
    reduced.value = preference.matches;
    preference.addEventListener("change", motionChange);
    document.addEventListener("visibilitychange", visibility);
    observer = new ResizeObserver(([entry]) => {
      if (!entry || !enabled.value) return;
      const { width, height } =
        host.value?.querySelector("svg")?.getBoundingClientRect() ??
        entry.contentRect;
      if (!width || !height) return;
      const old = size.value;
      size.value = { width, height };
      if (autoFit) fit(false);
      else
        camera.value = {
          ...camera.value,
          x: camera.value.x + (width - old.width) / 2,
          y: camera.value.y + (height - old.height) / 2,
        };
    });
    if (host.value) observer.observe(host.value);
  });
  onBeforeUnmount(() => {
    disposed = true;
    stop();
    observer?.disconnect();
    preference?.removeEventListener("change", motionChange);
    document.removeEventListener("visibilitychange", visibility);
  });
  return {
    nodes,
    camera,
    size,
    moving,
    framing,
    reduced,
    setGraph,
    setScope,
    reset,
    zoom,
    manual,
    dragNode,
    release,
    stop,
    fit,
  };
}
