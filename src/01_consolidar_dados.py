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

    # 1. Remover produtos com título nulo/vazio, duplicados e peças problemáticas conhecidas
    df_completo = df_completo[df_completo['title'].notna() & (df_completo['title'].astype(str).str.strip() != '')].copy()
    # Excluir peças com fotos inconsistentes de origem no CDN
    titulos_bloqueados = [
        'Regata Boxy em Tricô Texturizada Branco',  # foto incorreta no CDN
        'Bermuda Fila Player FBOX II-8 Masculina',   # peça masculina em arquivo feminino
        'Bermuda Masculina Umbro Flex Essential',     # peça masculina em arquivo feminino
    ]
    df_completo = df_completo[~df_completo['title'].isin(titulos_bloqueados)].copy()
    df_consolidado = df_completo.drop_duplicates(subset=['title']).copy()

    # 2. Tratar e padronizar preço
    df_consolidado['preco_limpo'] = df_consolidado.apply(limpar_preco, axis=1)

    # 3. Garantir coluna de cor padronizada
    if 'color' not in df_consolidado.columns:
        df_consolidado['color'] = 'Não informada'
    else:
        df_consolidado['color'] = df_consolidado['color'].fillna('Não informada')

    # 4. Extrair imagem estritamente do próprio produto, descartando banners, svgs e produtos relacionados ("compre o look")
    def extrair_melhor_imagem(row):
        candidatas = []
        ordem_colunas = ['image', 'image_1', 'image2', 'image_2', 'image3', 'image_3', 'image_4', 'image4', 'image_5']
        for col in ordem_colunas:
            if col in row and pd.notna(row[col]):
                for l in str(row[col]).split('\n'):
                    l = l.strip()
                    if not l.startswith('http') or l.endswith('.svg') or l.endswith('.png') or '/banner/' in l:
                        continue
                    candidatas.append(l)

        if not candidatas:
            return None

        # Obter o prefixo de 6 dígitos da galeria principal (image ou image_1)
        prefix6 = None
        for col in ['image', 'image_1']:
            if col in row and pd.notna(row[col]):
                m = re.search(r'/item/(\d{6})', str(row[col]))
                if m:
                    prefix6 = m.group(1)
                    break
        
        if not prefix6:
            m = re.search(r'/item/(\d{6})', candidatas[0])
            if m:
                prefix6 = m.group(1)

        # Restringir estritamente à família do produto (elimina 100% de produtos relacionados/compre o look)
        if prefix6:
            urls_validas = [u for u in candidatas if f'/item/{prefix6}' in u]
        else:
            urls_validas = candidatas

        if not urls_validas:
            urls_validas = candidatas

        # Se houver SKU exato de 9 dígitos, priorizar imagens correspondentes
        sku_val = str(row.get('sku', ''))
        m_sku = re.search(r'(\d{9})', sku_val)
        if m_sku:
            sku_exato = m_sku.group(1)
            urls_sku = [u for u in urls_validas if f'/item/{sku_exato}/' in u]
            if urls_sku:
                urls_validas = urls_sku

        # Priorização de qualidade e enquadramento (packshot limpo + maior resolução)
        def score_img(url):
            score = 0
            if '/original/' in url: score += 10
            elif '/large/' in url: score += 5
            elif '/medium/' in url: score += 2
            
            if '/13.jpg' in url: score += 20
            elif '/14.jpg' in url: score += 18
            elif '/1.jpeg' in url: score += 15
            elif '/1.jpg' in url: score += 12
            elif '/3.jpg' in url: score += 8
            return score

        urls_validas.sort(key=score_img, reverse=True)
        return urls_validas[0]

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