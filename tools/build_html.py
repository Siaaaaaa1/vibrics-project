"""Export the full project page as one portable, self-contained HTML file."""
import argparse
import base64
import json
import re
from pathlib import Path

from examples.gallery import collect, SCRIPT
from tools.build_download import check as download_current

DOCS = Path(__file__).resolve().parents[1] / 'docs'
MIME = {'.mp4': 'video/mp4', '.jpg': 'image/jpeg', '.webp': 'image/webp',
        '.csv': 'text/csv;charset=utf-8', '.zip': 'application/zip',
        '.json': 'application/json;charset=utf-8', '.svg': 'image/svg+xml'}

# One resource at a time keeps large binary strings out of the document tree.
LOADER = """
window.VIBRICS_FILES = new Map();
function unpack(name, type) {
  const tag = document.currentScript.previousElementSibling;
  const data = tag.textContent, blocks = [];
  for (let i = 0; i < data.length; i += 524288) {
    const chunk = data.slice(i, i + 524288);
    if (Uint8Array.fromBase64) blocks.push(Uint8Array.fromBase64(chunk));
    else {
      const raw = atob(chunk), bytes = new Uint8Array(raw.length);
      for (let j = 0; j < raw.length; j++) bytes[j] = raw.charCodeAt(j);
      blocks.push(bytes);
    }
  }
  window.VIBRICS_FILES.set(name, URL.createObjectURL(new Blob(blocks, {type})));
  tag.remove();
  document.currentScript.remove();
}
"""
RESTORE = """
for (const kind of ['src','poster','href']) {
  const attr = 'data-offline-' + kind;
  for (const el of document.querySelectorAll('[' + attr + ']')) {
    const path = el.getAttribute(attr);
    if (el.hasAttribute('download')) el.download = path.split('/').pop();
    el.setAttribute(kind, window.VIBRICS_FILES.get(path));
    el.removeAttribute(attr);
  }
}
"""


def build(output, language="en"):
    if not (DOCS / 'index.html').is_file():
        raise SystemExit('Use the full repository to build the portable page.')
    if output.suffix.lower() != '.html' or output.resolve().is_relative_to(DOCS.resolve()):
        raise SystemExit('Choose an HTML path outside docs/.')
    if not download_current():
        raise SystemExit('Run python -m tools.build_download first.')
    cases = collect()
    recorded = json.loads(SCRIPT.read_text(encoding='utf-8').split('=', 1)[1].strip().removesuffix(';'))
    if recorded != cases:
        raise SystemExit('Refresh the gallery with python -m examples.gallery --build.')
    page = 'zh.html' if language == 'zh' else 'index.html'
    source = (DOCS / page).read_text(encoding='utf-8')
    source = re.sub(r' *<link rel="alternate" [^>]+>\n', '', source)
    source = re.sub(r'data-language href="[^"]+"', 'data-language href="#"', source)
    scripts = re.findall(r'<script defer src="([^"]+)"></script>', source)
    source = re.sub(r' *<script defer src="[^"]+"></script>\n', '', source)
    css = (DOCS / 'assets/style.css').read_text(encoding='utf-8')
    for path in (DOCS / 'fonts').glob('*.woff2'):
        css = css.replace('../fonts/' + path.name, 'data:font/woff2;base64,' +
                          base64.b64encode(path.read_bytes()).decode('ascii'))
    source = source.replace('<link rel="stylesheet" href="assets/style.css">', '<style>\n' + css + '</style>')
    resources = set()

    def local(match):
        kind, path = match.groups()
        if path.startswith(('#', 'https://', 'data:')):
            return match.group()
        resources.add(path)
        return f'data-offline-{kind}="{path}"'

    source = re.sub(r'(?<![-\w])(src|poster|href)="([^"]+)"', local, source)
    for spec in cases.values():
        resources.update((spec['source'], spec['cover']))
        if spec.get('rubric'):
            resources.add(spec['rubric'])
        for path in spec['files']:
            resources.update((path, str(Path(path).with_suffix('.jpg').as_posix())))
    head, end = source.split('</body>')
    with output.open('wb') as stream:
        def emit(value):
            stream.write(value.encode('utf-8'))
        emit(head + '<script>' + LOADER + '</script>\n')
        for name in sorted(resources):
            file = DOCS / name
            if not file.resolve().is_relative_to(DOCS.resolve()):
                raise ValueError(name)
            emit('<script type="application/octet-stream">')
            with file.open('rb') as resource:
                while chunk := resource.read(3 * 262144):
                    stream.write(base64.b64encode(chunk))
            emit('</script><script>unpack(' + json.dumps(name) + ', ' + json.dumps(MIME[file.suffix]) + ');</script>\n')
        emit('<script>' + RESTORE + '</script>\n')
        for script in scripts:
            body = (DOCS / script).read_text(encoding='utf-8')
            emit('<script>\n' + body.replace('</script', '<\\/script') + '\n</script>\n')
        emit('</body>' + end)
    print(f'{output.name} includes {len(resources)} local resources.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--language', choices=('en', 'zh'), default='en')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    default = 'Vibrics-zh.html' if args.language == 'zh' else 'Vibrics.html'
    build(args.output or Path(default), args.language)
