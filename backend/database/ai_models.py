from datetime import datetime
from sqlalchemy import String, Text, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from database.db import Base


class LlmCall(Base):
    __tablename__ = "llm_calls"

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int | None] = mapped_column(ForeignKey("runs.id"), nullable=True)
    stage: Mapped[str] = mapped_column(String(50))  # plan, reasoning, completion
    model: Mapped[str] = mapped_column(String(100), default="")
    status: Mapped[str] = mapped_column(String(20), default="success")  # success or failed
    error_type: Mapped[str] = mapped_column(String(50), default="")
    error_detail: Mapped[str] = mapped_column(Text, default="")
    prompt: Mapped[str] = mapped_column(Text, default="")
    response: Mapped[str] = mapped_column(Text, default="")
    duration_ms: Mapped[int] = mapped_column(default=0)
    tokens_in: Mapped[int | None] = mapped_column(nullable=True)
    tokens_out: Mapped[int | None] = mapped_column(nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class AiRunResult(Base):
    """What the AI decided for one run: reasoning, completion, and the final report text."""
    __tablename__ = "ai_run_results"

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("runs.id"))
    reasoning: Mapped[str] = mapped_column(Text, default="{}")    # JSON text
    completion: Mapped[str] = mapped_column(Text, default="{}")   # JSON text
    report_text: Mapped[str] = mapped_column(Text, default="")
    final_status: Mapped[str] = mapped_column(String(30), default="")  # completed or pending_review
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)