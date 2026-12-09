#!/usr/bin/env python3
"""
normalize_portraits.py — единый холст для портретов происхождений.

Проблема: портреты приходят из разных источников (2048×2732, 600×600, 580×580),
у части персонаж стоит не по центру холста (у Жителя НКР — на 135 px левее,
у Дикаря — на 183 px). В карточке картинка центрируется как прямоугольник,
поэтому персонаж «уезжает» относительно жёлтой кляксы, а на странице статьи
портреты разного роста выглядят по-разному.

Что делает: обрезает прозрачные поля до контента, вписывает его (по высоте 86%)
в общий холст 3:4 и ставит по центру. Итог — все портреты одной пропорции,
персонаж всегда по центру, размеры сопоставимы.

Запуск:
  python3 tools/normalize_portraits.py            # собрать в out/origins/portraits
  python3 tools/normalize_portraits.py --upload    # + залить на сайт (+ миниатюры)
"""
import subprocess
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SITE = 'https://fallout2d20.na4u.ru'
CACHE = Path('/tmp/port')
OUT = ROOT / 'out' / 'origins' / 'portraits'
THUMBS = ROOT / 'out' / 'origins' / 'thumbs'

CANVAS_W, CANVAS_H = 750, 1000     # 3:4 — как выглядит портрет на макетах
CONTENT_H = 0.86                   # доля высоты холста под самого персонажа
THUMB_W = 250

SOURCES = {
    'posvyashchjonnyj-v-bratstvo-stali': 'images/2025/09/05/img_4337.png',
    'zhitel-nkr':                        'images/origins/ncr-citizen.png',
    'minitmen':                          'images/2025/03/29/background-removed-1.png',
    'ditya-atoma':                       'images/2025/05/07/img_4113.png',
    'dikar':                             'images/2025/04/22/img_4024.png',
    'obitatel-ubezhishcha':              'images/origins/vault-dweller.png',
    'gul':                               'images/origins/ghoul.png',
    'supermutant':                       'images/origins/super-mutant.png',
    'ten':                               'images/origins/shadow.png',
    'mister-pomoshchnik':                'images/origins/mister-handy.png',
    'vyzhivshij':                        'images/2025/03/29/4887b186-47fc-4251-b858-bf8a49602f39_removalai_preview.png',
    'robomozg':                          'images/2025/03/30/7acecdee-4e5e-474a-8a6b-c67a044c92cb_removalai_preview.png',
    'oskolok-anklava':                   'images/2025/10/01/231c0e2f-fc52-42ea-a721-6ee46cf1c5bb_removalai_preview.png',
    'protektron':                        'images/origins/protectron.png',
    'tri-semi':                          'images/origins/tri-semi.png',
    'shturmotron':                       'images/origins/assaultron.png',
    'izgoj-bratstva':                    'images/origins/brotherhood-outcast.png',
}


def normalize(im: Image.Image) -> Image.Image:
    im = im.convert('RGBA')
    bb = im.getchannel('A').getbbox()
    if not bb:
        raise SystemExit('пустая альфа')
    content = im.crop(bb)
    target_h = int(CANVAS_H * CONTENT_H)
    scale = target_h / content.height
    if content.width * scale > CANVAS_W * 0.94:          # слишком широкий — вписываем по ширине
        scale = (CANVAS_W * 0.94) / content.width
    w = max(1, round(content.width * scale))
    h = max(1, round(content.height * scale))
    content = content.resize((w, h), Image.LANCZOS)
    canvas = Image.new('RGBA', (CANVAS_W, CANVAS_H), (0, 0, 0, 0))
    canvas.paste(content, ((CANVAS_W - w) // 2, (CANVAS_H - h) // 2), content)
    return canvas


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    THUMBS.mkdir(parents=True, exist_ok=True)
    CACHE.mkdir(parents=True, exist_ok=True)

    for alias, src in SOURCES.items():
        local = CACHE / (alias + Path(src).suffix)
        if not local.exists():
            subprocess.run(['curl', '-sSL', '--max-time', '60', '-o', str(local), SITE + '/' + src], check=True)
        canvas = normalize(Image.open(local))
        dst = OUT / (alias + '.png')
        canvas.save(dst)
        thumb = canvas.resize((THUMB_W, round(CANVAS_H * THUMB_W / CANVAS_W)), Image.LANCZOS)
        thumb.save(THUMBS / (alias + '.webp'), 'WEBP', quality=86, method=6)
        print('%-34s → %s  (миниатюра %d×%d, %d Б)'
              % (alias, dst.relative_to(ROOT), thumb.width, thumb.height, (THUMBS / (alias + '.webp')).stat().st_size))

    if '--upload' in sys.argv:
        key = str(Path.home() / '.ssh/deploy_ed25519')
        base = 'c54016@91.201.52.233:~/fallout2d20.na4u.ru/www'
        subprocess.run(['ssh', '-i', key, '-o', 'StrictHostKeyChecking=no',
                        'c54016@91.201.52.233', 'mkdir -p ~/fallout2d20.na4u.ru/www/images/origins/portraits'], check=True)
        subprocess.run(['scp', '-q', '-i', key, '-o', 'StrictHostKeyChecking=no',
                        *[str(p) for p in OUT.glob('*.png')], base + '/images/origins/portraits/'], check=True)
        subprocess.run(['scp', '-q', '-i', key, '-o', 'StrictHostKeyChecking=no',
                        *[str(p) for p in THUMBS.glob('*.webp')], base + '/images/origins/thumbs/'], check=True)
        print('залито: images/origins/portraits/ + thumbs/')


if __name__ == '__main__':
    main()
