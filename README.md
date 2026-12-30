# Padronização Visual de App

Skill Agent em PT-BR para auditar visualmente e padronizar a interface e a paleta de cores de apps já prontos (especialmente gerados por IA), unindo **pranchas sempre no limite legível** (navegador headless + Pillow + catálogo em CSS compilado real), **classificação sem redundância (4 Fundações + 8 Grupos)** e **3 análises visuais** (catálogo antes, catálogo depois e telas completas). Otimizada e compactada com carregamento progressivo de referências sob demanda para não encher a janela de contexto.

## O que entrega

- **Varredura estática (`scripts/varrer_padroes_ui.py`):** detecta deriva de paleta (`cor-hardcoded-fora-da-paleta` para `#hex`, `rgb`, `hsl`, `oklch`, `color-mix` e utilitários fora de tokens, com inventário de cores), `rounded-none`, bordas secas, fontes `< 12px`, botões sem sinal visual de ação e `<h2>` duplicados.
- **Catálogo compilado legível (`scripts/gerar_catalogo_componentes.py`):** extrai `<button>` (incluindo `className` estático, template e `cn/clsx`) com parser JSX balanceado, aplica o CSS real compilado com caminho resolvido e pagina automaticamente em `<= 60` itens/prancha (`GLOBAL` em verde primeiro, `#N` abaixo).
- **Pranchas de telas completas (`scripts/montar_prancha_ui.py`):** monta celular, tablet e desktop em escuro/claro (`<= 6` quadros/PNG) com paginação automática e faixa desktop opcional no rodapé (`--hero-bottom`).
- **Protocolo de correção global:** trava a paleta em tokens semânticos (escuro/claro) primeiro, ataca 1 grupo por vez no molde único, sem remendos locais e preservando 100% da lógica.

## Estrutura

```text
padrao-visual/
├── SKILL.md
├── README.md
├── references/
│   ├── grupos-globais-de-design.md
│   └── padroes-de-varredura-e-correcao.md
└── scripts/
    ├── varrer_padroes_ui.py
    ├── gerar_catalogo_componentes.py
    └── montar_prancha_ui.py
```

## Comandos principais

```bash
# 1. Varredura estática + inventário de cores
python3 scripts/varrer_padroes_ui.py ./src --json --strict-tailwind

# 2. Catálogo paginado de botões com CSS real (<= 60/prancha)
python3 scripts/gerar_catalogo_componentes.py ./src --out-dir ./tmp-cat --css ./dist/assets/index.css

# 3. Prancha legível de telas completas (<= 6 quadros/PNG + faixa desktop)
python3 scripts/montar_prancha_ui.py --cols 3 --max-per-page 6 --title "Validação Visual" \
  --hero-bottom "Desktop 1440x900=cap/desk.png" --out validacao.png \
  "Celular | Escuro=cap/m1.png" "Tablet | Escuro=cap/t1.png" "Celular | Claro=cap/m2.png"
```

## Fronteiras

- Criar sites ou apps novos do zero: `sites-e-apps`.
- Design gráfico estático, criação de paleta do zero e brandbook: `design-grafico`.
- Backend, APIs, banco de dados e autenticação: `backend-apis`.

## Licença

MIT.
