# Testing

Automated checks cover contract permissions and custody transitions, API authentication,
private evidence, event indexing and browser workflows. Commands and local setup are
in the [README](../README.md#tests).

| Area | Tests |
| --- | --- |
| Contract | `test/SportChain.ts` |
| API and security | `backend/tests/test_security.py` |
| Live chain integration | `backend/tests/test_live_chain.py` |
| Browser workflows and layout | `frontend/tests/` |
| Gas and lookup-latency workload | `backend/benchmark.py`, `backend/tests/test_benchmark.py` |

## Verification against the supplied proposal

The final local verification used Node.js 24.20.0, Python 3.12.3, Solidity
0.8.28, Hardhat 3.21.2, Chromium, and a separate PostgreSQL 17 container.
Application services and data were preserved; test chains, databases and files
were isolated. Backend and wallet browser suites sharing an RPC ran sequentially.

| Check | Result |
| --- | --- |
| Smart-contract suite | 44 passed |
| Backend including live chain and benchmark, temporary SQLite | 25 passed, none skipped |
| Same backend suite, disposable PostgreSQL | 25 passed, none skipped |
| Production browser suite, wallet journey enabled | 36 passed, none skipped |
| Targeted production wallet journey repeated twice | 2 passed |
| Compile and root TypeScript checks | Passed |
| Frontend TypeScript and production build | Passed |
| Frontend Prettier check | Passed |
| Both local Compose and combined server configuration validation | Passed |
| Python dependency consistency (`pip check`) | Passed |
| Strict static UI audit with existing native selects documented | No findings |

The browser suite covers public QR rendering without wallet requests,
manufacturer/distributor/retailer/certifier/administrator interactions, rejected
signature retry, confirmed on-chain sale status, file hash match/mismatch,
responsive layouts, keyboard navigation, reduced motion, failure recovery and
automated accessibility checks. It uses a wallet adapter, not the MetaMask
browser extension. The normal backend command skips five opt-in live checks;
set `SPORTCHAIN_LIVE_TEST=1` to include them. Browser tests skip the wallet
journey unless the separate test API URL is supplied, as documented in the README.

Known non-failing diagnostics: Vite reports a main chunk slightly above 500 kB;
Python emits upstream TestClient/httpx and websockets deprecation warnings.
Hosted GitHub Actions has not been run as part of this local verification.
The Compose files were validated; the full container stack was not redeployed
over the user's running application. See [proposal traceability](proposal-verification.md)
and [raw measurements](measurements/README.md) for scope and evidence.

Live integration and wallet browser tests use disposable databases and revert chain
snapshots. Avoid manual transactions on the same chain while these tests run.

## Manual walkthrough

Start the stack using the README. Use a disposable chain and database for this
walkthrough; it creates records and completes a sale.

1. Account #0: add organization profiles and inspect role grants. Profiles alone
   do not grant permission.
2. Account #1: create model slot 1, batch `DEMO-BATCH-01`, and pair
   `DEMO-PAIR-01`. Look up that serial publicly.
3. Upload a small text document privately, sign **Anchor hash**, and compare the
   same file and an edited copy. Expect a match only for the unchanged bytes.
4. Initiate transfer to account #2. Confirm the sender retains custody while in
   transit. Cancel once, initiate again, then accept using account #2.
5. Account #2: send to account #3; account #3 confirms receipt, then records sale
   and handover using the permanent-operation confirmation.
6. Account #4: prepare and inspect a claim manifest; sign an assessment. Public
   lookup should show its exact claim, signer and custody history.
7. Verify a non-custodian cannot ship, public users cannot download private
   documents, and sold pairs cannot transfer or sell again.
