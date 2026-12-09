#!/usr/bin/env python3
"""
art_adjust.py — поворот/обрезка артов оружия по списку.

Часть артов лежит «по диагонали» или с большими пустыми полями. Крутить на глаз
руками в редакторе — долго и невоспроизводимо, поэтому углы задаются таблицей
`datacache/art-adjust.json`:

    {
      "schema": "f2d20.art-adjust/v1",
      "arts": {
        "underwater-gun.png": {"rotate": -38, "trim": true},
        "harpoon-gun.png":    {"trim": true}
      }
    }

  rotate — градусы ПРОТИВ часовой стрелки (как `Image.rotate` в PIL).
           Владелец на выверке диктует углы «по часовой»: его «+15°» = здесь −15.
           Формула при правке: rotate_new = rotate_old − (угол владельца).
  trim   — обрезать прозрачные поля по краю (по alpha-маске).

Скрипт-помощник: `--suggest` считает угол главной оси оружия по alpha-маске
(наклон, который надо «выпрямить»), `--sheet` собирает контрольный лист
out/art-sheet.png с номерами, названиями и подсказками, чтобы диктовать углы.

  python3 tools/art_adjust.py --sheet          # контрольный лист для выверки
  python3 tools/art_adjust.py --suggest        # список: файл → предлагаемый угол
  python3 tools/art_adjust.py --apply art.png --rotate -38 --trim
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
ART_DIR = ROOT / 'art-cache'
SPEC = ROOT / 'datacache' / 'art-adjust.json'
SHEET = ROOT / 'out' / 'art-sheet.png'


# ------------------------------------------------------------------ настройки
def load_spec() -> dict:
    if SPEC.is_file():
        data = json.loads(SPEC.read_text(encoding='utf-8'))
        return data.get('arts', {})
    return {}


def save_spec(arts: dict) -> None:
    SPEC.parent.mkdir(parents=True, exist_ok=True)
    SPEC.write_text(json.dumps({'schema': 'f2d20.art-adjust/v1',
                                'comment': 'rotate — градусы против часовой, trim — обрезать прозрачные поля',
                                'arts': dict(sorted(arts.items()))},
                               ensure_ascii=False, indent=1), encoding='utf-8')


# ------------------------------------------------------------------ обработка
def suggest_angle(im: Image.Image) -> float:
    """Угол, на который надо повернуть арт, чтобы ствол встал горизонтально.

    Считается по главной оси непрозрачных пикселей (оружие вытянуто вдоль ствола).
    Знак — как у `Image.rotate`: положительный = против часовой стрелки.
    Значение можно сразу класть в `rotate` файла art-adjust.json.
    """
    a = np.asarray(im.convert('RGBA').split()[-1])
    ys, xs = np.nonzero(a > 32)
    if xs.size < 100:
        return 0.0
    pts = np.stack([xs - xs.mean(), ys - ys.mean()]).astype(np.float64)
    cov = pts @ pts.T / max(1, xs.size)
    vals, vecs = np.linalg.eigh(cov)
    vx, vy = vecs[:, int(np.argmax(vals))]
    deg = math.degrees(math.atan2(vy, vx))      # экранные координаты: y вниз
    if deg > 90:
        deg -= 180
    elif deg < -90:
        deg += 180
    return round(deg, 1)


def apply(im: Image.Image, spec: dict) -> Image.Image:
    deg = float(spec.get('rotate') or 0)
    if deg:
        im = im.rotate(deg, resample=Image.BICUBIC, expand=True)
    if spec.get('trim'):
        bbox = im.convert('RGBA').split()[-1].getbbox()
        if bbox:
            im = im.crop(bbox)
    return im


def adjusted(art: str, raw: bytes) -> bytes:
    """Байты арта после применения art-adjust.json (без записи)."""
    spec = load_spec().get(art)
    if not spec:
        return raw
    import io
    im = Image.open(io.BytesIO(raw)).convert('RGBA')
    buf = io.BytesIO()
    apply(im, spec).save(buf, 'PNG')
    return buf.getvalue()


# --------------------------------------------------------------- контрольный лист
def build_sheet() -> None:
    arts = sorted(f for f in ART_DIR.iterdir() if f.suffix.lower() == '.png')
    spec = load_spec()
    cols, cell_w, cell_h, pad = 6, 260, 210, 10
    rows = (len(arts) + cols - 1) // cols
    W = cols * (cell_w + pad) + pad
    H = rows * (cell_h + pad) + pad + 40
    sheet = Image.new('RGB', (W, H), (247, 245, 240))
    d = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 13)
        small = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 11)
    except Exception:
        font = small = ImageFont.load_default()
    d.text((pad, 10), 'Арты оружия: номер — файл — подсказка угла (пусто = ровно)', fill=(60, 60, 60), font=font)

    for i, art in enumerate(arts):
        im = Image.open(art).convert('RGBA')
        ang = suggest_angle(im)
        box_w, box_h = cell_w, cell_h - 30
        thumb = im.copy()
        thumb.thumbnail((box_w - 8, box_h - 8))
        x = pad + (i % cols) * (cell_w + pad)
        y = 40 + pad + (i // cols) * (cell_h + pad)
        d.rectangle([x, y, x + box_w, y + box_h], fill=(255, 255, 255), outline=(190, 190, 190))
        sheet.paste(thumb, (x + (box_w - thumb.width) // 2, y + (box_h - thumb.height) // 2), thumb)
        title = f'{i + 1}. {art.name}'
        d.text((x + 2, y + box_h + 2), title[:44], fill=(30, 30, 30), font=small)
        hint = f'повернуть на {ang:+.0f}°' if abs(ang) >= 3 else 'ровно'
        cur = spec.get(art.name, {})
        extra = ''
        if cur:
            extra = ' → задано: ' + ', '.join(f'{k}={v}' for k, v in cur.items())
        d.text((x + 2, y + box_h + 15), hint + extra, fill=(120, 60, 20) if abs(ang) >= 3 else (110, 110, 110), font=small)

    SHEET.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(SHEET)
    print(f'{SHEET} — артов: {len(arts)}, клеток: {rows}×{cols}')


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument('--sheet', action='store_true', help='собрать контрольный лист out/art-sheet.png')
    ap.add_argument('--suggest', action='store_true', help='напечатать предлагаемые углы')
    ap.add_argument('--apply', metavar='ART', help='записать настройку для файла арта')
    ap.add_argument('--rotate', type=float, help='градусы против часовой')
    ap.add_argument('--trim', action='store_true', help='обрезать прозрачные поля')
    ap.add_argument('--reset', action='store_true', help='снять настройки с файла')
    args = ap.parse_args()

    if args.sheet:
        build_sheet()
        return

    if args.suggest:
        arts = sorted(f for f in ART_DIR.iterdir() if f.suffix.lower() == '.png')
        rows = [(a.name, suggest_angle(Image.open(a))) for a in arts]
        steep = [r for r in rows if abs(r[1]) >= 3]
        print(f'артов: {len(rows)}, с заметным наклоном: {len(steep)}')
        for name, ang in sorted(steep, key=lambda r: -abs(r[1])):
            print(f'  {ang:+6.1f}°  {name}')
        return

    if args.apply:
        arts = load_spec()
        if args.reset:
            arts.pop(args.apply, None)
        else:
            spec = arts.get(args.apply, {})
            if args.rotate is not None:
                spec['rotate'] = args.rotate
            if args.trim:
                spec['trim'] = True
            arts[args.apply] = spec
        save_spec(arts)
        print(f'{SPEC} — записей: {len(arts)}')
        return

    print(__doc__)


if __name__ == '__main__':
    main()
