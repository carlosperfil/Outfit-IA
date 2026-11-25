import numpy as np
import streamlit as st
import torch
from transformers import CLIPModel, CLIPProcessor


PROMPTS_ROUPA = (
    "a product photo of a shirt or blouse",
    "a product photo of pants, shorts or a skirt",
    "a product photo of a jacket or coat",
    "a product photo of shoes or sneakers",
    "a person wearing a fashionable outfit",
)
PROMPTS_OUTROS = (
    "a photo of an animal, such as a monkey or a cat",
    "a photo of a landscape or scenery",
    "a photo of food or a drink",
    "a photo of an everyday object that is not clothing",
)
SIMILARIDADE_MINIMA_ROUPA = 0.20
MARGEM_MINIMA_ROUPA = 0.01


@st.cache_resource
def carregar_modelo():
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model_id = "openai/clip-vit-base-patch32"
    model = CLIPModel.from_pretrained(model_id).to(device)
    processor = CLIPProcessor.from_pretrained(model_id)
    return model, processor, device


def extrair_embedding(imagem_pil):
    model, processor, device = carregar_modelo()
    inputs = processor(images=imagem_pil, return_tensors="pt").to(device)
    with torch.no_grad():
        features = model.get_image_features(**inputs)
        if not isinstance(features, torch.Tensor):
            features = features.pooler_output
        features = features / features.norm(p=2, dim=-1, keepdim=True)
        return features.cpu().numpy().flatten()


@st.cache_data
def extrair_embedding_texto(texto):
    """Gera o embedding textual normalizado usando o codificador de texto CLIP."""
    model, processor, device = carregar_modelo()
    inputs = processor(text=[texto], return_tensors="pt", padding=True).to(device)
    with torch.no_grad():
        features = model.get_text_features(**inputs)
        if not isinstance(features, torch.Tensor):
            features = features.pooler_output
        features = features / features.norm(p=2, dim=-1, keepdim=True)
        return features.cpu().numpy().flatten()


def imagem_e_de_roupa(vetor_imagem):
    """Verifica se CLIP associa a imagem a vestuário mais do que a outros temas."""
    similaridades_roupa = [
        float(np.dot(vetor_imagem, extrair_embedding_texto(prompt)))
        for prompt in PROMPTS_ROUPA
    ]
    similaridades_outros = [
        float(np.dot(vetor_imagem, extrair_embedding_texto(prompt)))
        for prompt in PROMPTS_OUTROS
    ]
    melhor_score_roupa = max(similaridades_roupa)
    melhor_score_outros = max(similaridades_outros)
    return (
        melhor_score_roupa >= SIMILARIDADE_MINIMA_ROUPA
        and melhor_score_roupa - melhor_score_outros >= MARGEM_MINIMA_ROUPA
    )
