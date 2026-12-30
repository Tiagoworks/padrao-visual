#!/usr/bin/env python3
"""Extrai <button> com parser JSX balanceado e gera catálogo HTML paginado no limite legível (<= 60/página)."""

from __future__ import annotations

import argparse
import html
import json
import math
import os
import re
import sys
from collections import Counter
from pathlib import Path

EXTS = {".tsx", ".jsx", ".html", ".vue", ".svelte"}
SKIP_DIRS = {"node_modules", "dist", "build", ".git", "__pycache__", ".next"}

RE_DESTRUCTIVE = re.compile(r"\b(excluir|remover|deletar|apagar|desconectar|bloquear|encerrar|danger|destructive|error|red-|rose-)\b", re.I)
RE_PRIMARY = re.compile(r"\b(salvar|criar|enviar|confirmar|entrar|continuar|aplicar|publicar|instalar|primary|btn-primary|bg-blue-|bg-indigo-|bg-emerald-)\b", re.I)
RE_STR_ASSIGN_BEFORE = re.compile(r"""(?:=|:|\()\s*["'`][^"'`]*$""")


def _strip_comments_preserve_lines(text: str) -> str:
    """Remove /* ... */ e // ... respeitando strings, apóstrofos JSX e regex escapada."""
    out: list[str] = []
    i, n = 0, len(text)
    quote: str | None = None
    while i < n:
        ch = text[i]
        if quote:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if ch == quote or (ch == "\n" and quote in ("'", '"')):
                quote = None
            i += 1
            continue
        if ch in ("'", '"', "`"):
            if ch == "'" and i > 0 and i + 1 < n and text[i - 1].isalpha() and text[i + 1].isalpha():
                out.append(ch)
                i += 1
                continue
            quote = ch
            out.append(ch)
            i += 1
            continue
        if ch == "/" and i + 1 < n and text[i + 1] == "*":
            end = text.find("*/", i + 2)
            out.append("\n" * (text[i:] if end == -1 else text[i : end + 2]).count("\n"))
            i = n if end == -1 else end + 2
            continue
        if ch == "/" and i + 1 < n and text[i + 1] == "/" and (i == 0 or text[i - 1] != "\\"):
            nl = text.find("\n", i + 2)
            i = n if nl == -1 else nl
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _read_balanced_tag(text: str, start: int) -> tuple[str, int] | None:
    i, n, depth = start, len(text), 0
    quote: str | None = None
    while i < n:
        ch = text[i]
        if quote:
            if ch == "\\" and i + 1 < n:
                i += 2
                continue
            if ch == quote:
                quote = None
        else:
            if ch in ("'", '"', "`"):
                quote = ch
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth = max(0, depth - 1)
            elif ch == ">" and depth == 0:
                return text[start : i + 1], i + 1
        i += 1
    return None


def _read_balanced_braces(text: str, start: int) -> tuple[str, int] | None:
    """Lê {...} a partir de '{' e retorna (conteúdo, índice após '}'), ou None se desbalanceado."""
    if start >= len(text) or text[start] != "{":
        return None
    i, depth = start + 1, 1
    quote: str | None = None
    while i < len(text) and depth > 0:
        ch = text[i]
        if quote:
            if ch == "\\" and i + 1 < len(text):
                i += 2
                continue
            if ch == quote:
                quote = None
        else:
            if ch in ("'", '"', "`"):
                quote = ch
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return text[start + 1 : i], i + 1
        i += 1
    return None


def _extract_template_literals(expr: str) -> list[str]:
    """Extrai partes estáticas e literais de string em expressões JSX/template sem vazar código."""
    tokens: list[str] = []
    i, n = 0, len(expr)
    while i < n:
        ch = expr[i]
        if ch in ("'", '"'):
            j, buf = i + 1, []
            while j < n and expr[j] != ch:
                if expr[j] == "\\" and j + 1 < n:
                    buf.append(expr[j + 1])
                    j += 2
                else:
                    buf.append(expr[j])
                    j += 1
            if j < n:
                val = "".join(buf).strip()
                if val:
                    tokens.append(val)
            i = j + 1
        elif ch == "`":
            j, buf = i + 1, []
            while j < n and expr[j] != "`":
                if expr[j] == "\\" and j + 1 < n:
                    buf.append(expr[j + 1])
                    j += 2
                elif expr[j] == "$" and j + 1 < n and expr[j + 1] == "{":
                    part = "".join(buf).strip()
                    if part:
                        tokens.append(part)
                    buf = []
                    sub_res = _read_balanced_braces(expr, j + 1)
                    if sub_res is None:
                        j = expr.find("`", j + 2)
                        j = n if j == -1 else j
                        break
                    sub, next_j = sub_res
                    tokens.extend(_extract_template_literals(sub))
                    j = next_j
                else:
                    buf.append(expr[j])
                    j += 1
            part = "".join(buf).strip()
            if part:
                tokens.append(part)
            i = j + 1
        else:
            i += 1
    return tokens


