---
name: padrao-visual
description: "Skill Agent Padronização Visual de App: audita e padroniza interface e cores pela paleta de apps já prontos usando varredura estática, capturas reais em navegador headless (trocando tema pela UI) e pranchas sempre no limite legível (catálogo em CSS real até 60 itens/PNG e prancha de telas até 6 telas/PNG). Executa o ciclo completo: achar e classificar (4 Fundações com paleta semântica única + 8 Grupos sem redundância), analisar catálogo ANTES, corrigir no molde global único, validar DEPOIS no catálogo e validar telas completas. Acione por intenção mesmo sem dizer 'skill': padronizar botões, cores pela paleta ou visual de app pronto, catalogar componentes reais, comparar celular/tablet/desktop, montar prancha visual ou eliminar divergências visuais geradas por IA. Não use para criar site/app do zero (sites-e-apps), design gráfico/brandbook (design-grafico) nem backend/APIs (backend-apis)."
license: MIT
---

# Padronização Visual de App

Audite e unifique a interface e a paleta de cores de um aplicativo já pronto com consistência real e baixo custo de contexto, combinando **pranchas sempre no limite legível**, **design global por grupos** e **3 análises visuais distintas**.

## 1. Fluxo Completo em 6 Etapas (Agent Loop com Gate Binário)

Execute as 6 etapas na ordem exata seguindo o ciclo `Execução -> Análise visual/estática -> Correção cirúrgica no molde global -> Revalidação até atingir PASS`. Só avance quando o gate atual fechar em `PASS`. Em `CORRIGIR`, execute no máximo **3 rodadas cirúrgicas** na etapa reprovada; persistindo falha após o teto, encerre o loop com saída limpa marcada como `REVISAR` / `TETO_ATINGIDO`, listando o que ficou pendente e o motivo.

**Atalho controlado (somente auditoria/catálogo):** se o usuário pedir apenas auditoria, diagnóstico ou catálogo sem editar código, execute exclusivamente as **Etapas 1 a 3** (pulando 4 a 6) e declare o escopo somente leitura.

1. **Etapa 1 (Achar e Classificar):** rode `python3 scripts/varrer_padroes_ui.py <src> --json` (sem Python, busque manualmente hex/rgb/hsl/oklch soltos fora de tokens, `bg-white`/`text-black` fora de tema, `rounded-none`, `border-b`/`border-t` secos, fontes `< 12px`, `<button>` sem sinal visual de ação e `<h2>` duplicados) e classifique cada achado nas **4 Fundações** (incluindo inventário de cores fora da paleta) ou nos **8 Grupos Mutuamente Exclusivos** (`references/grupos-globais-de-design.md`).
   - **Gate 1 (`PASS`/`CORRIGIR`):** achados e `color_inventory_top` mapeados por arquivo, linha e grupo/fundação exata.

2. **Etapa 2 (Gerar Catálogo Compilado no Limite Legível):** para o grupo em foco (ex.: Ações/Botões; o extrator v1 cobre `<button>` HTML/JSX com `className` estático, template ou `cn/clsx`), rode `python3 scripts/gerar_catalogo_componentes.py <src> --out-dir <dir> --css <css-compilado> --global-regex "<regex-do-app>"` (teto **`60` itens/prancha**, máximo absoluto `80`, paginação `parte-1-de-N`) e capture cada HTML gerado em navegador headless (ex.: Playwright `full_page=True`).
   - **Gate 2 (`PASS`/`CORRIGIR`):** prancha(s) legíveis geradas com CSS real carregado, `GLOBAL` (verde) no topo e `#N` abaixo.

3. **Etapa 3 (Análise 1: Catálogo Antes de Corrigir):** abra cada prancha do grupo e julgue pelo olho cada item `#N`: defina para qual molde global e token de cor da paleta ele migra, marque itens fora da paleta, sem sinal visual de ação ou cortados e separe exceções geométricas reais (`references/padroes-de-varredura-e-correcao.md`).
   - **Gate 3 (`PASS`/`CORRIGIR`):** plano fechado de migração do grupo sem remendos isolados.

4. **Etapa 4 (Correção no Molde Global Único):** ataque na ordem `Fundações (paleta única em tokens semânticos escuro/claro) -> Molde único do grupo -> Migração em lote dos #N para GLOBAL` (**1 grupo por vez**). Substitua hex/rgb/hsl/oklch e utilitários de cor soltos pelo token semântico equivalente e preserve integralmente comportamento (`onClick`, rotas, estado, textos e `aria-label`).
   - **Gate 4 (`PASS`/`CORRIGIR`):** build limpo (`0` erros de compilação), zero cor fixada no código no lote e migração no molde único.

5. **Etapa 5 (Análise 2: Pós-Correção no Catálogo `DEPOIS`):** recompile o CSS, rode novamente `gerar_catalogo_componentes.py` + captura headless e confirme na prancha `DEPOIS` o avanço real do placar (`X de Y no padrão global`) sem fuga da paleta nem quebra de altura, contraste ou texto.
   - **Gate 5 (`PASS`/`CORRIGIR`):** placar evoluído e zero defeito visual nos itens migrados.

