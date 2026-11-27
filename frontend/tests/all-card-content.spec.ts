import { test, expect } from "@playwright/test";
import { populatedRegistry } from "./helpers/populated";

for (const width of [1440, 1024, 390]) {
  test(`populated cards contain long content at ${width}px`, async ({
    page,
  }) => {
    await page.setViewportSize({ width, height: 1000 });
    await populatedRegistry(page);
    for (const route of [
      "/",
      "/manufacturer",
      "/distributor",
      "/retailer",
      "/certifier",
      "/admin",
      "/lookup/0xpair",
    ]) {
      await page.goto(route);
      await expect(page.locator("main h1")).toBeVisible();
      await page.getByRole("button", { name: "Connect wallet" }).click();
      await expect(page.locator(".wallet-button")).not.toContainText(
        "Connect wallet",
      );
      if (route === "/certifier") {
        await page
          .getByRole("textbox", { name: "Pair ID or serial" })
          .fill("0xpair");
        await page
          .getByRole("button", { name: "Look up pair", exact: true })
          .click();
        await expect(page.locator(".certifier-pair")).toBeVisible();
      }
      if (route.startsWith("/lookup/")) {
        await page.getByText("Transaction details", { exact: true }).click();
        await expect(
          page.getByRole("button", { name: "Copy transaction hash" }),
        ).toBeVisible();
        expect(
          await page
            .locator(".passport-summary")
            .evaluate((el) => el.getBoundingClientRect().width),
        ).toBeGreaterThan(200);
      }
      const issues = await page.locator("main .panel").evaluateAll((cards) =>
        cards.flatMap((card) => {
          const bounds = card.getBoundingClientRect();
          return [
            ...card.querySelectorAll(
              "button, input, select, textarea, dl, .inventory-item, .selected-product, .sale-product, .document-row, .history-row",
            ),
          ]
            .filter((el) => {
              if (
                el.closest(".table-scroll, .horizontal-scroll") ||
                !el.getClientRects().length ||
                !el.checkVisibility()
              )
                return false;
              const r = el.getBoundingClientRect();
              return (
                r.width > 0 &&
                (r.left < bounds.left - 1 ||
                  r.right > bounds.right + 1 ||
                  r.bottom > bounds.bottom + 1 ||
                  (el.matches("button") &&
                    el.scrollHeight > el.clientHeight + 2))
              );
            })
            .map(
              (el) =>
                `${el.tagName}.${el.className}: ${el.textContent?.trim().slice(0, 70)}`,
            );
        }),
      );
      if (route === "/distributor" || route === "/retailer") {
        for (const name of [
          "Transfer History",
          "Details",
          "Evidence & Documents",
        ]) {
          await page.getByRole("tab", { name, exact: true }).click();
          const selected = page.locator(".selected-passport");
          expect
            .soft(
              await selected.evaluate((el) => {
                const card = el.getBoundingClientRect();
                const content = el
                  .querySelector(".detail-tab-content")!
                  .getBoundingClientRect();
                return (
                  content.bottom <= card.bottom &&
                  content.left >= card.left &&
                  content.right <= card.right
                );
              }),
              `${route} ${name} fits`,
            )
            .toBe(true);
        }
      }
      await page.screenshot({
        path: `/tmp/cards-${route.replaceAll("/", "-") || "overview"}-${width}.png`,
        fullPage: true,
      });
      expect.soft(issues, `${route} at ${width}`).toEqual([]);
      expect
        .soft(
          await page.evaluate(
            () => document.documentElement.scrollWidth <= innerWidth,
          ),
          `${route} horizontal overflow`,
        )
        .toBe(true);
    }
  });
}
