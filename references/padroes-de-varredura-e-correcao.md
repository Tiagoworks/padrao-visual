# Varredura, Limite Legível, 3 Análises e Protocolo de Correção

Use esta referência junto com `scripts/varrer_padroes_ui.py`, `scripts/gerar_catalogo_componentes.py` e `scripts/montar_prancha_ui.py` para executar o ciclo completo sem desperdício de contexto.

## 1. Varredura Estática (O que Buscar Primeiro)

| Padrão no código | Problema visual típico | Alvo |
| :--- | :--- | :--- |
| `#hex`, `rgb()`, `hsl()`, `oklch()`, `color-mix()` ou `bg-white`/`text-black` fora de tokens | Deriva de paleta (múltiplos tons concorrentes ou quebra em tema escuro/claro) | Fundação Cor e Tema |
| `rounded-none` | Cantos secos destoando dos cartões arredondados | Contêineres / Ações |
| `border-b` / `border-t` isolados | Linhas retas duras no mobile ou listas sem molde | Shell / Contêineres |
| `text-[9px]` a `text-[11px]` / `font-size: 10px/11px` | Abaixo do piso de legibilidade (`>= 12px`) | Fundação Tipografia |
| `<button>` sem fundo/borda/pílula | Baixa affordance (parece texto comum) | Ações |
| Múltiplos `<h2>` no mesmo arquivo | Título duplicado ou hierarquia confusa no mobile | Shell e Navegação |
| Blocos longos abertos sem controle expansível | Excesso de carga cognitiva inicial | Contêineres (Revelação) |

## 2. Regra do Limite Legível por Prancha (Obrigatório)

Nunca comprima dezenas de telas ou centenas de componentes em uma imagem comprida que perde nitidez:

| Tipo de prancha | Grade fixa | Teto legível por PNG | Comportamento acima do teto |
| :--- | :--- | :--- | :--- |
| **Catálogo de componentes (botões, alertas, chips)** | `5` colunas (`~1560px` largura) | **`60` itens** (`5x12`, máximo absoluto `80`) | Paginação automática (`parte-1-de-N`, `parte-2-de-N`) mantendo o placar `X de Y no padrão global`. |
| **Matriz multiplataforma de telas** | `3` colunas (`celular \| tablet \| desktop`) | **`6` telas** (`3x2`: escuro e claro) | Paginação automática por fluxo (`parte-1-de-N`). |
| **Painel Visual & Geométrico** | `3` a `5` telas mobile em cima + `1` faixa larga desktop embaixo (`--hero-bottom`) | **`6` quadros** (até `5` mobile + `1` desktop) | O script reserva 1 vaga para `--hero-bottom` na última página e pagina o excedente automaticamente. |

## 3. As 3 Análises Visuais Obrigatórias

1. **Análise 1 (Catálogo `ANTES`, por grupo isolado):** inspecione cada prancha paginada do grupo e classifique cada `#N`:
   - Qual variante global e token semântico de cor ele deve receber (primário, secundário, destrutivo, chip, só-ícone).
   - Quais itens estão fora da paleta oficial, sem affordance, com texto cortado ou com contraste fraco.
   - Quais poucos casos são exceção geométrica legítima (anotar o motivo).
2. **Análise 2 (Catálogo `DEPOIS`, pós-correção do grupo):** recompile o CSS, regere a prancha do mesmo grupo e verifique pelo olho:
   - O placar `X de Y no padrão global` subiu conforme esperado.
   - Nenhum item migrado perdeu contraste, fugiu da paleta ou quebrou altura/padding/rótulo.
3. **Análise 3 (Telas Completas no App Vivo):** sirva o build real (`dist/`), percorra telas reais e modais/sheets via navegador headless trocando o tema **pela própria UI** (nunca só `localStorage`), monte a prancha legível (`montar_prancha_ui.py`) e valide:
   - Harmonia de cores seguindo a paleta única em contexto real (celular, tablet, desktop; escuro e claro).
   - Contraste WCAG determinístico via `page.evaluate()` usando `getComputedStyle(el).color` e `backgroundColor` (luminância relativa `>= 4.5:1` em texto normal, `>= 3:1` em texto grande/ícones/bordas) nos dois temas.
   - Centralização óptica, ausência de `<h2>` duplicado, folga sobre barra fixa, `0 pageerrors` e `0 overflow`.

## 4. Protocolo de Correção Global (Prompt Operacional)

Siga estas 6 travas ao aplicar correções no código:

1. **Paleta travada antes dos grupos:** use `color_inventory_top` de `varrer_padroes_ui.py --json` para consolidar todas as cores soltas num único arquivo de tokens semânticos (escuro + claro). Substitua cada cor hardcoded ou classe fora da paleta pelo token semântico do papel correspondente (nunca troque um hex solto por outro hex solto).
2. **Ordem fixa de ataque:** Fundações (paleta + tipografia + geometria) -> 1 molde global único do grupo -> migração em lote dos `#N` para `GLOBAL`. Feche **1 grupo por vez** antes de iniciar o próximo.
3. **Proibição de remendo local:** nunca corrija classe inline solta numa tela se o elemento pertence a um grupo; ajuste a classe/componente-base do grupo e substitua a chamada.
4. **Preservação funcional:** nunca altere `onClick`, rotas, props de estado, textos nem `aria-label` existentes durante a padronização visual.
5. **Exceção explícita:** mantenha classe fora do padrão apenas com motivo geométrico real (ex.: controle em toolbar ultracompacta), registrando a justificativa.
6. **Prova visual obrigatória:** só marque um grupo como concluído após rodar build + Análise 2 (`DEPOIS` no catálogo) + Análise 3 (telas completas com `0 pageerrors`, `0 overflow` e contraste WCAG válido nos dois temas).
