#!/usr/bin/env python3
"""
art_finalize.py — из нарисованного арта сделать файл для сайта.

Что делает: обрезает поле вокруг предмета, по желанию вырезает бумагу
в прозрачность (чтобы предмет стоял на кремовом фоне страницы), уменьшает
до нужной высоты и кладёт в `images/<раздел>/<alias>.png|webp`.

  python3 tools/art_finalize.py out/art/stimpak/gen/stimpak-v1.png \
      --alias stimpak --section chems --transparent --webp

Прозрачность: бумага у «карандашных» генераций не белая и неровная (виньетка,
фактура листа), поэтому сравниваем не с абсолютным белым, а с локальной
моделью бумаги (размытая и раздутая копия кадра). Светлые места внутри
предмета — циферблат, блики стекла — тоже становятся полупрозрачными:
для карандашного рисунка это правильно, сквозь них видно бумагу страницы.
"""
import argparse
from pathlib import Path

from PIL import Image, ImageChops, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
PAD = 0.07          # поля вокруг предмета — 6% от большей стороны
OBJ_MIN = 200       # темнее этого — точно предмет (светлее: пыль, царапины, зерно)
ALPHA_FADE = 30     # на сколько единиц ниже уровня бумаги начинается непрозрачность


def flatten(im):
    if im.mode in ('RGBA', 'LA', 'P'):
        im = im.convert('RGBA')
        bg = Image.new('RGBA', im.size, (255, 255, 255, 255))
        im = Image.alpha_composite(bg, im)
    return im.convert('RGB')


def darkest(im):
    """Картинка «минимум из каналов»: и цветные, и серые штрихи видно одинаково."""
    r, g, b = im.split()
    return ImageChops.darker(ImageChops.darker(r, g), b)


def paper_level(im):
    """Медиана яркости по рамке кадра — уровень бумаги."""
    lum = darkest(im)
    w, h = lum.size
    edge = max(4, min(w, h) // 40)
    strips = [lum.crop((0, 0, w, edge)), lum.crop((0, h - edge, w, h)),
              lum.crop((0, 0, edge, h)), lum.crop((w - edge, 0, w, h))]
    hist = [0] * 256
    for s in strips:
        for i, v in enumerate(s.histogram()):
            hist[i] += v
    total = sum(hist)
    seen = 0
    for v, n in enumerate(hist):
        seen += n
        if seen >= total / 2:
            return v
    return 255


def content_box(im, obj_min=None):
    """bbox самого предмета; None — если картинка пустая."""
    lim = OBJ_MIN if obj_min is None else obj_min
    mask = darkest(im).point(lambda p: 255 if p < lim else 0)
    return mask.getbbox()


def paper_model(lum):
    """Модель бумаги: сильно уменьшить, раздуть (MaxFilter) и растянуть обратно.

    Так уходит неравномерность листа — виньетка, тени у краёв, фактура, —
    и «бумагой» считается то, что светлее локального фона, а не абсолютный
    белый. Иначе на странице остаётся серый прямоугольник от виньетки.
    """
    w, h = lum.size
    sw, sh = max(8, w // 32), max(8, h // 32)
    small = lum.resize((sw, sh), Image.BOX).filter(ImageFilter.MaxFilter(9))
    return small.resize((w, h), Image.BILINEAR)


def cut_paper(im):
    """Бумага → альфа. Возвращает RGBA."""
    lum = darkest(im)
    bg = paper_model(lum)
    diff = ImageChops.subtract(bg, lum)          # на сколько темнее локальной бумаги
    t1, t2 = 10, 40                              # 10 — ещё бумага, 40 — уже штрих
    lut = []
    for v in range(256):
        if v <= t1:
            lut.append(0)
        elif v >= t2:
            lut.append(255)
        else:
            lut.append(int(255 * (v - t1) / (t2 - t1)))
    out = im.convert('RGBA')
    out.putalpha(diff.point(lut))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src')
    ap.add_argument('--alias', required=True, help='имя файла на сайте, без расширения')
    ap.add_argument('--section', default='drinks', help='папка images/<section>/ (drinks)')
    ap.add_argument('--height', type=int, default=1200)
    ap.add_argument('--transparent', action='store_true',
                    help='вырезать бумагу в прозрачность (кремовый фон страницы)')
    ap.add_argument('--webp', action='store_true',
                    help='сохранить в WebP (в 3–4 раза легче PNG)')
    ap.add_argument('--obj-min', type=int, default=OBJ_MIN,
                    help='яркость, ниже которой пиксель считается предметом (200); '
                         'для генераций с пятнами на бумаге снизить до 170')
    ap.add_argument('--local', action='store_true',
                    help='положить исходник ещё и в art-local/<alias>.(webp|png) — оттуда '
                         'скрипты раскладывают версии на сайт (в git)')
    ap.add_argument('--keep-margin', action='store_true',
                    help='не обрезать поле (если предмет уже по центру с нужными полями)')
    args = ap.parse_args()

    src = Path(args.src)
    im = flatten(Image.open(src))

    if not args.keep_margin:
        box = content_box(im, args.obj_min)
        if not box:
            raise SystemExit('на картинке нет ничего, кроме фона: %s' % src)
        w, h = box[2] - box[0], box[3] - box[1]
        pad = int(max(w, h) * PAD)
        box = (max(0, box[0] - pad), max(0, box[1] - pad),
               min(im.width, box[2] + pad), min(im.height, box[3] + pad))
        im = im.crop(box)

    if im.height > args.height:
        im = im.resize((round(im.width * args.height / im.height), args.height),
                       Image.LANCZOS)

    if args.transparent:
        im = cut_paper(im)

    out_dir = ROOT / 'images' / args.section
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / (args.alias + ('.webp' if args.webp else '.png'))
    if args.webp:
        im.save(out, 'WEBP', quality=88, method=6)
    else:
        im.save(out, 'PNG', optimize=True)
    if args.local:
        local_dir = ROOT / 'art-local'
        local_dir.mkdir(parents=True, exist_ok=True)
        # в git кладём WebP, если он есть: PNG с полупрозрачной бумагой весит
        # в 10 раз больше, а на сайте всё равно пережимается
        local = local_dir / (args.alias + ('.webp' if args.webp else '.png'))
        if args.webp:
            im.save(local, 'WEBP', quality=92, method=6)
        else:
            im.save(local, 'PNG', optimize=True)
        print('  источник для сайта: %s (%.0f КБ)' % (local.relative_to(ROOT),
                                                    local.stat().st_size / 1024))
    kb = out.stat().st_size / 1024
    print('%s → %s  %dx%d, %.0f КБ%s' % (src.name, out.relative_to(ROOT), im.width, im.height,
                                        kb, ', бумага вырезана' if args.transparent else ''))
    print('дальше: прописать image=%s в overrides/ и пересобрать страницы' % out.name)


if __name__ == '__main__':
    main()
