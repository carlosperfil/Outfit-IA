import io
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import requests
from PIL import Image

from recommendation.service import complementary_categories, recommend


def test_complementary_categories_for_top():
    assert complementary_categories("Parte de Cima") == [
        "Parte de Baixo",
        "Casacos e Jaquetas",
        "Tênis",
    ]


def test_recommend_raises_when_gender_has_no_items():
    catalog = pd.DataFrame(
        [{"genero": "Feminino", "categoria_macro": "Parte de Cima"}]
    )

    try:
        recommend(
            np.array([1.0, 0.0]),
            catalog,
            np.array([[1.0, 0.0]]),
            "Masculino",
        )
    except ValueError as error:
        assert "Nenhum item encontrado" in str(error)
    else:
        raise AssertionError("Era esperado ValueError")


def test_recommend_returns_up_to_three_items_per_category():
    rows = [
        {"genero": "Masculino", "categoria_macro": "Parte de Cima", "subcategoria": "Camiseta"},
    ]
    embeddings = [[1.0, 0.0]]

    for category in ["Parte de Baixo", "Casacos e Jaquetas"]:
        for score in [0.2, 0.4, 0.3]:
            rows.append(
                {
                    "genero": "Masculino",
                    "categoria_macro": category,
                    "subcategoria": category,
                }
            )
            embeddings.append([score, (1 - score**2) ** 0.5])

    for score in [0.1, 0.5, 0.3]:
        rows.append(
            {
                "genero": "Masculino",
                "categoria_macro": "Calçados",
                "subcategoria": "Tênis",
            }
        )
        embeddings.append([score, (1 - score**2) ** 0.5])

    result = recommend(
        np.array([1.0, 0.0]),
        pd.DataFrame(rows),
        np.array(embeddings),
        "Masculino",
        max_recommendations_per_category=3,
    )

    assert len(result.recommendations) == 9
    assert [
        recommendation.category for recommendation in result.recommendations
    ] == [
        "Parte de Baixo",
        "Parte de Baixo",
        "Parte de Baixo",
        "Casacos e Jaquetas",
        "Casacos e Jaquetas",
        "Casacos e Jaquetas",
        "Tênis",
        "Tênis",
        "Tênis",
    ]
    assert [
        recommendation.score for recommendation in result.recommendations[:3]
    ] == [0.4, 0.3, 0.2]


def test_recommend_rejects_more_than_three_items_per_category():
    with pytest.raises(ValueError, match="entre 1 e 3"):
        recommend(
            np.array([1.0, 0.0]),
            pd.DataFrame(
                [
                    {
                        "genero": "Masculino",
                        "categoria_macro": "Parte de Cima",
                    }
                ]
            ),
            np.array([[1.0, 0.0]]),
            "Masculino",
            max_recommendations_per_category=4,
        )


@pytest.mark.integration
def test_primeira_imagem_do_catalogo_e_valida():
    catalog_path = (
        Path(__file__).parents[1]
        / "data"
        / "processed"
        / "catalogo_renner_consolidado.csv"
    )
    catalog = pd.read_csv(catalog_path)
    image_url = catalog["image"].dropna().iloc[0]

    response = requests.get(image_url, timeout=15)
    response.raise_for_status()

    with Image.open(io.BytesIO(response.content)) as image:
        image.verify()
        assert image.format == "JPEG"