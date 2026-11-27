import hashlib
import json
import os

import pytest
from eth_account import Account
from eth_account.messages import encode_defunct
from fastapi.testclient import TestClient

from app.main import create_app
from app.models import Challenge, SessionToken


class FakeChain:
    identity = "test:deployment"
    config = {"chainId": 31337, "address": "0x" + "12" * 20, "abi": [], "accounts": {}}
    def sync(self, db):
        return None
    def roles(self, address):
        return ["MANUFACTURER_ROLE"]
    def can_attach(self, product_id, address):
        return address.lower() == wallet.address.lower()
    def product(self, product_id):
        return {"productId": product_id, "currentCustodian": wallet.address, "manufacturer": wallet.address, "status": 1}
    def anchored(self, product_id):
        return []


wallet = Account.create()
PAIR = "0x" + "ab" * 32


@pytest.fixture
def client(tmp_path):
    database_url = os.getenv("SPORTCHAIN_TEST_DATABASE_URL") or f"sqlite:///{tmp_path / 'test.db'}"
    if os.getenv("SPORTCHAIN_TEST_DATABASE_URL"):
        # Opt-in dedicated test database only. Never point this at application data.
        from sqlalchemy import create_engine
        from app.models import Base
        test_engine = create_engine(database_url)
        Base.metadata.drop_all(test_engine)
        test_engine.dispose()
    app = create_app(database_url=database_url, storage=tmp_path / "files", chain=FakeChain())
    with TestClient(app) as c:
        c.evidence_storage = tmp_path / "files"
        yield c


def login(client):
    challenge = client.post("/api/auth/challenge", json={"address": wallet.address}).json()
    signature = Account.sign_message(encode_defunct(text=challenge["message"]), wallet.key).signature.hex()
    body = {"challengeId": challenge["id"], "signature": signature}
    response = client.post("/api/auth/verify", json=body)
    assert response.status_code == 200
    return {"Authorization": "Bearer " + response.json()["token"]}, body


def test_challenge_is_single_use(client):
    _, body = login(client)
    assert client.post("/api/auth/verify", json=body).status_code == 401


def test_private_upload_requires_session_and_remains_private(client):
    assert client.post(f"/api/products/{PAIR}/documents", files={"file": ("a.txt", b"proof")}, data={"docType": "1"}).status_code == 401
    headers, _ = login(client)
    response = client.post(f"/api/products/{PAIR}/documents", headers=headers, files={"file": ("../a.txt", b"proof")}, data={"docType": "1"})
    assert response.status_code == 201
    record = response.json()
    assert record["hash"] == "0x" + hashlib.sha256(b"proof").hexdigest()
    assert record["status"] == "pending"
    assert client.get(f"/api/documents/{record['id']}").status_code == 401
    assert client.get(f"/api/documents/{record['id']}", headers=headers).content == b"proof"
    assert "storage" not in json.dumps(record)


def test_private_evidence_is_encrypted_at_rest_and_tampering_is_rejected(client):
    headers, _ = login(client)
    proof = b"private simulated certificate bytes"
    response = client.post(f"/api/products/{PAIR}/documents", headers=headers,
        files={"file": ("certificate.txt", proof)}, data={"docType": "4"})
    assert response.status_code == 201
    record = response.json()
    stored = client.evidence_storage / record["id"]
    encrypted = stored.read_bytes()
    assert proof not in encrypted
    assert encrypted != proof
    assert client.get(f"/api/documents/{record['id']}", headers=headers).content == proof
    stored.write_bytes(encrypted[:-1] + bytes([encrypted[-1] ^ 1]))
    result = client.get(f"/api/documents/{record['id']}", headers=headers)
    assert result.status_code == 409
    assert "integrity" in result.json()["detail"].lower()


def test_legacy_plaintext_evidence_remains_downloadable_and_can_be_migrated(client):
    headers, _ = login(client)
    proof = b"existing legacy evidence"
    record = client.post(f"/api/products/{PAIR}/documents", headers=headers,
        files={"file": ("legacy.txt", proof)}, data={"docType": "0"}).json()
    stored = client.evidence_storage / record["id"]
    stored.write_bytes(proof)
    assert client.get(f"/api/documents/{record['id']}", headers=headers).content == proof
    from app.storage import EvidenceStore
    store = EvidenceStore(client.evidence_storage)
    assert store.migrate_legacy(record["id"], record["hash"]) is True
    assert proof not in stored.read_bytes()
    assert store.migrate_legacy(record["id"], record["hash"]) is False
    assert client.get(f"/api/documents/{record['id']}", headers=headers).content == proof


