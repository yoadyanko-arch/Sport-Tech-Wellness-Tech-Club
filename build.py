#!/usr/bin/env python3
"""Regenerate the Partners section of index.html from companies.json.

companies.json is the source of truth. This script rewrites the four
marker-delimited regions in index.html so they can never drift apart:

    <!-- BEGIN:companies-cards -->   the 19 card <div>s in the grid
    /* BEGIN:companies-i18n-en */    T.en.co   (+ coname_* overrides)
    /* BEGIN:companies-i18n-he */    T.he.co   (+ coname_* overrides)
    /* BEGIN:companies-data */       the COMPANIES object

Nothing outside those markers is touched, and index.html stays a complete
static file — there is no runtime fetch, so the deployed behaviour is
unchanged.

Usage:
    python3 build.py           rewrite index.html
    python3 build.py --check   exit 1 if index.html is out of date (no write)
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
HTML = os.path.join(HERE, 'index.html')
DATA = os.path.join(HERE, 'companies.json')


def esc_js(s):
    """Escape a value for a single-quoted JS string literal."""
    return s.replace('\\', '\\\\').replace("'", "\\'")


def esc_attr(s):
    """Escape a value for a double-quoted HTML attribute."""
    return s.replace('&', '&amp;').replace('"', '&quot;').replace('<', '&lt;')


def build_cards(companies):
    out = []
    for c in companies:
        i18n = ''
        if c['card']['he'] != c['card']['en']:
            i18n = ' data-i18n="coname_%s"' % c['key']
        out.append(
            '      <div class="co-card" onclick="openModal(\'co\',\'%s\')">'
            '<div class="co-logo"><img src="%s" alt="%s"></div>'
            '<p class="co-name"%s>%s</p></div>'
            % (c['key'], c['logo'], esc_attr(c['alt']), i18n, c['card']['en'])
        )
    return '\n'.join(out)


def build_i18n(companies, lang):
    lines = []
    for c in companies:
        if c['card']['he'] != c['card']['en']:
            lines.append("      coname_%s:'%s'," % (c['key'], esc_js(c['card'][lang])))
    lines.append('      co: {')
    width = max(len(c['key']) for c in companies) + 2
    for c in companies:
        lines.append(
            "        %-*s { name:'%s', desc:'%s' },"
            % (width, c['key'] + ':', esc_js(c['name'][lang]), esc_js(c['desc'][lang]))
        )
    lines.append('      },')
    return '\n'.join(lines)


def build_data(companies):
    width = max(len(c['key']) for c in companies) + 2
    lines = []
    for c in companies:
        lines.append(
            "    %-*s { logo:'%s', url:'%s', speaker:'%s',\n"
            "                   video:'%s' },"
            % (width, c['key'] + ':', c['logo'], c['url'],
               esc_js(c['speaker']), c['video'])
        )
    return '\n'.join(lines)


def replace_region(src, begin, end, body):
    i = src.index(begin)
    i = src.index('\n', i) + 1
    j = src.index(end)
    j = src.rindex('\n', 0, j) + 1
    return src[:i] + body + '\n' + src[j:]


def validate(companies):
    """Fail loudly rather than publish something broken."""
    errors = []
    seen = set()
    for c in companies:
        k = c.get('key', '?')
        if not re.fullmatch(r'[a-z0-9]+', k):
            errors.append('%s: key must be lowercase letters/digits only' % k)
        if k in seen:
            errors.append('%s: duplicate key' % k)
        seen.add(k)
        for field in ('logo', 'url', 'speaker', 'video', 'alt'):
            if not str(c.get(field, '')).strip():
                errors.append('%s: %s is empty' % (k, field))
        for field in ('card', 'name', 'desc'):
            for lang in ('en', 'he'):
                if not str(c.get(field, {}).get(lang, '')).strip():
                    errors.append('%s: %s.%s is empty' % (k, field, lang))
        for field in ('logo', 'video'):
            path = os.path.join(HERE, c.get(field, ''))
            if c.get(field) and not os.path.exists(path):
                errors.append('%s: %s not found on disk -> %s' % (k, field, c[field]))
        if not str(c.get('url', '')).startswith('http'):
            errors.append('%s: url must start with http' % k)
    return errors


def main():
    check_only = '--check' in sys.argv
    companies = json.load(open(DATA, encoding='utf-8'))['companies']

    errors = validate(companies)
    if errors:
        print('companies.json has %d problem(s):' % len(errors))
        for e in errors:
            print('  -', e)
        return 1

    src = open(HTML, encoding='utf-8').read()
    new = src
    new = replace_region(new, '<!-- BEGIN:companies-cards', '<!-- END:companies-cards -->',
                         build_cards(companies))
    new = replace_region(new, '/* BEGIN:companies-i18n-en */', '/* END:companies-i18n-en */',
                         build_i18n(companies, 'en'))
    new = replace_region(new, '/* BEGIN:companies-i18n-he */', '/* END:companies-i18n-he */',
                         build_i18n(companies, 'he'))
    new = replace_region(new, '/* BEGIN:companies-data', '/* END:companies-data */',
                         build_data(companies))

    if new == src:
        print('index.html already up to date (%d companies)' % len(companies))
        return 0
    if check_only:
        print('index.html is OUT OF DATE - run: python3 build.py')
        return 1
    open(HTML, 'w', encoding='utf-8').write(new)
    print('index.html rebuilt from companies.json (%d companies)' % len(companies))
    return 0


if __name__ == '__main__':
    sys.exit(main())
