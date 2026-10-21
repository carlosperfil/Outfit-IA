import io
import requests
import pandas as pd
import numpy as np
from pathlib import Path
from PIL import Image
import torch
from transformers import CLIPProcessor, CLIPModel
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

ROOT_DIR = Path(__file__).resolve().parents[1]
PROCESSED_DIR = ROOT_DIR / 'data' / 'processed'

# 1. Configurar o dispositivo (GPU se disponível, caso contrário CPU)
device = "cuda" if torch.cuda.is_available() else "cpu"
print(f"A utilizar o dispositivo: {device}")

# 2. Carregar o modelo CLIP pré-treinado da OpenAI
print("A carregar o modelo CLIP (openai/clip-vit-base-patch32)...")
model_id = "openai/clip-vit-base-patch32"
model = CLIPModel.from_pretrained(model_id).to(device)
processor = CLIPProcessor.from_pretrained(model_id)

# 3. Carregar o catálogo consolidado
df = pd.read_csv(PROCESSED_DIR / 'catalogo_renner_consolidado.csv')
print(f"Catálogo carregado com {len(df)} produtos.")

def descarregar_imagem(url):
    """Transfere e valida uma imagem a partir do URL."""
    if not isinstance(url, str) or not url.strip():
        raise ValueError("URL da imagem ausente ou inválida")

    response = sessao.get(url, timeout=(10, 30))
    response.raise_for_status()

    try:
        return Image.open(io.BytesIO(response.content)).convert('RGB')
    except (OSError, ValueError) as exc:
        raise ValueError("conteúdo recebido não é uma imagem válida") from exc


sessao = requests.Session()
sessao.headers.update({'User-Agent': 'Mozilla/5.0'})
sessao.mount(
    'http://',
    HTTPAdapter(
        max_retries=Retry(
            total=3,
            connect=3,
            read=3,
            backoff_factor=1,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=['GET'],
        )
    ),
)
sessao.mount(
    'https://',
    HTTPAdapter(
        max_retries=Retry(
            total=3,
            connect=3,
            read=3,
            backoff_factor=1,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=['GET'],
        )
    ),
)

# 4. Extrair os embeddings para cada produto
embeddings_lista = []
falhas = []

print("A iniciar a vetorização das imagens do catálogo...")
for idx, row in df.iterrows():
    img_url = row['image']
    try:
        imagem = descarregar_imagem(img_url)
        # Processar imagem e obter embedding com CLIP
        inputs = processor(images=imagem, return_tensors="pt").to(device)
        with torch.no_grad():
            image_features = model.get_image_features(**inputs)
            if not isinstance(image_features, torch.Tensor):
                image_features = image_features.pooler_output
            # Normalização L2 para cálculo direto de similaridade por cosseno
            image_features = image_features / image_features.norm(p=2, dim=-1, keepdim=True)
            vector = image_features.cpu().numpy().flatten()
        if vector.shape != (512,) or not np.isfinite(vector).all():
            raise ValueError(f"embedding inválido com formato {vector.shape}")
        embeddings_lista.append(vector)
    except (requests.RequestException, ValueError, RuntimeError) as exc:
        falhas.append({
            'id_produto': row['id_produto'],
            'title': row['title'],
            'image': img_url,
            'erro': str(exc),
        })
        print(f"[Erro] Produto {row['id_produto']} - {row['title']}: {exc}")
    
    if (idx + 1) % 50 == 0 or (idx + 1) == len(df):
        print(f"Progresso: {idx + 1}/{len(df)} imagens processadas.")

if falhas:
    falhas_df = pd.DataFrame(falhas)
    falhas_df.to_csv(PROCESSED_DIR / 'falhas_vetorizacao.csv', index=False)
    raise RuntimeError(
        f"{len(falhas)} produto(s) não puderam ser vetorizados. "
        f"Detalhes salvos em '{PROCESSED_DIR / 'falhas_vetorizacao.csv'}'."
    )

# 5. Guardar a matriz de embeddings num ficheiro NumPy (.npy)
matriz_embeddings = np.array(embeddings_lista, dtype=np.float32)
if matriz_embeddings.shape != (len(df), 512):
    raise RuntimeError(
        f"Matriz de embeddings inconsistente: {matriz_embeddings.shape}; "
        f"esperado: ({len(df)}, 512)"
    )
np.save(PROCESSED_DIR / 'embeddings_catalogo.npy', matriz_embeddings)

print("\nConcluído com sucesso!")
print(f"Matriz de embeddings gerada com formato: {matriz_embeddings.shape}")
print("Ficheiro guardado como: 'embeddings_catalogo.npy'")