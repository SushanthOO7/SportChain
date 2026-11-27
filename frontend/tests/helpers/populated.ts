import type { Page } from "@playwright/test";
export async function populatedRegistry(page: Page) {
  const wallet = "0x1111111111111111111111111111111111111111";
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
    batchCode: "Production-Batch-November-2026-123456",
    serial: "AirJordan limited edition performance shoe pair number 12345",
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
          ? {
              items: [
                pair,
                ...[1, 2, 3, 4, 5].map((status) => ({
                  ...pair,
                  productId: `0xpair${status}`,
                  status,
                  manufacturer: wallet,
                  currentCustodian: wallet,
                  pendingCustodian:
                    "0x2222222222222222222222222222222222222222",
                })),
              ],
              total: 6,
            }
          : path.startsWith("/api/products/")
            ? {
                ...pair,
                documents: [
                  {
                    hash: "0x" + "a".repeat(64),
                    docType: 0,
                    submittedBy: wallet,
                    submittedAt: pair.registeredAt,
                  },
                ],
                claims: [],
                timeline: [
                  {
                    event: "TransferInitiated",
                    timestamp: pair.updatedAt,
                    transactionHash: "0x" + "b".repeat(64),
                    block: 123,
                    args: { from: wallet, to: pair.currentCustodian },
                  },
                ],
              }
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
              : path === "/api/models"
                ? [
                    {
                      id: 1,
                      name: "AirJordan performance limited edition running shoes",
                      category: "Running",
                      color: "White",
                      description: "Performance footwear",
                    },
                  ]
                : path === "/api/batches"
                  ? [
                      {
                        batchId: pair.batchId,
                        modelId: 1,
                        manufacturer: wallet,
                        batchDocHash: "0x" + "a".repeat(64),
                        createdAt: pair.registeredAt,
                        code: pair.batchCode,
                      },
                    ]
                  : path === "/api/organizations"
                    ? [
                        {
                          name: "SportChain International Footwear Manufacturing Organization",
                          wallet,
                          type: "manufacturer",
                          description: "Footwear provenance partner",
                          roles: ["MANUFACTURER_ROLE"],
                        },
                      ]
                    : [];
    return route.fulfill({ json });
  });
}
