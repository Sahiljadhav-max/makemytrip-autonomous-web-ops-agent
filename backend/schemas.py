from datetime import datetime
from pydantic import BaseModel, Field


class TaskCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    objective: str = Field(min_length=1)
    target_domains: list[str] = Field(min_length=1)
    frequency: str = "one_time"
    expected_fields: list[str] = []


class TaskOut(BaseModel):
    id: int
    name: str
    objective: str
    target_domains: list[str]
    frequency: str
    expected_fields: list[str]
    status: str
    created_at: datetime

class PlanCreate(BaseModel):
    task_id: int
    steps: list[dict]
    extraction_schema: dict = {}
    requires_approval: bool = False


class PlanOut(BaseModel):
    id: int
    task_id: int
    steps: list[dict]
    extraction_schema: dict
    requires_approval: bool
    approved: bool
    created_at: datetime

class RunCreate(BaseModel):
    plan_id: int


class RunStateUpdate(BaseModel):
    state: str
    message: str = ""
    summary: str = ""


class RunOut(BaseModel):
    id: int
    task_id: int
    plan_id: int
    state: str
    failure_reason: str
    step_log: list[dict]
    started_at: datetime
    updated_at: datetime
    summary: str = ""
    workflow: str | None = None 
    
    
class ExtractedRecordIn(BaseModel):
    entity: str = Field(min_length=1, max_length=300)
    data: dict = {}
    source_url: str = Field(min_length=1, max_length=1000)
    confidence: float = Field(ge=0, le=1)
    notes: str = ""


class ExtractRequest(BaseModel):
    run_id: int
    workflow: str = Field(min_length=1, max_length=100)
    snapshot_id: int | None = None
    records: list[ExtractedRecordIn] = Field(min_length=1)


class ExtractedRecordOut(BaseModel):
    id: int
    run_id: int
    snapshot_id: int | None
    workflow: str
    entity: str
    data: dict
    source_url: str
    confidence: float
    low_confidence: bool
    notes: str
    extracted_at: datetime


class ExtractOut(BaseModel):
    run_id: int
    total: int
    low_confidence_count: int
    records: list[ExtractedRecordOut]


class FeedbackCreate(BaseModel):
    run_id: int
    comparison_id: int | None = None
    reviewer: str = Field(min_length=1, max_length=200)
    decision: str
    note: str = ""


class FeedbackOut(BaseModel):
    id: int
    run_id: int
    comparison_id: int | None
    reviewer: str
    decision: str
    note: str
    created_at: datetime
