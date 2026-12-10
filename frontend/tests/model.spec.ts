import { test, expect } from "./fixtures";
import { readFileSync } from "node:fs";
test("real baseline checkpoint: synthetic image upload, eight scores, CAM and analysis-linked graph", async ({
  page,
}) => {
  test.skip(
    !process.env.RETINASCOPE_E2E_API,
    "Requires a disposable backend with local weights",
  );
  await page.goto("/screening");
  const available = await page.evaluate(
    async () =>
      (await (await fetch("/api/v1/capabilities")).json()).inference.available,
  );
  test.skip(!available, "No real checkpoint configured");
  for (const [eye, label] of [
    ["left", "上传左眼"],
    ["right", "上传右眼"],
  ]) {
    const buffer = readFileSync(
      new URL("./fixtures/synthetic.png", import.meta.url),
    );
    await page.getByLabel(label).setInputFiles({
      name: `synthetic-${eye}.png`,
      mimeType: "image/png",
      buffer,
    });
  }
  await page.getByRole("button", { name: "开始分析", exact: true }).click();
  await expect(page.locator(".score-row")).toHaveCount(8, { timeout: 30000 });
  await page.getByRole("button", { name: "生成热力图", exact: true }).click();
  const cam = page.getByAltText("病例级 Grad-CAM 热力图");
  await expect(cam).toBeVisible({ timeout: 30000 });
  expect(
    await cam.evaluate((img: HTMLImageElement) => img.naturalWidth),
  ).toBeGreaterThan(0);
  await expect(cam).toHaveCSS("filter", "none");
  for (const frame of await page.locator(".eye-frame.filled").all()) {
    await expect(frame.locator("img")).toHaveCSS("object-fit", "contain");
    await expect(frame.locator("img")).toHaveCSS("filter", "none");
    const label = await frame.locator(".eye-label").boundingBox();
    const image = await frame.locator("img").boundingBox();
    expect(label!.y + label!.height).toBeLessThanOrEqual(image!.y);
  }
  await page.screenshot({
    path: "test-results/surfaces-real-baseline-cam.png",
    fullPage: true,
  });
  await page.getByRole("link", { name: "医学图谱", exact: true }).click();
  await expect(page.locator(".graph-node.active")).not.toHaveCount(0);
});
