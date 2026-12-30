#!/usr/bin/env python3
"""Monta capturas em prancha(s) PNG legíveis com paginação automática (<= 6 quadros/PNG) e faixa desktop opcional."""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    print("Erro: Pillow (PIL) não instalado. Execute: pip install pillow", file=sys.stderr)
    raise SystemExit(2)


def load_font(size: int) -> ImageFont.ImageFont:
    candidates = (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
        "C:/Windows/Fonts/segoeuib.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
    )
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                pass
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def parse_item(spec: str) -> tuple[str, Path]:
    if "=" in spec:
        label, raw_path = spec.split("=", 1)
        return label.strip(), Path(raw_path.strip())
    p = Path(spec.strip())
    return p.stem, p


def fit_image(img: Image.Image, max_w: int, max_h: int, bg: str = "#1B2230") -> Image.Image:
    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
        rgba = img.convert("RGBA")
        base = Image.new("RGBA", rgba.size, bg)
        copy = Image.alpha_composite(base, rgba).convert("RGB")
    else:
        copy = img.convert("RGB")
    if max_w > 0 and max_h > 0:
        copy.thumbnail((max_w, max_h), Image.Resampling.LANCZOS)
    return copy


def truncate_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, max_px: int) -> str:
    if max_px <= 20 or draw.textlength(text, font=font) <= max_px:
        return text
    ellipsis = "..."
    lo, hi = 0, len(text)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if draw.textlength(text[:mid] + ellipsis, font=font) <= max_px:
            lo = mid
        else:
            hi = mid - 1
    return text[:lo] + ellipsis if lo > 0 else ellipsis


def paginate_items(
    parsed: list[tuple[str, Path]],
    max_per_page: int,
    has_hero: bool,
) -> list[tuple[list[tuple[str, Path]], bool]]:
    """Divide telas respeitando o teto estrito de quadros/PNG (inclusive max_per_page=1 com hero_bottom)."""
    if not has_hero:
        chunks = [parsed[i : i + max_per_page] for i in range(0, len(parsed), max_per_page)]
        return [(c, False) for c in chunks]
    if max_per_page == 1:
        pages: list[tuple[list[tuple[str, Path]], bool]] = [([item], False) for item in parsed]
        pages.append(([], True))
        return pages
    pages = []
    idx = 0
    n = len(parsed)
    while idx < n:
        remaining = n - idx
        if remaining <= max_per_page - 1:
            pages.append((parsed[idx:], True))
            break
        if remaining == max_per_page:
            split_at = max_per_page - 1
            pages.append((parsed[idx : idx + split_at], False))
            idx += split_at
        else:
            pages.append((parsed[idx : idx + max_per_page], False))
            idx += max_per_page
    return pages


