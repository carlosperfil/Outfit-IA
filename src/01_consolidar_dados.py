import pandas as pd
import glob
import os
import re
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT_DIR / 'data' / 'raw'
PROCESSED_DIR = ROOT_DIR / 'data' / 'processed'

def limpar_preco(row):
    """Procura o preço em várias colunas possíveis geradas pelo scraper."""
    colunas_preco = [
        'price', 'Price', 'discount_price', 'Price_Sale', 
        'Price_After_Discount', 'product_price', 'original_price'
    ]
    for col in colunas_preco:
        if col in row and pd.notna(row[col]):
            val = str(row[col])
            matches = re.findall(r'(\d+[\.,]\d+)', val)
            if matches:
                num_str = matches[-1].replace('.', '').replace(',', '.')
                try:
                    p = float(num_str)
                    if 10 <= p <= 2000:  # Faixa plausível de preço de roupa
                        return p
                except ValueError:
                    pass
    return None

def processar_e_consolidar_csvs():
    arquivos = glob.glob(str(RAW_DIR / "lojasrenner*.csv"))
    lista_dfs = []

    for arq in arquivos:
        df = pd.read_csv(arq)
        nome_arq = os.path.basename(arq).lower()

        # Identificação de Gênero
        genero = 'Feminino' if 'feminina' in nome_arq or 'feminino' in nome_arq else 'Masculino'

        # Identificação de Categoria Macro e Subcategoria
        if 'bermuda' in nome_arq:
            cat_macro = 'Parte de Baixo'
            subcat = 'Bermuda'
        elif 'calça' in nome_arq or 'calca' in nome_arq:
            cat_macro = 'Parte de Baixo'
            subcat = 'Calça'
        elif 'saia' in nome_arq:
            cat_macro = 'Parte de Baixo'
            subcat = 'Saia'
        elif 'casaco' in nome_arq:
            cat_macro = 'Casacos e Jaquetas'
            subcat = 'Casaco'
        elif 'jaqueta' in nome_arq:
            cat_macro = 'Casacos e Jaquetas'
            subcat = 'Jaqueta'
        elif 'tenis' in nome_arq or 'tênis' in nome_arq:
            cat_macro = 'Calçados'
            subcat = 'Tênis'
        elif 'sapato' in nome_arq:
            cat_macro = 'Calçados'
            subcat = 'Sapato'
        elif 'cropped' in nome_arq:
            cat_macro = 'Parte de Cima'
            subcat = 'Cropped'
        elif 'polo' in nome_arq:
            cat_macro = 'Parte de Cima'
            subcat = 'Polo'
        elif 'regata' in nome_arq:
            cat_macro = 'Parte de Cima'
            subcat = 'Regata'
        elif 'blusa' in nome_arq:
            cat_macro = 'Parte de Cima'
            subcat = 'Blusa'
        else:
            cat_macro = 'Parte de Cima'
            subcat = 'Camiseta'

        df['genero'] = genero
        df['categoria_macro'] = cat_macro
        df['subcategoria'] = subcat

        lista_dfs.append(df)

    # Unir todos os DataFrames
    df_completo = pd.concat(lista_dfs, ignore_index=True)

    # 1. Remover produtos duplicados pelo título
    df_consolidado = df_completo.drop_duplicates(subset=['title']).copy()

    # 2. Tratar e padronizar preço
    df_consolidado['preco_limpo'] = df_consolidado.apply(limpar_preco, axis=1)

    # 3. Garantir coluna de cor padronizada
    if 'color' not in df_consolidado.columns:
        df_consolidado['color'] = 'Não informada'
    else:
        df_consolidado['color'] = df_consolidado['color'].fillna('Não informada')

    # 4. Extrair a melhor imagem priorizando fotos de peças isoladas (packshots /13.jpg ou /1.jpeg)
    def extrair_melhor_imagem(row):
        todas_urls = []
        for col in [c for c in row.index if 'image' in c.lower()]:
            val = row[col]
            if pd.notna(val) and isinstance(val, str):
                for linha in val.split('\n'):
                    linha = linha.strip()
                    if linha.startswith('http'):
                        todas_urls.append(linha)
        if not todas_urls:
            return None
        packshots = [u for u in todas_urls if '/13.jpg' in u or '/1.jpeg' in u]
        return packshots[0] if packshots else todas_urls[0]

    df_consolidado['image'] = df_consolidado.apply(extrair_melhor_imagem, axis=1)
    df_consolidado = df_consolidado[df_consolidado['image'].notna()].copy()

    # 5. Selecionar e renomear colunas essenciais para a IA e PoC
    colunas_chave = [
        'title', 'genero', 'categoria_macro', 'subcategoria', 
        'color', 'preco_limpo', 'image', 'item_page_link', 'brand'
    ]
    
    # Manter apenas as colunas que existem no DataFrame final
    colunas_finais = [c for c in colunas_chave if c in df_consolidado.columns]
    df_final = df_consolidado[colunas_finais].copy()

    # Resetar índice
    df_final.reset_index(drop=True, inplace=True)
    df_final.index.name = 'id_produto'

    # Salvar o dataset unificado
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    df_final.to_csv(PROCESSED_DIR / 'catalogo_renner_consolidado.csv')
    print(f"Sucesso! Dataset consolidado salvo com {len(df_final)} produtos únicos.")
    return df_final

# Executar a consolidação
df_pronto = processar_e_consolidar_csvs()