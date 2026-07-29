from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class JobCreateRequest(BaseModel):
    input: str = Field(min_length=1, max_length=5000)


class JobCreateResponse(BaseModel):
    job_id: str


class JobSummary(BaseModel):
    id: str
    status: str
    created_at: datetime
    updated_at: datetime


class JobDetail(BaseModel):
    id: str
    input_text: str
    status: str
    result: Optional[str] = None
    created_at: datetime
    updated_at: datetime
