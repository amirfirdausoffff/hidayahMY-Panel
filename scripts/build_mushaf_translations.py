#!/usr/bin/env python3
"""Split full-Quran translations into per-page files matching the mushaf pages.

Usage:
    python3 scripts/build_mushaf_translations.py <translations_dir>

<translations_dir> holds {resource_id}.json from
    https://api.quran.com/api/v4/quran/translations/{id}?fields=verse_key

A verse is listed on the page that carries its ayah-number marker (where the
verse ends), so each translation sits beside its numbered roundel.
Requires assets/quran/pages/*.json from build_mushaf_data.py.

Output: assets/quran/tr/{lang}/{page}.json = [[surah, ayah, text], ...]
        assets/quran/tr/sources.json
"""
import html
import json
import os
import re
import sys

SOURCES = {
    'ms': {'id': 39, 'name': 'Abdullah Muhammad Basmeih', 'label': 'Bahasa Melayu'},
    'id': {'id': 33, 'name': 'Kementerian Agama Republik Indonesia', 'label': 'Bahasa Indonesia'},
    'en': {'id': 20, 'name': 'Saheeh International', 'label': 'English'},
}
TOTAL_PAGES = 604


def clean(text):
    text = re.sub(r'<sup[^>]*>.*?</sup>', '', text)      # footnote markers
    text = re.sub(r'<[^>]+>', '', text)
    text = html.unescape(text)
    return re.sub(r'\s+', ' ', text).strip()


def main(src):
    root = os.path.join(os.path.dirname(__file__), '..', 'assets', 'quran')
    end_page = {}
    for p in range(1, TOTAL_PAGES + 1):
        page = json.load(open(os.path.join(root, 'pages', f'{p}.json'), encoding='utf-8'))
        for words in page['l'].values():
            for s, a, _glyph, is_end, _txt in words:
                if is_end:
                    end_page[(s, a)] = p
    assert len(end_page) == 6236, len(end_page)

    for lang, meta in SOURCES.items():
        data = json.load(open(os.path.join(src, f"{meta['id']}.json"), encoding='utf-8'))
        rows = data['translations']
        assert len(rows) == 6236, (lang, len(rows))
        pages = {p: [] for p in range(1, TOTAL_PAGES + 1)}
        for r in rows:
            s, a = map(int, r['verse_key'].split(':'))
            pages[end_page[(s, a)]].append([s, a, clean(r['text'])])
        out = os.path.join(root, 'tr', lang)
        os.makedirs(out, exist_ok=True)
        total = 0
        for p, verses in pages.items():
            verses.sort()
            body = json.dumps(verses, ensure_ascii=False, separators=(',', ':'))
            total += len(body.encode())
            with open(os.path.join(out, f'{p}.json'), 'w', encoding='utf-8') as fh:
                fh.write(body)
        print(f'{lang}: {total / 1024:.0f} KB')

    with open(os.path.join(root, 'tr', 'sources.json'), 'w', encoding='utf-8') as fh:
        json.dump({k: {'name': v['name'], 'label': v['label']} for k, v in SOURCES.items()},
                  fh, ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main(sys.argv[1])
