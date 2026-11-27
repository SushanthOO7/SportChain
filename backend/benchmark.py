"""Measure the proposal's local workload without using application data or RPCs.

Run from the repository root: backend/.venv/bin/python backend/benchmark.py
All wallets, locations, products, claims and evidence below are simulated fixtures.
"""
import argparse
from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import platform
import shutil
import socket
import statistics
import subprocess
import tempfile
import time

from eth_account import Account
from eth_account.messages import encode_defunct
from fastapi.testclient import TestClient
from sqlalchemy import delete
from web3 import Web3

from app.chain import Chain, ROOT, plain
from app.main import create_app
from app.models import Event, Meta


def summarize(samples):
    """Nearest-rank p95, with an exact median and no interpolation of tail values."""
    if not samples:
        raise ValueError("At least one measurement is required")
    values = sorted(samples)
    return {
        "count": len(values), "min": min(values), "median": statistics.median(values),
        "p95": values[math.ceil(0.95 * len(values)) - 1], "max": max(values),
        "mean": statistics.mean(values),
    }


def run_benchmark(models=5, pairs_per_model=2, lookups=50):
    """Own the chain process, deployment, database and files; always clean them up."""
    if not 5 <= models <= 10 or not 1 <= pairs_per_model <= 20 or not 5 <= lookups <= 1000:
        raise ValueError("Use 5–10 models, 1–20 pairs per model and 5–1000 lookups")
    artifact_path = ROOT / "artifacts/contracts/SportChain.sol/SportChain.json"
    if not artifact_path.exists():
        raise RuntimeError("Run npm ci and npm run compile before measuring")
    artifact = json.loads(artifact_path.read_text())
    node = shutil.which("node")
    if not node:
        raise RuntimeError("Node.js is required")
    with tempfile.TemporaryDirectory(prefix="sportchain-benchmark-") as directory:
        scratch = Path(directory)
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
        rpc = Web3(Web3.HTTPProvider(f"http://127.0.0.1:{port}", request_kwargs={"timeout": 5}))
        with (scratch / "chain.log").open("w+") as log:
            process = subprocess.Popen(
                [node, str(ROOT / "node_modules/hardhat/dist/src/cli.js"), "node",
                 "--hostname", "127.0.0.1", "--port", str(port)],
                cwd=ROOT, stdout=log, stderr=subprocess.STDOUT,
            )
            try:
                for _ in range(100):
                    if process.poll() is not None:
                        log.seek(0)
                        raise RuntimeError("Disposable chain failed: " + log.read()[-2000:])
                    if rpc.is_connected():
                        break
                    time.sleep(0.1)
                else:
                    raise RuntimeError("Disposable chain did not become ready")
                if rpc.eth.chain_id != 31337:
                    raise RuntimeError("Measurements require the disposable local Hardhat chain")
                return _measure(rpc, artifact, scratch, models, pairs_per_model, lookups, node)
            finally:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()


