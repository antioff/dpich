#!/usr/bin/env python3
"""Собрать node_modules из package-lock.json без npm.

Качает архивы пакетов по адресам из package-lock.json, сверяет integrity
(sha512) и распаковывает в каталог node_modules. Берутся только пакеты,
нужные для сборки на linux x64 glibc; скрипты установки не запускаются.

Запуск: npm-vendor.py КАТАЛОГ_FRONTEND КАТАЛОГ_NODE_MODULES
"""
import base64
import hashlib
import io
import json
import os
import shutil
import sys
import tarfile
import urllib.request
from concurrent.futures import ThreadPoolExecutor

REGISTRY = 'https://registry.npmjs.org/'
front, out = sys.argv[1:3]
lock = json.load(open(os.path.join(front, 'package-lock.json'), encoding='utf-8'))
if lock.get('lockfileVersion') != 3:
    sys.exit('package-lock.json: ожидается lockfileVersion 3')


def fits(p):
    """Пакет подходит для сборочной машины (linux, x64, glibc)."""
    return ('linux' in p.get('os', ['linux']) and 'x64' in p.get('cpu', ['x64'])
            and 'glibc' in p.get('libc', ['glibc']))


todo = []
for path, p in lock['packages'].items():
    if not path.startswith('node_modules/') or p.get('link') or not fits(p):
        continue
    rel = path[len('node_modules/'):]
    if os.path.isabs(rel) or '..' in rel.split('/'):
        sys.exit(f'недопустимый путь в package-lock.json: {path}')
    if not p['resolved'].startswith(REGISTRY):
        sys.exit(f'{path}: чужой адрес {p["resolved"]}')
    todo.append((rel, p['resolved'], p['integrity']))


def fetch(item):
    rel, url, integrity = item
    with urllib.request.urlopen(url, timeout=60) as r:
        data = r.read()
    algo, _, want = integrity.partition('-')
    if algo != 'sha512' or base64.b64encode(hashlib.sha512(data).digest()).decode() != want:
        sys.exit(f'{rel}: не совпала контрольная сумма')
    return rel, data


shutil.rmtree(out, ignore_errors=True)
with ThreadPoolExecutor(8) as pool:
    got = list(pool.map(fetch, todo))
# родительские пакеты раньше вложенных node_modules
for rel, data in sorted(got):
    dest = os.path.join(out, rel)
    os.makedirs(dest, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(data)) as t:
        for m in t.getmembers():
            # в архивах npm всё лежит в одном верхнем каталоге (обычно package/)
            m.name = m.name.partition('/')[2]
            if m.name and (m.isfile() or m.isdir()):
                t.extract(m, dest, filter='data')
print(f'node_modules: {len(got)} пакетов')
