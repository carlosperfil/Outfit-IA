from dataclasses import dataclass
from typing import Any

@dataclass
class Recommendation:
    category: str
    item: dict[str, Any]
    score: float

@dataclass
class RecommendationResult:
    detected_category: str
    recommendations: list[Recommendation]