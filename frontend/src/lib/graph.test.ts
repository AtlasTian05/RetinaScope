import { describe, it, expect } from "vitest";
import {
  adjacency,
  expandScope,
  scopedEdges,
  fitCamera,
  worldPoint,
  zoomCamera,
} from "./graph";
import type { GraphNode } from "../types";
const nodes = ["a", "b", "c", "isolated"].map((id, i) => ({
  id,
  label: id,
  kind: "disease",
  x: i * 100,
  y: i * 30,
  r: 10,
  active: false,
})) satisfies GraphNode[];
const edges = [
  { source: "a", target: "b" },
  { source: "b", target: "c" },
  { source: "c", target: "a" },
  { source: "bad", target: "c" },
];
describe("medical graph geometry", () => {
  it("deduplicates cyclic frontiers and ignores invalid endpoints", () => {
    const links = adjacency(nodes, edges),
      original = new Set(["a"]),
      next = expandScope(original, links);
    expect([...next]).toEqual(["a", "b", "c"]);
    expect([...original]).toEqual(["a"]);
    expect(expandScope(next, links)).toEqual(next);
    expect(links.get("isolated")?.size).toBe(0);
    expect(scopedEdges(edges, next)).toHaveLength(3);
    expect(edges[0].source).toBe("a");
  });
  it("fits empty and coincident data without invalid transforms", () => {
    for (const points of [
      [],
      [{ x: 0, y: 0 }],
      [
        { x: 5, y: 5 },
        { x: 5, y: 5 },
      ],
    ]) {
      const camera = fitCamera(points, 358, 400);
      expect(Object.values(camera).every(Number.isFinite)).toBe(true);
      expect(camera.k).toBeGreaterThan(0);
    }
  });
  it("keeps the pointer world coordinate fixed during zoom", () => {
    const camera = { x: 60, y: -20, k: 0.8 },
      pointer = { x: 90, y: 160 };
    const next = zoomCamera(camera, pointer, 1.5);
    expect(worldPoint(pointer, next).x).toBeCloseTo(
      worldPoint(pointer, camera).x,
    );
    expect(worldPoint(pointer, next).y).toBeCloseTo(
      worldPoint(pointer, camera).y,
    );
    expect(zoomCamera(camera, pointer, 100).k).toBe(3);
  });
});
