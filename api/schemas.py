"""
Pydantic models for API request/response validation
"""
from pydantic import BaseModel, Field
from typing import Optional, Literal
from datetime import datetime


class UploadResponse(BaseModel):
    """Response after video upload"""
    job_id: str
    status: Literal["pending", "processing", "completed", "failed"]
    message: str


class JobStatusResponse(BaseModel):
    """Job status response"""
    job_id: str
    status: Literal["pending", "processing", "completed", "failed"]
    progress: Optional[int] = None  # 0-100
    message: Optional[str] = None
    error: Optional[str] = None
    created_at: datetime
    completed_at: Optional[datetime] = None
    pdf_ready: bool = False


class HealthResponse(BaseModel):
    """Health check response"""
    status: str
    timestamp: datetime
    version: str = "1.0.0"
