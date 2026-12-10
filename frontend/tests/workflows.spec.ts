import { test, expect } from "./fixtures";
const png = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jp1sAAAAASUVORK5CYII=",
  "base64",
);
const image = { name: "synthetic.png", mimeType: "image/png", buffer: png };
const labels = ["N", "D", "G", "C", "A", "H", "M", "O"];
const answer =
  "信息不足，建议眼科检查评估。[R1]\n\n本回答仅为 AI 辅助建议，不能替代专业医生面诊、检查和最终医疗判断。";

test("real app: navigation, local image storage, lexical evidence, responsive layout", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: "洞见细微。 看见更多。" }),
  ).toBeVisible();
  await page.screenshot({
    path: "test-results/home-desktop.png",
    fullPage: true,
  });
  await page.getByRole("link", { name: "开始筛查" }).click();
  await expect(
    page.getByRole("heading", { name: "眼底筛查", exact: true }),
  ).toBeVisible();
  await page.getByLabel("上传左眼").setInputFiles(image);
  await page.getByLabel("上传右眼").setInputFiles(image);
  await page.getByRole("button", { name: "保存影像" }).click();
  await expect(page.getByText("左眼 · 质量待复核")).toBeVisible();
  const available = await page.evaluate(
    async () =>
      (await (await fetch("/api/v1/capabilities")).json()).inference.available,
  );
  if (available)
    await expect(page.getByRole("button", { name: "开始分析" })).toBeEnabled();
  else
    await expect(page.getByRole("button", { name: "开始分析" })).toBeDisabled();
  await page.screenshot({
    path: "test-results/screening-desktop.png",
    fullPage: true,
  });
  await page.getByRole("link", { name: "医学图谱", exact: true }).click();
  await page.getByLabel("搜索医学图谱").fill("青光眼");
  await page.getByRole("button", { name: "检索", exact: true }).click();
  await expect(page.locator(".evidence")).toBeVisible();
  await page.locator(".evidence summary").click();
  await expect(page.locator(".evidence article").first()).toContainText(
    "glaucoma.md",
  );
  await page.getByRole("button", { name: "关系表", exact: true }).click();
  await expect(page.locator(".relationship-table")).toBeVisible();
  await page.getByRole("button", { name: "图谱", exact: true }).click();
  await page.screenshot({
    path: "test-results/graph-desktop.png",
    fullPage: true,
  });
  await page.getByRole("link", { name: "影像复核", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "暂无复核记录" }),
  ).toBeVisible();
  await page.getByRole("link", { name: "AI 咨询", exact: true }).click();
  await expect(page.getByLabel("咨询问题")).toBeVisible();
  await page.getByLabel("咨询问题").fill("眼底检查");
  await page.getByRole("button", { name: "发送", exact: true }).click();
  await expect(page.getByRole("dialog")).toContainText("云端处理");
  await page.getByRole("button", { name: "取消", exact: true }).click();
  await page.setViewportSize({ width: 390, height: 844 });
  for (const path of ["/", "/screening", "/graph", "/review", "/consult"]) {
    await page.goto(path);
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth + 1,
      ),
    ).toBeTruthy();
    await page.screenshot({
      path: `test-results/mobile-${path.slice(1) || "home"}.png`,
      fullPage: true,
    });
  }
  await page.getByRole("button", { name: "展开导航" }).click();
  await expect(
    page.getByRole("link", { name: "医学图谱", exact: true }),
  ).toBeVisible();
  expect(errors).toEqual([]);
});

