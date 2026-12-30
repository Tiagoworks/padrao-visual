#!/usr/bin/env python3
"""Varredura estática determinística de padrões visuais e deriva de cores em UI."""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

EXTS = {".tsx", ".jsx", ".ts", ".js", ".html", ".css", ".vue", ".svelte"}
SKIP_DIRS = {"node_modules", "dist", "build", ".git", "__pycache__", ".next"}
TOKEN_FILE_HINTS = ("token", "theme", "variable", "palette", "tailwind.config")

RE_ROUNDED_NONE = re.compile(r"\brounded-none\b")
RE_DRY_BORDER = re.compile(r"\bborder-[bt]\b(?!-(?:0|transparent|none))")
RE_SMALL_FONT = re.compile(r"(?:text-\[(?:[0-9]|1[01])(?:\.\d+)?px\]|font-size\s*:\s*(?:[0-9]|1[01])(?:\.\d+)?px\b)")
RE_BUTTON_AFFORDANCE = re.compile(r"(?:bg-|border(?!-0\b)|ring-|rounded-full|pill|variant=|\bbtn\b|\bbtn-)")
RE_H2_TAG = re.compile(r"<h2\b", re.IGNORECASE)
RE_CSS_VAR_DEF = re.compile(r"^\s*--[\w-]+\s*:")
RE_ANCHOR_OR_URL_HEX = re.compile(
    r"""(?:href|xlink:href|id)\s*=\s*["']#[0-9a-fA-F]{3,8}["']|url\(\s*["']?#[0-9a-fA-F]{3,8}["']?\s*\)""",
    re.IGNORECASE,
)
RE_HEX_COLOR = re.compile(r"(?<![\w-])#(?:[0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})\b")
RE_COLOR_FUNC_START = re.compile(r"\b(?:rgba?|hsla?|oklch|oklab|lch|lab|color-mix|color)\s*\(", re.IGNORECASE)
RE_LITERAL_COLOR_FUNC = re.compile(r"\b(?:rgba?|hsla?|oklch|oklab|lch|lab)\s*\(", re.IGNORECASE)
RE_TW_COLOR_CLASS = re.compile(
    r"\b(?:bg|text|border|ring|fill|stroke|from|via|to)-(?:"
    r"(?:slate|gray|zinc|neutral|stone|red|orange|amber|yellow|lime|green|emerald|"
    r"teal|cyan|sky|blue|indigo|violet|purple|fuchsia|pink|rose)-\d{2,3}(?:/\d{1,3})?|"
    r"(?:white|black)(?:/\d{1,3})?|"
    r"\[(?:#[0-9a-fA-F]{3,8}|(?:rgba?|hsla?|oklch|oklab|lch|lab|color-mix|color)\([^]]+\))\])"
)


def iter_files(root: Path):
    for p in sorted(root.rglob("*")):
        if p.is_file() and p.suffix.lower() in EXTS and not any(part in SKIP_DIRS for part in p.parts):
            yield p


def is_token_file(path: Path) -> bool:
    name = path.name.lower()
    return any(hint in name for hint in TOKEN_FILE_HINTS)


def _strip_comments_preserve_lines(text: str) -> str:
    """Remove /* ... */ e // ... respeitando strings/escapes e resetando aspas simples/duplas em quebra de linha."""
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
            # Evita travar em apóstrofo dentro de texto JSX (ex.: Don't)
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
            if end == -1:
                out.append("\n" * text[i:].count("\n"))
                break
            out.append("\n" * text[i : end + 2].count("\n"))
            i = end + 2
            continue
        if ch == "/" and i + 1 < n and text[i + 1] == "/" and (i == 0 or text[i - 1] != "\\"):
            nl = text.find("\n", i + 2)
            if nl == -1:
                break
            i = nl
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _read_balanced_tag(text: str, start: int) -> tuple[str, int] | None:
    """Lê <button ...> respeitando aspas e chaves JSX {}."""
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


def _extract_color_funcs(line: str) -> list[tuple[int, int, str]]:
    found: list[tuple[int, int, str]] = []
    pos = 0
    while True:
        m = RE_COLOR_FUNC_START.search(line, pos)
        if not m:
            break
        start, i, depth = m.start(), m.end(), 1
        while i < len(line) and depth > 0:
            if line[i] == "(":
                depth += 1
            elif line[i] == ")":
                depth -= 1
            i += 1
        if depth == 0:
            found.append((start, i, line[start:i]))
            pos = i
        else:
            pos = m.end()
    return found


def _is_token_only_color_mix(expr: str) -> bool:
    low = expr.lower()
    return low.startswith("color-mix(") and "var(--" in low and not RE_HEX_COLOR.search(expr) and not RE_LITERAL_COLOR_FUNC.search(expr)


def _overlaps(span: tuple[int, int], spans: list[tuple[int, int]]) -> bool:
    s0, e0 = span
    return any(s0 < e1 and s1 < e0 for s1, e1 in spans)


