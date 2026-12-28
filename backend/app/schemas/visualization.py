"""Pydantic schemas for Interactive Math Visualization (spec v1).

``VisualizationSpec`` is the single source of truth shared between backend and
frontend. Backend always re-validates and recomputes derived data (samples,
roots, extrema, intersections) with SymPy; clients never trust LLM output.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional, Tuple

from pydantic import BaseModel, ConfigDict, Field, field_validator

ExpressionKind = Literal[
    "explicit", "parametric", "polar", "inequality", "implicit", "parametric_surface"
]
InequalityOp = Literal[">", ">=", "<", "<="]
Visibility = Literal["private", "unlisted", "public"]


class Viewport(BaseModel):
    model_config = ConfigDict(extra="forbid")
    x: Tuple[float, float] = (-10.0, 10.0)
    y: Tuple[float, float] = (-8.0, 8.0)

    @field_validator("x", "y")
    @classmethod
    def _ordered(cls, value: Tuple[float, float]) -> Tuple[float, float]:
        low, high = value
        if not (low < high):
            raise ValueError("viewport range must be increasing")
        if high - low > 200 or low < -1000 or high > 1000:
            raise ValueError("viewport range is out of bounds")
        return (float(low), float(high))


class VisualizationExpression(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(min_length=1, max_length=64)
    kind: ExpressionKind = "explicit"
    expression: str = Field(default="", max_length=300)
    x_expression: str = Field(default="", max_length=300)
    y_expression: str = Field(default="", max_length=300)
    # 3D: z(t) cho đường cong, z(u, v) cho mặt tham số.
    z_expression: str = Field(default="", max_length=300)
    # 2D explicit: khoảng x. 3D implicit: khoảng z (mặc định -4..4).
    domain: Optional[Tuple[float, float]] = None
    t_range: Optional[Tuple[float, float]] = None
    theta_range: Optional[Tuple[float, float]] = None
    u_range: Optional[Tuple[float, float]] = None
    v_range: Optional[Tuple[float, float]] = None
    inequality: InequalityOp = ">="
    color: str = Field(default="#4f46e5", pattern=r"^#[0-9a-fA-F]{6}$")
    visible: bool = True
    weight: float = Field(default=2.5, ge=0.5, le=8)
    label: str = Field(default="", max_length=80)


class VisualizationParameter(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(pattern=r"^[a-zA-Z][a-zA-Z0-9_]{0,15}$")
    value: float = 1.0
    min: float = -5.0
    max: float = 5.0
    step: float = Field(default=0.1, gt=0, le=2)
    label: str = Field(default="", max_length=40)

    @field_validator("min", "max", "value")
    @classmethod
    def _finite(cls, value: float) -> float:
        if value != value or value in (float("inf"), float("-inf")):
            raise ValueError("parameter values must be finite")
        return float(value)


class VisualizationMarker(BaseModel):
    model_config = ConfigDict(extra="forbid")
    x: float
    y: float
    z: Optional[float] = None
    label: str = Field(default="", max_length=60)
    kind: str = Field(default="point", max_length=24)
    color: str = Field(default="#dc2626", pattern=r"^#[0-9a-fA-F]{6}$")
    step_id: Optional[str] = Field(default=None, max_length=80)
    highlight: bool = False
    note: str = Field(default="", max_length=300)


class ParameterMilestone(BaseModel):
    """Mốc giá trị của tham số (ví dụ nơi Δ = 0) để thanh trượt bắt dính và phát sáng."""

    model_config = ConfigDict(extra="forbid")
    name: str = Field(pattern=r"^[a-zA-Z][a-zA-Z0-9_]{0,15}$")
    value: float
    label: str = Field(default="", max_length=80)
    note: str = Field(default="", max_length=300)
    kind: str = Field(default="boundary", max_length=24)
    x: Optional[float] = None
    y: Optional[float] = None
    color: str = Field(default="#f59e0b", pattern=r"^#[0-9a-fA-F]{6}$")

    @field_validator("value", "x", "y")
    @classmethod
    def _finite(cls, value: Optional[float]) -> Optional[float]:
        if value is None:
            return value
        if value != value or value in (float("inf"), float("-inf")):
            raise ValueError("milestone values must be finite")
        return float(value)


class VisualizationSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: Literal["1.0"] = "1.0"
    template: str = Field(default="", max_length=64)
    title: str = Field(default="", max_length=160)
    kind: Literal[
        "graph2d", "graph3d", "geometry2d", "geometry3d", "numberline"
    ] = "graph2d"
    expressions: List[VisualizationExpression] = Field(default_factory=list, max_length=8)
    parameters: List[VisualizationParameter] = Field(default_factory=list, max_length=8)
    viewport: Viewport = Field(default_factory=Viewport)
    markers: List[VisualizationMarker] = Field(default_factory=list, max_length=48)
    parameter_milestones: List[ParameterMilestone] = Field(default_factory=list, max_length=12)
    analysis: Dict[str, Any] = Field(default_factory=dict)
    geometry: Dict[str, Any] = Field(default_factory=dict)
    step_ids: List[str] = Field(default_factory=list, max_length=64)
    caption: str = Field(default="", max_length=600)
    source: str = Field(default="manual", max_length=24)


class VisualizationValidateRequest(BaseModel):
    spec: VisualizationSpec


class VisualizationValidateResponse(BaseModel):
    valid: bool
    errors: List[str] = Field(default_factory=list)
    spec: Optional[VisualizationSpec] = None


class FromExpressionRequest(BaseModel):
    # Rỗng được phép với kind="parametric" (dùng x_expression/y_expression).
    expression: str = Field(default="", max_length=300)
    kind: ExpressionKind = "explicit"
    # "3d": dựng hình 3D (spec.kind="graph3d") thay vì đồ thị 2D.
    #   explicit -> mặt z = f(x, y)
    #   parametric -> đường cong (x(t), y(t), z(t))
    #   parametric_surface -> mặt (x(u, v), y(u, v), z(u, v))
    #   implicit -> mặt ẩn f(x, y, z) = 0
    space: Literal["2d", "3d"] = "2d"
    x_expression: str = Field(default="", max_length=300)
    y_expression: str = Field(default="", max_length=300)
    z_expression: str = Field(default="", max_length=300)
    inequality: InequalityOp = ">="
    t_range: Optional[Tuple[float, float]] = None
    u_range: Optional[Tuple[float, float]] = None
    v_range: Optional[Tuple[float, float]] = None
    z_range: Optional[Tuple[float, float]] = None
    title: str = Field(default="", max_length=160)
    viewport: Optional[Viewport] = None
    parameters: Dict[str, float] = Field(default_factory=dict)
    step_ids: List[str] = Field(default_factory=list)
    include_samples: bool = True


class EvaluateRequest(BaseModel):
    spec: VisualizationSpec
    parameters: Dict[str, float] = Field(default_factory=dict)
    include_samples: bool = True


class EvaluateResponse(BaseModel):
    spec: VisualizationSpec
    samples: Dict[str, List[List[List[float]]]] = Field(default_factory=dict)
    markers: List[VisualizationMarker] = Field(default_factory=list)
    analysis: Dict[str, Any] = Field(default_factory=dict)
    errors: List[str] = Field(default_factory=list)


class VisualizationCreateRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=160)
    spec: VisualizationSpec
    visibility: Visibility = "private"
    source: str = Field(default="manual", max_length=24)
    problem_hash: Optional[str] = Field(default=None, max_length=64)


class VisualizationUpdateRequest(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=160)
    spec: Optional[VisualizationSpec] = None
    visibility: Optional[Visibility] = None


class VisualizationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    owner_id: Optional[int] = None
    title: str
    spec: VisualizationSpec
    visibility: Visibility
    source: str
    problem_hash: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None


class VisualizationListResponse(BaseModel):
    items: List[VisualizationOut] = Field(default_factory=list)
    total: int = 0


class VisualizationAiRequest(BaseModel):
    expression: str = Field(default="", max_length=300)
    kind: ExpressionKind = "explicit"
    space: Literal["2d", "3d"] = "2d"
    title: str = Field(default="", max_length=160)
    prompt: str = Field(default="", max_length=300)
    x_expression: str = Field(default="", max_length=300)
    y_expression: str = Field(default="", max_length=300)
    z_expression: str = Field(default="", max_length=300)
    t_range: Optional[Tuple[float, float]] = None
    u_range: Optional[Tuple[float, float]] = None
    v_range: Optional[Tuple[float, float]] = None


class VisualizationEventRequest(BaseModel):
    event_type: Literal["view", "save", "param_change"]
    visualization_id: Optional[int] = None
    detail: str = Field(default="", max_length=180)


class VisualizationEventOut(BaseModel):
    id: int
    user_id: Optional[int] = None
    visualization_id: Optional[int] = None
    event_type: str
    detail: str = ""
    created_at: datetime