6. **Etapa 6 (Análise 3: Telas Completas no App Vivo):** sirva o build real (`dist/`), percorra as telas completas via navegador headless trocando o tema (escuro/claro) **pela própria UI** e monte prancha(s) com `python3 scripts/montar_prancha_ui.py` (teto rígido **`6` quadros/PNG**, sendo até `5` mobile + `1` faixa desktop `--hero-bottom`). Valide aderência à paleta, contraste WCAG (`>= 4.5:1` texto, `>= 3:1` UI/ícones) via `getComputedStyle`, centralização óptica, folga sobre barra fixa, `0 pageerrors` e `0 overflow` (`scrollWidth <= innerWidth`).
   - **Gate 6 (`PASS`/`CORRIGIR`):** `0 pageerrors`, `0 overflow`, contraste aprovado e telas completas consistentes em escuro e claro.

## 2. Comandos Rápidos

```bash
python3 scripts/varrer_padroes_ui.py ./src --json
python3 scripts/gerar_catalogo_componentes.py ./src --out-dir ./tmp-cat --css ./dist/assets/index.css --global-regex "\\bapp-btn\\b"
python3 scripts/montar_prancha_ui.py --cols 3 --max-per-page 6 --title "Telas Completas" --hero-bottom "Desktop=cap/desk.png" --out validacao.png "Mobile Escuro=cap/m1.png" "Mobile Claro=cap/m2.png"
```

## 3. Mapa de Carregamento Progressivo

| Arquivo | Quando abrir |
| :--- | :--- |
| `references/grupos-globais-de-design.md` | Consultar as **4 Fundações** (paleta semântica única, tipografia, ícones, geometria), os **8 Grupos** e critérios binários de aprovação. |
| `references/padroes-de-varredura-e-correcao.md` | Consultar tabela de limites legíveis, protocolo de paleta + contraste WCAG, 3 análises visuais e travas de correção global. |
| `scripts/varrer_padroes_ui.py` | Varredura estática determinística de padrões e deriva de cores (`--json`, `--strict`, `--strict-tailwind`). |
| `scripts/gerar_catalogo_componentes.py` | Gerar catálogo HTML paginado (`<= 60` itens/prancha) com CSS compilado real, parser JSX balanceado e aviso de calibração `--global-regex`. |
| `scripts/montar_prancha_ui.py` | Montar prancha(s) PNG de telas completas (`<= 6` quadros/PNG) com paginação automática e faixa desktop `--hero-bottom`. |

## 4. Regras Invioláveis

- **Sempre no limite legível:** nunca comprima mais de `60` componentes (teto rígido `80`) nem mais de `6` quadros em um único PNG; deixe a paginação automática dividir em partes.
- **Paleta única semântica:** toda cor vem de tokens semânticos (escuro e claro); proibido hex/rgb/hsl/oklch solto ou tons concorrentes em componentes.
- **Nunca remendar tela por tela:** toda correção recorrente nasce no molde global do grupo e se propaga por substituição.
- **Troca de tema pela UI real:** nunca simule modo escuro/claro apenas mexendo em `localStorage`.
- **Preservação funcional:** padronização visual não altera regras de negócio, handlers, rotas nem textos funcionais.
- **Honestidade de ambiente:** se navegador headless, Pillow ou build local não estiverem disponíveis, declare a limitação e entregue a varredura estática + plano de captura.
- **Zero nomes de terceiros:** não insira nomes de marcas, pessoas ou produtos específicos nos moldes, rótulos ou relatórios.

## 5. Fronteiras com Outras Skills

- Criar site, web app ou landing page nova do zero: `sites-e-apps`.
- Design gráfico estático, criação de paleta do zero, tipografia ou brandbook: `design-grafico`.
- Backend, APIs, banco de dados e autenticação: `backend-apis`.
## 6. Autonomia, Revalidação e Bloco Final Obrigatório

- **Execução one-shot sem pausas:** conclua o fluxo completo (Etapas 1 a 6, ou Etapas 1 a 3 no atalho de auditoria/catálogo) sem parar para pedir confirmação no meio do processo.
- **Ciclo de autocura:** em qualquer falha visual ou estática, aplique `Execução -> Análise visual/estática -> Correção cirúrgica no molde global -> Revalidação até atingir PASS` respeitando o teto de 3 rodadas por etapa (`REVISAR` / `TETO_ATINGIDO` se não fechar).
- **Bloco final obrigatório de dúvidas e premissas:** sempre ao final da resposta, entregue um bloco curto e objetivo listando:
  - **Premissas assumidas:** tokens semânticos adotados, mapeamentos de variantes ambíguas ou exceções preservadas.
  - **Telas ou estados não alcançados:** telas sem rota direta, modais condicionais ou limitações de ambiente (ex.: ausência de headless/Pillow/build).
  - **Dúvidas em aberto para decisão do usuário:** até 3 perguntas diretas e acionáveis caso algum ponto precise de validação humana após a entrega (ou `Nenhuma pendência aberta` quando tudo fechar em `PASS` sem ambiguidade).
