"""MongoDB backup export service.

Provides an authenticated streaming ZIP of the entire database using
`bson.json_util` extended JSON so BSON-native types (ObjectId, datetime,
UUID, Decimal128, Binary, Regex, etc.) are preserved on export/import.

This module is intentionally isolated: it does NOT touch the shared
`serialize_doc` helper, does NOT alter regular API responses, and only
READS from Mongo — never writes.
"""
import json
import logging
import os
from datetime import datetime, timezone

from bson import json_util
from pymongo import MongoClient
from zipstream import ZipStream, ZIP_DEFLATED

logger = logging.getLogger(__name__)

# Options preserve full BSON fidelity in Extended JSON (Canonical mode).
_JSON_OPTIONS = json_util.CANONICAL_JSON_OPTIONS

# System collections we skip (nothing user-owned lives here).
_SKIP_COLLECTIONS = {"system.indexes", "system.profile", "system.views"}

BACKUP_ZIP_NAME = "raybotixhr-emergent-backup.zip"


def _get_sync_db():
    """Sync MongoClient so we can iterate cursors from the generator without an
    event loop dependency. Reads MONGO_URL/DB_NAME from env exactly like the
    rest of the app."""
    mongo_url = os.environ["MONGO_URL"]
    db_name = os.environ.get("DB_NAME", "hr_consultancy_db")
    client = MongoClient(mongo_url)
    return client, client[db_name], db_name


def _dump_docs_extended_json(cursor) -> bytes:
    """Stream a Mongo cursor into a UTF-8 bytes blob of Extended JSON.

    Format: a JSON array of documents, one document per line. This keeps
    files diffable and easy to re-import with `mongoimport` or `json_util`.
    """
    chunks = [b"[\n"]
    first = True
    count = 0
    for doc in cursor:
        prefix = b"" if first else b",\n"
        line = json_util.dumps(doc, json_options=_JSON_OPTIONS)
        chunks.append(prefix + b"  " + line.encode("utf-8"))
        first = False
        count += 1
    chunks.append(b"\n]\n")
    return b"".join(chunks), count


def build_backup_zipstream() -> tuple[ZipStream, dict]:
    """Build the streaming ZIP of all collections + manifest.

    Returns the ZipStream (an iterable of bytes chunks suitable for
    StreamingResponse) and a summary dict (used for logging).
    """
    client, db, db_name = _get_sync_db()

    zs = ZipStream(compress_type=ZIP_DEFLATED)

    manifest = {
        "database": db_name,
        "export_timestamp": datetime.now(timezone.utc).isoformat(),
        "tool": "bson.json_util (Canonical Extended JSON)",
        "zip_name": BACKUP_ZIP_NAME,
        "collections": [],
        "total_documents": 0,
    }

    try:
        coll_names = sorted(db.list_collection_names())
    except Exception as e:
        client.close()
        raise RuntimeError(f"Failed to list collections: {e}")

    for name in coll_names:
        if name in _SKIP_COLLECTIONS:
            continue
        try:
            cursor = db[name].find({})
            data, count = _dump_docs_extended_json(cursor)
        except Exception as e:
            logger.exception("Failed to dump collection %s", name)
            # Continue exporting other collections; record failure in manifest
            manifest["collections"].append({"name": name, "document_count": 0, "error": str(e)})
            continue

        zs.add(data, f"collections/{name}.json")
        manifest["collections"].append({"name": name, "document_count": count})
        manifest["total_documents"] += count

    # Add manifest as the final entry so it reflects final counts.
    manifest_bytes = json.dumps(manifest, indent=2, sort_keys=True).encode("utf-8")
    zs.add(manifest_bytes, "manifest.json")

    # Also drop a short README so anyone opening the zip understands the format.
    readme = (
        f"raybotixhr MongoDB backup\n"
        f"Database: {db_name}\n"
        f"Exported: {manifest['export_timestamp']}\n"
        f"Format: Extended JSON (Canonical) via bson.json_util\n"
        f"Collections: {len(manifest['collections'])}\n"
        f"Total documents: {manifest['total_documents']}\n\n"
        f"To restore a collection using mongoimport:\n"
        f"  mongoimport --uri <MONGO_URL> --db <target_db> --collection <name> \\\n"
        f"    --file collections/<name>.json --jsonArray --mode upsert\n"
    ).encode("utf-8")
    zs.add(readme, "README.txt")

    # NOTE: we intentionally do not close `client` here — the ZipStream is a
    # generator and needs the cursors alive while consumed. FastAPI's
    # StreamingResponse will exhaust the iterator; closing after that is safe.
    # We store the client on the ZipStream object so the route can close it.
    zs._backup_mongo_client = client  # type: ignore[attr-defined]

    return zs, manifest
