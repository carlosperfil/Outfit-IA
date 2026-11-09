# Outfit IA

Aplicação de recomendação de looks baseada em embeddings visuais do modelo CLIP
e compatibilidade de cores. A recomendação monta outfits completos com uma peça
de cada categoria complementar, podendo retornar até três combinações.

## Estrutura

- `data/raw/`: CSVs brutos do catálogo.
- `data/processed/`: catálogo consolidado e embeddings.
- `src/01_consolidar_dados.py`: consolida os CSVs brutos.
- `src/02_vetorizar_catalogo.py`: gera os embeddings das imagens.
- `src/03_mecanismo_recomendacao.py`: executa um teste de recomendação.
- `app.py`: interface Streamlit.

## Execução

A partir da raiz do projeto:

```powershell
python .\src\01_consolidar_dados.py
python .\src\02_vetorizar_catalogo.py
python .\src\03_mecanismo_recomendacao.py
python -m streamlit run .\app.py
```

## Testes

Instale as dependências e execute os testes a partir da raiz:

```bash
python -m pip install -r requirements.txt
python -m pytest
```

O teste marcado como `integration` usa a primeira imagem disponível no catálogo
consolidado e precisa de acesso à internet. Para executar apenas esse teste:

```bash
python -m pytest -m integration
```
