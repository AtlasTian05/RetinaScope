import type { GraphNode, MedicalGraph } from "../types";
export type Edge = MedicalGraph["edges"][number];
export type Camera = { x: number; y: number; k: number };
export type Point = { x: number; y: number };

export function adjacency(nodes: GraphNode[], edges: Edge[]) {
  const result = new Map(nodes.map((n) => [n.id, new Set<string>()]));
  for (const { source, target } of edges) {
    if (!result.has(source) || !result.has(target)) continue;
    result.get(source)!.add(target);
    result.get(target)!.add(source);
  }
  return result;
}
export function expandScope(ids: Set<string>, links: Map<string, Set<string>>) {
  const next = new Set(ids);
  for (const id of ids)
    for (const neighbor of links.get(id) ?? []) next.add(neighbor);
  return next;
}
export function scopedEdges(edges: Edge[], ids: Set<string>) {
  return edges.filter((e) => ids.has(e.source) && ids.has(e.target));
}
export function fitCamera(
  points: Point[],
  width: number,
  height: number,
): Camera {
  if (!points.length) return { x: width / 2, y: height / 2, k: 1 };
  const xs = points.map((p) => p.x),
    ys = points.map((p) => p.y);
  const minX = Math.min(...xs),
    maxX = Math.max(...xs);
  const minY = Math.min(...ys),
    maxY = Math.max(...ys);
  const k = Math.min(
    1.6,
    Math.max(
      0.12,
      Math.min(
        Math.max(80, width - 144) / Math.max(160, maxX - minX),
        Math.max(80, height - 156) / Math.max(160, maxY - minY),
      ),
    ),
  );
  return {
    x: width / 2 - ((minX + maxX) / 2) * k,
    y: (height - 24) / 2 - ((minY + maxY) / 2) * k,
    k,
  };
}
export function worldPoint(p: Point, c: Camera): Point {
  return { x: (p.x - c.x) / c.k, y: (p.y - c.y) / c.k };
}
export function zoomCamera(c: Camera, point: Point, factor: number): Camera {
  const k = Math.max(0.12, Math.min(3, c.k * factor));
  const world = worldPoint(point, c);
  return { x: point.x - world.x * k, y: point.y - world.y * k, k };
}
