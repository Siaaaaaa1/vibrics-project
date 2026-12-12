import csv
import hashlib
import io
import json
from pathlib import Path

from . import prompts
from .media import audio_reference, cached, evidence, image_part, read, save, sha
from .provider import decide


def text(value):
    return {'type': 'input_text', 'text': json.dumps(value, ensure_ascii=False)}


def strings(obj, *fields):
    if not isinstance(obj, dict) or any(not isinstance(obj.get(f), str) or not obj[f].strip() for f in fields):
        raise ValueError('Missing text fields: ' + ', '.join(fields))


def grade(obj):
    s = obj['score']
    if type(s) not in (int, float) or not 0 <= s <= 10 or s * 2 != int(s * 2):
        raise ValueError('score must be a number on the 0–10 half-point scale')


def validate_plan(obj):
    strings(obj, 'experience', 'latitude')
    priorities = obj['priorities']
    if not isinstance(priorities, list) or len(priorities) not in (2, 3) or not all(isinstance(s, str) and s.strip() for s in priorities):
        raise ValueError('priorities must contain 2 or 3 nonempty strings')


def validate_critic(obj):
    strings(obj, 'experience', 'decisive', 'boundary', 'uncertainty')
    grade(obj)


def ranking_check(ids):
    def validate(obj):
        rows = obj['rows']
        if not isinstance(rows, list) or sorted(r['id'] for r in rows) != sorted(ids):
            raise ValueError('Expected these IDs exactly once: ' + ', '.join(ids))
        for row in rows:
            strings(row, 'id', 'reason', 'uncertainty')
            grade(row)
            if type(row.get('comparison_rank')) is not int or row['comparison_rank'] < 1:
                raise ValueError('comparison_rank must be a positive integer')
        ordered = sorted(rows, key=lambda row: (-row['score'], row['comparison_rank']))
        for ahead, behind in zip(ordered, ordered[1:]):
            if (ahead['comparison_rank'] > behind['comparison_rank'] or
                    ahead['score'] > behind['score'] and ahead['comparison_rank'] == behind['comparison_rank']):
                raise ValueError('Comparison ranks must respect overall scores')
    return validate


def load_task(path):
    raw, base = read(path), path.parent
    strings(raw, 'task_id', 'request')
    from evaluation import load_report
    from rubric import load_standard, source_identity

    assets = [base / path for path in raw.get('references', [])]
    if not raw.get('standard'):
        raise ValueError('Holistic evaluation requires a shared frozen rubric')
    standard_path = base / raw['standard']
    standard = load_standard(standard_path)
    if standard['task_id'] != raw['task_id'] or standard['source'] != source_identity(raw['request'], assets):
        raise ValueError('Frozen rubric differs from this request or references')

    task = dict(request=raw['request'], criteria=standard['criteria'], rubric_sha256=standard['rubric_sha256'])
    clips, ids = {}, set()
    for candidate in raw['candidates']:
        strings(candidate, 'id', 'video', 'report')
        video = base / candidate['video']
        digest = sha(video)
        if digest in standard.get('construction_sha256', []):
            raise ValueError('A scored candidate was used during rubric construction')
        alias = 'V' + digest[:12]
        if alias in clips or candidate['id'] in ids:
            raise ValueError('Duplicate video bytes or candidate ID')
        ids.add(candidate['id'])
        report = load_report(base / candidate['report'], standard_path, candidate_id=candidate['id'],
                             video=video, candidate=candidate)
        clips[alias] = dict(id=candidate['id'], video=video, sha=digest, facts=report['judgments'],
                            structured_utility=report['scores']['utility'])
    if not clips:
        raise ValueError('Empty cohort')
    return raw['task_id'], task, assets, clips


def reference_parts(assets, out, a, key):
    parts = []
    for index, path in enumerate(assets):
        parts.append(text(f'Reference {index+1}'))
        ext = path.suffix.lower()
        if ext in {'.md', '.txt', '.json', '.csv'}:
            parts.append(text(path.read_text(encoding='utf-8-sig')))
        elif ext in {'.jpg', '.jpeg', '.png', '.webp', '.bmp'}:
            parts.append(image_part(path))
        elif ext in {'.mp3', '.wav', '.m4a', '.aac', '.flac', '.ogg', '.opus'}:
            observations = cached(out / f'reference_{index}.json',
                                  lambda: audio_reference(path, a.ffmpeg, key, a.media_model))
            parts.append(text(observations))
        elif ext in {'.mp4', '.mov', '.webm', '.mkv'}:
            dest = out / f'reference_{index}'
            parts.extend([text(evidence(path, dest, a.ffmpeg, key, a.media_model)), image_part(dest / 'overview.jpg')])
        else:
            raise ValueError(f'Unsupported reference format {ext}; supply an explicit text or media derivative.')
    return parts


