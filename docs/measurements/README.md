# Reproducible local measurements

The proposal commits to measuring gas and lookup latency. The benchmark uses
actual deployed Solidity, real Hardhat JSON-RPC, FastAPI, SQLAlchemy and private
evidence storage. Results are local prototype observations, not production
throughput, public-network fees or browser-rendering measurements.

## Reproduce

From the project root, after installing the README dependencies:

```bash
npm run compile
backend/.venv/bin/python backend/benchmark.py --models 5 --pairs-per-model 2 --lookups 50 --output /tmp/sportchain-10-pairs.json
backend/.venv/bin/python backend/benchmark.py --models 10 --pairs-per-model 5 --lookups 50 --output /tmp/sportchain-50-pairs.json
```

No running application services are required. Each command owns a new Hardhat
process on a loopback port, a new deployment, temporary SQLite, an encryption
key and encrypted files. It terminates its node and removes the temporary data
even if an assertion fails. It ignores the application's RPC/deployment/database
selection, so it does not populate or reset an application registry.

## Workload and measurements

- Create five or ten fictional model descriptions, marked `SIMULATED`, and one
  batch per model. Descriptions are original project-authored text.
- Register two or five pairs per model. Attach a simulated shipping document with
  fictional origin/destination fields, verify pending-to-confirmed anchoring and
  private byte-for-byte download, and reject an altered file's SHA-256 hash.
- Cancel an initial shipment, complete both custody legs and receipts, add a
  clearly simulated certifier assessment, and record retailer-attested sale.
- Gas is the `gasUsed` of successful receipts. Deployment, role grant,
  registration, anchoring, initiation, cancellation, receipt, assessment and sale
  are reported separately. Failed-transaction gas is not included. Samples
  include both custody legs; their gas can differ.
- Clear only the harness's temporary event index, then time one cold product
  lookup including index reconstruction. Warm up every product once. Time 50
  further sequential product lookups, cycling through the catalog.
- Duration uses a monotonic nanosecond clock around FastAPI TestClient requests,
  including request handling, SQL, real local RPC, live contract reads, JSON
  serialization, evidence hashes, claim manifests and timeline lookup. It
  excludes external HTTP/TLS, wallet approval, browser rendering and QR scanning.
  It is a single-client workload, not a concurrency/load test.
- Statistics include sample count, min, median, mean, nearest-rank p95 and max.
  The raw result records actual compiler/optimizer settings, EVM target,
  bytecode fingerprint, runtime versions, platform, workload and measurement time.

## Interpretation and limits

Recorded results (unoptimized Solidity 0.8.28, Cancun EVM; local host conditions):

| Workload | Models | Pairs | Cold index rebuild | Warm median | Warm p95 | Warm samples |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [Small](local-workload.json) | 5 | 10 | 465.72 ms | 87.36 ms | 116.03 ms | 50 |
| [Larger](larger-workload.json) | 10 | 50 | 1,992.15 ms | 110.82 ms | 132.99 ms | 50 |

Both completed every pair's custody journey, document anchoring, hash comparison,
certifier assessment and sale. Median pair registration used 141,844 gas and
median sale used 39,244 gas in both runs. Deployment used 3,241,059 gas.
Raw JSON includes the per-function ranges and exact compiler/bytecode metadata.
The larger cold lookup took longer because it rebuilt more event history; these
two runs alone do not establish a complexity class or a production capacity limit.

The checked-in JSON files are the recorded measurements; rerunning changes timing
values. A single cold sample is an observation, not a statistically estimated
tail latency. Use the warm sample distribution for median/p95 comparisons.
Host load, loopback RPC overhead and SQLite caching affect latency. PostgreSQL
is separately integration-tested; these timing files do not benchmark PostgreSQL.

Most writes address one product and have roughly fixed gas for comparable
state transitions. Appending document/claim records grows storage permanently.
The public product-detail endpoint reads the product's full history and evidence;
inventory/overview currently scan the local catalog and should not be presented
as production-scale indexed queries. At larger workloads, use paginated contract
reads, dedicated indexers and bounded event/history queries. Public-network cost
would be `gasUsed × effectiveGasPrice`; no real ETH price or fee prediction is
implied by free local test accounts.

For the report, compare the measured record sizes and latency distributions with
the central-database alternative: a database avoids transaction execution and
consensus overhead, but one operator controls the accepted history. This local
single-node prototype demonstrates signed business-rule enforcement and
tamper-evident records, not independently governed consensus or guaranteed truth.
