import numpy as np
import pandas as pd
import streamlit as st
import torch
from transformers import CLIPModel, CLIPProcessor

from config import PROCESSED_DIR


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
    model = CLIPModel.from_pretrained(model_id).to(device)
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
    with torch.no_grad():
        features = _model.get_image_features(**inputs)
        if not isinstance(features, torch.Tensor):
            features = features.pooler_output
        features = features / features.norm(p=2, dim=-1, keepdim=True)
        return features.cpu().numpy().flatten()


@st.cache_data
def extrair_embedding_texto(texto):
    """Gera o embedding textual normalizado (L2) usando o text encoder do CLIP."""
    inputs = _processor(text=[texto], return_tensors="pt", padding=True).to(_device)
    with torch.no_grad():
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
        "a photo of a piece of clothing",
        "a photo of a garment",
        "a flat lay photo of clothes",
        "a photo of a shirt, pants, dress or shoes",
    ],
    "outro": [
        "a photo of an animal",
        "a photo of a monkey",
        "a photo of a person",
        "a photo of an object",
        "a photo of food",
        "a photo of a room interior",
        "a photo of a landscape",
    ],
}

_prompts_emb = None


def _embedding_texto_sem_cache(texto):
    inputs = _processor(text=[texto], return_tensors="pt", padding=True).to(_device)
    with torch.no_grad():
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
            vetores = np.stack([_embedding_texto_sem_cache(p) for p in prompts])
            media = np.mean(vetores, axis=0)
            _prompts_emb[rotulo] = media / np.linalg.norm(media)
    return _prompts_emb


def classificar_imagem_geral(vetor_img):
    """
    Classifica o embedding de imagem como 'roupa' ou 'outro' via similaridade
    com prompts textuais. Retorna (rotulo, margem) onde margem > 0 favorece 'roupa'.
    """
    prompts_emb = _embeddings_prompts_validacao()
    sim_roupa = float(np.dot(vetor_img, prompts_emb["roupa"]))
    sim_outro = float(np.dot(vetor_img, prompts_emb["outro"]))
    margem = sim_roupa - sim_outro
    # Pequena margem positiva evita falsos positivos em imagens ambíguas (ex.: fundo liso)
    return ("roupa" if margem > 0.01 else "outro"), margem
