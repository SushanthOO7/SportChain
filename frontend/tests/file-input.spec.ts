import { test, expect } from "@playwright/test";
import { populatedRegistry } from "./helpers/populated";

for (const width of [1440, 390]) {
  test(`file selectors fit and select files at ${width}px`, async ({
    page,
  }) => {
    await page.setViewportSize({ width, height: 1000 });
    await populatedRegistry(page);
    await page.goto("/lookup/0xpair");
    await page.getByRole("button", { name: "Connect wallet" }).click();
    for (const id of ["verify-file", "document-file"]) {
      const input = page.locator(`#${id}`);
      await expect(input).toBeVisible();
      expect(
        await input.evaluate((el) => {
          const style = getComputedStyle(el);
          const button = getComputedStyle(el, "::file-selector-button");
          return (
            parseFloat(button.height) +
              parseFloat(style.paddingTop) +
              parseFloat(style.paddingBottom) +
              parseFloat(style.borderTopWidth) +
              parseFloat(style.borderBottomWidth) <=
            el.clientHeight + 2
          );
        }),
      ).toBe(true);
      await input.setInputFiles({
        name: "product-evidence.txt",
        mimeType: "text/plain",
        buffer: Buffer.from("Footwear evidence"),
      });
      expect(
        await input.evaluate((el) => (el as HTMLInputElement).files?.[0].name),
      ).toBe("product-evidence.txt");
      await input.screenshot({ path: `/tmp/${id}-${width}.png` });
    }
  });
}
