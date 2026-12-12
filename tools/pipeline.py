"""Build one rubric, score a request, order its videos and optionally refine one."""

import argparse
from pathlib import Path

import vibrics
from order_review.media import read, sha
from rubric import require_text


def prepare(source, out, candidate):
    source = source.resolve()
    manifest = read(source)
    base = source.parent
    for field in ('references', 'construction_videos'):
        manifest[field] = [str((base / name).resolve()) for name in manifest.get(field, [])]
    clips = manifest.get('candidates', [])
    if not clips:
        raise ValueError('Provide at least one candidate')
    ids, hashes = set(), set()
    for clip in clips:
        name = require_text(clip.get('id'), 'candidate ID')
        path = (base / clip['video']).resolve()
        digest = sha(path)
        if digest != clip.get('sha256', digest):
            raise ValueError(f'Video checksum mismatch for {name}')
        if name in ids or digest in hashes:
            raise ValueError('Holistic review requires distinct candidate IDs and videos')
        ids.add(name)
        hashes.add(digest)
        clip['video'] = str(path)
        clip.pop('report', None)
    if candidate is not None and candidate not in ids:
        raise ValueError('Unknown refinement candidate')
    # The orchestrator always builds its own rubric. The staged CLI also accepts a supplied one.
    manifest['standard'] = 'rubric/standard.json'
    out.mkdir(parents=True, exist_ok=True)
    input_path = out / 'inputs.json'
    vibrics.bind(input_path, manifest)
    return manifest, input_path


def pipeline(args):
    out = args.out.resolve()
    manifest, path = prepare(args.manifest, out, args.refine)

    def stage(mode, folder, *extra):
        vibrics.main([mode, str(path), '--out', str(out / folder), '--workers', str(args.workers),
                      '--ffmpeg', args.ffmpeg, '--ffprobe', args.ffprobe, *extra])

    stage('rubric', 'rubric')
    stage('evaluate', 'evaluation')
    results = read(out / 'evaluation/evaluation.json')
    for clip in manifest['candidates']:
        clip['report'] = 'evaluation/' + results[clip['id']]['path']
    path = out / 'scored.json'
    vibrics.bind(path, manifest)
    stage('order', 'order')
    if args.refine is not None:
        extra = ['--generator-command', args.generator_command] if args.generator_command else []
        stage('refine', 'refinement', '--candidate', args.refine, *extra)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', type=Path)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--refine', metavar='ID', help='also revise this candidate')
    parser.add_argument('--generator-command', help='executable adapter for regeneration and re-evaluation')
    parser.add_argument('--workers', type=int, default=4)
    parser.add_argument('--ffmpeg', default='ffmpeg')
    parser.add_argument('--ffprobe', default='ffprobe')
    args = parser.parse_args(argv)
    if args.generator_command and not args.refine:
        parser.error('--generator-command requires --refine ID')
    try:
        pipeline(args)
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.error(str(error))


if __name__ == '__main__':
    main()
