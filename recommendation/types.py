from dataclasses import dataclass
from typing import Any

@dataclass
class Recommendation:
    category: str
    item: dict[str, Any]
    score: float


@dataclass
class Outfit:
    recommendations: list[Recommendation]
    score: float


@dataclass
class RecommendationResult:
    detected_category: str
    outfits: list[Outfit]