def scan_file(path: Path, root: Path, color_counter: Counter[str], strict_tailwind: bool = False) -> list[dict]:
    try:
        raw_text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    rel = str(path.relative_to(root)) if path.is_relative_to(root) else str(path)
    findings: list[dict] = []
    clean_text = _strip_comments_preserve_lines(raw_text)
    lines = clean_text.splitlines()
    raw_lines = raw_text.splitlines()
    token_file = is_token_file(path)
    in_css_var_def = False

    for idx, line in enumerate(lines, start=1):
        raw_snippet = raw_lines[idx - 1].strip()[:120] if idx - 1 < len(raw_lines) else line.strip()[:120]
        if RE_ROUNDED_NONE.search(line):
            findings.append({"file": rel, "line": idx, "rule": "rounded-none", "snippet": raw_snippet})
        if RE_DRY_BORDER.search(line):
            findings.append({"file": rel, "line": idx, "rule": "border-seco-bt", "snippet": raw_snippet})
        if RE_SMALL_FONT.search(line):
            findings.append({"file": rel, "line": idx, "rule": "fonte-menor-12px", "snippet": raw_snippet})

        tw_spans: list[tuple[int, int]] = []
        tw_matches: list[str] = []
        for m in RE_TW_COLOR_CLASS.finditer(line):
            tw_spans.append((m.start(), m.end()))
            tw_matches.append(m.group(0))
            color_counter[m.group(0)] += 1

        is_var_line = in_css_var_def or bool(RE_CSS_VAR_DEF.search(line))
        if is_var_line:
            in_css_var_def = ";" not in line and "}" not in line

        if not token_file and not is_var_line:
            sanitized = RE_ANCHOR_OR_URL_HEX.sub(lambda m: " " * len(m.group(0)), line)
            hard_found: list[str] = []
            func_spans: list[tuple[int, int]] = []
            for s, e, val in _extract_color_funcs(sanitized):
                if _is_token_only_color_mix(val):
                    func_spans.append((s, e))
                    continue
                if not _overlaps((s, e), tw_spans):
                    func_spans.append((s, e))
                    hard_found.append(val.lower())
                    color_counter[val.lower()] += 1
            for m in RE_HEX_COLOR.finditer(sanitized):
                span = (m.start(), m.end())
                if not _overlaps(span, tw_spans) and not _overlaps(span, func_spans):
                    hard_found.append(m.group(0).lower())
                    color_counter[m.group(0).lower()] += 1
            has_hard_tw = any("[" in tw or tw.endswith(("white", "black")) or "-white/" in tw or "-black/" in tw for tw in tw_matches)
            if hard_found or has_hard_tw or (strict_tailwind and tw_matches):
                findings.append({"file": rel, "line": idx, "rule": "cor-hardcoded-fora-da-paleta", "snippet": raw_snippet})

    lower_clean = clean_text.lower()
    pos = 0
    while True:
        idx = lower_clean.find("<button", pos)
        if idx == -1:
            break
        nxt = clean_text[idx + 7 : idx + 8]
        if nxt and (nxt.isalnum() or nxt in ("_", "-")):
            pos = idx + 7
            continue
        res = _read_balanced_tag(clean_text, idx)
        if not res:
            break
        tag, next_pos = res
        if not RE_BUTTON_AFFORDANCE.search(tag):
            line_no = clean_text.count("\n", 0, idx) + 1
            findings.append({"file": rel, "line": line_no, "rule": "button-sem-affordance", "snippet": " ".join(tag.split())[:120]})
        pos = next_pos

    h2_count = len(RE_H2_TAG.findall(clean_text))
    if h2_count >= 2:
        findings.append({"file": rel, "line": 1, "rule": "h2-multiplo-no-arquivo", "snippet": f"{h2_count} tags <h2> encontradas (conferir duplicacao no mobile)"})

    return findings


def main() -> int:
    parser = argparse.ArgumentParser(description="Varredura estática de padrões visuais e cores em apps web.")
    parser.add_argument("target", help="Diretório do código-fonte (ex.: ./src)")
    parser.add_argument("--json", action="store_true", help="Saída estruturada em JSON")
    parser.add_argument("--strict", action="store_true", help="Retorna exit code 1 se houver qualquer achado")
    parser.add_argument("--strict-tailwind", action="store_true", help="Também acusa classes Tailwind de cor nomeadas (ex.: bg-blue-600) fora de tokens")
    args = parser.parse_args()

    root = Path(args.target).resolve()
    if not root.exists():
        print(f"Erro: caminho não encontrado: {root}", file=sys.stderr)
        return 2

    files = [root] if root.is_file() else list(iter_files(root))
    all_findings: list[dict] = []
    color_counter: Counter[str] = Counter()
    for f in files:
        all_findings.extend(scan_file(f, root if root.is_dir() else root.parent, color_counter, strict_tailwind=args.strict_tailwind))

    summary: dict[str, int] = {}
    for item in all_findings:
        summary[item["rule"]] = summary.get(item["rule"], 0) + 1
    top_colors = [{"color": c, "count": n} for c, n in color_counter.most_common(50)]

    if args.json:
        print(json.dumps({"target": str(root), "total": len(all_findings), "by_rule": summary, "unique_colors_found": len(color_counter), "color_inventory_top": top_colors, "findings": all_findings}, ensure_ascii=False, indent=2))
    else:
        print(f"Arquivos varridos: {len(files)} | Achados: {len(all_findings)} | Cores unicas detectadas: {len(color_counter)}")
        for rule, count in sorted(summary.items()):
            print(f"  - {rule}: {count}")
        if top_colors:
            print("Top cores encontradas (conferir aderencia a paleta):")
            for entry in top_colors[:15]:
                print(f"  * {entry['color']}: {entry['count']}x")
        for item in all_findings[:40]:
            print(f"  [{item['rule']}] {item['file']}:{item['line']} -> {item['snippet']}")
        if len(all_findings) > 40:
            print(f"  ... ({len(all_findings) - 40} achados adicionais; use --json para ver todos)")

    return 1 if (args.strict and all_findings) else 0


if __name__ == "__main__":
    raise SystemExit(main())
