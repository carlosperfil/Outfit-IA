import textwrap

import pandas as pd
from recommendation.types import Recommendation

from utils.image_utils import descarregar_imagem_url, pil_to_base64


def renderizar_card_recomendacao(recommendation: Recommendation) -> str:
    """Monta o HTML de uma recomendação."""
    item = recommendation.item
    suggested_image = descarregar_imagem_url(item["image"])
    image_tag = ""

    if suggested_image:
        encoded_image = pil_to_base64(suggested_image, max_width=400)
        image_tag = (
            f'<img src="{encoded_image}" class="card-img" '
            f'alt="{item["title"]}" />'
        )

    price = item["preco_limpo"]
    price_text = f"R$ {price:.2f}" if pd.notna(price) else "Preço não informado"

    return textwrap.dedent(
        f"""\
        <div class="recommendation-card">
        <h3>{recommendation.category}</h3>
        <strong>{item['title']}</strong>
        <p class="item-meta">{price_text}  |  {item['color']}</p>
        <span class="metric">Afinidade {recommendation.score:.2%}</span>
        {image_tag}
        <br/>
        <a href="{item['item_page_link']}" target="_blank" class="product-link">Ver na Renner</a>
        </div>"""
    ).strip()
