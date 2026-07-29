"""File upload/download endpoints backed by object storage."""
import uuid
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Header, Query
from fastapi.responses import Response

from auth import get_current_user, decode_token
from database import db, serialize_doc
from storage_service import put_object, get_object, guess_ct, make_storage_path

router = APIRouter(prefix="/files", tags=["files"])

MAX_FILE_MB = 15


@router.post("/upload")
async def upload(
    file: UploadFile = File(...),
    entity_type: str = Form(...),
    entity_id: str = Form(...),
    label: Optional[str] = Form(None),
    current=Depends(get_current_user),
):
    data = await file.read()
    if len(data) > MAX_FILE_MB * 1024 * 1024:
        raise HTTPException(status_code=400, detail=f"File too large (max {MAX_FILE_MB}MB)")
    if len(data) == 0:
        raise HTTPException(status_code=400, detail="Empty file")

    path = make_storage_path(entity_type, entity_id, file.filename or "file.bin")
    ct = file.content_type or guess_ct(file.filename or "")

    try:
        result = put_object(path, data, ct)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Upload failed: {e}")

    now = datetime.utcnow().isoformat()
    doc = {
        "id": str(uuid.uuid4()),
        "storage_path": result["path"],
        "original_filename": file.filename,
        "label": label,
        "content_type": ct,
        "size": result.get("size", len(data)),
        "entity_type": entity_type,
        "entity_id": entity_id,
        "uploaded_by": current["id"],
        "uploaded_by_name": current["name"],
        "is_deleted": False,
        "created_at": now,
    }
    await db.files.insert_one(doc)

    # Also attach to entity for quick lookup
    if entity_type == "candidate":
        await db.candidates.update_one({"id": entity_id}, {"$push": {"attachments": {"id": doc["id"], "label": label or "resume", "filename": file.filename, "content_type": ct, "size": doc["size"], "uploaded_at": now}}, "$set": {"resume_url": f"/api/files/{doc['id']}/download"} if (label or 'resume').lower() == 'resume' else {}})
    elif entity_type == "onboarding":
        await db.onboardings.update_one({"id": entity_id}, {"$push": {"attachments": {"id": doc["id"], "label": label or "document", "filename": file.filename, "content_type": ct, "size": doc["size"], "uploaded_at": now}}})
    elif entity_type == "offboarding":
        await db.offboardings.update_one({"id": entity_id}, {"$push": {"attachments": {"id": doc["id"], "label": label or "document", "filename": file.filename, "content_type": ct, "size": doc["size"], "uploaded_at": now}}})

    return {"id": doc["id"], "original_filename": doc["original_filename"], "label": label, "size": doc["size"], "content_type": ct, "download_url": f"/api/files/{doc['id']}/download"}


@router.get("/{file_id}/download")
async def download(file_id: str, authorization: Optional[str] = Header(None), auth: Optional[str] = Query(None)):
    # Support ?auth=... query param for direct browser downloads
    token = None
    if authorization and authorization.startswith("Bearer "):
        token = authorization.split(" ", 1)[1]
    elif auth:
        token = auth
    if not token:
        raise HTTPException(status_code=401, detail="Missing auth token")
    payload = decode_token(token)
    user_id = payload.get("sub")
    user = await db.users.find_one({"id": user_id})
    if not user:
        raise HTTPException(status_code=401, detail="User not found")

    record = await db.files.find_one({"id": file_id, "is_deleted": False})
    if not record:
        raise HTTPException(status_code=404, detail="File not found")

    try:
        data, ct = get_object(record["storage_path"])
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Download failed: {e}")

    filename = record.get("original_filename") or "file"
    return Response(content=data, media_type=record.get("content_type") or ct, headers={"Content-Disposition": f'inline; filename="{filename}"'})


@router.delete("/{file_id}")
async def soft_delete(file_id: str, current=Depends(get_current_user)):
    rec = await db.files.find_one({"id": file_id})
    if not rec:
        raise HTTPException(status_code=404, detail="File not found")
    await db.files.update_one({"id": file_id}, {"$set": {"is_deleted": True}})
    if rec.get("entity_type") == "candidate":
        await db.candidates.update_one({"id": rec["entity_id"]}, {"$pull": {"attachments": {"id": file_id}}})
    elif rec.get("entity_type") == "onboarding":
        await db.onboardings.update_one({"id": rec["entity_id"]}, {"$pull": {"attachments": {"id": file_id}}})
    elif rec.get("entity_type") == "offboarding":
        await db.offboardings.update_one({"id": rec["entity_id"]}, {"$pull": {"attachments": {"id": file_id}}})
    return {"ok": True}


@router.get("")
async def list_files(entity_type: str, entity_id: str, current=Depends(get_current_user)):
    docs = await db.files.find({"entity_type": entity_type, "entity_id": entity_id, "is_deleted": False}, {"_id": 0, "storage_path": 0}).to_list(200)
    return [serialize_doc(d) for d in docs]
