/**
 * Запуск tools/test_f2d20.php без PHP в системе — через php-wasm.
 *
 *   npm i --no-save php-wasm        # один раз, во временную папку сойдёт
 *   node tools/run_php_test.js
 *
 * Если php-wasm не установлен, скрипт просто скажет, что делать.
 * Нужен, чтобы проверять плагин там, где нет PHP (в т.ч. в CI-песочнице):
 * сам тест — обычный PHP-скрипт, его можно запустить и напрямую:
 *   php tools/test_f2d20.php
 */
'use strict';

const fs = require('fs');
const path = require('path');

const ROOT = path.resolve(__dirname, '..');
const PLUGIN = path.join(ROOT, 'plugins-src', 'f2d20');

function loadWasm() {
    const tries = ['php-wasm/PhpNode.js', 'php-wasm'];
    for (const name of tries) {
        try {
            return require(name);
        } catch (e) {
            /* пробуем следующий вариант */
        }
    }
    return null;
}

(async () => {
    const mod = loadWasm();
    if (!mod || !mod.PhpNode) {
        console.error('php-wasm не найден. Установите его и повторите:\n' +
            '  npm i --no-save php-wasm\n' +
            '  node tools/run_php_test.js\n' +
            'Либо запустите тест напрямую, если в системе есть PHP:\n' +
            '  php tools/test_f2d20.php');
        process.exit(2);
    }

    const php = new mod.PhpNode();
    let out = '';
    php.addEventListener('output', (e) => {
        const detail = e.detail;
        out += Array.isArray(detail) ? detail.join('') : String(detail);
    });

    await php.run('<?php @mkdir("/repo/plugins-src/f2d20", 0777, true); @mkdir("/t", 0777, true);');

    const test = fs.readFileSync(path.join(ROOT, 'tools', 'test_f2d20.php'), 'utf8')
        .replace("$root = dirname(__DIR__);", "$root = '/repo';");
    await php.writeFile('/t/test_f2d20.php', test);

    for (const f of ['f2d20.php', 'catalog-keys.json', 'terms.json']) {
        const p = path.join(PLUGIN, f);
        if (fs.existsSync(p)) {
            await php.writeFile('/repo/plugins-src/f2d20/' + f, fs.readFileSync(p));
        }
    }

    try {
        await php.run('<?php require "/t/test_f2d20.php";');
    } catch (e) {
        // php-wasm бросает исключение на exit() — это нормально
    }

    process.stdout.write(out);
    process.exit(/ПРОВАЛЕНО/.test(out) ? 1 : 0);
})();
