# Proposal and code-rubric evidence

Group 24 · 2026 Fall B · CSE 540 · SportChain

Team: Sachin Shivanand Shankarikoppa, Naga Sai Rama Srikar Vinjanampati,
Sushanth Urubailu Vasudeva, Sree Lasya Reddy Chinthalapani.

This document maps the supplied Group 24 project proposal (pp. 1–2), Project 1
specification (pp. 1–3), and Final Project Deliverables Overview (pp. 2, 6–8)
to the repository. It is evidence for the **Code and Repository** deliverable,
not a substitute for the separately graded report or presentation and not a
guarantee of an instructor's score.

## Proposal acceptance requirements

| Proposal requirement | Implementation | Verification |
| --- | --- | --- |
| One Solidity contract on local Hardhat Ethereum | `contracts/SportChain.sol`, `hardhat.config.ts` | Contract suite deploys registries and exercises their state; benchmark deploys its own node |
| Pair ID linked to model and production batch | `registerBatch`, `registerProduct`; slots 1–10 | Registration, duplicate IDs, wrong manufacturer, model bounds and missing-record tests |
| Manufacturer → distributor → retailer | `initiateTransfer`, `confirmReceipt`, `cancelTransfer` | Full contract lifecycle, live backend integration and signed browser journey |
| Retailer-attested delivery and sale | `markSold`, retailer confirmation UI | Sold is terminal; repeated sale/transfer and revoked-role tests; browser checks API status 5 after sale |
| Optional certifier verification of exact claim | `recordClaimVerification`, canonical manifest API, certifier workspace | Attributed assessments, conflicting histories, unauthorized/zero-hash rejection; full browser journey |
| Consumers have read-only access and QR lookup | `Lookup.tsx`, public product API | QR rendering/download; public lookup performs no wallet requests; contract RBAC rejects public writes |
| MetaMask signs participant transactions | `context.tsx` uses injected EIP-1193 wallet | Browser adapter exercises real local contract transactions, signing, refusal/retry and account roles |
| Invalid/duplicate custody actions rejected | Contract modifiers, stage checks and custom errors | Wrong custodian, wrong recipient, revoked role, overlapping send, terminal state and missing-record tests |
| Auditable registration/transfer/receipt/verification/sale events | `ISportChain.sol` events; `chain.py` durable index | Event arguments, chronological history, replay idempotence and chain-rewind tests |
| PostgreSQL and private off-chain files | SQLAlchemy PostgreSQL/SQLite; wallet authentication; encrypted file storage | Security suite and live integration run on both databases; unauthorized download, altered ciphertext and swapped-file tests |
| Uploaded file stays pending until matching transaction | `chain.py` matches deployment, product, hash, type and uploader | Live tests cover pending/confirmed states, other signers, rewinds and redeployment |
| Modified documents detected by hash comparison | SHA-256 of original file bytes; on-chain anchor; browser-local comparison | Original versus modified evidence in contract, benchmark and browser tests |
| No customer personal information on-chain | Contract stores custodians, states and hashes; sale records retailer attestation | ABI/storage inspection and sold-state tests; no buyer identity or consumer signature is required |
| Five to ten models and clearly simulated records | UI supports slots 1–10; benchmark creates 5–10 original fictional model descriptions | Five-model live benchmark regression and documented workload reports; normal startup remains empty |
| Location/time/actor/business-step-style supporting context | Chain timestamps, signer and named lifecycle events; hashed simulated shipping/origin documents | Benchmark records fictional origin/destination evidence; no EPCIS-compliance claim |
| Gas and lookup latency under a documented workload | `backend/benchmark.py`, `docs/measurements/` | Successful receipt gas; cold-index and warm API timings, raw JSON and methodology |
| Cited or team-owned descriptions/images | Original project-authored fictional descriptions; ChatGPT-generated illustrations, confirmed by owner | `docs/artwork.md`; fonts retain their separate license files |

The browser test uses an injected wallet adapter rather than automating the
MetaMask extension. It exercises the same application wallet interface and real
local-chain transactions. A human MetaMask walkthrough is documented in the README
and testing guide; the automated result does not claim extension-specific coverage.

## Five grading criteria

| Criterion | Concrete evidence |
| --- | --- |
| Functional completeness | Proposal mapping above; integrated custody, evidence, sale and certification acceptance checks |
| Smart contract quality | Separated interface; OpenZeppelin AccessControl; named errors and events; validation; NatSpec documenting cancellation, revocation and terminal-state decisions |
| Stakeholder interactions and transactions | Manufacturer, distributor, retailer, certifier, administrator workspaces and public lookup; active wallet determines authority; signed integrated journey |
| Testing and error handling | `test/SportChain.ts`, `backend/tests/`, `frontend/tests/`; invalid inputs/roles/stages, private-file limits, replay/session expiration, encrypted-file integrity and retry tests; CI includes wallet browser run |
| README and comments | Root README setup/deploy/use/test/troubleshooting instructions; `docs/architecture.md`, `docs/testing.md`, measurement methodology; contract NatSpec and focused implementation comments |

See [the testing guide](testing.md) for the actual commands and verification
results. A passing check proves the covered case, not the absence of every bug.
Keep the deployed application and test chain separate, or run snapshot-based
backend/browser suites sequentially.

## Scope boundaries and submission requirements

- The proposal explicitly excludes resale, payments, NFTs, live IoT, oracles,
  mainnet and public-testnet deployment. The generic Project 1 examples do not
  override that chosen scope. The prototype does not demonstrate independent
  validators or decentralized organization governance.
- Consumers are read-only. Retailer-attested handover is the proposal's delivery
  confirmation; consumer ownership tokens or buyer signatures are not required.
- A hash proves integrity of recorded bytes, not physical authenticity, claim
  truth or an uncopyable QR label. Certifier decisions remain attributed opinions.
- New evidence is encrypted at rest; public metadata stays readable in the
  database. Legacy plaintext files require the documented explicit migration.
  Production database/volume encryption, external key management, TLS and
  independent security review remain deployment work, not claimed features.
- Normal startup creates no sample inventory. The isolated evaluation workload
  supplies reproducible simulated models and records without changing user data.
- Public product descriptions entered later must cite outside sources when used;
  the committed test workload uses original fictional descriptions instead.
- The supplied Project 1 brief contains older 2025 milestone dates. They are not
  assumed to be current submission deadlines. The Final Deliverables Overview
  separately specifies report and presentation requirements; follow the current
  course submission spaces and instructor guidance for those artifacts.
- The code deliverable is a `.txt` link to a public GitHub repository. The prepared
  `Group24_2026FallB_CSE 540_SportChain Code.txt` uses the supplied team/term/project
  naming pattern. The repository was anonymously accessible during verification.
  Local changes still need to be committed and pushed before that link contains
  the finalized implementation. No report, recording, contribution claims or
  course submission is fabricated or submitted by this code verification work.
