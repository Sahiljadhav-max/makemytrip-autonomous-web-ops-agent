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


class RunOut(BaseModel):
    id: int
    task_id: int
    plan_id: int
    state: str
    failure_reason: str
    step_log: list[dict]
    started_at: datetime
    updated_at: datetime