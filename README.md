# Outfit IA

**Recomendação inteligente de looks a partir de fotos** — Proof of Concept do projeto prático da disciplina SIN 323 (Inteligência Artificial), Universidade Federal de Viçosa, Campus Rio Paranaíba.

> [!NOTE]
> **Demo ao vivo:** https://outfit-ia.streamlit.app

## Sobre o projeto

Decidir o que vestir é uma tarefa diária que consome tempo e gera repetição de combinações. O Outfit IA resolve isso sugerindo um look completo a partir de uma única foto de peça de roupa, combinando visão computacional, regras de moda e feedback de usuários.

**Autores:** Pedro Victor Bastos · Carlos P. Souza ·<br>
Profa. Dra. Larissa Ferreira Rodrigues Moreira

**Curso:** Sistemas de Informação — UFV — Campus Rio Paranaíba

## Funcionalidades

- Upload ou captura de foto de uma peça de roupa (câmera ou galeria)
- Validação zero-shot via CLIP: rejeita imagens que não são roupas
- Remoção de fundo e recorte inteligente da peça (rembg / U2-Net lite)
- Geração de look completo com peças complementares do catálogo
- Dois modos de recomendação:
  - **Combinação Segura** — paleta neutra fixa
  - **Combinação Ousada** — harmonia de cor por matiz (complementar + triádicos)
- Score híbrido: 60% similaridade multimodal + 25% cor + 15% estilo − 12% diversidade cromática
- Avaliação de satisfação (nota 1–5 + comentário) com persistência em SQLite/Supabase
- Painel administrativo com métricas e exportação CSV

## Arquitetura

```
Foto da peça
    │
    ├─► Validação zero-shot (CLIP) ──► rejeita não-roupas
    │
    ├─► Remoção de fundo + recorte (U2-Net)
    │
    ├─► Embedding de imagem (CLIP ViT-B/32) ──┐
    │                                        ├─► Fusão 75% img + 25% texto
    ├─► Embedding de estilo (CLIP texto) ────┘         │
    │                                                  ▼
    │                              Similaridade cosseno × catálogo (1.299 produtos)
    │                                                  │
    │                                                  ▼
    │                              Score híbrido + regras de cor/estilo
    │                                                  │
    ▼                                                  ▼
Look recomendado (Segura/Ousada) ◄── seleção diversa por categoria
    │
    └─► Avaliação do usuário ──► SQLite/Supabase ──► experimento comparativo
```

### Stack

| Camada | Tecnologia |
|---|---|
| Interface | Streamlit |
| Modelo de visão/linguagem | CLIP ViT-B/32 (transformers, PyTorch) |
| Segmentação | rembg / U2-Net lite (ONNX Runtime) |
| Catálogo | 1.299 produtos (Lojas Renner — fonte de demonstração) |
| Persistência | SQLite local + Supabase (opcional) |
| Deploy | Streamlit Cloud |

## Resultados do experimento comparativo

205 avaliações coletadas (escala 1–5, média geral **4,53**). Comparação entre o método completo (score híbrido + regras) e um baseline de similaridade visual pura:

| Estilo | Baseline | Completo |
|---|---|---|
| Combinação Segura | 4,59 (n=37) | **4,80** (n=55) |
| Combinação Ousada | **4,34** (n=29) | 4,22 (n=54) |

- Diferença geral não significativa (4,51 vs. 4,48)
- As regras de moda ajudam em alguns casos, mas não em todos — motivou a versão `harmonia_matiz_v2` de harmonia de cores, ainda em avaliação

## Estrutura do projeto

```
├── app.py                  # Interface Streamlit (orquestração da UI)
├── config.py               # Caminhos centrais do projeto
├── requirements.txt        # Dependências
├── recommendation/         # Lógica de recomendação (scores, harmonia de cor)
├── services/               # CLIP, feedback e persistência
├── ui/                     # Estilos e componentes visuais
├── utils/                  # Helpers de imagem (recorte, rembg, base64)
├── src/                    # Pipeline de dados (consolidação, vetorização, auditoria)
├── data/
│   ├── raw/                # CSVs brutos do catálogo
│   ├── processed/          # Catálogo consolidado + embeddings (necessário p/ app)
│   └── imagens/            # Imagens locais que substituem URLs quebradas
└── tests/                  # Testes unitários
```

## Como executar

### Pré-requisitos

- Python 3.11+
- `git clone https://github.com/carlosperfil/Outfit-IA.git`

### Instalação

```bash
pip install -r requirements.txt
streamlit run app.py
```

### Dados processados

O app requer `data/processed/catalogo_renner_consolidado.csv` e `embeddings_catalogo.npy`. Para regenerá-los a partir dos CSVs brutos:

```bash
python src/01_consolidar_dados.py
python src/02_vetorizar_catalogo.py
```

### Avaliações (opcional)

Por padrão as avaliações são salvas em `data/feedback.db` (SQLite). Para usar Supabase, configure as credenciais em `.streamlit/secrets.toml` (veja `data/supabase_schema.sql`). A senha do painel admin usa a chave `ADMIN_PASSWORD`.

## Limitações conhecidas

- Catálogo restrito a uma única loja (Renner, usada como fonte de demonstração — a arquitetura aceita qualquer catálogo de e-commerce)
- ~18% dos produtos sem cor e ~21% sem preço no catálogo
- Sem contexto de ocasião, clima ou tipo de corpo
- Não aprende preferências individuais do usuário
- Desempenho depende de fotos nítidas com a peça bem visível
- Viés estético do CLIP (treinado em dados da internet)

## Trabalho futuro

- Guarda-roupa pessoal do usuário como catálogo customizado
- Entrada de texto livre para estilo/ocasião (hoje usa prompts fixos por modo)
- Aprendizado de preferências via histórico de avaliações
- Integração com múltiplas lojas e APIs oficiais

## Licença

Projeto acadêmico — código aberto para fins educacionais.
