import { type Locator } from "@playwright/test";
import { test, expect } from "./fixtures";
async function contrast(locator: Locator, property = "color", minimum = 4.5) {
  const colors = await locator.evaluate((element, prop) => {
    const style = getComputedStyle(element);
    let background = style.backgroundColor;
    let ancestor: Element | null = element;
    while (
      background === "rgba(0, 0, 0, 0)" &&
      (ancestor = ancestor.parentElement)
    )
      background = getComputedStyle(ancestor).backgroundColor;
    return [style.getPropertyValue(prop), background];
  }, property);
  const luminance = (color: string) => {
    const channels = color
      .match(/[\d.]+/g)!
      .slice(0, 3)
      .map(Number)
      .map((n) => {
        const s = n / 255;
        return s <= 0.04045 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
      });
    return channels.reduce(
      (sum, value, i) => sum + value * [0.2126, 0.7152, 0.0722][i],
      0,
    );
  };
  const levels = colors.map(luminance).sort((a, b) => b - a);
  expect((levels[0] + 0.05) / (levels[1] + 0.05)).toBeGreaterThanOrEqual(
    minimum,
  );
}
for (const width of [1440, 800, 390]) {
  test(`continuous product stages and light reading areas at ${width}px`, async ({
    page,
  }) => {
    await page.setViewportSize({ width, height: width === 390 ? 844 : 1000 });
    await page.emulateMedia({ reducedMotion: "reduce" });
    const errors: string[] = [];
    page.on("pageerror", (e) => errors.push(e.message));
    const overflow = async () =>
      expect(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth + 1,
        ),
      ).toBe(true);
    await page.goto("/screening");
    await expect(page.locator(".image-workspace")).toHaveCSS(
      "background-color",
      "rgb(11, 11, 11)",
    );
    await expect(page.locator(".analysis-panel")).toHaveCSS(
      "background-color",
      "rgb(255, 255, 255)",
    );
    await expect(page.locator(".page-heading")).toHaveCSS(
      "background-color",
      "rgb(11, 11, 11)",
    );
    await contrast(page.locator(".page-heading h1"));
    const stage = await page.locator(".screening-layout").boundingBox();
    expect(stage?.x).toBe(0);
    expect(stage?.width).toBe(width);
    const heading = await page.locator(".page-heading").boundingBox();
    expect(stage?.y).toBeCloseTo(heading!.y + heading!.height, 1);
    await contrast(page.locator(".upload-target").first());
    await overflow();
    await page.screenshot({
      path: `test-results/surfaces-screening-${width}.png`,
      fullPage: true,
    });
    await page.goto("/graph");
    await expect(page.locator(".graph-node").first()).toBeVisible();
    await expect(page.locator(".graph-canvas")).toHaveCSS(
      "background-color",
      "rgb(11, 11, 11)",
    );
    await expect(page.locator(".graph-detail")).toHaveCSS(
      "background-color",
      "rgb(255, 255, 255)",
    );
    await contrast(page.locator(".graph-node text").first(), "fill");
    await contrast(page.locator(".graph-scope"));
    await overflow();
    await page.screenshot({
      path: `test-results/surfaces-graph-${width}.png`,
      fullPage: true,
    });
    await page.getByRole("button", { name: "关系表", exact: true }).click();
    await expect(page.locator(".graph-canvas")).toHaveCSS(
      "background-color",
      "rgb(255, 255, 255)",
    );
    await expect(page.locator(".relationship-table")).toBeVisible();
    await overflow();
    await page.goto("/review");
    await expect(page.locator(".page-heading")).toHaveCSS(
      "background-color",
      "rgb(11, 11, 11)",
    );
    await expect(page.locator(".filter-row")).toHaveCSS(
      "background-color",
      "rgb(255, 255, 255)",
    );
    await contrast(page.locator(".page-heading h1"));
    await expect(page.getByLabel("疾病筛选")).toHaveCSS(
      "background-color",
      "rgb(245, 245, 245)",
    );
    await page.getByLabel("疾病筛选").selectOption("G");
    await contrast(page.locator(".inline-range"));
    await expect(page.getByLabel("最低评分")).toHaveCSS(
      "color",
      "rgb(22, 22, 22)",
    );
    await overflow();
    await page.screenshot({
      path: `test-results/surfaces-review-${width}.png`,
      fullPage: true,
    });
    await page.goto("/consult");
    await expect(page.locator(".page-heading")).toHaveCSS(
      "background-color",
      "rgb(11, 11, 11)",
    );
    await contrast(page.locator(".page-heading h1"));
    await expect(page.locator(".consult-context")).toHaveCSS(
      "background-color",
      "rgb(255, 255, 255)",
    );
    await expect(page.locator(".composer-wrap")).toHaveCSS(
      "background-color",
      "rgb(255, 255, 255)",
    );
    await expect(page.locator(".chat-messages")).toHaveCSS(
      "background-color",
      "rgb(255, 255, 255)",
    );
    await page.getByRole("button", { name: "病例信息", exact: true }).click();
    await expect(page.locator(".clinical-form")).toBeVisible();
    await contrast(page.locator(".clinical-form label").first());
    await contrast(page.locator(".composer-meta"));
    await expect(page.locator(".clinical-form input").first()).toHaveCSS(
      "color",
      "rgb(22, 22, 22)",
    );
    await page.getByLabel("咨询问题").fill("眼底检查");
    await page.getByRole("button", { name: "发送", exact: true }).click();
    await expect(page.getByRole("dialog")).toHaveCSS(
      "background-color",
      "rgb(255, 255, 255)",
    );
    await page.getByRole("button", { name: "取消", exact: true }).click();
    await overflow();
    await page.screenshot({
      path: `test-results/surfaces-consult-${width}.png`,
      fullPage: true,
    });
    expect(errors).toEqual([]);
  });
}
