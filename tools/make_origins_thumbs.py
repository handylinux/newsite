#!/usr/bin/env python3
"""
make_origins_thumbs.py — миниатюры портретов происхождений для витрины.

Оригиналы — 2048×2732 px (сотни КБ каждая), а в карточке портрет живёт
шириной 250 px. Скрипт качает оригиналы с сайта, делает WebP шириной 250 px
(альфа сохраняется) и кладёт в out/origins/thumbs/<alias>.webp.

Запуск:
  python3 tools/make_origins_thumbs.py            # собрать
  python3 tools/make_origins_thumbs.py --upload   # собрать и залить на сайт в images/origins/thumbs/
"""
import subprocess
import sys
from pathlib import Path

from PIL import Image

SITE = 'https://fallout2d20.na4u.ru'
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'out' / 'origins' / 'thumbs'
WIDTH = 250
MAXH = 320

PORTRAITS = {
    'posvyashchjonnyj-v-bratstvo-stali': 'images/2025/09/05/img_4337.png',
    'zhitel-nkr': 'images/2025/03/29/1c9661c6-bac9-4089-be4a-bf5a4fc09ccc_removalai_preview.png',
    'minitmen': 'images/2025/03/29/background-removed-1.png',
    'ditya-atoma': 'images/2025/05/07/img_4113.png',
    'obitatel-ubezhishcha': 'images/2025/03/29/ec06bbc7-2516-46a5-9214-de0e82667ec6_removalai_preview.png',
    'vyzhivshij': 'images/2025/03/29/4887b186-47fc-4251-b858-bf8a49602f39_removalai_preview.png',
    'gul': 'images/2025/03/29/b40fcda5-3120-47a2-bc50-fceb36fe4dbb_removalai_preview.png',
    'shturmotron': 'images/2025/03/30/9b2ca13b-208a-4081-a4bc-1a9967ee2715_removalai_preview-2.png',
    'supermutant': 'images/2025/03/29/6c69dabb-8f33-451e-8657-5491e14ca695_removalai_preview.png',
    'mister-pomoshchnik': 'images/2025/05/26/img_4151.png',
    'izgoj-bratstva': 'images/2025/03/30/8d4b3fb0-6012-4a79-a296-1c4b918b325f_removalai_preview.png',
    'ten': 'images/2025/04/22/img_4057.png',
    'robomozg': 'images/2025/03/30/7acecdee-4e5e-474a-8a6b-c67a044c92cb_removalai_preview.png',
    'dikar': 'images/2025/04/22/img_4024.png',
    'oskolok-anklava': 'images/2025/10/01/231c0e2f-fc52-42ea-a721-6ee46cf1c5bb_removalai_preview.png',
}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    before = after = 0
    for alias, src in PORTRAITS.items():
        local = Path('/tmp/orig-portraits') / Path(src).name
        local.parent.mkdir(parents=True, exist_ok=True)
        if not local.exists():
            subprocess.run(['curl', '-sS', '-L', '--max-time', '60', '-o', str(local), SITE + '/' + src], check=True)
        im = Image.open(local)
        w, h = im.size
        nw = min(WIDTH, w)
        nh = round(h * nw / w)
        if nh > MAXH:
            nh, nw = MAXH, round(w * MAXH / h)
        im = im.resize((nw, nh), Image.LANCZOS)
        dst = OUT / (alias + '.webp')
        im.save(dst, 'WEBP', quality=86, method=6)
        before += local.stat().st_size
        after += dst.stat().st_size
        print('%-32s %4d×%-4d → %3d×%-3d  %6d Б' % (alias, w, h, nw, nh, dst.stat().st_size))
    print('\nитого: %.1f МБ → %.0f КБ' % (before / 1048576, after / 1024))

    if '--upload' in sys.argv:
        subprocess.run(['ssh', '-i', str(Path.home() / '.ssh/deploy_ed25519'), '-o', 'StrictHostKeyChecking=no',
                        'c54016@91.201.52.233', 'mkdir -p ~/fallout2d20.na4u.ru/www/images/origins/thumbs'], check=True)
        subprocess.run(['scp', '-q', '-i', str(Path.home() / '.ssh/deploy_ed25519'), '-o', 'StrictHostKeyChecking=no',
                        *[str(p) for p in OUT.glob('*.webp')],
                        'c54016@91.201.52.233:~/fallout2d20.na4u.ru/www/images/origins/thumbs/'], check=True)
        print('залито в /images/origins/thumbs/')


if __name__ == '__main__':
    main()