def test_missing_encryption_key_does_not_replace_it_or_destroy_evidence(client):
    headers, _ = login(client)
    proof = b"recoverable private evidence"
    record = client.post(f"/api/products/{PAIR}/documents", headers=headers,
        files={"file": ("proof.txt", proof)}, data={"docType": "0"}).json()
    key_path = client.evidence_storage.parent / ".files.key"
    key = key_path.read_bytes()
    key_path.unlink()
    assert client.get(f"/api/documents/{record['id']}", headers=headers).status_code == 503
    result = client.post(f"/api/products/{PAIR}/documents", headers=headers,
        files={"file": ("another.txt", b"new evidence")}, data={"docType": "0"})
    assert result.status_code == 503
    assert not key_path.exists()
    key_path.write_bytes(key)
    assert client.get(f"/api/documents/{record['id']}", headers=headers).content == proof


def test_encrypted_documents_cannot_be_swapped_between_identifiers(client):
    headers, _ = login(client)
    ids = []
    for content in [b"first private file", b"second private file"]:
        response = client.post(f"/api/products/{PAIR}/documents", headers=headers,
            files={"file": ("file.txt", content)}, data={"docType": "0"})
        assert response.status_code == 201
        ids.append(response.json()["id"])
    first, second = [client.evidence_storage / doc_id for doc_id in ids]
    first.write_bytes(second.read_bytes())
    assert client.get(f"/api/documents/{ids[0]}", headers=headers).status_code == 409


def test_wrong_signature_is_rejected(client):
    challenge = client.post("/api/auth/challenge", json={"address": wallet.address}).json()
    other = Account.create()
    signature = Account.sign_message(encode_defunct(text=challenge["message"]), other.key).signature.hex()
    assert client.post("/api/auth/verify", json={"challengeId": challenge["id"], "signature": signature}).status_code == 401


def test_public_config_and_claim_canonicalization(client):
    assert client.get("/api/config").status_code == 200
    headers, _ = login(client)
    body = {"claim": "recycle\u0301", "evidenceHashes": ["0x" + "CD" * 32, "0x" + "cd" * 32]}
    response = client.post(f"/api/products/{PAIR}/claims", headers=headers, json=body)
    assert response.status_code == 201
    record = response.json()
    expected = json.dumps({"schema": "sportchain.claim.v1", "productId": PAIR, "claim": "recyclé", "evidenceHashes": ["0x" + "cd" * 32]}, ensure_ascii=False, separators=(",", ":"))
    assert record["manifest"] == expected
    assert record["hash"] == "0x" + hashlib.sha256(expected.encode()).hexdigest()


def test_expired_challenge_and_session_are_rejected(client):
    headers, _ = login(client)
    with client.app.state.sessions() as db:
        from sqlalchemy import select
        token = db.scalar(select(SessionToken))
        token.expires = 0
        db.commit()
    assert client.get("/api/me", headers=headers).status_code == 401
    challenge = client.post("/api/auth/challenge", json={"address": wallet.address}).json()
    with client.app.state.sessions() as db:
        db.get(Challenge, challenge["id"]).expires = 0
        db.commit()
    signature = Account.sign_message(encode_defunct(text=challenge["message"]), wallet.key).signature.hex()
    assert client.post("/api/auth/verify", json={"challengeId": challenge["id"], "signature": signature}).status_code == 401


def test_upload_limits_and_invalid_types(client):
    headers, _ = login(client)
    for content, kind, expected in [(b"", "1", 422), (b"x", "9", 422), (b"x" * (10 * 1024 * 1024 + 1), "1", 413)]:
        assert client.post(f"/api/products/{PAIR}/documents", headers=headers, files={"file": ("a.txt", content)}, data={"docType": kind}).status_code == expected


def test_private_file_cannot_be_read_by_another_wallet(client):
    headers, _ = login(client)
    response = client.post(f"/api/products/{PAIR}/documents", headers=headers, files={"file": ("a.txt", b"proof")}, data={"docType": "1"})
    other = Account.create()
    challenge = client.post("/api/auth/challenge", json={"address": other.address}).json()
    signature = Account.sign_message(encode_defunct(text=challenge["message"]), other.key).signature.hex()
    auth = client.post("/api/auth/verify", json={"challengeId": challenge["id"], "signature": signature}).json()
    other_headers = {"Authorization": "Bearer " + auth["token"]}
    assert client.get(f"/api/documents/{response.json()['id']}", headers=other_headers).status_code == 403
    assert client.post(f"/api/products/{PAIR}/documents", headers=other_headers, files={"file": ("a.txt", b"bad")}, data={"docType": "1"}).status_code == 403


