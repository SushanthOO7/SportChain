# SportChain

SportChain records athletic-footwear provenance: manufacturer registration, receipt-confirmed custody transfers, retailer sale and handover, private evidence storage, local SHA-256 comparison, and certifier attestations.

The application starts with an empty registry. Manufacturers add catalog models, batches and pairs; administrators add organization profiles.

Repository: https://github.com/SushanthOO7/SportChain

Course team: Group 24, 2026 Fall B, CSE 540. Members: Sachin Shivanand
Shankarikoppa, Naga Sai Rama Srikar Vinjanampati, Sushanth Urubailu Vasudeva,
and Sree Lasya Reddy Chinthalapani.

This is a **local course prototype with simulated records**, not a live product
authentication service. See the [proposal/rubric evidence](docs/proposal-verification.md)
and [measured gas and lookup latency](docs/measurements/README.md).

## Run locally

Requirements: Node.js 22.13+ (supported even-numbered release), Python 3.11+, and MetaMask or another injected Ethereum wallet for stakeholder writes. Public lookup requires no wallet.

Install dependencies:

```bash
npm ci
npm ci --prefix frontend
python3 -m venv backend/.venv
backend/.venv/bin/pip install -r backend/requirements.lock
npm run compile
```

Keep three terminals open from the project root:

```bash
# Terminal 1
npm run node
```

```bash
# Terminal 2: deploy the registry and start the API
npm run seed
backend/.venv/bin/python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

```bash
# Terminal 3
npm run frontend
```

Open http://127.0.0.1:5173. API docs: http://127.0.0.1:8000/docs. RPC: http://127.0.0.1:8545.

`npm run seed` deploys an empty registry and assigns only local wallet permissions. It never creates catalog or business records. Running it again switches the application to a fresh registry. Restarting the local blockchain discards its state; deploy again afterward. Existing catalog and organization metadata remain in the database unless deliberately backed up and cleared.

On Windows use `npm.cmd` and `backend/.venv/Scripts/python.exe`. The PowerShell launcher `scripts/start-local.ps1` also deploys an empty registry.

## Run with Docker

Alternatively, with Docker and Docker Compose installed, start the local stack:

```bash
docker compose up --build
```

Open http://127.0.0.1:5173. Compose starts PostgreSQL, the local blockchain, registry deployment, the API, and the frontend. Stop it with `docker compose down`. Database and uploaded-file volumes persist, while restarting the blockchain requires a fresh deployment. After a chain reset, run `docker compose run --rm seed` to export a fresh registry deployment, then refresh the application. This configuration uses development accounts and credentials.

## Wallet setup

Add SportChain Local to MetaMask: RPC `http://127.0.0.1:8545`, chain ID `31337`, currency `ETH`. Import the appropriate local Hardhat account using the development key printed by `npm run node`:

| Account | Role |
| --- | --- |
| #0 | Administrator |
| #1 | Manufacturer |
| #2 | Distributor |
| #3 | Retailer |
| #4 | Certifier |

These are public development accounts; never use them with real funds. Workspace navigation changes the screen, not the active wallet. Switching wallet accounts clears permissions and private sessions; reconnect in the app.

## Start using your own records

1. As administrator, open Administration and add your organization profiles. Names and wallets are entered by you; saving a profile does not grant blockchain permissions. Use Role Management to grant or revoke roles.
2. As manufacturer, create your catalog model. The current contract supports model slots 1–10. Register a production batch, then register its unique pairs.
3. Registration is wallet-signed. The human-readable batch/serial label is saved separately through wallet-authenticated metadata. Public serial lookup resolves the corresponding blockchain identifier.
4. Attach documents using the evidence form. Files remain private to their uploader. Sign **Anchor hash** to publish only the document fingerprint.
5. Select eligible pairs, enter an authorized distributor wallet, and initiate transfer. Each pair requires its own wallet transaction. The sender retains custody until receipt.
6. As distributor, confirm incoming receipt, select inventory, and transfer to an authorized retailer. A sender can cancel a pending transfer even after its role is revoked.
7. As retailer, confirm receipt, review the pair and permanent-operation notice, check the confirmation box, and sign sale and handover. This ends further custody transfers.
8. As certifier, look up the pair, enter the exact claim and evidence hashes, prepare the manifest, review it, select the assessment, and sign the attestation.
9. Public users can view the passport and compare a selected file's hash locally. Neither public lookup nor local comparison needs wallet sign-in.

