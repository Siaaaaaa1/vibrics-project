"""Render the Chinese entry point from the shared layout and translation catalog."""
import argparse
import html
import json
import re
from pathlib import Path

DOCS = Path(__file__).resolve().parents[1] / 'docs'


def translate():
    raw = (DOCS / 'assets/zh.js').read_text(encoding='utf-8')
    catalog = json.loads(raw.split('=', 1)[1].strip().removesuffix(';'))
    words = catalog['page']
    source = (DOCS / 'index.html').read_text(encoding='utf-8')

    def text(match):
        value = match[0].strip()
        translated = words.get(html.unescape(value))
        if translated is None:
            return match[0]
        return match[0].replace(value, html.escape(translated, quote=False))

    def attribute(match):
        key, value = match.groups()
        return key + '="' + html.escape(words[html.unescape(value)], quote=True) + '"'

    source = source.replace('<html lang="en">', '<html lang="zh-CN">')
    source = source.replace('data-language href="zh.html" lang="zh-CN" hreflang="zh-CN">&#20013;&#25991;',
                            'data-language href="index.html" lang="en" hreflang="en">English')
    source = re.sub(r'(?<=>)[^<>]+(?=<)', text, source)
    source = re.sub(r'(?<![\w-])(title|aria-label|alt)="([^"]+)"', attribute, source)
    source = re.sub(r'(?<=name="description" )(content)="([^"]+)"', attribute, source)
    return re.sub(r'</strong> +(?=[，。])', '</strong>', source)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    output = DOCS / 'zh.html'
    if not (DOCS / 'index.html').exists():
        raise SystemExit('Use the full repository to build the site.')
    content = translate()
    if args.check:
        if content != output.read_text(encoding='utf-8'):
            raise SystemExit('Refresh the Chinese page with python -m tools.build_zh.')
    else:
        output.write_text(content, encoding='utf-8')


if __name__ == '__main__':
    main()