def test_chunked_multipart_is_limited_before_parsing(client):
    headers, _ = login(client)
    headers["Content-Type"] = "multipart/form-data; boundary=limit-test"
    def stream():
        yield b'--limit-test\r\nContent-Disposition: form-data; name="padding"\r\n\r\n'
        for _ in range(12):
            yield b"x" * (1024 * 1024)
        yield b"\r\n--limit-test--\r\n"
    assert client.post(f"/api/products/{PAIR}/documents", headers=headers, content=stream()).status_code == 413


def test_catalog_starts_empty_and_requires_authorized_creation(client):
    assert client.get('/api/models').json() == []
    body = {'id': 1, 'name': 'User supplied model', 'category': 'Running', 'color': '#f05a18', 'description': 'Entered by a manufacturer'}
    assert client.post('/api/models', json=body).status_code == 401
    headers, _ = login(client)
    assert client.post('/api/models', json=body, headers=headers).status_code == 201
    assert client.get('/api/models').json()[0]['name'] == body['name']
    assert client.post('/api/models', json=body, headers=headers).status_code == 409
    assert client.post('/api/models', json={**body, 'id': 11}, headers=headers).status_code == 422


def test_organizations_start_empty_and_require_administrator(client):
    assert client.get('/api/organizations').json() == []
    headers, _ = login(client)
    body = {'name': 'User organization', 'wallet': wallet.address, 'type': 'manufacturer', 'description': ''}
    assert client.post('/api/organizations', json=body, headers=headers).status_code == 403
    original = client.app.state.chain.roles
    client.app.state.chain.roles = lambda address: ['DEFAULT_ADMIN_ROLE']
    try:
        assert client.post('/api/organizations', json=body, headers=headers).status_code == 201
        assert client.get('/api/organizations').json()[0]['name'] == body['name']
    finally:
        client.app.state.chain.roles = original


def test_pair_labels_require_registering_wallet(client):
    from app.main import identifier
    headers, _ = login(client)
    client.app.state.chain.validate = lambda: None
    code = 'USER-REGISTERED-PAIR'
    response = client.post('/api/identifiers', json={'code':code,'kind':'pair'}, headers=headers)
    assert response.status_code == 201
    assert response.json()['recordId'] == identifier(code)
    assert client.get('/api/config').json()['pairs'][0]['serial'] == code


def test_manifest_is_not_displayed_for_another_product(client):
    headers, _ = login(client)
    prepared = client.post(f"/api/products/{PAIR}/claims", headers=headers,
        json={"claim": "Product-specific claim", "evidenceHashes": []}).json()
    client.app.state.chain.claims = lambda pid: [{"hash": prepared["hash"]}]
    assert client.get(f"/api/products/{PAIR}").json()["claims"][0]["manifest"]["productId"] == PAIR
    other = "0x" + "ef" * 32
    assert client.get(f"/api/products/{other}").json()["claims"][0]["manifest"] is None


@pytest.mark.parametrize("endpoint", ["detail", "list", "batches"])
def test_pair_and_batch_labels_keep_separate_namespaces(client, endpoint):
    """A valid pair ID can equal a batch ID; labels must keep their kind."""
    from app.models import Event, RecordLabel
    original_product = client.app.state.chain.product
    client.app.state.chain.product = lambda pid: {**original_product(pid), "batchId": PAIR, "pendingCustodian": "0x" + "00" * 20}
    with client.app.state.sessions() as db:
        for kind, code in [("pair", "Pair serial"), ("batch", "Batch code")]:
            db.add(RecordLabel(id=kind, record_id=PAIR, kind=kind, code=code, deployment="test:deployment"))
        db.add(Event(id="registration", block=1, log_index=0, name="ProductRegistered", product_id=PAIR, payload="{}", timestamp=1, transaction="0x" + "01" * 32))
        db.add(Event(id="batch", block=1, log_index=1, name="BatchRegistered", product_id="", payload=json.dumps({"batchId": PAIR}), timestamp=1, transaction="0x" + "02" * 32))
        db.commit()
    if endpoint == "batches":
        assert client.get("/api/batches").json()[0]["code"] == "Batch code"
    else:
        row = client.get(f"/api/products/{PAIR}").json() if endpoint == "detail" else client.get("/api/products").json()["items"][0]
        assert row["serial"] == "Pair serial"
        assert row["batchCode"] == "Batch code"