def _extract_attr(tag: str, attr: str, first_only: bool = False) -> tuple[str, bool]:
    """Extrai atributo estático ou dinâmico sem confundir prefixos data-*."""
    for quote_pat in (rf'(?<![\w-]){attr}\s*=\s*"([^"]*)"', rf"(?<![\w-]){attr}\s*=\s*'([^']*)'"):
        m = re.search(quote_pat, tag)
        if m:
            return m.group(1).strip(), False
    m = re.search(rf"(?<![\w-]){attr}\s*=\s*\{{", tag)
    if m:
        res = _read_balanced_braces(tag, m.end() - 1)
        if not res:
            return "", True
        tokens = _extract_template_literals(res[0])
        if not tokens:
            return "", True
        return (tokens[0] if first_only else " ".join(tokens)).strip(), True
    return "", False


def _clean_label(raw_inner: str, aria_label: str) -> str:
    if aria_label:
        return aria_label[:42]
    no_tags = re.sub(r"<[^>]+>", " ", raw_inner)
    literals = re.findall(r"""['"]([^'"]{2,40})['"]""", no_tags)
    plain = " ".join(re.sub(r"\{[^{}]*\}", " ", no_tags).split())
    if plain and not any(tok in plain for tok in ("=>", "className=", "setShow", "&&", "||", "}}")):
        return plain[:42]
    return literals[0][:42] if literals else "Botão"


def _classify_button(label: str, cls: str) -> str:
    hay = f"{label} {cls}"
    if RE_DESTRUCTIVE.search(hay):
        return "destrutivos"
    return "primarios" if RE_PRIMARY.search(hay) else "secundarios"


