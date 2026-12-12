"""Evaluate, diagnose, and refine a video generation pipeline."""

import argparse
import fcntl
from hashlib import sha256
from pathlib import Path
import shutil
import subprocess

from evaluation import evaluate, evaluation_inputs, load_report
from order_review.media import read, save, sha
from refinement import compare, propose
from rubric import ROLE_MODELS, build_standard, load_standard, require_text, source_identity
from runtime import Runtime


def paths(base, values):
    return [(base / path).resolve() for path in values]


def bind(path, value):
    if path.exists():
        if read(path) != value:
            raise ValueError(f'{path.name} differs from this run. Choose a new output directory.')
    else:
        save(path, value)


def implementation():
    root = Path(__file__).resolve().parent
    code = sorted([*root.glob('*.py'), *(root / 'order_review').glob('*.py')])
    return {str(path.relative_to(root)): sha256(path.read_bytes()).hexdigest() for path in code}


def score(runtime, standard_path, standard, candidate, video, references, output, workers):
    if output.exists():
        return load_report(output, standard_path, candidate_id=candidate['id'], video=video, candidate=candidate)
    report = evaluate(runtime, standard, candidate, video, references, output.stem + '_media', workers)
    save(output, report)
    return report


def run(args):
    runtime = Runtime(args.out, args.ffmpeg, args.ffprobe)
    if args.mode == 'order':
        from order_review.cli import run as order

        args.model = ROLE_MODELS['holistic']
        args.media_model = runtime.media_model
        return order(args, runtime.key)

    manifest = read(args.manifest)
    base = args.manifest.resolve().parent
    task_id = require_text(manifest.get('task_id'), 'task_id')
    request = require_text(manifest.get('request'), 'request')
    references = paths(base, manifest.get('references', []))
    construction = paths(base, manifest.get('construction_videos', []))
    candidates = manifest.get('candidates', [])
    source = source_identity(request, references)
    if args.mode == 'rubric':
        construction_hashes = [sha(path) for path in construction]
        if set(construction_hashes) & {sha(base / row['video']) for row in candidates}:
            raise ValueError('Construction videos must be disjoint from scored candidates')
        output = args.out / 'standard.json'
        bind(args.out / 'build_input.json', dict(
            task_id=task_id, source=source, construction=construction_hashes,
            models=ROLE_MODELS, implementation=implementation(),
        ))
        if output.exists():
            load_standard(output)
            return output
        observations = [dict(sha256=digest, observations=runtime.video(path, f'construction_{index}'))
                        for index, (path, digest) in enumerate(zip(construction, construction_hashes))]
        standard = build_standard(task_id, request, references, runtime.references(references),
                                  runtime.model, observations)
        save(output, standard)
        return output

    standard_path = (base / require_text(manifest.get('standard'), 'standard')).resolve()
    standard = load_standard(standard_path)
    if standard['task_id'] != task_id or standard['source'] != source:
        raise ValueError('Frozen rubric differs from the original request or references')
    if not candidates:
        raise ValueError('Provide at least one candidate')
    identifiers = [require_text(row.get('id'), 'candidate id') for row in candidates]
    if len(identifiers) != len(set(identifiers)):
        raise ValueError('Candidate identifiers must be unique')
    if args.mode == 'refine' and args.candidate not in identifiers:
        raise ValueError('Refinement requires the ID of an existing candidate')
    if args.mode == 'refine' and f'{args.candidate}:refined' in identifiers:
        raise ValueError('The refined candidate ID already exists')
    records = [(row, (base / row['video']).resolve()) for row in candidates
               if args.mode == 'evaluate' or row['id'] == args.candidate]
    video_hashes = [sha(path) for _, path in records]
    if set(video_hashes) & set(standard.get('construction_sha256', [])):
        raise ValueError('Construction videos must be disjoint from scored candidates')
    bind(args.out / 'run_input.json', dict(
        mode=args.mode, task_id=task_id, rubric_sha256=standard['rubric_sha256'],
        candidates=[dict(manifest=evaluation_inputs(row), video_sha256=digest) for (row, _), digest in zip(records, video_hashes)],
        models=ROLE_MODELS, implementation=implementation(),
    ))
    materials = runtime.references(references)
    if args.mode == 'evaluate':
        result = {}
        for index, (candidate, path) in enumerate(records, 1):
            report_path = args.out / f'candidate_{index:03d}.json'
            report = score(runtime, standard_path, standard, candidate, path, materials, report_path, args.workers)
            result[candidate['id']] = dict(path=report_path.name, scores=report['scores'])
        output = args.out / 'evaluation.json'
        save(output, result)
        return output

    candidate, video = records[0]
    require_text(candidate.get('prompt'), 'initial prompt')
    generator = candidate.get('generator')
    if not isinstance(generator, dict) or not isinstance(generator.get('settings'), dict):
        raise ValueError('Refinement requires the original generator and settings')
    require_text(generator.get('name'), 'generator name')
    # Some hosted backends do not expose a seed parameter. Record that explicitly.
    unseeded = generator.get('seed_control') == 'unavailable'
    if unseeded and ('seed' in generator or 'candidate_seed' in generator):
        raise ValueError('Do not supply seeds when seed control is unavailable')
    if not unseeded and type(generator.get('seed')) is not int:
        raise ValueError('Refinement requires the original integer seed')
    # The five regeneration methods share a candidate seed. It can differ from
    # the seed of the initial video, which is excluded from their ranking.
    generator = generator.copy()
    if not unseeded:
        generator['seed'] = generator.pop('candidate_seed', generator['seed'])
        if type(generator['seed']) is not int:
            raise ValueError('The regeneration seed must be an integer')
    archived = candidate.get('report')
    if archived:
        before = load_report(base / archived, standard_path, candidate_id=candidate['id'], video=video,
                             candidate=candidate)
    else:
        before = score(runtime, standard_path, standard, candidate, video, materials,
                       args.out / 'initial.json', args.workers)
    proposal_path = args.out / 'production_plan.json'
    if proposal_path.exists():
        proposal = read(proposal_path)
    else:
        proposal = propose(runtime, standard, candidate, video, materials, before, generator, 'refinement_media')
        save(proposal_path, proposal)
    generator_input = args.out / 'generation_input.json'
    bind(generator_input, dict(prompt=proposal['prompt'], generator=generator,
                               references=[str(path) for path in references]))
    if args.generator_command is None:
        return proposal_path

    executable = shutil.which(args.generator_command)
    if not executable:
        raise ValueError('Generator command is not an executable')
    bind(args.out / 'generation_command.json', dict(path=executable, sha256=sha(Path(executable))))
    result_video = args.out / 'refined.mp4'
    receipt_path = args.out / 'generation_result.json'
    if receipt_path.exists():
        if read(receipt_path)['video_sha256'] != sha(result_video):
            raise ValueError('Regenerated video differs from its recorded checksum')
    else:
        temporary = args.out / 'refined.pending.mp4'
        temporary.unlink(missing_ok=True)
        subprocess.run([executable, str(generator_input.resolve()), str(temporary.resolve())], check=True)
        runtime.properties(temporary)
        temporary.replace(result_video)
        save(receipt_path, dict(video_sha256=sha(result_video)))
    revised = dict(id=f'{candidate["id"]}:refined', video=str(result_video.resolve()),
                   prompt=proposal['prompt'], generator=generator)
    if sha(result_video) in standard.get('construction_sha256', []):
        raise ValueError('A regenerated video overlaps rubric construction inputs')
    after = score(runtime, standard_path, standard, revised, result_video, materials,
                  args.out / 'refined.json', args.workers)
    output = args.out / 'comparison.json'
    save(output, compare(before, after))
    return output


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest='mode', required=True)
    for mode, description in (
        ('rubric', 'Build the frozen request rubric'),
        ('evaluate', 'Score candidates and diagnose failures'),
        ('order', 'Compare candidate videos holistically'),
        ('refine', 'Produce a diagnosis-guided revision'),
    ):
        command = modes.add_parser(mode, help=description)
        command.add_argument('manifest', type=Path)
        command.add_argument('--out', type=Path, required=True)
        command.add_argument('--ffmpeg', default='ffmpeg')
        command.add_argument('--ffprobe', default='ffprobe')
        command.add_argument('--workers', type=int, default=4)
        if mode == 'refine':
            command.add_argument('--candidate', required=True)
            command.add_argument('--generator-command', help='executable receiving generation-input JSON and output MP4')
    args = parser.parse_args(argv)
    if args.workers < 1:
        parser.error('--workers must be positive')
    try:
        args.out.mkdir(parents=True, exist_ok=True)
        with (args.out / '.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            print(run(args))
        return 0
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        parser.exit(1, f'vibrics: {error}\n')


if __name__ == '__main__':
    raise SystemExit(main())