def build_grid(
    items: list[tuple[str, Path]],
    cols: int,
    max_w: int,
    max_h: int,
    pad: int,
    bg: str,
    title: str | None = None,
    hero_bottom: tuple[str, Path] | None = None,
) -> Image.Image:
    cell_bg = "#1B2230"
    loaded: list[tuple[str, Image.Image]] = []
    for label, path in items:
        if not path.exists():
            raise FileNotFoundError(f"Imagem não encontrada: {path}")
        with Image.open(path) as im:
            loaded.append((label, fit_image(im, max_w, max_h, bg=cell_bg)))

    label_h = 34
    hdr_h = 46 if title else 0
    if loaded:
        eff_cols = max(1, min(cols, len(loaded)))
        rows = math.ceil(len(loaded) / eff_cols)
        cell_w = max(im.width for _, im in loaded) + pad
        cell_h = max(im.height for _, im in loaded) + label_h + pad
        canvas_w = max(eff_cols * cell_w + pad, 900 if hero_bottom else eff_cols * cell_w + pad)
        grid_h = rows * cell_h + pad
    else:
        eff_cols = 1
        cell_w = 0
        cell_h = 0
        canvas_w = 960
        grid_h = pad

    hero_img: Image.Image | None = None
    hero_h = 0
    if hero_bottom:
        h_label, h_path = hero_bottom
        if not h_path.exists():
            raise FileNotFoundError(f"Imagem desktop não encontrada: {h_path}")
        with Image.open(h_path) as him:
            hero_img = fit_image(him, canvas_w - pad * 4, 620, bg=cell_bg)
        hero_h = hero_img.height + label_h + pad * 2

    canvas_h = hdr_h + grid_h + hero_h
    canvas = Image.new("RGB", (canvas_w, canvas_h), color=bg)
    draw = ImageDraw.Draw(canvas)
    font = load_font(15)
    title_font = load_font(18)

    if title:
        draw.text((pad, 12), truncate_text(draw, title, title_font, canvas_w - pad * 2), fill="#F8FAFC", font=title_font)

    for idx, (label, im) in enumerate(loaded):
        r, c = divmod(idx, eff_cols)
        x0 = pad + c * cell_w
        y0 = hdr_h + pad + r * cell_h
        box_inner_w = cell_w - pad
        draw.rounded_rectangle([x0, y0, x0 + box_inner_w, y0 + cell_h - pad], radius=10, fill=cell_bg, outline="#323C4F", width=1)
        draw.text((x0 + 12, y0 + 8), truncate_text(draw, label, font, box_inner_w - 24), fill="#F1F5F9", font=font)
        ix = x0 + ((box_inner_w - im.width) // 2)
        iy = y0 + label_h + ((cell_h - pad - label_h - im.height) // 2)
        canvas.paste(im, (ix, iy))

    if hero_bottom and hero_img is not None:
        h_label, _ = hero_bottom
        hx0 = pad
        hy0 = hdr_h + grid_h
        box_w = canvas_w - pad * 2
        box_h = hero_img.height + label_h + pad
        draw.rounded_rectangle([hx0, hy0, hx0 + box_w, hy0 + box_h], radius=10, fill=cell_bg, outline="#323C4F", width=1)
        draw.text((hx0 + 12, hy0 + 8), truncate_text(draw, h_label, font, box_w - 24), fill="#F1F5F9", font=font)
        ix = hx0 + ((box_w - hero_img.width) // 2)
        canvas.paste(hero_img, (ix, hy0 + label_h))

    return canvas


def main() -> int:
    parser = argparse.ArgumentParser(description="Monta capturas em grade(s) PNG sempre dentro do limite legível (<= 6 quadros/PNG).")
    parser.add_argument("items", nargs="+", help="Itens no formato 'Rotulo=caminho.png' ou 'caminho.png'")
    parser.add_argument("--cols", type=int, default=3, help="Colunas por prancha (1 a 5; padrão: 3)")
    parser.add_argument("--max-per-page", type=int, default=6, help="Teto legível de quadros por PNG (1 a 6; padrão: 6)")
    parser.add_argument("--max-cell-width", type=int, default=420, help="Largura máxima por captura (px)")
    parser.add_argument("--max-cell-height", type=int, default=720, help="Altura máxima por captura (px)")
    parser.add_argument("--padding", type=int, default=16, help="Espaçamento entre células (px)")
    parser.add_argument("--bg", default="#0E1116", help="Cor de fundo")
    parser.add_argument("--title", default=None, help="Título no topo da prancha")
    parser.add_argument("--hero-bottom", default=None, help="Faixa larga opcional no rodapé ('Rotulo=desktop.png')")
    parser.add_argument("--out", required=True, help="Caminho do PNG final (se paginar, gera sufixo _parte-X-de-N.png)")
    args = parser.parse_args()

    if not (1 <= args.cols <= 5) or not (1 <= args.max_per_page <= 6):
        print("Erro: use --cols entre 1 e 5 e --max-per-page entre 1 e 6 para manter leitura nítida.", file=sys.stderr)
        return 2

    parsed = [parse_item(s) for s in args.items]
    hero = parse_item(args.hero_bottom) if args.hero_bottom else None
    pages = paginate_items(parsed, args.max_per_page, has_hero=bool(hero))
    total_pages = len(pages)
    out_base = Path(args.out).resolve()
    out_base.parent.mkdir(parents=True, exist_ok=True)

    for page_idx, (chunk, include_hero) in enumerate(pages):
        page_title = args.title
        if page_title and total_pages > 1:
            page_title = f"{page_title} · Parte {page_idx + 1}/{total_pages}"
        page_hero = hero if include_hero else None
        try:
            grid = build_grid(chunk, args.cols, args.max_cell_width, args.max_cell_height, args.padding, args.bg, page_title, page_hero)
        except (FileNotFoundError, OSError) as e:
            print(f"Erro: {e}", file=sys.stderr)
            return 1
        out_path = out_base if total_pages == 1 else out_base.with_name(f"{out_base.stem}_parte-{page_idx + 1}-de-{total_pages}{out_base.suffix}")
        grid.save(out_path, format="PNG")
        total_quadros = len(chunk) + (1 if include_hero else 0)
        print(f"Prancha salva: {out_path} ({grid.width}x{grid.height}px, {total_quadros} quadros)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
