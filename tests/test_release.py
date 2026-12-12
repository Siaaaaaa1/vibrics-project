"""Credential-free release checks using synthetic fixtures and published tables."""
import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from evaluation import evaluation_inputs
from examples.offline_demo import demo
from order_review.cli import load_task
from order_review.media import save, sha
from rubric import CRAFT, fingerprint, seal, source_identity
from tools.alignment import per_request
from tools.build_site_data import build, ROOT


class ReleaseTests(unittest.TestCase):
    def test_offline_example(self):
        with TemporaryDirectory() as directory:
            initial, revised = demo(Path(directory))
            self.assertEqual(initial['scores']['utility'], 0.4)
            self.assertEqual(revised['scores']['utility'], 0.9)
            self.assertEqual(initial['diagnostics']['requirements'][0]['action'], 'revise_realization')

    def test_holistic_rejects_changed_candidate_prompt(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            video = root / 'video.mp4'
            video.write_bytes(b'synthetic bytes for identity test only')
            request = 'A display lights up.'
            standard = seal(dict(task_id='example', source=source_identity(request, []),
                                 criteria=[dict(id='R001', requirement=request, source=request,
                                                stages={'video': dict(channel='visual', acceptance='Dark to lit', evidence='Frames')})],
                                 craft_dimensions={key: list(items) for key, items in CRAFT.items()}))
            save(root / 'standard.json', standard)
            candidate = dict(id='a', video='video.mp4', prompt='The display lights up.', report='report.json')
            report = dict(task_id='example', candidate_id='a', rubric_sha256=standard['rubric_sha256'],
                          video_sha256=sha(video), candidate_inputs=fingerprint(evaluation_inputs(candidate)),
                          judgments=[], scores={'utility': 0.5})
            save(root / 'report.json', dict(report, report_sha256=fingerprint(report)))
            manifest = dict(task_id='example', request=request, references=[], standard='standard.json', candidates=[candidate])
            save(root / 'request.json', manifest)
            load_task(root / 'request.json')
            candidate['prompt'] = 'The display is already illuminated.'
            save(root / 'request.json', manifest)
            with self.assertRaisesRegex(ValueError, 'Candidate evaluation inputs changed'):
                load_task(root / 'request.json')

    def test_alignment_prediction_ties_are_incorrect(self):
        self.assertEqual(per_request([(1, 1), (1, 2)])['ordering_accuracy'], 0.0)
        self.assertIsNone(per_request([(1, 1), (2, 1)])['ordering_accuracy'])

    def test_benchmark_categories_and_examples(self):
        with (ROOT / 'data/composition.csv').open(newline='', encoding='utf-8') as stream:
            composition = list(csv.DictReader(stream))
        with (ROOT / 'data/requests.csv').open(newline='', encoding='utf-8') as stream:
            examples = {r['id']: r for r in csv.DictReader(stream)}
        self.assertEqual(len(examples), 16)
        self.assertEqual(set(examples), {r['example_id'] for r in composition if r['example_id']})
        for dimension, size in [('input_type', 8), ('scenario', 15), ('action', 3), ('attached_media', 7)]:
            rows = [row for row in composition if row['dimension'] == dimension]
            self.assertEqual(len({r['category'] for r in rows}), size)
            total = 172 if dimension == 'attached_media' else 240
            self.assertEqual(sum(int(row['count']) for row in rows), total)
            for row in rows:
                self.assertEqual(row['share_pct'], f"{int(row['count']) * 100 / total:.2f}")
                if dimension != 'attached_media':
                    self.assertEqual(examples[row['example_id']][dimension], row['category'])

    def test_aggregate_matrix_and_site_data(self):
        with (ROOT / 'data/pipelines.csv').open(newline='', encoding='utf-8') as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(len(rows), 50)
        self.assertEqual(len({(r['subset'], r['generator'], r['prompt_source']) for r in rows}), 50)
        self.assertTrue(all(not r['human'] for r in rows if r['subset'] == 'full_240'))
        for row in rows:
            self.assertLessEqual(abs((float(row['fulfillment']) + float(row['craft'])) / 2 - float(row['utility'])), 0.011)
        self.assertEqual((ROOT / 'assets/paper-data.js').read_text(encoding='utf-8'), build())


if __name__ == '__main__':
    unittest.main()
