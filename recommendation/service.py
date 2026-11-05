import numpy as np
import pandas as pd

from .types import Recommendation, RecommendationResult


def complementary_categories(category: str) -> list[str]:
    categories = {
        "Parte de Cima": ["Parte de Baixo", "Casacos e Jaquetas"],
        "Parte de Baixo": ["Parte de Cima", "Casacos e Jaquetas"],
        "Calçados": [
            "Parte de Cima",
            "Parte de Baixo",
            "Casacos e Jaquetas",
        ],
    }

    result = categories.get(
        category,
        ["Parte de Cima", "Parte de Baixo"],
    )

    if category != "Calçados":
        result.append("Tênis")

    return result


def recommend(
    query_embedding: np.ndarray,
    catalog: pd.DataFrame,
    catalog_embeddings: np.ndarray,
    gender: str,
    max_recommendations_per_category: int = 1,
) -> RecommendationResult:
    if not 1 <= max_recommendations_per_category <= 3:
        raise ValueError(
            "max_recommendations_per_category deve estar entre 1 e 3."
        )

    filtered = catalog[catalog["genero"] == gender].copy()

    if filtered.empty:
        raise ValueError(f"Nenhum item encontrado para o gênero {gender!r}.")

    scores = np.dot(catalog_embeddings, query_embedding)
    catalog_with_scores = catalog.copy()
    catalog_with_scores["score"] = scores

    filtered = catalog_with_scores[
        catalog_with_scores["genero"] == gender
    ].copy()

    detected_category = filtered.loc[
        filtered["score"].idxmax(),
        "categoria_macro",
    ]

    recommendations = []

    for category in complementary_categories(detected_category):
        if category == "Tênis":
            candidates = filtered[filtered["subcategoria"] == category]
        else:
            candidates = filtered[
                filtered["categoria_macro"] == category
            ]

        if candidates.empty:
            continue

        best_candidates = candidates.nlargest(
            max_recommendations_per_category,
            "score",
        )

        recommendations.extend(
            Recommendation(
                category=category,
                item=row.to_dict(),
                score=float(row["score"]),
            )
            for _, row in best_candidates.iterrows()
        )

    return RecommendationResult(
        detected_category=detected_category,
        recommendations=recommendations,
    )