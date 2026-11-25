# Outfit IA — Recomendação Inteligente de Looks

**SIN 323 - Inteligência Artificial - UFV 2026/2**

**Autores:** Carlos (e integrantes do grupo)  
**Instituição:** Universidade Federal de Viçosa (UFV)

---

## Problema

**Dificuldade em combinar roupas diariamente**

- Mulheres 18-60 anos gastam **17 min/dia** decidindo o que vestir (6 meses da vida)
- **36 "pânicos do guarda-roupa"** por ano em média
- 83% vestem as mesmas combinações; 80% têm roupas nunca usadas
- Mercado de Personal Styling: **$5B -> $9.3B** (2025-2033)

**Solução:** Sistema de recomendação que sugere combinações de peças baseado em foto + estilo preferido.

---

## Solução: Outfit IA

Aplicação web que recomenda looks completos a partir de uma foto de peça de roupa.

**Funcionalidades:**
- Upload de foto ou seleção de exemplo do catálogo
- Validação zero-shot CLIP (rejeita imagens que não são roupas)
- Segmentação automática (rembg/U2-Net)
- Recomendação de 3-4 peças complementares
- Dois modos: Combinação Segura (neutros) e Ousada (harmonia de matiz)
- Avaliação de satisfação (1-5 estrelas)
- Painel administrativo com métricas

**Catálogo:** 1.307 produtos da Lojas Renner

---

## Papel da IA

**Aprendizado Profundo com CLIP (Contrastive Language-Image Pre-training)**

**Entradas:**
- Foto da peça de referência
- Categoria (Cima, Baixo, Calçados, Casacos)
- Estilo (Segura/Ousada)
- Gênero (Masc/Fem)

**Saídas:**
- Look recomendado (3-4 peças com fotos, preços, links)
- Score de compatibilidade (0-100%)
- Alternativas (Top-5)

**Pipeline:**
```
Foto -> Validação CLIP zero-shot -> Segmentação -> CLIP Image Encoder -> Embedding (512D)
Estilo -> CLIP Text Encoder -> Embedding (512D)
Fusão Multimodal (75% img + 25% texto)
v
Catálogo -> CLIP -> Embeddings -> Similaridade Cosseno
v
Score = 0.60*Visual + 0.25*Cor + 0.15*Estilo - 12% Diversidade
   (Ousada: harmonia de matiz complementar/triádico)
v
Ranking -> Top-5 por categoria
```

---

## Validação: Teste A/B

**Metodologia:** Comparação entre sistema completo (regras de moda) vs baseline (apenas CLIP visual)

**Resultados (205 avaliações):**

| Modo | Média Geral | Segura | Ousada |
|---|---|---|---|
| Baseline | 4.48 | 4.59 | 4.34 |
| Completo | 4.51 | **4.80** | **4.22** |

**Conclusões:**
- Regras de moda **ajudam** em Combinação Segura (+0.21)
- Regras **prejudicam** em Combinação Ousada (-0.12)
- Ajustes pós-teste: limpeza de catálogo, remoção de penalidade em Ousada
- **Iteração v2:** paleta terrosa substituída por harmonia de cor por matiz (complementar + triádicos); avaliações versionadas via campo `metodo`

---

## Análise Crítica

**Limitações:**
- Viés do CLIP (estética europeia/americana)
- Catálogo limitado (apenas Renner)
- Sem contexto de ocasião/clima/corpo
- Não aprende preferências individuais

**Vieses e Privacidade:**
- Dados de treinamento podem ter vieses de gênero/etnia
- Fotos não armazenadas permanentemente
- Catálogo raspado (PoC apenas)

**Casos de Erro:**
- Segmentação imprecisa com fundo complexo
- Bug de imagens duplicadas (corrigido)
- Peças atípicas com baixa similaridade

---

## Conclusão

Outfit IA demonstra que **aprendizado profundo pode gerar recomendações de moda úteis** a partir de fotos.

**Contribuições:**
- Arquitetura híbrida: CLIP + regras de moda + diversidade
- Fusão multimodal: imagem + texto no espaço latente
- Avaliação empírica: teste A/B com 205 usuários
- Correções baseadas em dados

**Trabalhos Futuros:**
- Aprendizado de preferências do usuário
- Contexto de ocasião/clima/estação
- Integração com guarda-roupa pessoal
- Expansão de catálogo (múltiplas lojas)

---

## Referências

1. Radford et al. "Learning Transferable Visual Models From Natural Language Supervision." ICML 2021.
2. suGATALOG. "Survey on Clothing Combinations." 2013.
3. ASOS plc. "Fashion Has Never Been Easier to Find." 2026.
4. Lin et al. "Wardrobe Panic." Recsys 2021.

---

**Demonstração:** [Streamlit Cloud URL]  
**Repositório:** https://github.com/carlosperfil/Outfit-IA