def extract_buttons(root: Path, global_pattern: re.Pattern[str]) -> list[dict]:
    items: list[dict] = []
    for p in sorted(root.rglob("*")):
        if not p.is_file() or p.suffix.lower() not in EXTS or any(d in SKIP_DIRS for d in p.parts):
            continue
        try:
            text = _strip_comments_preserve_lines(p.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            continue
        rel = str(p.relative_to(root)) if p.is_relative_to(root) else p.name
        lower_text = text.lower()
        pos = 0
        while True:
            idx = lower_text.find("<button", pos)
            if idx == -1:
                break
            nxt = text[idx + 7 : idx + 8]
            if nxt and (nxt.isalnum() or nxt in ("_", "-")):
                pos = idx + 7
                continue
            before_on_line = text[text.rfind("\n", 0, idx) + 1 : idx]
            if RE_STR_ASSIGN_BEFORE.search(before_on_line):
                pos = idx + 7
                continue
            res = _read_balanced_tag(text, idx)
            if not res:
                break
            open_tag, body_start = res
            if open_tag.rstrip().endswith("/>"):
                inner, next_pos = "", body_start
            else:
                close_idx = lower_text.find("</button>", body_start)
                next_open = lower_text.find("<button", body_start)
                if close_idx != -1 and (next_open == -1 or close_idx < next_open) and (close_idx - body_start) < 1200:
                    inner, next_pos = text[body_start:close_idx], close_idx + 9
                else:
                    inner, next_pos = "", body_start
            cls, is_dyn = _extract_attr(open_tag, "className")
            if not cls:
                cls, is_dyn = _extract_attr(open_tag, "class")
            aria, _ = _extract_attr(open_tag, "aria-label", first_only=True)
            label = _clean_label(inner, aria)
            items.append({
                "file": f"{rel}:{text.count(chr(10), 0, idx) + 1}",
                "label": label,
                "className": cls,
                "dynamic": is_dyn,
                "is_global": bool(global_pattern.search(cls)),
                "category": _classify_button(label, cls),
            })
            pos = next_pos
    return items


def _resolve_css_href(css_arg: str | None, out_dir: Path) -> str | None:
    if not css_arg or css_arg.startswith(("http://", "https://", "file://")):
        return css_arg
    css_path = Path(css_arg).resolve()
    if not css_path.exists():
        return css_arg
    try:
        return Path(os.path.relpath(css_path, out_dir)).as_posix()
    except ValueError:
        return css_path.as_uri()


def render_page_html(
    category: str,
    page_items: list[dict],
    page_num: int,
    total_pages: int,
    total_cat: int,
    total_global: int,
    start_index: int,
    css_href: str | None,
) -> str:
    css_link = f'<link rel="stylesheet" href="{html.escape(css_href)}">' if css_href else ""
    cards = []
    for offset, item in enumerate(page_items):
        num = start_index + offset + 1
        border = "#15803d" if item["is_global"] else "#334155"
        dyn = '<span class="badge-dyn">DYN</span>' if item.get("dynamic") else ""
        badge = '<span class="badge-global">GLOBAL</span>' if item["is_global"] else f'<span class="badge-num">#{num}</span>'
        cls_attr = html.escape(item["className"] or "fallback-btn")
        cards.append(
            f'<div class="cell" style="border-color:{border}">'
            f'<div class="preview"><button type="button" class="{cls_attr}">{html.escape(item["label"])}</button></div>'
            f'<div class="meta"><span class="loc">{html.escape(item["file"][-38:])}</span><span>{dyn}{badge}</span></div></div>'
        )
    return (
        f'<!doctype html>\n<html lang="pt-BR"><head><meta charset="utf-8">'
        f"<title>{html.escape(category)} ({page_num}/{total_pages})</title>{css_link}"
        "<style>body{margin:0;padding:20px;background:#0e1116;color:#f1f5f9;font-family:system-ui,sans-serif;width:1560px}"
        ".hdr{display:flex;justify-content:space-between;align-items:center;margin-bottom:14px}"
        ".hdr h1{margin:0;font-size:18px;font-weight:700}.pills{display:flex;gap:8px;font-size:12px}"
        ".pill{padding:4px 10px;border-radius:999px;background:#1e293b;color:#93c5fd}.pill.ok{background:#052e16;color:#4ade80}"
        ".grid{display:grid;grid-template-columns:repeat(5,1fr);gap:10px}"
        ".cell{background:#151a23;border:1px solid #334155;border-radius:12px;padding:12px 10px 8px;display:flex;flex-direction:column;justify-content:space-between;min-height:92px}"
        ".preview{display:flex;align-items:center;justify-content:center;min-height:48px}"
        ".fallback-btn{padding:8px 14px;border-radius:10px;border:1px solid #475569;background:#1e293b;color:#f8fafc;font-size:13px}"
        ".meta{display:flex;justify-content:space-between;align-items:center;margin-top:8px;font-size:12px;color:#94a3b8;font-family:monospace}"
        ".badge-global{color:#4ade80;font-weight:700}.badge-num{color:#64748b}.badge-dyn{color:#fbbf24;margin-right:6px;font-weight:700}"
        f"</style></head><body><div class=\"hdr\"><h1>{html.escape(category.title())} · Parte {page_num}/{total_pages} (Total: {total_cat})</h1>"
        f'<div class="pills"><span class="pill">{len(page_items)} nesta prancha</span><span class="pill ok">{total_global} de {total_cat} no padrão global</span></div></div>'
        f'<div class="grid">{"".join(cards)}</div></body></html>'
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Gera catálogo HTML paginado de botões (<= 60 por prancha legível).")
    parser.add_argument("src", help="Diretório do código-fonte (ex.: ./src)")
    parser.add_argument("--out-dir", required=True, help="Diretório de saída dos HTMLs e manifest.json")
    parser.add_argument("--global-regex", default=r"\b(?:ui-btn|app-btn|btn-global)\b", help="Regex que identifica classes do padrão global")
    parser.add_argument("--css", default=None, help="Caminho/URL do CSS compilado real do app")
    parser.add_argument("--max-per-page", type=int, default=60, help="Teto legível por prancha (padrão: 60 = 5x12; máximo permitido: 80)")
    args = parser.parse_args()

    if not (5 <= args.max_per_page <= 80):
        print("Erro: --max-per-page deve ficar entre 5 e 80 para manter leitura nítida.", file=sys.stderr)
        return 2
    root = Path(args.src).resolve()
    if not root.exists():
        print(f"Erro: diretório não encontrado: {root}", file=sys.stderr)
        return 2

    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    css_href = _resolve_css_href(args.css, out_dir)
    try:
        global_rx = re.compile(args.global_regex)
    except re.error as exc:
        print(f"Erro: --global-regex inválida ({exc}).", file=sys.stderr)
        return 2
    items = extract_buttons(root, global_rx)
    total_global_all = sum(1 for it in items if it["is_global"])
    suggested = [c for c, _ in Counter(tok for it in items for tok in it["className"].split() if len(tok) >= 3).most_common(3)]

    by_cat: dict[str, list[dict]] = {}
    for it in items:
        by_cat.setdefault(it["category"], []).append(it)

    manifest = {"total_buttons": len(items), "total_global": total_global_all, "max_per_page": args.max_per_page, "css_href": css_href, "suggested_global_classes": suggested if total_global_all == 0 else [], "pages": []}
    for cat, cat_items in sorted(by_cat.items()):
        cat_items.sort(key=lambda x: (not x["is_global"], x["file"]))
        total_global = sum(1 for x in cat_items if x["is_global"])
        total_pages = max(1, math.ceil(len(cat_items) / args.max_per_page))
        for p_idx in range(total_pages):
            start = p_idx * args.max_per_page
            chunk = cat_items[start : start + args.max_per_page]
            fname = f"catalogo-{cat}-parte-{p_idx + 1}-de-{total_pages}.html"
            (out_dir / fname).write_text(render_page_html(cat, chunk, p_idx + 1, total_pages, len(cat_items), total_global, start, css_href), encoding="utf-8")
            manifest["pages"].append({"category": cat, "page": p_idx + 1, "total_pages": total_pages, "count": len(chunk), "global_count": total_global, "file": fname})

    (out_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Catálogo gerado: {len(items)} botões em {len(manifest['pages'])} prancha(s) legíveis (teto {args.max_per_page}/prancha) -> {out_dir}")
    if items and total_global_all == 0:
        print(f"Aviso: 0 botões casaram com --global-regex. Classes mais frequentes: {', '.join(suggested) or 'nenhuma'}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
