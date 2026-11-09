import numpy as np
import streamlit as st
import torch
from PIL import Image
from transformers import CLIPModel, CLIPProcessor


@st.cache_resource
def carregar_modelo():
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model_id = "openai/clip-vit-base-patch32"
    model = CLIPModel.from_pretrained(model_id).to(device)
    processor = CLIPProcessor.from_pretrained(model_id)
    return model, processor, device


def extrair_embedding(
    imagem_pil: Image.Image,
    model: CLIPModel,
    processor: CLIPProcessor,
    device: str,
) -> np.ndarray:
    inputs = processor(images=imagem_pil, return_tensors="pt").to(device)
    with torch.no_grad():
        features = model.get_image_features(**inputs)
        if not isinstance(features, torch.Tensor):
            features = features.pooler_output
        features = features / features.norm(p=2, dim=-1, keepdim=True)
        return features.cpu().numpy().flatten()


def detectar_cor_dominante(imagem_pil: Image.Image) -> str:
    imagem = imagem_pil.convert("RGB")
    largura, altura = imagem.size
    recorte = imagem.crop(
        (
            int(largura * 0.15),
            int(altura * 0.15),
            int(largura * 0.85),
            int(altura * 0.85),
        )
    ).resize((32, 32))
    pixels = np.asarray(recorte, dtype=np.float32).reshape(-1, 3)
    mediana = np.median(pixels, axis=0)

    cores = {
        "preto": np.array([35, 35, 35]),
        "branco": np.array([235, 235, 235]),
        "cinza": np.array([128, 128, 128]),
        "bege": np.array([210, 185, 145]),
        "marrom": np.array([120, 75, 40]),
        "vermelho": np.array([190, 45, 45]),
        "laranja": np.array([220, 110, 35]),
        "amarelo": np.array([220, 190, 45]),
        "verde": np.array([55, 135, 70]),
        "azul": np.array([50, 95, 175]),
        "roxo": np.array([125, 65, 155]),
        "rosa": np.array([210, 100, 145]),
    }
    return min(
        cores,
        key=lambda cor: float(np.linalg.norm(mediana - cores[cor])),
    )
