from typing import List, Optional

from pydantic import BaseModel, Field


class AnalyzeRequest(BaseModel):
    url: str


class HtmlUploadStartRequest(BaseModel):
    """Open a chunked-upload session (#341) before streaming the pieces."""

    filename: str = ""
    size: int = 0
    part_bytes: int = Field(default=0, ge=0, le=1024 * 1024)


class DistillRequest(BaseModel):
    url: str = ""
    name: Optional[str] = None
    color: Optional[str] = None
    display: Optional[str] = None
    orientation: Optional[str] = None
    options: dict = Field(default_factory=dict)
    enable_cloud: bool = False
    pow_challenge: str = ""
    pow_solution: str = ""
    app_id: str = ""
    edit_token: str = ""


class HistoryImportPayload(BaseModel):
    version: int = 1
    items: List[dict] = Field(default_factory=list)


class HistoryBulkDeletePayload(BaseModel):
    app_ids: List[str] = Field(default_factory=list)
    edit_tokens: dict[str, str] = Field(default_factory=dict)


class ProfileUpdatePayload(BaseModel):
    name: str = ""
    bio_md: str = ""


class CommentPayload(BaseModel):
    body: str = ""
    rating: Optional[int] = None


class VisibilityPayload(BaseModel):
    visibility: str
    edit_token: str = ""
    tags: Optional[List[str]] = None
    languages: Optional[List[str]] = None
    description: Optional[str] = None


class UpdateUrlRequest(BaseModel):
    url: str
    edit_token: Optional[str] = None


class ReportPayload(BaseModel):
    reason: str = ""
