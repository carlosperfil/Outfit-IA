import gc

import numpy as np
import pandas as pd
import streamlit as st
import torch
from transformers import CLIPModel, CLIPProcessor

from config import PROCESSED_DIR

# Limita threads do torch para reduzir pico de memória no CPU
torch.set_num_threads(2)


# ── Modelo CLIP ─────────────────────────────────────────
_model = None
_processor = None
_device = None


def configurar_clip(model, processor, device):
    """Registra o modelo CLIP carregado para uso pelas funções do serviço."""
    global _model, _processor, _device
    _model, _processor, _device = model, processor, device


@st.cache_resource
def carregar_modelo():
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model_id = "openai/clip-vit-base-patch32"
    dtype = torch.float16 if device == "cuda" else torch.float32
    model = CLIPModel.from_pretrained(
        model_id, torch_dtype=dtype
    ).to(device).eval()
    processor = CLIPProcessor.from_pretrained(model_id)
    return model, processor, device


@st.cache_data
def carregar_catalogo_e_embeddings(csv_mtime, npy_mtime):
    df = pd.read_csv(PROCESSED_DIR / 'catalogo_renner_consolidado.csv')
    embeddings = np.load(PROCESSED_DIR / 'embeddings_catalogo.npy')
    return df, embeddings


def extrair_embedding_imagem(imagem_pil):
    """Gera o embedding visual normalizado (L2) de uma imagem PIL."""
    inputs = _processor(images=imagem_pil, return_tensors="pt").to(_device)
    with torch.inference_mode():
        features = _model.get_image_features(**inputs)
        if not isinstance(features, torch.Tensor):
            features = features.pooler_output
        features = features / features.norm(p=2, dim=-1, keepdim=True)
        return features.cpu().numpy().flatten()


@st.cache_data
def extrair_embedding_texto(texto):
    """Gera o embedding textual normalizado (L2) usando o text encoder do CLIP."""
    inputs = _processor(text=[texto], return_tensors="pt", padding=True).to(_device)
    with torch.inference_mode():
        features = _model.get_text_features(**inputs)
        if not isinstance(features, torch.Tensor):
            features = features.pooler_output
        features = features / features.norm(p=2, dim=-1, keepdim=True)
        return features.cpu().numpy().flatten()


def fundir_embeddings(vetor_img, vetor_txt, peso_img=0.75):
    """
    Combina os embeddings de imagem e texto no mesmo espaço latente (Composed Image Retrieval),
    re-normalizando L2 o vetor resultante.
    """
    vetor_fuso = (peso_img * vetor_img) + ((1.0 - peso_img) * vetor_txt)
    norma = np.linalg.norm(vetor_fuso)
    if norma > 0:
        vetor_fuso = vetor_fuso / norma
    return vetor_fuso


# ── Validação: a imagem é uma peça de roupa? ────────────
# Classificação zero-shot com o próprio CLIP: compara o embedding da imagem
# com prompts textuais de "roupa" vs. outras categorias (animais, pessoas, objetos).
PROMPTS_VALIDACAO = {
    "roupa": [
        "a product photo of a shirt or blouse",
        "a product photo of pants, shorts or a skirt",
        "a product photo of a jacket or coat",
        "a product photo of shoes or sneakers",
        "a person wearing a fashionable outfit",
    ],
    "outro": [
        "a photo of an animal, such as a monkey or a cat",
        "a photo of a landscape or scenery",
        "a photo of food or a drink",
        "a photo of an everyday object that is not clothing",
    ],
}
SIMILARIDADE_MINIMA_ROUPA = 0.15
MARGEM_MINIMA_ROUPA = 0.01

_prompts_emb = None


def _embedding_texto_sem_cache(texto):
    inputs = _processor(text=[texto], return_tensors="pt", padding=True).to(_device)
    with torch.inference_mode():
        features = _model.get_text_features(**inputs)
        if not isinstance(features, torch.Tensor):
            features = features.pooler_output
        features = features / features.norm(p=2, dim=-1, keepdim=True)
        return features.cpu().numpy().flatten()


def _embeddings_prompts_validacao():
    """Computa uma única vez os embeddings dos prompts de validação."""
    global _prompts_emb
    if _prompts_emb is None:
        _prompts_emb = {}
        for rotulo, prompts in PROMPTS_VALIDACAO.items():
            _prompts_emb[rotulo] = np.stack(
                [_embedding_texto_sem_cache(p) for p in prompts]
            )
    return _prompts_emb


def classificar_imagem_geral(vetor_img):
    """
    Classifica o embedding de imagem como 'roupa' ou 'outro' via similaridade
    com prompts textuais. Retorna (rotulo, margem): compara a similaridade média
    com prompts de roupa vs. prompts de outras categorias, exigindo margem mínima
    e similaridade absoluta mínima com "roupa".
    """
    prompts_emb = _embeddings_prompts_validacao()
    sim_roupa = float(np.mean(prompts_emb["roupa"] @ vetor_img))
    sim_outro = float(np.mean(prompts_emb["outro"] @ vetor_img))
    margem = sim_roupa - sim_outro
    eh_roupa = (
        sim_roupa >= SIMILARIDADE_MINIMA_ROUPA
        and margem >= MARGEM_MINIMA_ROUPA
    )
    return ("roupa" if eh_roupa else "outro"), margem
