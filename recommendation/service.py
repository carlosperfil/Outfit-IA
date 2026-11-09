import numpy as np
import pandas as pd
from itertools import product

from .types import Outfit, Recommendation, RecommendationResult

COLOR_ALIASES = {
    "preto": "preto",
    "black": "preto",
    "branco": "branco",
    "off white": "branco",
    "bege": "bege",
    "creme": "bege",
    "marrom": "marrom",
    "azul": "azul",
    "verde": "verde",
    "vermelho": "vermelho",
    "rosa": "rosa",
    "amarelo": "amarelo",
    "cinza": "cinza",
    "roxo": "roxo",
    "laranja": "laranja",
}

COLOR_COMPATIBILITY = {
    "preto": {
        "preto": 0.75,
        "branco": 1.00,
        "cinza": 0.95,
        "bege": 0.95,
        "marrom": 0.85,
        "azul": 0.90,
        "verde": 0.85,
        "vermelho": 0.85,
        "rosa": 0.90,
        "amarelo": 0.80,
        "roxo": 0.85,
        "laranja": 0.80,
    },
    "branco": {
        "branco": 0.70,
        "cinza": 0.95,
        "bege": 0.90,
        "marrom": 0.90,
        "azul": 0.95,
        "verde": 0.90,
        "vermelho": 0.90,
        "rosa": 0.90,
        "amarelo": 0.85,
        "roxo": 0.90,
        "laranja": 0.85,
    },
    "azul": {
        "azul": 0.70,
        "cinza": 0.90,
        "bege": 0.90,
        "marrom": 0.85,
        "verde": 0.75,
        "vermelho": 0.65,
        "laranja": 0.85,
    },
    "marrom": {
        "marrom": 0.70,
        "bege": 0.95,
        "cinza": 0.85,
        "verde": 0.85,
        "azul": 0.85,
    },
}


def normalizar_cores(value: object) -> list[str]:
    if not isinstance(value, str):
        return ["desconhecida"]

    text = value.lower()
    colors = []
    for alias, family in COLOR_ALIASES.items():
        if alias in text and family not in colors:
            colors.append(family)
    return colors or ["desconhecida"]


def compatibilidade_cor(color_a: str, color_b: str) -> float:
    if color_a == color_b:
        return 0.75

    return (
        COLOR_COMPATIBILITY.get(color_a, {}).get(color_b)
        or COLOR_COMPATIBILITY.get(color_b, {}).get(color_a)
        or 0.50
    )


def score_cores(query_color: object, item_color: object) -> float:
    query_colors = normalizar_cores(query_color)
    item_colors = normalizar_cores(item_color)
    return max(
        compatibilidade_cor(query, item)
        for query in query_colors
        for item in item_colors
    )


def score_harmonia_cores(colors: list[object]) -> float:
    if len(colors) < 2:
        return 0.0

    scores = [
        score_cores(color_a, color_b)
        for index, color_a in enumerate(colors)
        for color_b in colors[index + 1:]
    ]
    return sum(scores) / len(scores)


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
    max_outfits: int = 1,
    query_color: str | None = None,
) -> RecommendationResult:
    if not 1 <= max_outfits <= 3:
        raise ValueError(
            "max_outfits deve estar entre 1 e 3."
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
    if query_color is None or "color" not in filtered:
        filtered["score_cor"] = 0.50
        filtered["score_final"] = filtered["score"]
    else:
        filtered["score_cor"] = filtered["color"].apply(
            lambda color: score_cores(query_color, color)
        )
        filtered["score_final"] = (
            filtered["score_cor"] * 0.70
            + filtered["score"] * 0.30
        )

    detected_category = filtered.loc[
        filtered["score"].idxmax(),
        "categoria_macro",
    ]

    categories = complementary_categories(detected_category)
    candidate_lists = []

    for category in categories:
        if category == "Tênis":
            candidates = filtered[filtered["subcategoria"] == category]
        else:
            candidates = filtered[
                filtered["categoria_macro"] == category
            ]

        if candidates.empty:
            return RecommendationResult(
                detected_category=detected_category,
                outfits=[],
            )

        candidate_lists.append(
            candidates.nlargest(10, "score_final").to_dict("records")
        )

    outfits = []
    for items in product(*candidate_lists):
        colors = [item.get("color", "Não informada") for item in items]
        harmony_colors = (
            [query_color, *colors] if query_color is not None else colors
        )
        harmony_score = score_harmonia_cores(harmony_colors)
        relevance_score = sum(
            float(item["score_final"]) for item in items
        ) / len(items)
        outfit_score = (harmony_score * 0.70) + (relevance_score * 0.30)

        outfits.append(
            Outfit(
                recommendations=[
                    Recommendation(
                        category=category,
                        item=item,
                        score=float(item["score_final"]),
                    )
                    for category, item in zip(categories, items)
                ],
                score=outfit_score,
            )
        )

    outfits.sort(key=lambda outfit: outfit.score, reverse=True)

    return RecommendationResult(
        detected_category=detected_category,
        outfits=outfits[:max_outfits],
    )