A matching hash establishes file integrity, not physical authenticity or document truth. Attestations are attributable certifier statements. Customer identities are not stored on-chain. QR codes can be copied.

## Storage and integrations

React 19, TypeScript, Vite, React Router, ethers.js, Solidity/Hardhat, FastAPI, SQLAlchemy, and PostgreSQL or SQLite. The native default is SQLite at `backend/data/sportchain.db`; private files live under `backend/data/files`. Set `DATABASE_URL` and `STORAGE_DIR` explicitly to override them. Other settings are documented in `backend/.env.example`.

The API serves deployment ABI/address configuration, reads indexed blockchain history, and manages wallet-authenticated metadata and private uploads. Blockchain writes are always signed by the user's wallet. See [architecture notes](docs/architecture.md) for authentication, evidence manifests, and event indexing.

New private evidence is encrypted at rest using AES-256-GCM. SHA-256 hashes refer
to the original file bytes, so downloaded evidence still matches the on-chain
fingerprint. The default encryption key is `backend/data/.files.key`, outside
the file directory; set `STORAGE_KEY_FILE` to use a separately protected path.
Back up this key together with the database and evidence, and keep key access
restricted. Losing the key makes encrypted files unreadable. Public database
metadata is not encrypted by this application; host/disk encryption is a separate
deployment control.

Existing plaintext evidence remains readable with hash verification. After
backing up local data, stop API writes and inspect legacy evidence using
`backend/.venv/bin/python backend/encrypt_evidence.py`; add `--apply` to encrypt
the verified legacy files atomically. Normal startup does not migrate or delete
existing data. Multipart parsing may use temporary OS files; use encrypted
host storage if that threat is in scope.

## Tests

```bash
npm test
npm run typecheck
npm run build:frontend
npm run format:check --prefix frontend
backend/.venv/bin/python -m pytest backend/tests -q
```

Live backend tests create their own records in temporary databases and chain snapshots:

```bash
SPORTCHAIN_LIVE_TEST=1 backend/.venv/bin/python -m pytest backend/tests -q
```

Install the browser once, then run public UI checks against the running empty application:

```bash
npm exec --prefix frontend -- playwright install chromium
npm run test:e2e --prefix frontend
```

The wallet browser test deliberately skips unless `SPORTCHAIN_TEST_API_URL` is set to a separate API using a dedicated temporary database. To run it without populating your application, start a second API at port 8001 with a temporary `DATABASE_URL` and `STORAGE_DIR`, then serve the production frontend build on port 5174:

```bash
API_PROXY_URL=http://127.0.0.1:8001 npm --prefix frontend run preview -- --port 5174 --strictPort
```

The production preview avoids development hot-reload interruptions during long wallet journeys. Run:

```bash
SPORTCHAIN_UI_URL=http://127.0.0.1:5174 SPORTCHAIN_TEST_API_URL=http://127.0.0.1:8001 npm run test:e2e --prefix frontend
```

`SPORTCHAIN_TEST_RPC_URL` optionally selects a separate local Hardhat RPC for
the wallet browser test (default `http://127.0.0.1:8545`). It must match the RPC
and deployment configured in the isolated test API.

Browser tests revert chain snapshots. Do not make manual transactions while live integration or browser tests are running. Keep test databases separate from application data.

