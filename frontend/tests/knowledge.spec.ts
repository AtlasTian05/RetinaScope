import { test, expect } from "./fixtures";
async function settle(page: import("@playwright/test").Page) {
  await expect(page.locator(".graph-canvas > svg")).toHaveAttribute(
    "data-moving",
    "false",
  );
}
test("graph: force response, focus, expansion, reset and keyboard navigation", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto("/graph");
  const node = page.locator('[data-node-id="Glaucoma"]');
  await expect(node).toBeVisible();
  await settle(page);
  const allCount = await page.locator(".graph-node").count();
  expect(allCount).toBe(33);
  await node.focus();
  await page.keyboard.press("Enter");
  await expect(page.locator(".graph-detail h2")).toHaveText("青光眼");
  await expect(node).toHaveAttribute("aria-pressed", "true");
  await page.getByRole("button", { name: "聚焦", exact: true }).click();
  await settle(page);
  const focusedCount = await page.locator(".graph-node").count();
  expect(focusedCount).toBeLessThan(allCount);
  await page.getByRole("button", { name: "关系表", exact: true }).click();
  await expect(page.locator(".relationship-table")).toBeVisible();
  await page.getByRole("button", { name: "图谱", exact: true }).click();
  await expect(page.locator(".graph-node")).toHaveCount(focusedCount);
  await page.getByRole("button", { name: "展开", exact: true }).click();
  await settle(page);
  expect(await page.locator(".graph-node").count()).toBeGreaterThan(
    focusedCount,
  );
  await page.getByRole("button", { name: "全览", exact: true }).click();
  await settle(page);
  await expect(page.locator(".graph-node")).toHaveCount(allCount);
  const neighbor = page.locator('[data-node-id="Family History"]');
  const before = await neighbor.getAttribute("transform"),
    box = await node.boundingBox();
  if (!box) throw Error("Missing graph node");
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  await page.mouse.down();
  await page.mouse.move(
    box.x + box.width / 2 + 70,
    box.y + box.height / 2 + 30,
    { steps: 8 },
  );
  await page.mouse.up();
  await settle(page);
  expect(await neighbor.getAttribute("transform")).not.toBe(before);
  await expect(page.locator(".graph-node")).toHaveCount(allCount);
  const canvas = await page.locator(".graph-canvas > svg").boundingBox();
  if (!canvas) throw Error("Missing graph canvas");
  const pointer = {
    x: Math.floor(canvas.x + canvas.width * 0.7),
    y: Math.floor(canvas.y + canvas.height * 0.6),
  };
  const graphPoint = () =>
    page.locator(".graph-canvas > svg > g").evaluate((group, p) => {
      const local = new DOMPoint(p.x, p.y).matrixTransform(
        (group as SVGGraphicsElement).getScreenCTM()!.inverse(),
      );
      return { x: local.x, y: local.y };
    }, pointer);
  const atPointer = await graphPoint();
  const transformBefore = await page
    .locator(".graph-canvas > svg > g")
    .getAttribute("transform");
  await page.mouse.move(pointer.x, pointer.y);
  await page.mouse.wheel(0, -140);
  await expect(page.locator(".graph-canvas > svg > g")).not.toHaveAttribute(
    "transform",
    transformBefore!,
  );
  const afterZoom = await graphPoint();
  expect(afterZoom.x).toBeCloseTo(atPointer.x, 2);
  expect(afterZoom.y).toBeCloseTo(atPointer.y, 2);
  await page.getByRole("button", { name: "放大图谱", exact: true }).click();
  await page.getByRole("button", { name: "重置视图", exact: true }).click();
  await settle(page);
  await page.screenshot({
    path: "test-results/graph-dynamic-desktop.png",
    fullPage: true,
  });
  await page.getByRole("link", { name: "影像复核", exact: true }).click();
  expect(errors).toEqual([]);
});
test("graph: mobile targets, finite reduced motion and evidence search", async ({
  page,
}) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/graph");
  await expect(page.locator(".graph-node").first()).toBeVisible();
  await settle(page);
  const count = await page.locator(".graph-node").count();
  expect(count).toBeLessThan(33);
  const hit = await page.locator(".node-hit").first().boundingBox();
  expect(hit?.width).toBeGreaterThanOrEqual(43);
  const transforms = await page
    .locator(".graph-node")
    .evaluateAll((ns) => ns.map((n) => n.getAttribute("transform")));
  await page.getByLabel("搜索医学图谱").fill("青光眼");
  await page.getByRole("button", { name: "检索", exact: true }).click();
  await expect(page.locator(".evidence")).toBeVisible();
  expect(
    await page
      .locator(".graph-node")
      .evaluateAll((ns) => ns.map((n) => n.getAttribute("transform"))),
  ).toEqual(transforms);
  await page.getByRole("button", { name: "清除搜索" }).click();
  await page.getByRole("button", { name: "全览", exact: true }).click();
  await settle(page);
  await expect(page.locator(".graph-node")).toHaveCount(33);
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth + 1,
    ),
  ).toBe(true);
  await page.getByRole("button", { name: "聚焦", exact: true }).click();
  await page.screenshot({
    path: "test-results/graph-dynamic-mobile.png",
    fullPage: true,
  });
});
