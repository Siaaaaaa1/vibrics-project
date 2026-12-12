"""Offline protocol checks for the paper case, five-way ranks and full CLI."""

import csv
import io
import re
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from examples.prepare_demo import prepare as make_clips
from examples.sprint import inspect, ROOT
from order_review import prompts
from order_review.media import read, save
from tools import pipeline
from tools.alignment import alignment
from tools.refinement_ranks import summarize


class CaseTests(unittest.TestCase):
    def test_sprint(self):
        self.assertEqual([item['id'] for _, item in inspect()], ['initial', 'free-form', 'refined'])
        items = read(ROOT / 'examples/sprint.json')['candidates']
        original, freeform, refined = [clip['generator'] for clip in items]
        self.assertEqual(original['settings'], refined['settings'])
        self.assertEqual(freeform['settings'], refined['settings'])
        self.assertEqual(original['candidate_seed'], refined['seed'])
        self.assertEqual(freeform['seed'], refined['seed'])

    def test_fig11_manifest_pins_videos(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            save(path / 'manifest.json', {'candidates': [
                dict(id='candidate', video='manifest.json', sha256='wrong')
            ]})
            with self.assertRaisesRegex(ValueError, 'checksum'):
                pipeline.prepare(path / 'manifest.json', path / 'run', None)

    def test_expert_ties_and_averaging(self):
        rows = []
        for task, expert, labels in [('one','A',[1,2]), ('one','B',[1,1]),
                                     ('two','A',[2,1]), ('two','B',[2,1])]:
            for i, rating in enumerate(labels):
                rows.append(dict(task_id=task, expert=expert, candidate_id=i, prediction=i, rating=rating))
        scores = alignment(rows)
        self.assertEqual(scores['average']['ordering_accuracy'], 0.5)
        self.assertEqual(scores['mean_expert_accuracy'], 0.25)
        self.assertEqual(scores['valid_requests'], {'A': 2, 'B': 1})

    def test_five_way_tied_first(self):
        with (ROOT / 'examples/rankings.csv').open() as stream:
            rows = list(csv.DictReader(stream))
        result = summarize(rows)['methods']
        self.assertEqual(result['Vibrics-Refine'], dict(mean_rank=1.25, top1_pct=75))
        self.assertEqual(sum(row['top1_pct'] for row in result.values()), 100)
        for broken in (rows[:-1], rows + rows[:1], rows[:5], [dict(rows[0], method='Initial'), *rows[1:]]):
            with self.assertRaises(ValueError):
                summarize(broken)


def model(key, name, prompt, parts, validate):
    """Stand in for provider I/O only. Run all the real response validators."""
    if prompt == prompts.PLAN:
        value = dict(experience='Transition', latitude='Color', priorities=['onset', 'duration'])
    elif prompt == prompts.CRITIC:
        value = dict(experience='Transition', decisive='1 s', boundary='Clarity', uncertainty='Low', score=7)
    elif prompt in (prompts.FINAL, prompts.ADJUDICATE):
        ids = sorted(set(re.findall(r'V[0-9a-f]{12}', str(parts))))
        value = dict(rows=[dict(id=name, score=7, comparison_rank=i+1, reason='Transition', uncertainty='Low')
                           for i, name in enumerate(ids)])
    elif 'criteria array' in prompt:
        spec = dict(acceptance='Turns white', evidence='Timeline')
        value = dict(criteria=[dict(requirement='Display lights up', source='display',
                                     stages=dict(prompt=spec, video=dict(spec, channel='visual')))])
    elif prompt.startswith(('Locate evidence', 'Use the diagnostic')):
        value = dict(times=[0.2, 1.2], reason='Before and after')
    elif prompt.startswith('Judge exactly'):
        value = dict(status='met', evidence=['Display lights up'], reason='Transition')
    elif prompt.startswith('Judge the supplied'):
        value = dict(status='scored', score=8, evidence=['Clear'], reason='Visible')
    elif prompt.startswith('Refine the previous'):
        value = dict(rationale='Show the onset', setup='Dark screen',
                     events=[dict(start_s=0, end_s=2, action='Light up', shot='Static', audio='Silence')])
    else:
        raise AssertionError(prompt)
    validate(value)
    return dict(data=value, receipt='offline-test')


@unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'FFmpeg required')
class PipelineTests(unittest.TestCase):
    def test_clip_to_comparison_and_resume(self):
        with tempfile.TemporaryDirectory() as folder, redirect_stdout(io.StringIO()):
            base = Path(folder)
            manifest = read(ROOT / 'examples/request.json')
            manifest['candidates'][0]['generator']['candidate_seed'] = 138
            make_clips(base)
            save(base / 'request.json', manifest)
            adapter = base / 'adapter'
            adapter.write_text('#!/bin/sh\ncp "$(dirname "$0")/static.mp4" "$2"\n')
            adapter.chmod(0o700)
            out = base / 'runs'
            args = [str(base / 'request.json'), '--out', str(out),
                    '--refine', 'demo', '--generator-command', str(adapter)]
            with patch.dict('os.environ', DASHSCOPE_API_KEY='test'), \
                    patch('runtime.decide', model), patch('order_review.cli.decide', model), \
                    patch('order_review.media.observe', return_value={'observation':'screen', 'receipt':'test'}), \
                    patch('requests.post', side_effect=AssertionError('Unexpected network request')):
                pipeline.main(args)
                with patch('runtime.decide', side_effect=AssertionError('Unexpected re-evaluation')):
                    pipeline.main(args)
            self.assertEqual(len(read(out / 'order/ranking.json')['rows']), 2)
            self.assertEqual(read(out / 'refinement/generation_input.json')['generator']['seed'], 138)
            self.assertEqual(read(out / 'refinement/comparison.json')['rubric_sha256'],
                             read(out / 'rubric/standard.json')['rubric_sha256'])