def signature(qid, task, assets, clips, a):
    return dict(implementation={p.name:sha(p) for p in sorted(Path(__file__).parent.glob('*.py'))},
                task_id=qid, task=task, references=[sha(p) for p in assets],
                model=a.model, media_model=a.media_model,
                clips={alias:{k:v for k,v in c.items() if k != 'video'} for alias,c in sorted(clips.items())})


def export(out, rows):
    buf = io.StringIO(newline='')
    writer = csv.DictWriter(buf, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    tmp = out / 'scores.csv.tmp'
    tmp.write_text(buf.getvalue(), encoding='utf-8-sig')
    tmp.replace(out / 'scores.csv')


def decisions(rows):
    return {row['id']: (row['score'], row['comparison_rank']) for row in rows}


def run(a, key):
    qid, task, assets, clips = load_task(a.manifest.resolve())
    out = a.out
    config = signature(qid, task, assets, clips, a)
    if cached(out / 'run.json', lambda: config) != config:
        raise ValueError('Inputs, implementation or models changed. Choose a fresh output directory.')
    if (out / 'ranking.json').exists():
        export(out, read(out / 'ranking.json')['rows'])
        return out / 'scores.csv'
    refs = reference_parts(assets, out, a, key)
    def ask(file, prompt, parts, validate):
        return cached(out / file, lambda: decide(key, a.model, prompt, parts, validate))['data']
    plan = ask('plan.json', prompts.PLAN, [text(task), *refs], validate_plan)
    common = [text(task), *refs, text({'frozen_plan':plan})]
    packets, reviews = {}, {}
    for alias, clip in sorted(clips.items()):
        dest = out / alias
        witness = cached(dest / 'evidence.json', lambda: evidence(clip['video'], dest, a.ffmpeg, key, a.media_model))
        overview = image_part(dest / 'overview.jpg')
        material = [text(dict(id=alias, observation=witness, rubric_findings=clip['facts'])), overview]
        review = ask(Path(alias) / 'critic.json', prompts.CRITIC, [*common, *material], validate_critic)
        packets[alias] = [*material, text(dict(id=alias, independent_review=review))]
        reviews[alias] = review
        print(f'{alias} independent review complete', flush=True)
    ids = sorted(clips)
    def panel(file, order, prompt, extra=()):
        return ask(file, prompt, [*common, *(part for i in order for part in packets[i]), *extra],
                   ranking_check(ids))['rows']
    forward = panel('forward.json', ids, prompts.FINAL)
    final, mode = forward, 'single'
    if len(ids) > 1:
        reverse = panel('reverse.json', ids[::-1], prompts.FINAL)
        if decisions(forward) == decisions(reverse):
            mode = 'two_orders_agree'
        else:
            by_content = sorted(ids, key=lambda i:hashlib.sha256(('adjudicate'+i).encode()).digest())
            final = panel('adjudication.json', by_content, prompts.ADJUDICATE,
                          [text({'first_review': forward, 'second_review': reverse})])
            mode = 'adjudicated'
    rows = []
    utility_by_rank = {}
    for row in final:
        group = row['score'], row['comparison_rank']
        utility_by_rank.setdefault(group, []).append(clips[row['id']]['structured_utility'])

    def rank_key(row):
        group = row['score'], row['comparison_rank']
        utility = clips[row['id']]['structured_utility']
        return -group[0], group[1], -utility if None not in utility_by_rank[group] else 0.0

    for row in sorted(final, key=rank_key):
        i = row['id']
        rows.append(dict(task_id=qid, id=clips[i]['id'], alias=i, rating_rank=1+sum(r['score']>row['score'] for r in final),
                         comparison_rank=1 + sum(rank_key(other) < rank_key(row) for other in final),
                         final_score=row['score'], critic_score=reviews[i]['score'],
                         utility=clips[i]['structured_utility'],
                         reason=row['reason'], uncertainty=row['uncertainty']))
    save(out / 'ranking.json', dict(task_id=qid, mode=mode, rows=rows))
    export(out, rows)
    return out / 'scores.csv'

