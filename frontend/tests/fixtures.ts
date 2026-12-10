import { test as base, expect } from "@playwright/test";
// Runs before any browser action, including tests that persist real uploads.
export const test = base.extend<{ isolatedAPI: void }>({
  isolatedAPI: [
    async ({ page, request }, use) => {
      const target = process.env.RETINASCOPE_E2E_API;
      const token = process.env.RETINASCOPE_E2E_TOKEN;
      if (!target || !token)
        throw Error(
          "Run npm run test:e2e; a verified disposable backend is required",
        );
      const response = await request.get(target + "/api/v1/__e2e__");
      expect(response.ok(), "Refuse to write to an unverified backend").toBe(
        true,
      );
      expect(await response.json()).toMatchObject({ token, disposable: true });
      await page.route("**/api/v1/**", async (route) => {
        const url = new URL(route.request().url());
        const response = await route.fetch({
          url: target + url.pathname + url.search,
        });
        await route.fulfill({ response });
      });
      await use();
    },
    { auto: true },
  ],
});
export { expect };
