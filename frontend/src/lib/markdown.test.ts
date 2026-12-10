import { describe, it, expect } from "vitest";
import { markdown } from "./markdown";
describe("safe markdown", () => {
  it("renders headings and references", () => {
    expect(markdown("## 检查\n\n参考 [R1]")).toContain("<h2>检查</h2>");
  });
  it("drops HTML, event handlers, images and script links", () => {
    const value = markdown(
      '<img src=x onerror="alert(1)"><script>alert(2)</script>\n\n[link](javascript:alert(1))\n\n![x](https://example.com/tracker.png)',
    );
    expect(value).not.toContain("<script");
    expect(value).not.toContain("<img");
    expect(value).not.toContain("onerror");
    expect(value).not.toContain('href="javascript:');
  });
});

it("rejects nested SVG/MathML, encoded protocols and HTML inside fenced content", () => {
  const value = markdown(
    '<svg><foreignObject><img src=x onerror=alert(1)></foreignObject></svg>\n<math><mtext><table><mglyph><style><!--</style><img title="--><img src=1 onerror=alert(1)>">\n\n[x](java&#x73;cript:alert(1))\n\n```html\n<script>alert(1)</script>\n```',
  );
  const element = document.createElement("div");
  element.innerHTML = value;
  expect(element.querySelector("svg, math, img, script, iframe")).toBeNull();
  for (const link of element.querySelectorAll("a"))
    expect(link.getAttribute("href") || "").not.toMatch(/^javascript:/i);
});
