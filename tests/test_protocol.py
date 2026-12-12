import json
from pathlib import Path
import tempfile
import unittest

from evaluation import diagnose, programmatic, structured_scores, validate_judgment
from order_review.cli import ranking_check
from order_review.media import save
from refinement import compile_prompt, validate_plan
from rubric import CRAFT, load_standard, seal, source_identity


class ProtocolTests(unittest.TestCase):
    def test_fulfillment_craft_and_utility(self):
        rows = [
            dict(stage='video', axis='fulfillment', status='met'),
            dict(stage='video', axis='fulfillment', status='not_met'),
            dict(stage='video', axis='fulfillment', status='not_applicable'),
            dict(stage='prompt', axis='fulfillment', status='not_met'),
            dict(stage='process', axis='fulfillment', status='not_met'),
            dict(stage='video', axis='craft', dimension='rendering_quality', status='scored', score=0),
            dict(stage='video', axis='craft', dimension='rendering_quality', status='scored', score=10),
            dict(stage='video', axis='craft', dimension='visual_composition', status='scored', score=8),
        ]
        result = structured_scores(rows)
        self.assertEqual(result['fulfillment'], 0.5)
        self.assertEqual(result['craft'], 0.65)
        self.assertAlmostEqual(result['utility'], 0.575)
        rows[1]['status'] = 'insufficient_evidence'
        self.assertIsNone(structured_scores(rows)['utility'])

    def test_missing_required_element_and_measured_delivery(self):
        with self.assertRaises(ValueError):
            validate_judgment(dict(status='not_applicable', reason='The logo was missing.', evidence=[]))
        test = dict(metric='duration_s', operator='min', value=6)
        self.assertEqual(programmatic(test, {'duration_s': 5})['status'], 'not_met')
        self.assertEqual(programmatic(test, {})['status'], 'insufficient_evidence')

    def test_frozen_rubric_detects_mutation(self):
        base = dict(
            task_id='video', source=source_identity('The sign lights up.', []),
            criteria=[dict(id='R001', requirement='The sign lights up.', source='Original request',
                           stages={'video': dict(channel='visual', acceptance='Dark to lit',
                                                 evidence='A timestamped transition')})],
            craft_dimensions={name: list(items) for name, items in CRAFT.items()},
        )
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'standard.json'
            standard = seal(base)
            save(path, standard)
            self.assertEqual(load_standard(path), standard)
            path.write_text(json.dumps(dict(standard, task_id='different')))
            with self.assertRaisesRegex(ValueError, 'checksum'):
                load_standard(path)

    def test_cross_stage_diagnosis(self):
        rows = [
            dict(criterion_id='R001', stage='prompt', axis='fulfillment', status='met'),
            dict(criterion_id='R001', stage='process', axis='fulfillment', status='insufficient_evidence'),
            dict(criterion_id='R001', stage='video', axis='fulfillment', status='not_met'),
        ]
        self.assertEqual(diagnose(rows)['requirements'][0]['action'], 'revise_realization')

    def test_holistic_ties_can_have_different_ranks(self):
        rows = [dict(id=identifier, score=7, comparison_rank=rank, reason='Evidence', uncertainty='Limited')
                for identifier, rank in [('A', 1), ('B', 2)]]
        ranking_check(['A', 'B'])(dict(rows=rows))

    def test_refinement_preserves_temporal_plan(self):
        plan = dict(rationale='Restore the transition.', setup='A dark display.',
                    events=[dict(start_s=0, end_s=3, action='The display lights up.', shot='Close-up.',
                                 audio='Silence.')])
        validate_plan(plan, 3)
        self.assertIn('0–3 s.', compile_prompt(plan))
        with self.assertRaises(ValueError):
            validate_plan(plan, 2)


if __name__ == '__main__':
    unittest.main()
