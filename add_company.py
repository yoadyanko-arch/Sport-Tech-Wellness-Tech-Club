#!/usr/bin/env python3
"""Add one company to the site, or update an existing one, from a small JSON file.

    python3 add_company.py entry.json --video session.mov [--logo logo.svg] [--update]

entry.json holds the companies.json fields except "video" and "logo" (see the last entry there).
With --update only the fields present in entry.json change. The video is converted to a
web-friendly mp4 with ffmpeg; --no-convert copies a ready H.264 mp4 as is.
Nothing is written unless everything is valid, and index.html is rebuilt at the end.
"""
import argparse, json, os, re, shutil, subprocess, sys, tempfile
import build

FIELDS = {'key', 'card', 'name', 'desc', 'alt', 'url', 'speaker', 'session'}
LOGO_TYPES = ('.svg', '.png')
MAX_VIDEO = 60e6  # GitHub refuses files over 100 MB; a session clip should be far below this


def convert(src, dst):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', src, '-map', '0:v:0', '-map', '0:a:0?',
                    '-vf', "scale='min(720,iw)':-2", '-c:v', 'libx264', '-crf', '20', '-preset', 'medium',
                    '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '128k', '-movflags', '+faststart', dst], check=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('entry')
    ap.add_argument('--video')
    ap.add_argument('--logo')
    ap.add_argument('--update', action='store_true')
    ap.add_argument('--no-convert', action='store_true')
    a = ap.parse_args()

    entry = json.load(open(a.entry, encoding='utf-8'))
    data = json.load(open(build.DATA, encoding='utf-8'))
    companies = data['companies']
    key = str(entry.get('key', ''))
    if not re.fullmatch(r'[a-z0-9]+', key):
        sys.exit('key must be lowercase letters/digits only')
    if set(entry) - FIELDS:
        sys.exit('unknown fields: %s' % sorted(set(entry) - FIELDS))
    if re.search(r'[<>`\\]|\$\{', json.dumps(entry, ensure_ascii=False).replace('\\"', '')):
        sys.exit('text must not contain HTML or code')
    old = next((c for c in companies if c['key'] == key), None)
    if a.update and not old:
        sys.exit('%s is not on the site, nothing to update' % key)
    if old and not a.update:
        sys.exit('%s is already on the site; pass --update to change it' % key)
    if not old and not (a.video and a.logo):
        sys.exit('a new company needs --video and --logo')

    new = {**(old or {}), **entry}
    if a.logo:
        ext = os.path.splitext(a.logo)[1].lower()
        if ext not in LOGO_TYPES:
            sys.exit('logo must be svg or png')
        if ext == '.svg' and re.search(r'<script|\son\w+\s*=|javascript:', open(a.logo, encoding='utf-8').read(), re.I):
            sys.exit('logo svg contains script')
        new['logo'] = 'logo_%s%s' % (key, ext)
    if a.video:
        new['video'] = 'סרטונים/%s.mp4' % key

    with tempfile.TemporaryDirectory() as tmp:
        clip = None
        if a.video:
            clip = os.path.join(tmp, 'v.mp4')
            shutil.copy(a.video, clip) if a.no_convert else convert(a.video, clip)
            if not 1e5 < os.path.getsize(clip) < MAX_VIDEO:
                sys.exit('converted video has an unexpected size: %d bytes' % os.path.getsize(clip))
        media = [(clip, new.get('video')), (a.logo, new.get('logo'))]
        media = [(s, os.path.join(build.HERE, d)) for s, d in media if s]
        keep = {}  # what to restore if validation or the build fails
        for path in [build.DATA, build.HTML] + [d for _, d in media]:
            keep[path] = open(path, 'rb').read() if os.path.exists(path) else None
        try:
            for s, d in media:
                if os.path.abspath(s) != d:
                    shutil.copyfile(s, d)
            data['companies'] = [new if c is old else c for c in companies] if old else companies + [new]
            with open(build.DATA, 'w', encoding='utf-8') as f:
                f.write(json.dumps(data, ensure_ascii=False, indent=2))
            sys.argv = ['build.py']
            if build.main():
                raise SystemExit(1)
        except BaseException:
            for path, body in keep.items():
                if body is None:
                    if os.path.exists(path):
                        os.remove(path)
                else:
                    open(path, 'wb').write(body)
            print('nothing was changed')
            raise
    print('%s %s' % ('updated' if old else 'added', key))


if __name__ == '__main__':
    main()
