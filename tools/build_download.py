"""Build the project page's self-contained Python download from tracked release inputs."""

import argparse
from pathlib import Path
from zipfile import ZIP_STORED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / 'docs/Vibrics-code.zip'
SOURCES = (
    'LICENSE', 'NOTICE', 'DATASET_LICENSE.md', 'CITATION.bib', 'CITATION.cff',
    'requirements.txt', 'vibrics.py', 'evaluation.py', 'runtime.py', 'rubric.py', 'refinement.py',
    'order_review/*.py', 'tools/*.py', 'tests/test_*.py', 'examples/*.py',
    'examples/paired_scores.csv', 'examples/rankings.csv', 'examples/request.json', 'examples/sprint.json',
    'docs/USAGE.md', 'docs/REPRODUCIBILITY.md', 'docs/data/*.csv', 'docs/data/README.md',
    'docs/assets/paper-data.js', 'docs/fonts/*-LICENSE.txt',
    'docs/media/initial.mp4', 'docs/media/free-form.mp4', 'docs/media/refined.mp4',
)


def contents():
    for pattern in SOURCES:
        for path in sorted(ROOT.glob(pattern)):
            yield 'Vibrics/' + path.relative_to(ROOT).as_posix(), path.read_bytes()
    yield 'Vibrics/README.md', (
        '# Vibrics\n\n[Paper](https://arxiv.org/abs/2612.12662) · '
        '[Usage](docs/USAGE.md) · [Reproducibility](docs/REPRODUCIBILITY.md)\n\n'
        'Run `python -m examples.sprint` with Python 3.11+ to inspect the Figure 11 case offline. '
        'See [the guide](docs/USAGE.md) for installation, live scoring and regeneration.\n'
    ).encode()


def build():
    with ZipFile(ARCHIVE, 'w') as archive:
        for name, content in contents():
            info = ZipInfo(name)
            info.external_attr = (0o100755 if name.endswith('/tools/happywan.py') else 0o100644) << 16
            archive.writestr(info, content, compress_type=ZIP_STORED)


def check():
    with ZipFile(ARCHIVE) as archive:
        expected = dict(contents())
        return (archive.namelist() == list(expected) and
                all(archive.read(name) == content for name, content in expected.items()))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    if parser.parse_args().check:
        if not check():
            raise SystemExit('Stale download. Run python -m tools.build_download.')
    else:
        build()
