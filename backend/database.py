"""MongoDB client + serialization helpers."""
import os
from datetime import datetime, date
from motor.motor_asyncio import AsyncIOMotorClient
from pathlib import Path
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")

mongo_url = os.environ["MONGO_URL"]
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ.get("DB_NAME", "hr_consultancy_db")]


def _serialize_value(v):
    if isinstance(v, datetime):
        return v.isoformat()
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, dict):
        return {k: _serialize_value(val) for k, val in v.items()}
    if isinstance(v, list):
        return [_serialize_value(x) for x in v]
    return v


def serialize_doc(doc: dict) -> dict:
    """Recursively serialize Mongo doc to JSON-safe dict.
    Strips _id, converts datetimes to ISO strings.
    """
    if not doc:
        return doc
    out = {}
    for k, v in doc.items():
        if k == "_id":
            continue
        out[k] = _serialize_value(v)
    return out


def prepare_for_mongo(doc: dict) -> dict:
    """Convert datetime to ISO string before saving to Mongo."""
    return _serialize_value(doc)
