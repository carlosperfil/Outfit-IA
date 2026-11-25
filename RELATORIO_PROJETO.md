# Outfit IA — Projeto Prático SIN 323

## Proof of Concept (PoC): Recomendação Inteligente de Looks

**Autores:** Carlos (e integrantes do grupo)  
**Instituição:** Universidade Federal de Viçosa (UFV)  
**Disciplina:** SIN 323 - Inteligência Artificial  
**Data:** 04/12/2026

---

## 1. Problema Real

### Quem enfrenta a necessidade?

Pessoas que precisam decidir o que vestir diariamente, especialmente:
- **Mulheres entre 18-60 anos:** gastam em média **17 minutos por dia** decidindo o que vestir (equivalente a 6 meses da vida) [Fonte](https://www.dailysabah.com/fashion/2016/06/06/women-spend-6-months-on-deciding-what-to-wear)
- **Consumidores de moda em geral:** experimentam "pânico do guarda-roupa" em média **36 vezes por ano** [Fonte](http://yusanlin.com/files/papers/recsys21_tensornet.pdf)

### Qual sua relevância?

A dificuldade em combinar roupas é um problema amplamente documentado:

- **suGATALOG (2013):** Em survey com 54 pessoas, 83% vestem as mesmas combinações frequentemente, 80% têm roupas nunca usadas, e 76% acham que suas roupas poderiam ser melhor coordenadas [Fonte](https://doi.org/10.1007/978-3-642-39342-6_13)
- **ASOS (2026):** Pesquisa com ~2.000 consumidores UK mostra que 68% dizem que saber o que comprar é mais fácil que saber como usar; 69% acham que comprar roupas é avassalador; 64% acreditam que a indústria oferece muitas opções e pouca orientação [Fonte](https://www.asosplc.com/news-and-media/latest-news/fashion-has-never-been-easier-to-find-so-why-is-getting-dressed-still-so-hard/)
- **StyleBuddy Survey:** 7 em cada 10 pessoas admitem ter dificuldades em decidir o que comprar [Fonte](https://www.styleserum.fashion/post/stylebuddy-survey-shows-7-out-of-10-people-have-difficulties-in-deciding-what-clothes-to-buy)

### Mercado

- **Personal Styling Market:** $5.0B em 2025, projetado para $9.3B em 2033 (CAGR 8.85%) [Fonte](https://www.htfmarketintelligence.com/report/global-personal-styling-market)
- **Online Personal Stylist:** $2.1B em 2025, projetado para $5.4B em 2032 (CAGR 14.2%) [Fonte](https://www.worldwidemarketreports.com/market-insights/online-personal-stylist-market-939716)

### O que será melhorado?

O sistema visa:
1. **Reduzir o tempo de decisão:** de 17 minutos para segundos
2. **Aumentar a variedade de combinações:** quebrar a rotina de "mesmas roupas"
3. **Democratizar o styling:** tornar consultoria de moda acessível via IA
4. **Aproveitar o guarda-roupa existente:** sugerir combinações com peças que o usuário já tem

---

## 2. IA como Parte Essencial

### Qual tarefa a IA realiza?

O sistema usa **Aprendizado Profundo (Deep Learning)** para:
1. **Extrair embeddings visuais** de fotos de roupas usando o modelo CLIP (Contrastive Language-Image Pre-training)
2. **Calcular similaridade multimodal** combinando imagem + texto (intenção de estilo)
3. **Recomendar combinações** de peças complementares baseadas em similaridade visual e regras de moda

### Entradas

- **Foto da peça de referência:** upload ou captura de câmera
- **Categoria da peça:** "Parte de Cima", "Parte de Baixo", "Calçados", "Casacos e Jaquetas"
- **Estilo preferido:** "Combinação Segura" (neutros) ou "Combinação Ousada" (contraste)
- **Gênero/coleção:** Masculino ou Feminino

### Saídas

- **Look recomendado:** combinação de 3-4 peças complementares com fotos, preços e links
- **Compatibilidade visual:** score percentual (0-100%)
- **Alternativas:** botão "Ver alternativa" para navegar pelo Top-5 de sugestões

### Decisões que a IA apoia

- **Seleção de peças:** quais itens do catálogo combinam visualmente com a referência
- **Combinação de cores:** quais paletas são compatíveis com o estilo escolhido
- **Diversidade:** evita repetir cores entre as peças sugeridas

### Arquitetura da IA

```
Foto da peça -> Validação zero-shot CLIP (é roupa?) -> Segmentação (rembg/U2-Net) -> Recorte
                                              -> CLIP Image Encoder -> Embedding (512D)
                                                                                  v
Estilo textual -> CLIP Text Encoder -> Embedding (512D) -> Fusão Multimodal (75% img + 25% texto)
                                                                                  v
Catálogo -> CLIP Image Encoder -> Embeddings (512D) -> Similaridade Cosseno -> Score Visual
                                                                                  v
Regras de moda (cor + estilo) -> Score Final = 0.60*Visual + 0.25*Cor + 0.15*Estilo
            (Ousada: harmonia de matiz complementar/triádico | Segura: paleta de neutros)
                                                                                  v
Penalidade de diversidade (-12% se cor repetida) -> Ranking Final -> Top-5 por categoria
```

### Tecnologias

- **Modelo:** `openai/clip-vit-base-patch32` (CLIP)
- **Segmentação:** `rembg` com U2-Net
- **Backend:** Python, PyTorch, Transformers
- **Frontend:** Streamlit
- **Banco de dados:** Supabase (cloud) + SQLite (fallback local)
- **Arquitetura modular:** `app.py` (UI) + `services/` (CLIP e feedback) + `recommendation/` (lógica de recomendação) + `utils/` (imagens) + `ui/` (estilos)

---

## 3. Produto Funcional

### PoC Executável

A aplicação está **funcional e demonstrável** em:
- **URL:** Streamlit Cloud (deploy automático via GitHub)
- **Repositório:** https://github.com/carlosperfil/Outfit-IA

### Funcionalidades Implementadas

1. **Upload de foto ou seleção de exemplo do catálogo**
2. **Validação da imagem de entrada:** classificação zero-shot com o CLIP que rejeita fotos que não são peças de roupa (ex.: animais, objetos, pessoas), sem custo adicional de modelo
3. **Segmentação automática** do fundo e recorte da peça
3. **Geração de embeddings CLIP** em tempo real
4. **Recomendação de 3-4 peças complementares** com fotos, preços e links
5. **Alternativa de looks** (botão "Ver alternativa" para Top-5)
6. **Dois modos de estilo:** Segura (neutros) e Ousada (contraste)
7. **Avaliação de satisfação:** notas de 1-5 estrelas + comentários
8. **Painel administrativo:** métricas, CSV export, performance
9. **Persistência:** Supabase (cloud) com fallback SQLite

### Catálogo

- **Fonte:** Lojas Renner (raspagem para PoC)
- **Tamanho:** 1.307 produtos (após limpeza de duplicatas e correções manuais de imagem)
- **Categorias:** Parte de Cima, Parte de Baixo, Casacos e Jaquetas, Calçados, Tênis
- **Gêneros:** Masculino e Feminino

### Limitação de Escopo (PoC)

- Apenas catálogo da Renner (não considera outras lojas)
- Não considera ocasião (trabalho, festa), clima ou estação
- Não aprende preferências individuais do usuário
- Fotos precisam ser de boa qualidade para segmentação precisa

---

## 4. Validação

### Metodologia de Teste A/B

Para validar se as regras de moda (cor + estilo + diversidade) agregam valor, foi implementado um **teste A/B temporário**:

- **Modo Completo:** scoring atual (60% visual + 25% cor + 15% estilo, menos 12% diversidade)
- **Modo Baseline:** apenas similaridade visual CLIP (cosseno puro)

**Desenho experimental:**
- Usuários selecionavam o modo na sidebar
- Cada avaliação gravava o modo usado no banco de dados
- Comparação de médias de satisfação por modo

### Resultados do Teste A/B

**Total de avaliações:** 205

#### Média Geral por Modo

| Modo | Média | N | Desvio-padrão |
|---|---|---|---|
| Baseline | 4.48 | 66 | 0.66 |
| Completo | 4.51 | 109 | 0.82 |

**Diferença:** +0.03, **não significativa** na média geral.

#### Detalhe por Estilo

| Modo | Combinação Segura | Combinação Ousada |
|---|---|---|
| Baseline | 4.59 (N=37) | 4.34 (N=29) |
| Completo | **4.80** (N=55) | **4.22** (N=54) |

**Conclusões:**
- **Combinação Segura:** o sistema completo **vence** o baseline (4.80 vs 4.59), as regras de moda ajudam
- **Combinação Ousada:** o baseline **vence** o completo (4.34 vs 4.22), as heurísticas de estilo prejudicam looks ousados

#### Distribuição de Notas

| Nota | Baseline | Completo |
|---|---|---|
| 1 | 0 | 3 |
| 3 | 6 | 5 |
| 4 | 22 | 31 |
| 5 | 38 | 70 |

O modo completo tem mais notas extremas (3 notas 1 estrela), possivelmente ligadas ao bug de imagens duplicadas corrigido posteriormente.

### Ajustes Pós-Teste

Com base nos resultados, foram implementadas correções:

1. **Limpeza de catálogo:** Removidos 50 produtos com imagens duplicadas (incluindo 29 casacos femininos com foto errada)
2. **Ajuste de `score_estilo`:** Para "Combinação Ousada", removida a penalidade de cores contrastantes
3. **Regeração de embeddings:** Catálogo e embeddings sincronizados
4. **Correções manuais de imagem:** 4 produtos com foto errada substituídos por imagens locais (`data/imagens/`) e 2 produtos inadequados removidos do catálogo (tênis infantil e blusa com imagem incorreta); embeddings das peças afetadas foram recalculados

### Segunda Iteração: Harmonia de Cor por Matiz (`harmonia_matiz_v2`)

A observação de que o baseline parecia melhor em "Combinação Ousada" motivou a revisão da paleta fixa de tons terrosos, que não representava cores de alto contraste. Na nova versão:

- **Mapeamento nome→matiz:** cada cor do catálogo é associada a um matiz aproximado (0-360°)
- **Score de harmonia:** distância circular do matiz do produto aos matizes harmônicos da referência (complementar a 180° + triádicos a ±120°), com decaimento linear a 90°
- **Neutros e terrosos:** neutros recebem nota de suporte (0.6); terrosos intermediária (0.7); cromáticas plena (1.0)
- **Rastreabilidade:** cada avaliação grava o campo `metodo` (`harmonia_matiz_v2`), permitindo comparar objetivamente com as 205 avaliações da versão anterior

A coleta de avaliações da nova versão está em andamento para uma segunda rodada de conclusões.

### Feedback Qualitativo dos Usuários

Principais comentários coletados:
- **Positivo:** "Combinações variadas", "não repete cores", "boas sugestões"
- **Negativo:** "foto errada" (bug corrigido), "peça repetida em Ousada", "roupa masculina no catálogo feminino"

### Métricas de Performance

Tempos médios de processamento (última geração):
- **CLIP:** ~100-200ms
- **Segmentação (rembg):** ~500-1000ms
- **Similaridade:** ~10-30ms
- **Total:** ~600-1200ms (varia conforme hardware)

---

## 5. Análise Crítica

### Limitações do Sistema

1. **Viés do modelo CLIP:**
   - Treinado em dados genéricos da internet, com tendência para estética europeia/americana
   - Pode não capturar bem estilos brasileiros ou regionais específicos
   - Tendência a sugerir looks "genéricos" em vez de expressivos

2. **Catálogo limitado:**
   - Apenas Lojas Renner (PoC)
   - Não considera outras lojas, marcas ou peças do guarda-roupa do usuário
   - Produtos podem estar desatualizados ou indisponíveis

3. **Sem contexto de ocasião:**
   - Não considera ocasião (trabalho, casual, festa, esporte)
   - Não considera clima/estação do ano
   - Não considera tipo de corpo do usuário

4. **Estilo pessoal:**
   - Não aprende preferências individuais do usuário
   - Não usa histórico de compras ou feedback detalhado
   - Recomendações são baseadas apenas na foto de referência

5. **Qualidade das imagens:**
   - Fotos com fundo poluído ou peça parcialmente fora do quadro podem falhar na segmentação
   - Peças muito deformadas (amassadas, em manequins) têm embeddings de baixa qualidade
   - Bug de imagens duplicadas no catálogo (corrigido)

### Vieses e Privacidade

1. **Dados de treinamento do CLIP:**
   - Podem conter vieses de representação de gênero, etnia e estilo de vida
   - Risco de reproduzir estereótipos de moda

2. **Privacidade de fotos:**
   - Fotos enviadas pelo usuário não são armazenadas permanentemente
   - Apenas embeddings vetoriais são gerados em memória e descartados
   - Não há coleta de dados pessoais identificáveis

3. **Dados raspados:**
   - Catálogo da Renner obtido para fins de teste/PoC
   - Em produção, seria necessário acordo de licenciamento ou integração oficial com APIs

### Casos de Erro Conhecidos

- **Segmentação imprecisa:** fotos com fundo complexo ou iluminação ruim
- **Cores similares:** podem não ser adequadamente penalizadas em todas as situações
- **Peças atípicas:** trajes formais, roupas esportivas, ou estilos muito específicos podem ter baixa similaridade
- **Duplicatas no catálogo:** bug identificado e corrigido (50 produtos removidos)

### Riscos de Segurança

- **API keys:** configuradas em `.streamlit/secrets.toml` (não versionadas)
- **SQL injection:** queries usam ORM do Supabase (protegido)
- **XSS:** outputs sanitizados pelo Streamlit
- **Dados sensíveis:** nenhum dado pessoal armazenado além de avaliações anônimas

### Uso Responsável

- Sistema é **assistente de styling**, não substitui julgamento humano
- Recomendações devem ser verificadas pelo usuário
- Não deve ser usado para decisões de compra automatizadas
- Transparência: usuário sabe que é IA gerando as sugestões

---

## Conclusão

O Outfit IA demonstra que **aprendizado profundo pode gerar recomendações de moda úteis e relevantes** a partir de fotos de peças de roupa. A PoC cumpre seu objetivo de:

1. **Resolver um problema real:** reduzir a dificuldade de combinar roupas
2. **Usar IA como parte essencial:** CLIP para embeddings visuais + regras de moda
3. **Ser funcional e demonstrável:** aplicação web com catálogo real
4. **Ser validada:** teste A/B com 205 avaliações de usuários
5. **Análise crítica:** limitações, vieses e casos de erro documentados

### Principais Contribuições

- **Arquitetura híbrida:** CLIP (visão) + regras de moda (lógica) + diversidade
- **Fusão multimodal:** combinação de imagem + texto no espaço latente do CLIP
- **Validação de entrada zero-shot:** rejeição de imagens que não são peças de roupa sem modelo adicional
- **Avaliação empírica:** teste A/B identificou que regras de moda ajudam em "Segura" mas prejudicam "Ousada"
- **Iteração baseada em dados:** harmonia de cor por matiz substituindo paleta fixa, com versionamento de avaliações
- **Engenharia modular:** código separado em serviços, recomendação, utilitários e interface

### Trabalhos Futuros

1. **Aprendizado de preferências:** usar histórico de avaliações para personalizar
2. **Contexto de ocasião:** adicionar filtros por ocasião, clima, estação
3. **Integração com guarda-roupa:** usuário cadastra suas peças, sistema sugere combinações
4. **Expansão de catálogo:** múltiplas lojas, marcas, tamanhos
5. **Modelo fine-tuned:** treinar CLIP em dataset de moda específico

---

## Referências

1. Radford, A., et al. "Learning Transferable Visual Models From Natural Language Supervision." ICML 2021.
2. Zhang, Y., et al. "Contrastive Language-Image Pre-training (CLIP)." OpenAI.
3. suGATALOG. "Survey on Clothing Combinations." 2013.
4. ASOS plc. "Fashion Has Never Been Easier to Find." 2026.
5. StyleBuddy. "Survey on Fashion Decision Difficulties."
6. Lin, Y., et al. "Wardrobe Panic." Recsys 2021.
7. Personal Styling Market Report. HTF Market Intelligence. 2025.
8. Online Personal Stylist Market Report. Worldwide Market Reports. 2025.

---

**Fim do documento**
