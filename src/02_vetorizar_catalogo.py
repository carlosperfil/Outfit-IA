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
    """Transfere e valida uma imagem a partir do URL ou caminho local."""
    if not isinstance(url, str) or not url.strip():
        raise ValueError("URL da imagem ausente ou inválida")

    if not url.startswith(('http://', 'https://')):
        caminho_local = ROOT_DIR / url
        if not caminho_local.exists():
            raise ValueError(f"imagem local não encontrada: {url}")
        try:
            return Image.open(caminho_local).convert('RGB')
        except (OSError, ValueError) as exc:
            raise ValueError("conteúdo local não é uma imagem válida") from exc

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

# 4. Carregar cache de embeddings anteriores se existir
cache_embeddings = {}
catalogo_bak = PROCESSED_DIR / 'catalogo_renner_consolidado.csv.bak'
embeddings_path = PROCESSED_DIR / 'embeddings_catalogo.npy'
if catalogo_bak.exists() and embeddings_path.exists():
    try:
        df_bak = pd.read_csv(catalogo_bak)
        matriz_bak = np.load(embeddings_path)
        if len(df_bak) == len(matriz_bak):
            cache_embeddings = dict(zip(df_bak['image'], matriz_bak))
            print(f"Cache encontrado: {len(cache_embeddings)} embeddings reaproveitáveis.")
    except Exception as exc:
        print(f"Não foi possível carregar cache anterior: {exc}")

# 5. Extrair os embeddings para cada produto
embeddings_lista = []
indices_sucesso = []
falhas = []

print("A iniciar a vetorização das imagens do catálogo...")
for idx, row in df.iterrows():
    img_url = str(row['image']).strip()
    
    # 5.1 Verificar se já está no cache
    if img_url in cache_embeddings:
        vector = cache_embeddings[img_url]
        embeddings_lista.append(vector)
        indices_sucesso.append(idx)
    else:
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
            indices_sucesso.append(idx)
        except (requests.RequestException, ValueError, RuntimeError, OSError) as exc:
            falhas.append({
                'id_produto': row.get('id_produto', idx),
                'title': row['title'],
                'image': img_url,
                'erro': str(exc),
            })
            print(f"[Aviso] Produto {idx} ignorado por falha na imagem ({exc})")
    
    if (idx + 1) % 50 == 0 or (idx + 1) == len(df):
        print(f"Progresso: {idx + 1}/{len(df)} imagens processadas ({len(embeddings_lista)} válidos).")

# 6. Sincronizar catálogo e matriz de embeddings
if falhas:
    print(f"\n{len(falhas)} produto(s) falharam e foram removidos do catálogo.")
    df_final = df.loc[indices_sucesso].copy().reset_index(drop=True)
    df_final.index.name = 'id_produto'
    df_final.to_csv(PROCESSED_DIR / 'catalogo_renner_consolidado.csv')
    falhas_df = pd.DataFrame(falhas)
    falhas_df.to_csv(PROCESSED_DIR / 'falhas_vetorizacao.csv', index=False)
else:
    df_final = df

# 7. Guardar a matriz de embeddings num ficheiro NumPy (.npy)
matriz_embeddings = np.array(embeddings_lista, dtype=np.float32)
if matriz_embeddings.shape != (len(df_final), 512):
    raise RuntimeError(
        f"Matriz de embeddings inconsistente: {matriz_embeddings.shape}; "
        f"esperado: ({len(df_final)}, 512)"
    )
np.save(PROCESSED_DIR / 'embeddings_catalogo.npy', matriz_embeddings)
df_final.to_csv(catalogo_bak)

print("\nConcluído com sucesso!")
print(f"Catálogo final: {len(df_final)} produtos sincronizados.")
print(f"Matriz de embeddings: {matriz_embeddings.shape}")