Run live backend and wallet browser suites **sequentially** when sharing an RPC.
Competing snapshots can undo another suite's transactions. Use a fresh disposable
browser database for each verification run; the wallet journey creates catalog
metadata as well as blockchain records.

Measure the proposal's five-model workload without starting or changing the
application:

```bash
npm run compile
backend/.venv/bin/python backend/benchmark.py --models 5 --pairs-per-model 2 --lookups 50 --output /tmp/sportchain-measurements.json
```

The harness starts and stops its own Hardhat process, uses temporary SQLite and
encrypted files, and deletes its simulated records afterward. It measures gas
from successful receipts and API latency including actual local RPC/database
work. It does not measure MetaMask signing or browser rendering. See the
[measurement methodology](docs/measurements/README.md).

GitHub Actions runs contract tests, root TypeScript checks, the frontend build,
format checks, live backend integration using disposable SQLite and PostgreSQL
databases, and the production browser suite with the wallet journey enabled.
See [the workflow](.github/workflows/verify.yml) and [testing guide](docs/testing.md). See the repository’s Actions tab for run results.

## Troubleshooting

| Symptom | Action |
| --- | --- |
| API reports no deployment or a chain reset | Confirm the local node is running, run `npm run seed`, then refresh the app. This creates a fresh registry; do not redeploy when trying to preserve a demo. |
| Wallet shows the wrong network | Select chain ID `31337` and RPC `http://127.0.0.1:8545`. After a node reset, clear stale local wallet activity if its nonce is out of sync. |
| Workspace loads but a write is forbidden | Switch to the required account and reconnect. Check its live role in Administration; a saved organization profile does not grant RBAC permissions. |
| Upload stays pending | The private upload and on-chain anchor are separate steps. Sign **Anchor hash** with the uploader wallet and wait for confirmation. |
| Browser tests skip the wallet journey | Set both test URLs to a separate frontend/API using a disposable database, as described above. |
| Native database connection fails | With no `DATABASE_URL`, SQLite is used. PostgreSQL needs a running database and an explicitly exported connection URL. `.env.example` is a reference and is not loaded automatically. |
| A port is already in use | Stop the earlier instance, or use separate ports and set `API_PROXY_URL` and test URLs consistently. |

## Repository contents

- `contracts/`, `ignition/`, `test/`: smart contracts, deployment modules, and contract tests.
- `backend/`: API, database models, environment example, and backend tests.
- `frontend/`: application source, active artwork, licensed fonts, and browser tests.
- `scripts/`: local deployment and Windows setup/start helpers.
- `docs/`: architecture, evidence-manifest encoding and testing guide.
- `.github/workflows/verify.yml`: automated contract, build and backend integration checks.
- `compose.yaml`, `compose.server.yaml`, and Dockerfiles: optional container setup.

Install dependencies and generate build artifacts after cloning; they are excluded from Git along with credentials, local deployments, uploads, databases, test reports, and internal planning files. Keep both npm lockfiles and `backend/requirements.lock` for reproducible installs. Back up local data separately before resetting or deleting it.
<<<<<<< HEAD

## Artwork and fonts

Footwear illustrations were **AI-generated with ChatGPT (OpenAI)**, as confirmed
by the project owner. They do not certify products or imply brand affiliation.
See [artwork and data attribution](docs/artwork.md). The frontend hosts Manrope,
Space Grotesk, Fraunces, and Anton locally; their SIL Open Font License files are
included in `frontend/public/fonts/` and must accompany redistribution.

## Course code submission

Submit [Group24_2026FallB_CSE 540_SportChain Code.txt](<Group24_2026FallB_CSE 540_SportChain Code.txt>)
to the course's Code submission space. It contains the public repository link.
Commit and push the finalized source, tests, documentation and lockfiles first,
then verify the link in a signed-out browser. The technical report and recorded
presentation are separate deliverables; this file submits only the code link.
=======
>>>>>>> 1cef8e18829f09ed169dd6f97dfbbbc41f77e619
