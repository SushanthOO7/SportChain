"""AES-256-GCM protection for persisted private evidence, independent of RBAC.

Hashes always identify the original plaintext. Document IDs are authenticated as
associated data, so swapping encrypted files cannot silently swap their identity.
Keep the key separately from files in production; this is a local-course default.
"""
import hashlib
import hmac
import os
from pathlib import Path
import secrets
import tempfile

from Crypto.Cipher import AES

MAGIC = b"SPORTCHAIN-AESGCM-1\x00"


class EvidenceIntegrityError(ValueError):
    pass


class EvidenceKeyError(RuntimeError):
    pass


class EvidenceStore:
    def __init__(self, directory, key_file=None):
        self.directory = Path(directory)
        self.key_file = Path(key_file) if key_file else self.directory.parent / f".{self.directory.name}.key"

    def _key(self, create=False):
        if not self.key_file.exists() and create:
            # A missing key must not be silently replaced when ciphertext exists.
            for path in self.directory.iterdir():
                if path.is_file():
                    with path.open("rb") as handle:
                        if handle.read(len(MAGIC)) == MAGIC:
                            raise EvidenceKeyError("Restore the evidence encryption key from backup")
            self.key_file.parent.mkdir(parents=True, exist_ok=True)
            # Publish a complete 0600 key atomically, including across API workers.
            descriptor, temporary = tempfile.mkstemp(prefix=".evidence-key-", dir=self.key_file.parent)
            try:
                with os.fdopen(descriptor, "wb") as handle:
                    handle.write(secrets.token_bytes(32))
                    handle.flush()
                    os.fsync(handle.fileno())
                try:
                    os.link(temporary, self.key_file)
                except FileExistsError:
                    pass
            finally:
                Path(temporary).unlink(missing_ok=True)
        try:
            key = self.key_file.read_bytes()
        except OSError as error:
            raise EvidenceKeyError("The evidence encryption key is unavailable") from error
        if len(key) != 32:
            raise EvidenceKeyError("The evidence encryption key must contain exactly 32 bytes")
        return key

    def _encrypted(self, doc_id, plaintext):
        cipher = AES.new(self._key(create=True), AES.MODE_GCM, nonce=secrets.token_bytes(12))
        cipher.update(doc_id.encode("ascii"))
        ciphertext, tag = cipher.encrypt_and_digest(plaintext)
        return MAGIC + cipher.nonce + tag + ciphertext

    def write(self, doc_id, plaintext):
        data = self._encrypted(doc_id, plaintext)
        descriptor = os.open(self.directory / doc_id, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(data)

    def read(self, doc_id, expected_hash):
        data = (self.directory / doc_id).read_bytes()
        if data.startswith(MAGIC):
            offset = len(MAGIC)
            try:
                cipher = AES.new(self._key(), AES.MODE_GCM, nonce=data[offset:offset + 12])
                cipher.update(doc_id.encode("ascii"))
                plaintext = cipher.decrypt_and_verify(data[offset + 28:], data[offset + 12:offset + 28])
            except ValueError as error:
                raise EvidenceIntegrityError("Private document integrity verification failed") from error
        else:
            # Compatibility for existing local files; migration is explicit and reversible via backup.
            plaintext = data
        actual = "0x" + hashlib.sha256(plaintext).hexdigest()
        if not hmac.compare_digest(actual, expected_hash):
            raise EvidenceIntegrityError("Private document integrity verification failed")
        return plaintext

    def migrate_legacy(self, doc_id, expected_hash):
        path = self.directory / doc_id
        with path.open("rb") as handle:
            encrypted = handle.read(len(MAGIC)) == MAGIC
        plaintext = self.read(doc_id, expected_hash)
        if encrypted:
            return False
        payload = self._encrypted(doc_id, plaintext)
        descriptor, temporary = tempfile.mkstemp(prefix=".encrypt-", dir=self.directory)
        try:
            with os.fdopen(descriptor, "wb") as handle:
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, path)
        finally:
            Path(temporary).unlink(missing_ok=True)
        return True
