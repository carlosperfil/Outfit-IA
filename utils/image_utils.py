import base64
import io

import requests
import streamlit as st
from rembg import new_session, remove
from PIL import Image

from config import ROOT_DIR


# ── Helpers de imagem ───────────────────────────────────
def pil_to_base64(img, max_width=480):
    """Converte PIL Image para data URI base64 (JPEG), redimensionando para performance."""
    img_copy = img.copy()
    ratio = max_width / img_copy.width
    new_size = (max_width, int(img_copy.height * ratio))
    img_copy = img_copy.resize(new_size, Image.LANCZOS)
    buf = io.BytesIO()
    img_copy.save(buf, format="JPEG", quality=85)
    b64 = base64.b64encode(buf.getvalue()).decode()
    return f"data:image/jpeg;base64,{b64}"


def recortar_peca(img, categoria=None):
    """Recorta a região da peça escolhida para ser usada pelo CLIP."""
    w, h = img.size

    if categoria == 'Parte de Cima':
        top, bottom = 0, int(h * 0.55)
    elif categoria == 'Parte de Baixo':
        top, bottom = int(h * 0.45), h
    else:
        return img

    return img.crop((0, top, w, bottom))


@st.cache_resource
def carregar_segmentador():
    # u2netp é a versão lite do U2-Net (~5MB vs ~170MB), suficiente para PoC
    return new_session("u2netp")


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
        if isinstance(url, str) and not url.startswith(('http://', 'https://')):
            caminho_local = ROOT_DIR / url
            if caminho_local.exists():
                return Image.open(caminho_local).convert('RGB')
            return None
        res = requests.get(url, headers={'User-Agent': 'Mozilla/5.0'}, timeout=5)
        if res.status_code == 200:
            return Image.open(io.BytesIO(res.content)).convert('RGB')
    except Exception:
        pass
    return None
