#!/usr/bin/env python3
"""Check that a deployed copy of the site is complete: python3 check_site.py https://sportechru.com

The served page must equal the local index.html, and every image, logo and video it uses
must exist with the right size. Exit code 1 means: roll back.
"""
import concurrent.futures as cf, os, re, sys, urllib.parse, urllib.request
import build


def assets(html):
    refs = re.findall(r'''(?:src|href|logo|video|img|photo|poster)\s*[=:]\s*["']([^"'$#{}]+)["']''', html)
    refs += re.findall(r'url\(["\']?([^"\')]+)', html)
    refs = {urllib.parse.unquote(r) for r in refs if not re.match(r'[a-z]+:|//', r)}
    return sorted(r for r in refs if re.search(r'\.\w{2,4}$', r))


def head(base, ref):
    try:
        req = urllib.request.Request(base + '/' + urllib.parse.quote(ref), method='HEAD')
        with urllib.request.urlopen(req, timeout=20) as r:
            size, local = int(r.headers.get('content-length') or -1), os.path.join(build.HERE, ref)
            if not os.path.exists(local):
                return ref, 'missing locally'
            return ref, None if size in (-1, os.path.getsize(local)) else 'size differs from local file'
    except Exception as e:
        return ref, str(e)


def main():
    base = sys.argv[1].rstrip('/')
    html = open(build.HTML, encoding='utf-8').read()
    problems = []
    with urllib.request.urlopen(base + '/', timeout=20) as r:
        if r.read().decode('utf-8') != html:
            problems.append('index.html differs from the local file')
    refs = assets(html)
    with cf.ThreadPoolExecutor(12) as ex:
        problems += ['%s: %s' % (ref, e) for ref, e in ex.map(lambda x: head(base, x), refs) if e]
    print('\n'.join(problems) or 'OK: page and %d files' % len(refs))
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main())
