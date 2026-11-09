import io
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import requests
from PIL import Image

from recommendation.service import (
    complementary_categories,
    recommend,
    score_cores,
)


def test_score_cores_prioriza_cores_que_combinam():
    assert score_cores("Preto", "Branco") > score_cores("Preto", "Preto")
    assert score_cores("Azul", "Bege") > score_cores("Azul", "Vermelho")


def test_recommend_monta_outfits_completos_e_prioriza_harmonia():
    rows = [
        {
            "genero": "Masculino",
            "categoria_macro": "Parte de Cima",
            "subcategoria": "Camiseta",
            "color": "Preto",
        },
    ]
    embeddings = [[1.0, 0.0]]
    for category, color in [
        ("Parte de Baixo", "Branco"),
        ("Parte de Baixo", "Preto"),
        ("Casacos e Jaquetas", "Cinza"),
        ("Tênis", "Branco"),
    ]:
        rows.append(
            {
                "genero": "Masculino",
                "categoria_macro": (
                    "Calçados" if category == "Tênis" else category
                ),
                "subcategoria": category,
                "color": color,
            }
        )
        embeddings.append([1.0, 0.0])

    result = recommend(
        np.array([1.0, 0.0]),
        pd.DataFrame(rows),
        np.array(embeddings),
        "Masculino",
        max_outfits=2,
        query_color="Preto",
    )

    assert len(result.outfits) == 2
    assert len(result.outfits[0].recommendations) == 3
    assert [
        recommendation.category
        for recommendation in result.outfits[0].recommendations
    ] == ["Parte de Baixo", "Casacos e Jaquetas", "Tênis"]
    assert result.outfits[0].recommendations[0].item["color"] == "Branco"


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


def test_recommend_returns_at_most_three_outfits():
    rows = [
        {"genero": "Masculino", "categoria_macro": "Parte de Cima", "subcategoria": "Camiseta"},
    ]
    embeddings = [[1.0, 0.0]]

    for category, score in [
        ("Parte de Baixo", 0.2),
        ("Casacos e Jaquetas", 0.4),
    ]:
        rows.append(
            {
                "genero": "Masculino",
                "categoria_macro": category,
                "subcategoria": category,
            }
        )
        embeddings.append([score, (1 - score**2) ** 0.5])

    rows.append(
        {
            "genero": "Masculino",
            "categoria_macro": "Calçados",
            "subcategoria": "Tênis",
        }
    )
    embeddings.append([0.3, (1 - 0.3**2) ** 0.5])

    result = recommend(
        np.array([1.0, 0.0]),
        pd.DataFrame(rows),
        np.array(embeddings),
        "Masculino",
        max_outfits=3,
    )

    assert len(result.outfits) == 1
    assert len(result.outfits[0].recommendations) == 3


def test_recommend_rejects_more_than_three_outfits():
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
            max_outfits=4,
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