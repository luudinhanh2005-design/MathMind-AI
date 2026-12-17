"""Schemas chuẩn cho Geometry Parser, Geometry Solver và Geometry Verifier."""

from __future__ import annotations

import dataclasses
from typing import Any

# Trạng thái chuẩn theo đặc tả TASK 02
VERIFIED = "VERIFIED"
FAILED = "FAILED"
UNVERIFIED = "UNVERIFIED"
INSUFFICIENT_DATA = "INSUFFICIENT_DATA"
UNSUPPORTED = "UNSUPPORTED"

SOLVED = "solved"
PARSED = "parsed"
CONTRADICTORY = "contradictory"
TIMEOUT = "timeout"


@dataclasses.dataclass
class GeometryObject:
    id: str
    type: str
    properties: dict[str, Any] = dataclasses.field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {"id": self.id, "type": self.type}
        if self.properties:
            payload["properties"] = dict(self.properties)
        return payload


@dataclasses.dataclass
class GeometryRelation:
    relation: str
    objects: list[str] = dataclasses.field(default_factory=list)
    points: list[str] = dataclasses.field(default_factory=list)
    value: Any = None
    unit: str = ""
    source: str = "text"
    extra: dict[str, Any] = dataclasses.field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {"relation": self.relation}
        if self.objects:
            payload["objects"] = list(self.objects)
        if self.points:
            payload["points"] = list(self.points)
        if self.value is not None:
            payload["value"] = self.value
        if self.unit:
            payload["unit"] = self.unit
        if self.source != "text":
            payload["source"] = self.source
        if self.extra:
            payload["extra"] = dict(self.extra)
        return payload


@dataclasses.dataclass
class GeometryTarget:
    relation: str
    objects: list[str] = dataclasses.field(default_factory=list)
    points: list[str] = dataclasses.field(default_factory=list)
    unit: str = ""

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {"relation": self.relation}
        if self.objects:
            payload["objects"] = list(self.objects)
        if self.points:
            payload["points"] = list(self.points)
        if self.unit:
            payload["unit"] = self.unit
        return payload


@dataclasses.dataclass
class TargetExtraction:
    """Kết quả tách Given facts / Requested target từ câu hỏi."""

    requested_targets: list[GeometryTarget] = dataclasses.field(default_factory=list)
    given_facts: list[str] = dataclasses.field(default_factory=list)
    question_clause: str = ""
    target_object_hint: str = ""
    target_confidence: float = 0.0
    solver_eligible: bool = False
    solver_ineligibility_reason: str = ""
    is_proof: bool = False
    is_multi_target: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "requested_targets": [t.to_dict() for t in self.requested_targets],
            "given_facts": list(self.given_facts),
            "question_clause": self.question_clause,
            "target_object_hint": self.target_object_hint,
            "target_confidence": round(self.target_confidence, 3),
            "solver_eligible": self.solver_eligible,
            "solver_ineligibility_reason": self.solver_ineligibility_reason,
            "is_proof": self.is_proof,
            "is_multi_target": self.is_multi_target,
        }


@dataclasses.dataclass
class DiagramData:
    objects: list[dict[str, Any]] = dataclasses.field(default_factory=list)
    relations: list[dict[str, Any]] = dataclasses.field(default_factory=list)
    status: str = UNSUPPORTED
    unsupported_statements: list[str] = dataclasses.field(default_factory=list)
    raw_asy: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "objects": list(self.objects),
            "relations": list(self.relations),
            "unsupported_statements": list(self.unsupported_statements),
        }


@dataclasses.dataclass
class GeometryProblem:
    original_text: str
    problem_type: str = "unknown"
    objects: list[GeometryObject] = dataclasses.field(default_factory=list)
    givens: list[GeometryRelation] = dataclasses.field(default_factory=list)
    relations: list[GeometryRelation] = dataclasses.field(default_factory=list)
    targets: list[GeometryTarget] = dataclasses.field(default_factory=list)
    diagram: DiagramData | None = None
    status: str = PARSED
    issues: list[str] = dataclasses.field(default_factory=list)
    unit: str = ""
    target_extraction: TargetExtraction | None = None

    def to_dict(self) -> dict[str, Any]:
        payload = {
            "original_text": self.original_text,
            "problem_type": self.problem_type,
            "status": self.status,
            "objects": [obj.to_dict() for obj in self.objects],
            "givens": [g.to_dict() for g in self.givens],
            "relations": [r.to_dict() for r in self.relations],
            "targets": [t.to_dict() for t in self.targets],
            "diagram": self.diagram.to_dict() if self.diagram else None,
            "issues": list(self.issues),
            "unit": self.unit,
        }
        if self.target_extraction is not None:
            payload["target_extraction"] = self.target_extraction.to_dict()
        return payload


@dataclasses.dataclass
class GeometrySolution:
    status: str = UNSUPPORTED
    method: str = ""
    final_answer: str = ""
    unit: str = ""
    exact_expr: str = ""
    numeric_value: float | None = None
    steps: list[str] = dataclasses.field(default_factory=list)
    formulas: list[str] = dataclasses.field(default_factory=list)
    calculations: list[dict[str, Any]] = dataclasses.field(default_factory=list)
    intermediates: dict[str, Any] = dataclasses.field(default_factory=dict)
    elapsed_ms: float = 0.0
    reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "method": self.method,
            "final_answer": self.final_answer,
            "unit": self.unit,
            "exact_expr": self.exact_expr,
            "numeric_value": self.numeric_value,
            "steps": list(self.steps),
            "formulas": list(self.formulas),
            "calculations": list(self.calculations),
            "intermediates": dict(self.intermediates),
            "elapsed_ms": round(self.elapsed_ms, 2),
            "reason": self.reason,
        }


@dataclasses.dataclass
class GeometryVerificationResult:
    status: str = UNVERIFIED
    checks: list[dict[str, Any]] = dataclasses.field(default_factory=list)
    errors: list[str] = dataclasses.field(default_factory=list)
    unverified_reasons: list[str] = dataclasses.field(default_factory=list)
    comparison: dict[str, Any] = dataclasses.field(default_factory=dict)
    detail: str = ""
    log_info: dict[str, Any] = dataclasses.field(default_factory=dict)
    constraint_results: list[dict[str, Any]] = dataclasses.field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "checks": list(self.checks),
            "errors": list(self.errors),
            "unverified_reasons": list(self.unverified_reasons),
            "comparison": dict(self.comparison),
            "detail": self.detail,
            "log_info": dict(self.log_info),
            "constraint_results": list(self.constraint_results),
        }
