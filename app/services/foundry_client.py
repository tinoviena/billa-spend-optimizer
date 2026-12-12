from collections.abc import Sequence
from typing import Protocol

from pydantic import BaseModel, Field

from app.core.config import Settings


class NormalizedLabel(BaseModel):
    normalized_name: str
    brand: str | None = None
    category: str | None = None
    is_clever: bool = False
    is_promo_or_sticker: bool = False


class OptimizationEnrichment(BaseModel):
    recommendations: list[str] = Field(default_factory=list)


class ReceiptAnalyzerClient(Protocol):
    async def normalize_labels(self, labels: Sequence[str]) -> list[NormalizedLabel]: ...
    async def enrich_optimization(self, report_json: dict[str, object]) -> OptimizationEnrichment: ...


class FoundryAdapter:
    """Optional boundary; deterministic parsing and arithmetic remain authoritative."""

    def __init__(self, settings: Settings) -> None:
        self.enabled = bool(settings.foundry_project_endpoint and settings.foundry_model_deployment)

    async def normalize_labels(self, labels: Sequence[str]) -> list[NormalizedLabel]:
        # TODO: call Foundry structured outputs and cache results by raw label.
        return [NormalizedLabel(normalized_name=label) for label in labels]

    async def enrich_optimization(self, report_json: dict[str, object]) -> OptimizationEnrichment:
        # TODO: invoke only after deterministic verification succeeds or explicitly requests repair.
        del report_json
        return OptimizationEnrichment()
