import pandas as pd
import streamlit as st
from PIL import Image

from utils.image_utils import descarregar_imagem_url


def selecionar_imagem_entrada(
    catalog: pd.DataFrame,
) -> tuple[Image.Image | None, str | None, str]:
    st.sidebar.markdown("## Outfit IA")
    st.sidebar.caption("Curadoria visual personalizada")
    st.sidebar.markdown("---")
    st.sidebar.markdown("### Configuração")
    selected_gender = st.sidebar.selectbox(
        "Coleção",
        ["Masculino", "Feminino"],
    )
    input_option = st.sidebar.radio(
        "Fonte da peça",
        ["Upload de Foto", "Exemplo do Catálogo"],
    )

    if input_option == "Upload de Foto":
        uploaded_file = st.sidebar.file_uploader(
            "Envie a foto de uma peça de roupa:",
            type=["jpg", "png", "jpeg"],
        )
        if uploaded_file is None:
            return None, None, selected_gender
        return Image.open(uploaded_file).convert("RGB"), None, selected_gender

    items_gender = catalog[catalog["genero"] == selected_gender]
    selected_title = st.sidebar.selectbox(
        "Selecione um produto de teste:",
        items_gender["title"].unique(),
    )
    selected_item = items_gender[items_gender["title"] == selected_title].iloc[0]
    selected_category = selected_item["categoria_macro"]
    st.sidebar.write(f"**Categoria:** {selected_category}")

    image = descarregar_imagem_url(selected_item["image"])
    return image, selected_category, selected_gender
