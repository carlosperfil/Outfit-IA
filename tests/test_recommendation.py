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