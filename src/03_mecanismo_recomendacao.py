import os
import io
import requests
import pandas as pd
import numpy as np
from pathlib import Path
from PIL import Image
import torch
from transformers import CLIPProcessor, CLIPModel

ROOT_DIR = Path(__file__).resolve().parents[1]
PROCESSED_DIR = ROOT_DIR / 'data' / 'processed'

# 1. Configurar Dispositivo e Carregar Modelo CLIP
device = "cuda" if torch.cuda.is_available() else "cpu"
print(f"A utilizar o dispositivo: {device}")

model_id = "openai/clip-vit-base-patch32"
model = CLIPModel.from_pretrained(model_id).to(device)
processor = CLIPProcessor.from_pretrained(model_id)

# 2. Carregar Catálogo e Matriz de Embeddings
df_catalogo = pd.read_csv(PROCESSED_DIR / 'catalogo_renner_consolidado.csv')
embeddings_catalogo = np.load(PROCESSED_DIR / 'embeddings_catalogo.npy')

def extrair_embedding_imagem(imagem_pil):
    """Gera e normaliza o vetor embedding para uma imagem PIL usando CLIP."""
    inputs = processor(images=imagem_pil, return_tensors="pt").to(device)
    with torch.no_grad():
        features = model.get_image_features(**inputs)
        if not isinstance(features, torch.Tensor):
            features = features.pooler_output
        features = features / features.norm(p=2, dim=-1, keepdim=True)
        return features.cpu().numpy().flatten()

def calcular_similaridade_cosseno(vetor_query, matriz_embeddings):
    """Calcula a similaridade por cosseno entre o vetor da imagem de entrada e a matriz."""
    # Como os vetores já estão normalizados L2, o produto escalar é igual à similaridade de cosseno
    return np.dot(matriz_embeddings, vetor_query)

def recomendar_look(imagem_input, genero_target='Masculino', top_k=1):
    """
    Recebe uma imagem PIL e o gênero desejado.
    Retorna as melhores peças complementares do catálogo para formar um look.
    """
    # 1. Gerar embedding da peça enviada pelo utilizador
    vetor_query = extrair_embedding_imagem(imagem_input)
    
    # 2. Calcular similaridade com todo o catálogo
    scores = calcular_similaridade_cosseno(vetor_query, embeddings_catalogo)
    df_temp = df_catalogo.copy()
    df_temp['score_similaridade'] = scores
    
    # 3. Filtrar por gênero
    df_filtrado = df_temp[df_temp['genero'] == genero_target]
    
    # 4. Identificar a categoria mais provável da peça de entrada
    # A peça com maior score absoluto indica a categoria da imagem enviada
    idx_mais_similar = df_filtrado['score_similaridade'].idxmax()
    categoria_detetada = df_filtrado.loc[idx_mais_similar, 'categoria_macro']
    
    print(f"\n[IA] Categoria identificada para a peça enviada: {categoria_detetada}")
    print("=" * 60)
    
    # 5. Definir categorias complementares necessárias para montar o look
    if categoria_detetada == 'Parte de Cima':
        cats_complementares = ['Parte de Baixo', 'Casacos e Jaquetas']
    elif categoria_detetada == 'Parte de Baixo':
        cats_complementares = ['Parte de Cima', 'Casacos e Jaquetas']
    elif categoria_detetada == 'Calçados':
        cats_complementares = ['Parte de Cima', 'Parte de Baixo', 'Casacos e Jaquetas']
    else:  # Casacos e Jaquetas
        cats_complementares = ['Parte de Cima', 'Parte de Baixo']

    if categoria_detetada != 'Calçados':
        cats_complementares.append('Tênis')
        
    recomendacoes = {}
    
    # 6. Selecionar os melhores itens de cada categoria complementar
    for cat in cats_complementares:
        if cat == 'Tênis':
            df_cat = df_filtrado[df_filtrado['subcategoria'] == cat]
        else:
            df_cat = df_filtrado[df_filtrado['categoria_macro'] == cat]
        df_top = df_cat.sort_values(by='score_similaridade', ascending=False).head(top_k)
        recomendacoes[cat] = df_top
        
    return categoria_detetada, recomendacoes

# --- TESTE PRÁTICO ---
if __name__ == "__main__":
    # Testar sorteando uma imagem do próprio catálogo para simular o envio do utilizador
    item_teste = df_catalogo[df_catalogo['genero'] == 'Masculino'].iloc[0]
    print(f"Testando recomendação para o item: {item_teste['title']} ({item_teste['categoria_macro']})")
    
    try:
        res = requests.get(item_teste['image'], headers={'User-Agent': 'Mozilla/5.0'}, timeout=5)
        res.raise_for_status()
        img_teste = Image.open(io.BytesIO(res.content)).convert('RGB')
        
        cat_detetada, sugeridos = recomendar_look(img_teste, genero_target='Masculino', top_k=1)
        
        print("\nLOOK RECOMENDADO PELA IA")
        for cat, df_sug in sugeridos.items():
            for _, row in df_sug.iterrows():
                print(f"- [{cat}] {row['title']}")
                preco = row['preco_limpo']
                preco_texto = f"R$ {preco:.2f}" if pd.notna(preco) else "Preço não informado"
                print(f"  Preço: {preco_texto} | Cor: {row['color']} | Score: {row['score_similaridade']:.4f}")
                print(f"  Link: {row['image']}\n")
    except Exception as e:
        print(f"Erro no teste: {e}")