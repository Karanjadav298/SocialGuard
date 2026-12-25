from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.cors import CORSMiddleware

from .analysis import analyze_profile, validate_instagram_username
from .image_comparison import (
    ImageValidationError,
    MAX_FILE_SIZE,
    compare_image_data,
    validate_and_hash,
)

app = FastAPI(
    title="SocialGuard API",
    version="0.1.0",
    description="Initial API service for the SocialGuard project.",
)

app.add_middleware(
    CORSMiddleware,
allow_origins=[
    "http://127.0.0.1:5500",
    "http://localhost:5500",
    "https://socialguard-arygb5zfy-karanjadav298-8264.vercel.app",
],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


class ProfileAnalysisRequest(BaseModel):
    suspected_username: str = Field(min_length=1, max_length=31)
    original_username: str | None = Field(default=None, max_length=31)
    suspected_display_name: str | None = Field(default=None, max_length=30)
    original_display_name: str | None = Field(default=None, max_length=30)
    suspected_bio: str | None = Field(default=None, max_length=150)
    original_bio: str | None = Field(default=None, max_length=150)

    @field_validator("suspected_username", "original_username", mode="before")
    @classmethod
    def normalize_usernames(cls, value: object, info: object) -> object:
        if value is None:
            if getattr(info, "field_name", "") == "suspected_username":
                raise ValueError("A suspected Instagram username is required.")
            return None

        if not isinstance(value, str):
            return value

        if not value.strip():
            if getattr(info, "field_name", "") == "suspected_username":
                raise ValueError("A suspected Instagram username is required.")
            return None

        return validate_instagram_username(value)

    @field_validator(
        "suspected_display_name",
        "original_display_name",
        "suspected_bio",
        "original_bio",
        mode="before",
    )
    @classmethod
    def normalize_optional_text(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip() or None
        return value


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    details = [
        {
            "field": ".".join(str(part) for part in error["loc"] if part != "body"),
            "message": error["msg"],
        }
        for error in exc.errors()
    ]
    return JSONResponse(
        status_code=422,
        content={
            "success": False,
            "error": {
                "code": 422,
                "message": "Request validation failed.",
                "details": details,
            },
        },
    )


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(
    request: Request,
    exc: StarletteHTTPException,
) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "success": False,
            "error": {
                "code": exc.status_code,
                "message": str(exc.detail),
            },
        },
        headers=exc.headers,
    )


@app.get("/api/health")
async def health_check() -> dict[str, object]:
    return {
        "success": True,
        "data": {
            "status": "ok",
            "service": "SocialGuard API",
        },
    }


@app.post("/api/profile/analyze")
async def profile_analysis(request: ProfileAnalysisRequest) -> dict[str, object]:
    result = analyze_profile(
        suspected_username=request.suspected_username,
        original_username=request.original_username,
        suspected_display_name=request.suspected_display_name,
        original_display_name=request.original_display_name,
        suspected_bio=request.suspected_bio,
        original_bio=request.original_bio,
    )
    return {"success": True, "data": result}


@app.post("/api/profile-picture/compare")
async def profile_picture_comparison(
    original_picture: UploadFile = File(...),
    suspected_picture: UploadFile = File(...),
) -> dict[str, object]:
    files = (
        ("Original", original_picture),
        ("Suspected", suspected_picture),
    )

    try:
        processed = []
        for label, upload in files:
            content = await upload.read(MAX_FILE_SIZE + 1)
            if len(content) > MAX_FILE_SIZE:
                raise ImageValidationError(f"{label} profile picture exceeds the 10 MB size limit.")
            processed.append(
                validate_and_hash(content, upload.content_type, f"{label} profile picture")
            )
        result = compare_image_data(processed[0], processed[1])
        return {"success": True, "data": result}
    except ImageValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except (OSError, ValueError) as exc:
        raise HTTPException(
            status_code=422,
            detail="A profile picture could not be processed safely.",
        ) from exc
    finally:
        for _, upload in files:
            await upload.close()
