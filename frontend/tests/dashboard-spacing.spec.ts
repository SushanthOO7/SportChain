import { test, expect } from "@playwright/test";

for (const width of [1440, 1280, 1024, 390]) {
  test(`populated overview keeps labels readable at ${width}px`, async ({
    page,
  }) => {
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.setViewportSize({ width, height: 900 });
    await page.route("**/api/overview", (route) =>
      route.fulfill({
        json: {
          registered: 1,
          transit: 1,
          sold: 0,
          attested: 0,
          documents: 0,
          batches: 1,
          distribution: [{ label: "manufacturer", count: 1 }],
          activity: [
            "TransferInitiated",
            "ProductRegistered",
            "BatchRegistered",
          ].map((event, i) => ({
            event,
            productId: "0x1234567890123456789012345678901234567890",
            timestamp: 1794787200,
            transactionHash: `event-${i}`,
            args: {},
          })),
        },
      }),
    );
    await page.goto("/");
    await expect(page.locator(".activity-list li")).toHaveCount(3);
    await page.evaluate(() => document.fonts.ready);
    const geometry = await page.evaluate(() => {
      const rail = [...document.querySelectorAll(".organization-rail > a")];
      const rows = [
        ...document.querySelectorAll(".activity-panel .activity-list li"),
      ];
      return {
        overflow: document.documentElement.scrollWidth > innerWidth,
        readableLinks: rail.every((a) => a.scrollWidth <= a.clientWidth + 1),
        stackedActivity: rows.every(
          (row, i) =>
            i === 0 ||
            row.getBoundingClientRect().top >=
              rows[i - 1].getBoundingClientRect().bottom,
        ),
        readableActivity: rows.every(
          (row) => row.scrollWidth <= row.clientWidth + 1,
        ),
      };
    });
    expect(geometry).toEqual({
      overflow: false,
      readableLinks: true,
      stackedActivity: true,
      readableActivity: true,
    });
    await page.screenshot({
      path: `/tmp/overview-spacing-${width}.png`,
      fullPage: true,
      animations: "disabled",
    });
  });
}
