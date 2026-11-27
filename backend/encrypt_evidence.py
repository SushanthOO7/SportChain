"""Check legacy evidence; pass --apply to encrypt verified plaintext in place.

Back up the database, evidence directory and encryption key before applying.
Uses the same DATABASE_URL, STORAGE_DIR and STORAGE_KEY_FILE as the API.
"""
import argparse
import os
from pathlib import Path

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.chain import ROOT
from app.models import Document
from app.storage import EvidenceStore, MAGIC


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    storage = Path(os.getenv("STORAGE_DIR", str(ROOT / "backend/data/files")))
    store = EvidenceStore(storage, key_file=os.getenv("STORAGE_KEY_FILE"))
    engine = create_engine(os.getenv("DATABASE_URL", f"sqlite:///{ROOT / 'backend/data/sportchain.db'}"))
    legacy = migrated = missing = 0
    try:
        with Session(engine) as db:
            for document in db.scalars(select(Document)):
                path = storage / document.id
                if not path.exists():
                    missing += 1
                    continue
                store.read(document.id, document.doc_hash)
                with path.open("rb") as handle:
                    is_legacy = handle.read(len(MAGIC)) != MAGIC
                if is_legacy:
                    legacy += 1
                    if args.apply:
                        migrated += int(store.migrate_legacy(document.id, document.doc_hash))
        print(f"Verified legacy files: {legacy}; encrypted: {migrated}; missing files: {missing}.")
        if legacy and not args.apply:
            print("No files changed. Back up your data and key, then pass --apply to encrypt legacy files.")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
