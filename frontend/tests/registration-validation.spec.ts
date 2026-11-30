import { test, expect } from "@playwright/test";
import { populatedRegistry } from "./helpers/populated";

for (const field of ["batch-code", "pair-serial", "pair-batch"]) {
  test(`${field} rejects overlong identifiers before requesting a signature`, async ({
    page,
  }) => {
    await populatedRegistry(page);
    await page.goto("/manufacturer");
    await page.getByRole("button", { name: "Connect wallet" }).click();
    const isBatch = field === "batch-code";
    await page
      .getByRole("button", {
        name: isBatch ? "Register Batch" : "Register Pair",
        exact: true,
      })
      .first()
      .click();
    if (isBatch) await page.getByLabel("Footwear model").selectOption("1");
    else {
      await page.locator("#pair-batch").fill("valid-batch");
      await page.locator("#pair-serial").fill("valid-serial");
    }
    const prompts: string[] = [];
    await page.exposeFunction("recordPrompt", (method: string) =>
      prompts.push(method),
    );
    await page.evaluate(() => {
      const w = window as any;
      const request = w.ethereum.request.bind(w.ethereum);
      w.ethereum.request = async (args: { method: string }) => {
        if (
          [
            "eth_requestAccounts",
            "personal_sign",
            "eth_sign",
            "eth_signTypedData_v4",
            "eth_sendTransaction",
          ].includes(args.method)
        )
          await w.recordPrompt(args.method);
        return request(args);
      };
    });
    let labelRequests = 0;
    page.on("request", (request) => {
      if (new URL(request.url()).pathname === "/api/identifiers")
        labelRequests++;
    });
    await page.locator(`#${field}`).fill("x".repeat(201));
    await page
      .getByRole("dialog")
      .getByRole("button", {
        name: isBatch ? "Register batch" : "Register pair",
        exact: true,
      })
      .click();
    await expect(page.locator(`#${field}`)).toHaveAttribute(
      "aria-invalid",
      "true",
    );
    await expect(
      page.getByText("Use 200 characters or fewer.", { exact: true }),
    ).toBeVisible();
    expect(prompts).toEqual([]);
    expect(labelRequests).toBe(0);
  });
}
