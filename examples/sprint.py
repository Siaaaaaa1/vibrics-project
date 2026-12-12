"""Inspect the original Figure 11 clips and their published outcomes offline."""

import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def inspect():
    manifest = json.loads((ROOT / 'examples/sprint.json').read_text(encoding='utf-8'))
    with (ROOT / 'docs/data/sprint.csv').open(encoding='utf-8', newline='') as stream:
        results = {row['id']: row for row in csv.DictReader(stream)}
    for clip in manifest['candidates']:
        path = (ROOT / 'examples' / clip['video']).resolve()
        with path.open('rb') as stream:
            digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        if digest != clip['sha256']:
            raise ValueError(f'Video checksum mismatch for {path.name}')
        yield path, results[clip['id']]


if __name__ == '__main__':
    print('Figure 11  |  APE + LTX 2.5  |  Reported scores, 0 to 100')
    print('Method           Fulfillment  Craft  Utility  Finish  Freeze')
    for path, row in inspect():
        print(f"{row['method']:<17}{row['fulfillment']:>11}  {row['craft']:>5}  "
              f"{row['utility']:>7}  {row['finish_crossing']:<6}  {row['freeze_frame']}")
    print('Three video checksums verified. Compare the clips at 10.5 seconds.')
    page = ROOT / 'docs/index.html'
    print(page.as_uri() + '#figure-11' if page.exists() else 'Open the clips in docs/media/.')
