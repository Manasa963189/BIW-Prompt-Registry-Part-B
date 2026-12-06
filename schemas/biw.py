"""Pydantic v2 contracts for the synthetic BIW activity-monitoring workflow."""
from __future__ import annotations

from datetime import date
from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Status(str, Enum):
    COMPLETED = "Completed"
    IN_PROGRESS = "In Progress"
    DELAYED = "Delayed"
    BLOCKED = "Blocked"


class BlockerCategory(str, Enum):
    DESIGN_DATA = "design_data"
    MATERIAL = "material"
    EQUIPMENT = "equipment"
    SUPPLIER = "supplier"
    APPROVAL = "approval"
    OTHER = "other"


ActivityName = str


class ExtractorInput(Contract):
    report_date: date
    update_text: str = Field(min_length=1, max_length=4000)


class ExtractedActivity(Contract):
    activity_name: ActivityName = Field(
        min_length=3,
        max_length=120,
        pattern=r"^[A-Za-z0-9][A-Za-z0-9 .&/()'-]*$",
    )
    owner: str | None = Field(default=None, min_length=2, max_length=80)
    planned_date: date | None = None
    progress_pct: int | None = Field(default=None, ge=0, le=100, strict=True)
    blocker: str | None = Field(default=None, max_length=250)
    blocker_category: BlockerCategory | None = None


class ExtractorOutput(Contract):
    activities: list[ExtractedActivity] = Field(max_length=100)
    out_of_scope: bool = False

    @model_validator(mode="after")
    def empty_only_if_out_of_scope(self) -> ExtractorOutput:
        if not self.activities and not self.out_of_scope:
            raise ValueError(
                "No activities extracted: set out_of_scope=true or extract at least one"
            )
        return self


class ClassifierInput(Contract):
    report_date: date
    activities: list[ExtractedActivity] = Field(min_length=1, max_length=100)


class ClassifiedBase(Contract):
    """Lenient record used by the validator so it can inspect incorrect model output."""

    activity_name: ActivityName = Field(min_length=3, max_length=120)
    status: Status
    delay_days: int = Field(ge=0, le=365, strict=True)
    escalation_owner: str | None = Field(default=None, min_length=2, max_length=80)
    rationale: str = Field(min_length=10, max_length=300)


class ClassifiedActivity(ClassifiedBase):
    @model_validator(mode="after")
    def business_rules(self) -> ClassifiedActivity:
        if self.status == Status.DELAYED and self.delay_days == 0:
            raise ValueError("Delayed activity must have delay_days > 0")
        expected_owner = "Section Head" if self.delay_days > 3 else None
        if self.escalation_owner != expected_owner:
            raise ValueError(
                "delay_days > 3 requires escalation_owner='Section Head'; "
                "otherwise escalation_owner must be null"
            )
        return self


class ClassifierOutput(Contract):
    classified: list[ClassifiedActivity] = Field(min_length=1, max_length=100)


RuleId = Literal["R1", "R2", "R3", "R4", "R5", "R6"]


class ValidatorInput(Contract):
    report_date: date
    extracted: list[ExtractedActivity] = Field(min_length=1, max_length=100)
    classified: list[ClassifiedBase] = Field(min_length=1, max_length=100)


class Violation(Contract):
    activity_name: ActivityName = Field(min_length=3, max_length=120)
    rule_id: RuleId
    message: str = Field(min_length=5, max_length=200)


class ValidatorOutput(Contract):
    passed: bool
    violations: list[Violation] = Field(max_length=600)

    @model_validator(mode="after")
    def passed_consistent(self) -> ValidatorOutput:
        if self.passed and self.violations:
            raise ValueError("passed=true but violations listed")
        if not self.passed and not self.violations:
            raise ValueError("passed=false requires at least one violation")
        return self


class SummaryInput(Contract):
    report_date: date
    classified: list[ClassifiedActivity] = Field(max_length=100)
    violations: list[Violation] = Field(default_factory=list, max_length=600)


class NextAction(Contract):
    activity_name: ActivityName = Field(min_length=3, max_length=120)
    owner: str = Field(min_length=2, max_length=80)
    action: str = Field(min_length=5, max_length=200)


class SummaryOutput(Contract):
    headline: str = Field(min_length=10, max_length=200)
    total: int = Field(ge=0, le=100, strict=True)
    completed: int = Field(ge=0, le=100, strict=True)
    in_progress: int = Field(ge=0, le=100, strict=True)
    delayed: int = Field(ge=0, le=100, strict=True)
    blocked: int = Field(ge=0, le=100, strict=True)
    risks: list[str] = Field(max_length=200)
    next_actions: list[NextAction] = Field(max_length=100)

    @model_validator(mode="after")
    def counts_and_actions(self) -> SummaryOutput:
        if self.completed + self.in_progress + self.delayed + self.blocked != self.total:
            raise ValueError("Status counts must add up to total")
        if (self.delayed + self.blocked) > 0 and not self.next_actions:
            raise ValueError("Delayed/Blocked activities require next_actions")
        return self
