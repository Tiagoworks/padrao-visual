# Fundações e 8 Grupos Globais de Design

Taxonomia sem sobreposição (**1 elemento = 1 grupo**). Cada padrão visual recorrente vive em **um único molde de código**; ao ajustar o molde, o app inteiro herda a mudança sem remendos locais.

## 1. As 4 Fundações (Tokens que Governam Todos os Grupos)

### 1.1 Cor e Tema (Paleta Única Semântica)
Toda cor do aplicativo nasce num único arquivo de tokens CSS/tema (`:root` e `[data-theme="dark"]` / `.dark`) com papéis fechados nos dois temas:

| Papel semântico | Tokens mínimos sugeridos | Regra de uso |
| :--- | :--- | :--- |
| **Superfícies** | `--bg-canvas`, `--bg-surface`, `--bg-elevated` | Hierarquia de fundo sem `bg-white`/`bg-black` hardcoded. |
| **Texto** | `--text-primary`, `--text-secondary`, `--text-muted` | Contraste `>= 4.5:1` em texto normal (`>= 3:1` em texto grande `>= 18px` bold ou `>= 24px`). |
| **Bordas e foco** | `--border-subtle`, `--border-strong`, `--focus-ring` | Contraste `>= 3:1` para limites interativos e anel de foco visível. |
| **Marca / Ação** | `--brand-primary`, `--brand-hover`, `--brand-tint`, `--brand-fg` | Um único tom primário de CTA em todo o app (zero disputa de azuis/roxos). |
| **Semântica** | `--status-success`, `--status-warning`, `--status-danger`, `--status-info` | Cada estado com par de superfície suave + texto/borda legível nos dois temas. |

- **Critério `PASS`:** zero `#hex`, `rgb()`, `hsl()`, `oklch()` ou utilitários de cor brutos fora do arquivo de tokens; contraste aprovado em escuro e claro.

### 1.2 Tipografia
- **Famílias e escala:** máximo 2 famílias; piso absoluto `>= 12px` em qualquer texto legível.
- **Entrelinha explícita:** `150%` (`1.50`) em parágrafos, `125%` (`1.25`) em subtítulos, `100%` (`1.00`) em títulos menores e `90%` (`0.90`) em títulos grandes/display (em PT-BR com acentos altos e descendentes, subir display para `0.95` a `1.05` para evitar colisão vertical).
- **Critério `PASS`:** zero `font-size < 12px`, zero colisão de acentos e hierarquia consistente entre telas.

### 1.3 Iconografia
- **Consistência:** biblioteca única, espessura de traço uniforme e grade fixa (`16px`, `20px`, `24px`).
- **Centralização óptica:** compensar visualmente ícones assimétricos (ex.: play, setas, chevrons) para parecerem centrados dentro de botões circulares ou pílulas.
- **Critério `PASS`:** ícones alinhados ao centro óptico e com contraste `>= 3:1`.

### 1.4 Geometria e Interação
- **Raios concêntricos:** `radius_interno = max(0, radius_externo - padding)` para aninhar cartões, inputs e botões sem quinas secas (`rounded-none`).
- **Alvo de toque e estados:** mínimo `44px x 44px` em todo controle interativo, com estados explícitos (`hover`, `active`, `focus-visible`, `disabled`).
- **Critério `PASS`:** zero `rounded-none` destoante, zero alvo `< 44px` em mobile e `focus-visible` nítido.

## 2. Os 8 Grupos de Prancha (Mutuamente Exclusivos)

1. **Ações:** botões (primário, secundário, destrutivo, fantasma, só-ícone), chips clicáveis e pares `50/50`. Critério `PASS`: affordance explícita (nunca texto solto), altura e raio unificados por variante.
2. **Shell e Navegação:** cabeçalho/topbar (botão circular de voltar + título centrado + zero `<h2>` duplicado e sem linha reta dura no mobile), sidebar, bottom nav, barras fixas com safe-area, FAB, abas, breadcrumbs e paginação/stepper. Critério `PASS`: zero sobreposição de barra fixa sobre conteúdo.
3. **Entradas de Dados:** input, busca, textarea, select, checkbox, radio, switch, slider, date/time picker, upload e erro de campo. Critério `PASS`: altura, borda, foco e mensagem de erro padronizados no mesmo molde.
4. **Contêineres de Conteúdo:** cartões agrupados (`rounded-3xl`, rótulo fora do bloco, divisores internos suaves, `gap-6`, `px-5 py-4`), linhas de lista/opção, tabelas e acordeões/blocos expansíveis (revelação progressiva). Critério `PASS`: zero `border-b`/`border-t` secos em listas soltas.
5. **Sobreposições Bloqueantes:** modais/diálogos, bottom sheets e drawers laterais. Critério `PASS`: backdrop, raio, botão de fechar e área útil consistentes em mobile e desktop.
6. **Flutuantes Ancorados:** popovers, menus dropdown e tooltips. Critério `PASS`: ancoragem estável, zero recorte nas bordas da viewport e contraste legível.
7. **Feedback e Estados de Sistema:** banners/alertas inline (ícone + texto à esquerda + código + CTA unificado), toasts, badges de status, skeletons/spinners, estados vazios (pirâmide limpa, sem busca/filtros expostos) e telas de erro/offline. Critério `PASS`: cores estritamente nos tokens semânticos.
8. **Mídia e Blocos Ricos:** avatares, imagens/thumbnails, players, gráficos/KPIs e blocos de código/markdown. Critério `PASS`: proporção travada sem distorção nem estouro horizontal.

## 3. Pisos Técnicos Obrigatórios em Todos os Grupos

- **Contraste:** mínimo `4.5:1` (texto normal) e `3:1` (texto grande, ícones, bordas interativas) em escuro e claro.
- **Toque:** mínimo `44px x 44px` em todo controle interativo.
- **Texto:** nunca menor que `12px` em texto legível.
- **Overflow:** `document.documentElement.scrollWidth <= window.innerWidth` em celular, tablet e desktop.
- **Erros:** `0 pageerrors` e `0` erros graves de console ao percorrer rotas e trocar tema pela UI.
