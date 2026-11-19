#!/usr/bin/env python3
"""Build the static Madinah (QCF V2/V4) mushaf page data used by quran.html.

Usage:
    python3 scripts/build_mushaf_data.py <chapters_dir>

<chapters_dir> must contain 1.json … 114.json from
    https://api.quran.com/api/v4/verses/by_chapter/{n}?words=true
        &word_fields=code_v2,text_qpc_hafs&mushaf=1&per_page=300
and chapters.json from https://api.quran.com/api/v4/chapters

We group by each word's own page_number/line_number (same as the Flutter app's
QcfService.getMushafPages) because the API's /verses/by_page endpoint mixes in
verses from neighbouring pages.

Output (assets/quran/):
    meta.json         surah list + juz start pages
    pages/{1..604}.json
        {"p": page, "j": juz, "h": {line: surah}, "b": [bismillah lines],
         "c": [centred lines], "t": header label glyph index (0xF174 + t), "l": {line: [[surah, ayah, glyph, isEnd, text], ...]}}
"""
import json
import os
import sys

TOTAL_PAGES = 604
# Lines that are printed centred (not justified) in the Madinah mushaf, besides
# pages 1-2. Derived by rendering every page in the QCF V2 font and taking lines
# narrower than 0.85x the page's median line width, or narrower than 0.9x and
# ending a surah. QCF V4 line widths vary too much to detect this at runtime.
CENTERED = {255: [2], 528: [9], 534: [6], 545: [6], 586: [1], 593: [2], 594: [5],
            600: [10], 602: [5, 15], 603: [10, 15], 604: [4, 9, 14, 15]}
JUZ_START = [1, 22, 42, 62, 82, 102, 121, 142, 162, 182, 201, 222, 242, 262, 282,
             302, 322, 342, 362, 382, 402, 422, 442, 462, 482, 502, 522, 542, 562, 582]


def main(src):
    root = os.path.join(os.path.dirname(__file__), '..', 'assets', 'quran')
    out_pages = os.path.join(root, 'pages')
    os.makedirs(out_pages, exist_ok=True)

    pages = {p: {'p': p, 'j': None, 'h': {}, 'b': [], 'c': CENTERED.get(p, []), 'l': {}}
             for p in range(1, TOTAL_PAGES + 1)}
    first_word = {}  # surah -> (page, line)

    for s in range(1, 115):
        data = json.load(open(os.path.join(src, f'{s}.json')))
        verses = data['verses']
        assert len(verses) == data['pagination']['total_records'], s
        for v in verses:
            ayah = int(v['verse_key'].split(':')[1])
            for w in sorted(v['words'], key=lambda w: w['position']):
                p, ln = w['page_number'], w['line_number']
                page = pages[p]
                if page['j'] is None:
                    page['j'] = v['juz_number']
                is_end = w['char_type_name'] == 'end'
                page['l'].setdefault(ln, []).append(
                    [s, ayah, w['code_v2'], 1 if is_end else 0,
                     '' if is_end else w['text_qpc_hafs']])
                if s not in first_word:
                    first_word[s] = (p, ln)

    def place(p, ln):
        # A header that falls "before line 1" sits at the bottom of the previous page.
        while ln < 1:
            p, ln = p - 1, ln + 15
        return p, ln

    for s, (p, ln) in first_word.items():
        hp, hl = place(p, ln - (1 if s in (1, 9) else 2))
        pages[hp]['h'][hl] = s
        if s not in (1, 9):
            bp, bl = place(p, ln - 1)
            pages[bp]['b'].append(bl)

    # Validate: every line 1..15 is words, a header, or a bismillah (pages 3+).
    problems = []
    for p, page in pages.items():
        for ln in list(page['h']) + page['b']:
            if ln in page['l']:
                problems.append((p, ln, 'header/bismillah overlaps words'))
        if p > 2:
            for ln in range(1, 16):
                if ln not in page['l'] and ln not in page['h'] and ln not in page['b']:
                    problems.append((p, ln, 'unexplained empty line'))
    if problems:
        print('PROBLEMS:', problems)
        sys.exit(1)

    # Page-header surah label: the QCF4_QBSML font has one glyph per distinct
    # header text (0xF174 + index), in mushaf order from page 3. A page's label
    # lists the surahs that begin on it, else the surah it continues.
    # Pages 1-2 carry no header (t = -1).
    labels = []
    for p in range(3, TOTAL_PAGES + 1):
        first = {}
        for ln in sorted(pages[p]['l']):
            for w in pages[p]['l'][ln]:
                first.setdefault(w[0], w[1])
        label = tuple(s for s, a in first.items() if a == 1) or (min(first),)
        if not labels or labels[-1] != label:
            labels.append(label)
        pages[p]['t'] = len(labels) - 1
    pages[1]['t'] = pages[2]['t'] = -1
    assert len(labels) == 98 and len(set(labels)) == 98, len(labels)

    total = 0
    for p, page in pages.items():
        page['b'].sort()
        body = json.dumps(page, ensure_ascii=False, separators=(',', ':'))
        total += len(body.encode())
        with open(os.path.join(out_pages, f'{p}.json'), 'w', encoding='utf-8') as fh:
            fh.write(body)

    chapters = json.load(open(os.path.join(src, 'chapters.json')))['chapters']
    meta = {
        'surahs': [[c['id'], c['name_simple'], c['name_arabic'], c['verses_count'],
                    c['pages'][0], c['revelation_place']] for c in chapters],
        'juz': JUZ_START,
    }
    with open(os.path.join(root, 'meta.json'), 'w', encoding='utf-8') as fh:
        json.dump(meta, fh, ensure_ascii=False, separators=(',', ':'))
    print(f'ok: {TOTAL_PAGES} pages, {total / 1024:.0f} KB total')


if __name__ == '__main__':
    main(sys.argv[1])
