import { test, expect } from "@playwright/test";

for (const width of [1440, 1024, 390]) {
  test(`populated incoming transfer aligns at ${width}px`, async ({ page }) => {
    const wallet = "0x1111111111111111111111111111111111111111";
    await page.setViewportSize({ width, height: 1000 });
    await page.addInitScript(
      ({ wallet }) => {
        (window as any).ethereum = {
          request: async ({ method }: { method: string }) => {
            if (method === "eth_chainId") return "0x7a69";
            if (method === "eth_accounts" || method === "eth_requestAccounts")
              return [wallet];
            if (method === "eth_call") return "0x" + "1".padStart(64, "0");
            throw new Error(method);
          },
        };
      },
      { wallet },
    );
    const pair = {
      productId: "0xpair",
      batchId: "0xbatch",
      batchCode: "Batch-1",
      serial: "AirJordan Shoe-pair1",
      modelId: 1,
      manufacturer: wallet,
      currentCustodian: "0x2222222222222222222222222222222222222222",
      pendingCustodian: wallet,
      status: 2,
      registeredAt: 1794787200,
      updatedAt: 1794787200,
    };
    await page.route("**/api/**", (route) => {
      const path = new URL(route.request().url()).pathname;
      const json =
        path === "/api/config"
          ? {
              chainId: 31337,
              address: wallet,
              deploymentBlockHash: "0xtest",
              accounts: {},
              pairs: [],
              abi: [
                "function hasRole(bytes32,address) view returns (bool)",
                ...[
                  "DEFAULT_ADMIN_ROLE",
                  "MANUFACTURER_ROLE",
                  "DISTRIBUTOR_ROLE",
                  "RETAILER_ROLE",
                  "CERTIFIER_ROLE",
                ].map((name) => `function ${name}() view returns (bytes32)`),
              ],
            }
          : path === "/api/products"
            ? { items: [pair], total: 1 }
            : path.startsWith("/api/products/")
              ? { ...pair, documents: [], claims: [], timeline: [] }
              : path === "/api/overview"
                ? {
                    registered: 1,
                    transit: 1,
                    sold: 0,
                    attested: 0,
                    documents: 0,
                    batches: 1,
                    distribution: [],
                    activity: [],
                  }
                : [];
      return route.fulfill({ json });
    });
    await page.goto("/distributor");
    await page.getByRole("button", { name: "Connect wallet" }).click();
    const card = page.locator(".incoming-item");
    await expect(card).toBeVisible();
    await expect(
      card.getByRole("button", { name: "Confirm receipt" }),
    ).toBeEnabled();
    expect(
      await card.evaluate((el) => {
        const identity = el
          .querySelector(".transfer-identity")!
          .getBoundingClientRect();
        const footer = el
          .querySelector(".receipt-actions")!
          .getBoundingClientRect();
        const bounds = el.getBoundingClientRect();
        return {
          separated: footer.top >= identity.bottom + 10,
          contained: [...el.querySelectorAll("button, .transfer-sender")].every(
            (child) => {
              const r = child.getBoundingClientRect();
              return (
                r.left >= bounds.left &&
                r.right <= bounds.right &&
                r.bottom <= bounds.bottom
              );
            },
          ),
        };
      }),
    ).toEqual({ separated: true, contained: true });
    await card.screenshot({ path: `/tmp/incoming-alignment-${width}.png` });
  });
}
