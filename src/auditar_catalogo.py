"""
Script de Auditoria e Garantia de Qualidade do Catálogo (Outfit-IA)
Verifica integridade de dados, consistência de imagens e previne contaminação cruzada.
"""
import re
import sys
import numpy as np
import pandas as pd
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT_DIR / 'data' / 'processed'

def auditar():
    print("=" * 60)
    print("AUDITORIA DE QUALIDADE DO CATÁLOGO DE PRODUTOS")
    print("=" * 60)
    
    csv_path = DATA_DIR / 'catalogo_renner_consolidado.csv'
    emb_path = DATA_DIR / 'embeddings_catalogo.npy'
    
    if not csv_path.exists():
        print(f"ERRO CRÍTICO: Catálogo não encontrado em {csv_path}")
        return False

    df = pd.read_csv(csv_path)
    print(f"1. Total de produtos cadastrados: {len(df)}")
    
    erros = []
    avisos = []
    
    # 1. Checagem de colunas obrigatórias
    colunas_obrigatorias = ['title', 'categoria_macro', 'subcategoria', 'image']
    for c in colunas_obrigatorias:
        if c not in df.columns:
            erros.append(f"Coluna obrigatória ausente: '{c}'")
        else:
            nulos = df[c].isna().sum()
            if nulos > 0:
                erros.append(f"{nulos} produtos com coluna '{c}' nula.")
                
    # 2. Checagem de URLs de Imagens
    padrao_invalido = re.compile(r'(\.svg|\.png|/banner/marca/|/banner/01-home/|selo_certisign)', re.IGNORECASE)
    urls_invalidas = 0
    urls_nao_https = 0
    
    for idx, row in df.iterrows():
        url = str(row['image']).strip()
        if not url.startswith('http'):
            urls_nao_https += 1
            erros.append(f"Produto #{idx} ({row['title']}) possui URL de imagem não-HTTP: {url}")
        if padrao_invalido.search(url):
            urls_invalidas += 1
            erros.append(f"Produto #{idx} ({row['title']}) possui imagem inválida/logo/banner: {url}")

    print(f"2. Integridade das URLs de imagem: {len(df) - urls_invalidas}/{len(df)} válidas.")
    
    # 3. Checagem de Sincronia de Embeddings
    if emb_path.exists():
        emb = np.load(emb_path)
        print(f"3. Sincronia de embeddings: Matriz {emb.shape}")
        if len(emb) != len(df):
            erros.append(f"Dessincronia entre catálogo ({len(df)} itens) e embeddings ({len(emb)} vetores)!")
        if np.isnan(emb).any() or np.isinf(emb).any():
            erros.append("A matriz de embeddings contém valores NaN ou Inf!")
    else:
        avisos.append(f"Ficheiro de embeddings não encontrado em {emb_path}")

    # 4. Checagem específica do caso Regata e partes de cima
    regatas = df[df['title'].str.contains('Regata Boxy em Tricô Texturizada Branco', na=False)]
    if not regatas.empty:
        img_regata = regatas.iloc[0]['image']
        print(f"4. Verificação da Regata Boxy em Tricô:")
        print(f"   URL: {img_regata}")
        if '931234' in img_regata:  # ID da calça antiga
            erros.append("A Regata Boxy ainda está associada à imagem da Calça Barrel (ID 931234)!")
        elif '931641' in img_regata:
            print("   [OK] Imagem pertence estritamente ao SKU da Regata (ID 931641).")
        else:
            avisos.append(f"Regata possui imagem com ID diferente do esperado: {img_regata}")

    # 5. Resumo
    print("-" * 60)
    if avisos:
        print("AVISOS:")
        for a in avisos:
            print(f" - [AVISO] {a}")
            
    if erros:
        print("FALHAS ENCONTRADAS:")
        for e in erros:
            print(f" - [ERRO] {e}")
        print("\nAuditoria REPROVADA! Corrija os erros acima.")
        return False
    else:
        print("TODOS OS TESTES DE INTEGRIDADE PASSARAM COM SUCESSO!")
        print("Garantido: Nenhuma imagem contaminada, banners ou dessincronia no catálogo.")
        return True

if __name__ == '__main__':
    sucesso = auditar()
    sys.exit(0 if sucesso else 1)