test("mocked model workflow: scores, CAM, feedback, consultation, export and clear", async ({
  page,
}) => {
  let created = false,
    review = false;
  const messages: any[] = [];
  const prediction = {
    labels,
    probs: [0.1, 0.82, 0.2, 0.1, 0.1, 0.15, 0.1, 0.12],
    preds: [0, 1, 0, 0, 0, 0, 0, 0],
    thresholds: Array(8).fill(0.5),
    model_version: "synthetic-test-only",
    device: "cpu",
    tta_enabled: true,
    inference_ms: 12,
    preprocessing_version: "test",
    scope: "merged_binocular",
  };
  const caseItem = {
    id: "test-case",
    title: "",
    created_at: "2026-01-01T00:00:00Z",
    quality: {
      left: { overall: "ok", checks: [] },
      right: { overall: "ok", checks: [] },
    },
    images: {
      left: "/api/v1/cases/test-case/images/left",
      right: "/api/v1/cases/test-case/images/right",
    },
  };
  const analysis = {
    id: "test-analysis",
    case_id: "test-case",
    created_at: "2026-01-01T00:00:00Z",
    result: prediction,
    cams: {},
  };
  const evidence = [
    {
      reference: "R1",
      citation_id: "synthetic-evidence",
      source: "glaucoma.md",
      title: "参考材料",
      text: "离线测试材料",
      score: 1,
    },
  ];
  await page.route("**/api/v1/**", async (route) => {
    const request = route.request(),
      url = new URL(request.url()),
      path = url.pathname.replace("/api/v1", ""),
      method = request.method();
    const json = (body: any, status = 200) =>
      route.fulfill({
        status,
        contentType: "application/json",
        body: JSON.stringify(body),
      });
    if (path === "/capabilities")
      return json({
        inference: { available: true, device: "cpu" },
        retrieval: { mode: "lexical", documents: 8 },
        generation: { configured: true, provider: "deepseek", model: "test" },
        samples: false,
      });
    if (
      path.includes("/images/") ||
      (path.endsWith("/cam/D") && method === "GET")
    )
      return route.fulfill({ contentType: "image/png", body: png });
    if (path === "/cases" && method === "GET")
      return json({ items: created ? [caseItem] : [], total: created ? 1 : 0 });
    if (path === "/cases" && method === "POST") {
      created = true;
      return json(caseItem, 201);
    }
    if (path === "/cases/test-case/analyses") return json(analysis, 201);
    if (path === "/cases/test-case")
      return json({ ...caseItem, analyses: [analysis] });
    if (path === "/analyses/test-analysis/cam/D")
      return json({ url: "/api/v1/analyses/test-analysis/cam/D" });
    if (path === "/analyses/test-analysis") return json(analysis);
    if (path === "/feedback") {
      review = true;
      return json({ id: "test-review" }, 201);
    }
    if (path === "/reviews")
      return json({
        total: review ? 1 : 0,
        items: review
          ? [
              {
                id: "test-review",
                analysis_id: analysis.id,
                created_at: analysis.created_at,
                correct: true,
                flagged: false,
                confidence: 3,
                comment: "离线复核",
                result: prediction,
              },
            ]
          : [],
      });
    if (path === "/conversations" && method === "POST")
      return json(
        {
          id: "test-conversation",
          case_id: "test-case",
          analysis_id: "test-analysis",
        },
        201,
      );
    if (path === "/conversations/test-conversation")
      return json({
        id: "test-conversation",
        case_id: "test-case",
        analysis_id: "test-analysis",
        messages,
      });
    if (path.endsWith("/stream")) {
      messages.push(
        {
          role: "user",
          content: JSON.parse(request.postData()!).question,
          evidence: [],
        },
        { role: "assistant", content: answer, evidence },
      );
      return route.fulfill({
        contentType: "text/event-stream",
        body: `event: evidence\ndata: ${JSON.stringify({ results: evidence })}\n\nevent: delta\ndata: ${JSON.stringify({ text: answer })}\n\nevent: done\ndata: ${JSON.stringify({ answer })}\n\n`,
      });
    }
    if (path.endsWith("/messages") && method === "DELETE") {
      messages.length = 0;
      return route.fulfill({ status: 204 });
    }
    if (path.endsWith("/export"))
      return route.fulfill({
        contentType: "text/plain",
        headers: { "Content-Disposition": 'attachment; filename="test.txt"' },
        body: answer,
      });
    return route.continue();
  });
  await page.goto("/screening");
  await page.getByLabel("上传左眼").setInputFiles(image);
  await page.getByLabel("上传右眼").setInputFiles(image);
  await page.getByRole("button", { name: "开始分析" }).click();
  await expect(
    page.getByRole("heading", { name: "影像待复核", exact: true }),
  ).toBeVisible();
  await expect(page.locator(".score-row")).toHaveCount(8);
  await page.getByRole("button", { name: "生成热力图" }).click();
  await expect(page.getByAltText("病例级 Grad-CAM 热力图")).toBeVisible();
  await expect(page.locator(".image-workspace")).toHaveCSS(
    "background-color",
    "rgb(11, 11, 11)",
  );
  await expect(page.getByAltText("病例级 Grad-CAM 热力图")).toHaveCSS(
    "filter",
    "none",
  );
  await expect(page.locator(".analysis-panel")).toHaveCSS(
    "background-color",
    "rgb(255, 255, 255)",
  );
  await page.screenshot({
    path: "test-results/surfaces-screening-populated.png",
    fullPage: true,
  });
  await page.getByRole("button", { name: "复核记录" }).click();
  await page.getByLabel("备注").fill("离线复核");
  await page.getByRole("button", { name: "保存", exact: true }).click();
  await page.getByRole("link", { name: "影像复核", exact: true }).click();
  await expect(page.locator(".review-table tbody tr")).toHaveCount(1);
  await page.getByRole("button", { name: "展开记录" }).click();
  await expect(page.getByText("离线复核", { exact: true })).toBeVisible();
  await expect(page.locator(".review-table thead")).toHaveCSS(
    "background-color",
    "rgb(255, 255, 255)",
  );
  await expect(page.locator(".review-table tbody")).toHaveCSS(
    "background-color",
    "rgb(255, 255, 255)",
  );
  await page.screenshot({
    path: "test-results/surfaces-review-populated.png",
    fullPage: true,
  });
  await page.getByRole("button", { name: "查看影像" }).click();
  await page.getByRole("button", { name: "关联咨询" }).click();
  await page.getByLabel("咨询问题").fill("需要哪些检查？");
  await page.getByRole("button", { name: "发送", exact: true }).click();
  await page.getByRole("button", { name: "同意并发送" }).click();
  await expect(page.locator(".markdown")).toContainText("建议眼科检查评估");
  await expect(page.locator(".user-content")).toHaveCSS(
    "color",
    "rgb(34, 34, 34)",
  );
  await expect(page.locator(".user-content")).toHaveCSS(
    "background-color",
    "rgb(245, 245, 245)",
  );
  await page.screenshot({
    path: "test-results/surfaces-consult-populated.png",
    fullPage: true,
  });
  await expect(page.locator(".evidence")).toBeVisible();
  await page.getByLabel("导出会话").click();
  const downloaded = page.waitForEvent("download");
  await page.getByRole("button", { name: "TXT", exact: true }).click();
  await downloaded;
  await page.getByRole("button", { name: "清空会话" }).click();
  await expect(page.locator(".chat-message")).toHaveCount(0);
});