def _measure(rpc, artifact, scratch, models, pairs_per_model, lookups, node):
    build_info = json.loads((ROOT / "artifacts/build-info" / f"{artifact['buildInfoId']}.json").read_text())
    compiler_settings = build_info["input"]["settings"]
    accounts = rpc.eth.accounts[:5]
    gas = defaultdict(list)

    def transact(function, account, name):
        receipt = rpc.eth.wait_for_transaction_receipt(function.transact({"from": account}))
        if receipt.status != 1:
            raise RuntimeError(f"{name} failed")
        gas[name].append(receipt.gasUsed)
        return receipt

    factory = rpc.eth.contract(abi=artifact["abi"], bytecode=artifact["bytecode"])
    deployment = transact(factory.constructor(accounts[0]), accounts[0], "deployment")
    contract = rpc.eth.contract(address=deployment.contractAddress, abi=artifact["abi"])
    for i, role in enumerate(["MANUFACTURER_ROLE", "DISTRIBUTOR_ROLE", "RETAILER_ROLE", "CERTIFIER_ROLE"], 1):
        transact(contract.functions.grantRole(Web3.keccak(text=role), accounts[i]), accounts[0], "grantRole")
    config = {
        "chainId": 31337, "address": deployment.contractAddress, "abi": artifact["abi"],
        "deploymentBlock": deployment.blockNumber, "deploymentBlockHash": plain(deployment.blockHash),
        "accounts": dict(zip(["admin", "manufacturer", "distributor", "retailer", "certifier"], accounts)),
    }
    deployment_file = scratch / "deployment.json"
    deployment_file.write_text(json.dumps(config))
    chain = Chain()
    # Explicit overrides prevent inherited application environment from selecting live data.
    chain.path = deployment_file
    chain.web3 = rpc
    app = create_app(database_url=f"sqlite:///{scratch / 'measurements.db'}", storage=scratch / "files", chain=chain)
    Account.enable_unaudited_hdwallet_features()

    with TestClient(app) as client:
        def checked(response, status=200):
            if response.status_code != status:
                raise RuntimeError(f"API {response.status_code}: {response.text}")
            return response.json()

        def login(index):
            wallet = Account.from_mnemonic(
                "test test test test test test test test test test test junk",
                account_path=f"m/44'/60'/0'/0/{index}",
            )
            challenge = checked(client.post("/api/auth/challenge", json={"address": wallet.address}))
            signature = Account.sign_message(encode_defunct(text=challenge["message"]), wallet.key).signature.hex()
            session = checked(client.post("/api/auth/verify", json={"challengeId": challenge["id"], "signature": signature}))
            return {"Authorization": "Bearer " + session["token"]}

        manufacturer, certifier = login(1), login(4)
        products = []
        for model in range(1, models + 1):
            checked(client.post("/api/models", headers=manufacturer, json={
                "id": model, "name": f"SIMULATED SportChain Model {model:02}",
                "category": "Educational fixture", "color": "#ff5a16",
                "description": "Original SportChain project-authored description. Simulated footwear model for local testing; no real manufacturer or certification is represented.",
            }), 201)
            batch_code = f"SIMULATED-BATCH-{model:02}"
            batch = Web3.keccak(text=batch_code)
            batch_document = json.dumps({"simulated": True, "origin": "Simulated factory A", "model": model}).encode()
            transact(contract.functions.registerBatch(batch, model, hashlib.sha256(batch_document).digest()), accounts[1], "registerBatch")
            checked(client.post("/api/identifiers", headers=manufacturer, json={"kind": "batch", "code": batch_code}), 201)
            for pair in range(1, pairs_per_model + 1):
                serial = f"SIMULATED-PAIR-{model:02}-{pair:02}"
                pid = plain(Web3.keccak(text=serial))
                products.append(pid)
                transact(contract.functions.registerProduct(pid, batch), accounts[1], "registerProduct")
                checked(client.post("/api/identifiers", headers=manufacturer, json={"kind": "pair", "code": serial}), 201)
                # Origin/location is supporting evidence, not a claim of EPCIS compliance.
                evidence = json.dumps({"simulated": True, "productId": pid,
                    "origin": "Simulated factory A", "destination": "Simulated retailer C",
                    "statement": "Educational shipping record; not a real shipment."}).encode()
                upload = checked(client.post(f"/api/products/{pid}/documents", headers=manufacturer,
                    files={"file": ("SIMULATED-shipping.json", evidence)}, data={"docType": "2"}), 201)
                pending = checked(client.get(f"/api/products/{pid}/uploads", headers=manufacturer))
                if pending[0]["status"] != "pending":
                    raise RuntimeError("Evidence was confirmed without a wallet transaction")
                transact(contract.functions.anchorDocument(pid, upload["hash"], 2), accounts[1], "anchorDocument")
                confirmed = checked(client.get(f"/api/products/{pid}/uploads", headers=manufacturer))
                if confirmed[0]["status"] != "confirmed":
                    raise RuntimeError("Anchored evidence was not confirmed")
                if client.get(f"/api/documents/{upload['id']}", headers=manufacturer).content != evidence:
                    raise RuntimeError("Private document round trip changed its bytes")
                if not contract.functions.verifyDocument(pid, hashlib.sha256(evidence).digest()).call():
                    raise RuntimeError("Original evidence hash did not match")
                if contract.functions.verifyDocument(pid, hashlib.sha256(evidence + b"modified").digest()).call():
                    raise RuntimeError("Modified evidence was accepted")
                # Cover cancellation and both custody legs in the gas measurements.
                transact(contract.functions.initiateTransfer(pid, accounts[2]), accounts[1], "initiateTransfer")
                transact(contract.functions.cancelTransfer(pid), accounts[1], "cancelTransfer")
                for sender, recipient in [(1, 2), (2, 3)]:
                    transact(contract.functions.initiateTransfer(pid, accounts[recipient]), accounts[sender], "initiateTransfer")
                    transact(contract.functions.confirmReceipt(pid), accounts[recipient], "confirmReceipt")
                claim = checked(client.post(f"/api/products/{pid}/claims", headers=certifier, json={
                    "claim": "SIMULATED educational material assessment; not a real certificate.",
                    "evidenceHashes": [upload["hash"]],
                }), 201)
                transact(contract.functions.recordClaimVerification(pid, claim["hash"], True), accounts[4], "recordClaimVerification")
                transact(contract.functions.markSold(pid), accounts[3], "markSold")

        # Rebuild only this harness's temporary index for one explicitly cold lookup.
        with app.state.sessions() as db:
            db.execute(delete(Event))
            db.execute(delete(Meta).where(Meta.key.in_(["deployment", "checkpoint", "checkpoint_hash"])))
            db.commit()

        def lookup(pid):
            start = time.perf_counter_ns()
            body = checked(client.get(f"/api/products/{pid}"))
            elapsed = (time.perf_counter_ns() - start) / 1_000_000
            if body["status"] != 5 or not body["claims"] or not body["documents"]:
                raise RuntimeError("Lookup did not include completed custody, evidence and certification")
            return elapsed

        cold = lookup(products[0])
        for pid in products:
            lookup(pid)
        warm = [lookup(products[i % len(products)]) for i in range(lookups)]
        return {
            "schema": "sportchain.measurements.v1", "measured_at_utc": datetime.now(timezone.utc).isoformat(),
            "environment": {"platform": platform.platform(), "python": platform.python_version(),
                "node": subprocess.check_output([node, "--version"], text=True).strip(),
                "hardhat": json.loads((ROOT / "node_modules/hardhat/package.json").read_text())["version"],
                "solidity": build_info["solcVersion"],
                "optimizer": compiler_settings.get("optimizer", {"enabled": False}),
                "evm_version": compiler_settings.get("evmVersion"),
                "build_info_id": artifact["buildInfoId"],
                "bytecode_sha256": hashlib.sha256(bytes.fromhex(artifact["bytecode"].removeprefix("0x"))).hexdigest(),
                "database": "temporary SQLite"},
            "method": "FastAPI TestClient end-to-end API duration including SQL and real loopback Hardhat JSON-RPC; excludes browser rendering, external HTTP/TLS and wallet signing. Single client, sequential requests. p95 uses nearest rank.",
            "workload": {"models": models, "pairs": len(products), "pairs_per_model": pairs_per_model,
                "warmup_lookups": len(products), "measured_warm_lookups": lookups, "chain_blocks": rpc.eth.block_number,
                "fixtures": "Original project-authored SIMULATED records; chain, database and files deleted after measurement."},
            "gas_used": {name: summarize(values) for name, values in sorted(gas.items())},
            "lookup_ms": {"cold_index": summarize([cold]), "warm": summarize(warm)},
            "acceptance": {"completed_sales": len(products), "modified_document_rejected": True,
                "pending_until_anchored": True, "private_document_round_trip": True},
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", type=int, default=5)
    parser.add_argument("--pairs-per-model", type=int, default=2)
    parser.add_argument("--lookups", type=int, default=50)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = run_benchmark(args.models, args.pairs_per_model, args.lookups)
    text = json.dumps(report, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding="utf-8")
    print(text, end="")
