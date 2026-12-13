"""POST /api/resume/upload : read a resume and return the extracted profile."""
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from app.config import settings
from app.deps import rate_limited
from app.schemas import UploadResponse
from app.services.resume_parser import ResumeParseError, extract_text, validate_upload
from app.services.skill_extractor import build_profile

router = APIRouter(prefix="/api/resume", tags=["resume"])


@router.post("/upload", response_model=UploadResponse, dependencies=[Depends(rate_limited)])
def upload_resume(file: UploadFile = File(...)):
    # Read at most (limit + 1 byte) so a huge file can't fill memory
    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    data = file.file.read(max_bytes + 1)
    try:
        validate_upload(file.filename or "", len(data), settings.MAX_UPLOAD_MB)
        text = extract_text(file.filename or "", data)
    except ResumeParseError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    finally:
        del data  # nothing is saved; drop the file bytes right away

    profile = build_profile(text)
    failed = profile.pop("failed_fields", [])
    labels = {"skills": "skills", "experience_years": "experience", "education": "education",
              "job_titles": "job titles", "location": "location"}
    warnings = [f"Couldn't read your {labels[f]} automatically. Please fill it in below." for f in failed]
    return {"profile": profile, "resume_text": text, "filename": file.filename, "warnings": warnings}
