/**
 * shot_pages.js — скриншоты собранных страниц без браузера в системе.
 *
 * Зачем: вёрстку надо видеть, а не угадывать. Скрипт поднимает headless
 * Chromium из npm-пакета и снимает страницы превью (десктоп и мобильный).
 *
 *   python3 tools/preview_server.py &                 # сервер на 8123
 *   npm i --no-save puppeteer-core @sparticuz/chromium
 *   node tools/shot_pages.js                          # out/shots/*.png
 *   node tools/shot_pages.js --only nyuka-kola,pivo --width 1440
 *
 * Пакет @sparticuz/chromium везёт с собой системные библиотеки (al2023.tar.br):
 * в минимальной песочнице их не хватает, скрипт распаковывает их сам.
 */
'use strict';

const fs = require('fs');
const os = require('os');
const path = require('path');
const zlib = require('zlib');
const { execFileSync } = require('child_process');

const ROOT = path.resolve(__dirname, '..');
const OUT = path.join(ROOT, 'out', 'shots');
const BASE = process.env.PREVIEW_BASE || 'http://127.0.0.1:8123';

function arg(name, def) {
    const i = process.argv.indexOf('--' + name);
    return i > -1 ? process.argv[i + 1] : def;
}

function need(mod) {
    try {
        return require(mod);
    } catch (e) {
        console.error('нет модуля ' + mod + '. Установите:\n' +
            '  npm i --no-save puppeteer-core @sparticuz/chromium');
        process.exit(2);
    }
}

/** Библиотеки, которые везёт @sparticuz/chromium (в песочнице нет libnss3 и др.). */
function ensureLibs(chromium) {
    const libDir = path.join(os.tmpdir(), 'al2023', 'lib');
    if (fs.existsSync(path.join(libDir, 'libnss3.so'))) return libDir;
    const br = path.join(path.dirname(require.resolve('@sparticuz/chromium')), 'bin', 'al2023.tar.br');
    if (!fs.existsSync(br)) return null;
    const tar = path.join(os.tmpdir(), 'al2023.tar');
    fs.writeFileSync(tar, zlib.brotliDecompressSync(fs.readFileSync(br)));
    fs.mkdirSync(path.join(os.tmpdir(), 'al2023'), { recursive: true });
    execFileSync('tar', ['xf', tar, '-C', path.join(os.tmpdir(), 'al2023')]);
    return libDir;
}

(async () => {
    const puppeteer = need('puppeteer-core');
    const chromium = need('@sparticuz/chromium');

    const only = (arg('only', '') || '').split(',').filter(Boolean);
    const width = parseInt(arg('width', '1280'), 10);
    const mobile = parseInt(arg('mobile', '390'), 10);

    const libDir = ensureLibs(chromium);
    const exe = await chromium.executablePath();
    const env = Object.assign({}, process.env);
    if (libDir) env.LD_LIBRARY_PATH = [libDir, env.LD_LIBRARY_PATH || ''].filter(Boolean).join(':');

    const browser = await puppeteer.launch({
        executablePath: exe,
        args: [...chromium.args, '--no-sandbox', '--disable-dev-shm-usage'],
        headless: 'shell',
        env,
    });

    // какие страницы снимать: всё из out/drinks-view или --only
    const view = path.join(ROOT, 'out', 'drinks-view');
    let pages = fs.existsSync(view)
        ? fs.readdirSync(view).filter(f => f.endsWith('.html')).map(f => f.slice(0, -5))
        : [];
    if (only.length) pages = pages.filter(p => only.includes(p));
    if (!pages.length) {
        console.error('нет страниц для съёмки: соберите python3 tools/build_drinks.py');
        process.exit(1);
    }

    fs.mkdirSync(OUT, { recursive: true });
    let n = 0;
    for (const name of pages) {
        for (const [tag, w] of [['desk', width], ['mob', mobile]]) {
            const page = await browser.newPage();
            await page.setViewport({ width: w, height: 900, deviceScaleFactor: 1 });
            await page.goto(`${BASE}/out/drinks-view/${name}.html?shot=${Date.now()}`,
                { waitUntil: 'networkidle2', timeout: 30000 });
            const file = path.join(OUT, `${tag}-${name}.png`);
            await page.screenshot({ path: file, fullPage: true });
            await page.close();
            n++;
        }
    }
    await browser.close();
    console.log(`скриншотов: ${n} → ${path.relative(ROOT, OUT)}/`);
})();
