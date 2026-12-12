"""Check the floating market clips and inspect the supplemental run offline."""
import hashlib
import json
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / 'docs' / 'data'


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def inspect():
    archive = read(DATA / 'market.json')
    demo = read(DATA / 'happywan.json')
    rubric = read(DATA / demo['standard'])
    body = {k: v for k, v in rubric.items() if k != 'rubric_sha256'}
    digest = hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False, allow_nan=False).encode()).hexdigest()
    if digest != rubric['rubric_sha256'] or digest != demo['public_rubric_sha256']:
        raise ValueError('The public rubric has changed')
    if not archive['request'] == demo['request'] == rubric['source']['request']:
        raise ValueError('The examples must use the same request')
    for clip in archive['clips'] + demo['candidates']:
        path = DATA / clip['video']
        with path.open('rb') as stream:
            digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        if clip['sha256'] != digest:
            raise ValueError(f'Video checksum mismatch for {path}')
    return demo, rubric


if __name__ == '__main__':
    if not (DATA / 'happywan.json').is_file() or not (DATA.parent / 'media/market').is_dir():
        raise SystemExit('Use the full repository for this example. The small download contains the sprint clips.')
    demo, rubric = inspect()
    print('Five video checksums and the public rubric verified.')
    print('HappyWan  |  Supplemental run  |  Automated judgments')
    print('ID     Direct        Refined                 Requirement')
    for row in rubric['criteria']:
        result = demo['video_judgments'][row['id']]
        print(f"{row['id']:<6} {result['initial']:<13} {result['refined']:<23} {row['requirement']}")
    print(demo['review_note'])
    print((DATA.parent / 'index.html').as_uri() + '#happywan')
