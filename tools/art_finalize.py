#!/usr/bin/env python3
"""
art_finalize.py — из нарисованного арта сделать файл для сайта.

Что делает: сплющивает прозрачность на белое, обрезает пустое поле вокруг
предмета (допуск 12/255, чтобы не поймать шум бумаги), добавляет поля 4%,
уменьшает до высоты 1200 px и кладёт в images/drinks/<alias>.png —
оттуда файл забирает `build_drinks.py --upload-images`.

  python3 tools/art_finalize.py out/art/nyuka-kola/gen/nyuka-kola-pencil.png \
      --alias nyuka-kola [--section drinks] [--height 1200] [--transparent]
"""
import argparse
from pathlib import Path

from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parent.parent
PAD = 0.06          # поля вокруг предмета — 6% от большей стороны
THRESH = 12         # насколько пиксель должен отличаться от белого


def flatten(im):
    if im.mode in ('RGBA', 'LA', 'P'):
        im = im.convert('RGBA')
        bg = Image.new('RGBA', im.size, (255, 255, 255, 255))
        im = Image.alpha_composite(bg, im)
    return im.convert('RGB')


WHITE_MIN = 246     # пиксель светлее этого по всем каналам — считаем бумагой
OBJ_MIN = 200       # темнее этого — точно предмет (светлее: пыль, царапины, зерно)


def make_transparent(im):
    """Белый фон → альфа-канал, чтобы предмет стоял на кремовой бумаге сайта.

    Бумага у генерации не чисто белая (242…255 с зерном), поэтому сначала
    всё светлее WHITE_MIN выравниваем в чистый белый, и только потом
    вырезаем по порогу: иначе зерно даёт серую дымку поверх кремового фона.
    """
    im = im.convert('RGB')
    px = im.load()
    out = Image.new('RGBA', im.size, (0, 0, 0, 0))
    dst = out.load()
    for y in range(im.height):
        for x in range(im.width):
            r, g, b = px[x, y]
            if min(r, g, b) >= WHITE_MIN:
                continue                      # бумага — прозрачно
            dst[x, y] = (r, g, b, 255)
    return out


def content_box(im):
    """bbox самого предмета; None — если картинка пустая.

    Считаем только плотные пиксели (темнее OBJ_MIN): редкие царапины и зерно
    бумаги по краям кадра не должны растягивать рамку — иначе предмет
    выглядит мелким на странице.
    """
    r, g, b = im.split()
    dark = ImageChops.darker(ImageChops.darker(r, g), b)
    mask = dark.point(lambda p: 255 if p < OBJ_MIN else 0)
    return mask.getbbox()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src')
    ap.add_argument('--alias', required=True, help='имя файла на сайте, без расширения')
    ap.add_argument('--section', default='drinks', help='папка images/<section>/ (drinks)')
    ap.add_argument('--height', type=int, default=1200)
    ap.add_argument('--transparent', action='store_true',
                    help='сделать белый фон прозрачным (для страниц на кремовой бумаге)')
    ap.add_argument('--webp', action='store_true',
                    help='сохранить в WebP (в 3–4 раза легче PNG)')
    ap.add_argument('--keep-margin', action='store_true',
                    help='не обрезать поле (если предмет уже по центру с нужными полями)')
    args = ap.parse_args()

    src = Path(args.src)
    im = flatten(Image.open(src))

    if not args.keep_margin:
        box = content_box(im)
        if not box:
            raise SystemExit('на картинке нет ничего, кроме белого фона: %s' % src)
        w, h = box[2] - box[0], box[3] - box[1]
        pad = int(max(w, h) * PAD)
        box = (max(0, box[0] - pad), max(0, box[1] - pad),
               min(im.width, box[2] + pad), min(im.height, box[3] + pad))
        im = im.crop(box)

    if im.height > args.height:
        im = im.resize((round(im.width * args.height / im.height), args.height),
                       Image.LANCZOS)

    out_dir = ROOT / 'images' / args.section
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / (args.alias + ('.webp' if args.webp else '.png'))
    if args.transparent:
        im = make_transparent(im)
    if args.webp:
        im.save(out, 'WEBP', quality=88, method=6)
    else:
        im.save(out, 'PNG', optimize=True)
    kb = out.stat().st_size / 1024
    print('%s → %s  %dx%d, %.0f КБ%s' % (src.name, out.relative_to(ROOT), im.width, im.height,
                                        kb, ', фон прозрачный' if args.transparent else ''))
    print('дальше: python3 tools/build_drinks.py --only %s' % args.alias)


if __name__ == '__main__':
    main()
