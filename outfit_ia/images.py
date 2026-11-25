import base64
import io

import requests
import streamlit as st
from PIL import Image
from rembg import new_session, remove


def pil_to_base64(img, max_width=480):
    """Converte uma imagem PIL para data URI base64 em JPEG."""
    img_copy = img.copy()
    ratio = max_width / img_copy.width
    new_size = (max_width, int(img_copy.height * ratio))
    img_copy = img_copy.resize(new_size, Image.LANCZOS)
    buffer = io.BytesIO()
    img_copy.save(buffer, format="JPEG", quality=85)
    b64 = base64.b64encode(buffer.getvalue()).decode()
    return f"data:image/jpeg;base64,{b64}"


def recortar_peca(img, categoria=None):
    """Recorta a região da peça selecionada."""
    width, height = img.size

    if categoria == "Parte de Cima":
        top, bottom = 0, int(height * 0.55)
    elif categoria == "Parte de Baixo":
        top, bottom = int(height * 0.45), height
    else:
        return img

    return img.crop((0, top, width, bottom))


@st.cache_resource
def carregar_segmentador():
    return new_session("u2net")


def recortar_peca_inteligente(img, categoria=None):
    """Remove o fundo e recorta a peça antes da análise do CLIP."""
    try:
        imagem_sem_fundo = remove(img, session=carregar_segmentador())
        caixa = imagem_sem_fundo.getbbox()
        if caixa is None:
            raise ValueError("não foi possível identificar a área da peça")
        imagem_recortada = imagem_sem_fundo.crop(caixa).convert("RGB")
        return recortar_peca(imagem_recortada, categoria)
    except (OSError, RuntimeError, ValueError) as exc:
        st.warning(
            f"Não foi possível aplicar o recorte inteligente ({exc}). "
            "A análise continuará com o recorte padrão."
        )
        return recortar_peca(img, categoria)


@st.cache_resource
def descarregar_imagem_url(url):
    try:
        response = requests.get(
            url,
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=5,
        )
        if response.status_code == 200:
            return Image.open(io.BytesIO(response.content)).convert("RGB")
    except Exception:
        pass
    return None
