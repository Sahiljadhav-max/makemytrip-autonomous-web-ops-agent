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