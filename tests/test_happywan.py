"""Offline tests for the optional text-to-video example and its provider mode."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import MagicMock, patch

import requests

from order_review.provider import decision_request
from refinement import compile_prompt, validate_plan
from tools.happywan import payload, render


class AdapterTests(unittest.TestCase):
    def setUp(self):
        self.spec = dict(prompt='Pass under the arch.', references=[], generator=dict(
            name='happywan', seed_control='unavailable',
            settings=dict(reference_task_type='auto', resolution='720P', ratio='16:9',
                          audio=True, duration_s=10)))
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.source = Path(tmp.name) / 'input.json'
        self.target = Path(tmp.name) / 'pending.mp4'
        self.source.write_text(json.dumps(self.spec), encoding='utf-8')

    def test_explicit_settings_and_unavailable_seed(self):
        request = payload(self.spec)
        self.assertEqual(request['input']['prompt'], self.spec['prompt'])
        self.assertEqual(request['parameters']['duration'], 10)
        self.assertNotIn('duration_s', request['parameters'])
        self.assertIn('duration_s', self.spec['generator']['settings'])
        for field in ('seed', 'candidate_seed'):
            with self.subTest(field=field), self.assertRaises(ValueError):
                payload(dict(self.spec, generator={**self.spec['generator'], field: 1}))
        with self.assertRaises(ValueError):
            payload(dict(self.spec, references=['one.jpg']))

    @patch.dict(os.environ, DASHSCOPE_API_KEY='test')
    @patch('tools.happywan.requests.post', side_effect=requests.Timeout)
    def test_unconfirmed_post_is_never_repeated(self, post):
        with self.assertRaises(requests.Timeout):
            render(self.source, self.target)
        with self.assertRaisesRegex(ValueError, 'unconfirmed'):
            render(self.source, self.target)
        post.assert_called_once()

    @patch.dict(os.environ, DASHSCOPE_API_KEY='test')
    @patch('tools.happywan.requests.get')
    @patch('tools.happywan.requests.post')
    def test_resume_and_reject_changed_request(self, post, get):
        post.return_value.json.return_value = {'output': {'task_id': 'example'}}
        result, media = MagicMock(), MagicMock()
        result.json.return_value = {'output': {'task_status': 'SUCCEEDED', 'video_url': 'https://example.org/clip'}}
        media.__enter__.return_value.iter_content.return_value = [b'a', b'b']
        get.side_effect = [requests.Timeout(), result, media]
        with self.assertRaises(requests.Timeout):
            render(self.source, self.target)
        render(self.source, self.target)
        self.assertEqual(self.target.read_bytes(), b'ab')
        self.assertNotIn('headers', get.call_args.kwargs)
        self.source.write_text(json.dumps(dict(self.spec, prompt='Another scene.')), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'Changed inputs'):
            render(self.source, self.target)
        post.assert_called_once()

    @patch.dict(os.environ, VIBRICS_DECISION_API='chat')
    @patch('order_review.provider.post')
    def test_chat_preserves_text_and_image(self, post):
        post.return_value = dict(id='example', choices=[{'message': {'content': '{}'}}])
        parts = [dict(type='input_text', text='Look here.'), dict(type='input_image', image_url='data:image/jpeg;base64,AA==')]
        self.assertEqual(decision_request('test', 'model', 'Judge.', parts), ('example', '{}'))
        endpoint, _, body, _ = post.call_args.args
        self.assertEqual(endpoint, '/chat/completions')
        self.assertEqual(body['messages'][1]['content'], [
            dict(type='text', text='Look here.'),
            dict(type='image_url', image_url={'url': parts[1]['image_url']})])

    def test_timed_plan_keeps_all_setup_directions(self):
        plan = dict(rationale='Give the reveal time.', setup=dict(global_scene='Canal.', subjects=['Boats.', 'Vendors.']),
                    events=[dict(start_s=8, end_s=10, action='Rise.', shot='Aerial.', audio='Water.')])
        validate_plan(plan, 10)
        self.assertEqual(compile_prompt(plan), 'Global scene. Canal.\nSubjects. Boats. Vendors.\n'
                         '8–10 s. Rise. Shot. Aerial. Audio. Water.')
        plan['events'][0]['start_s'] = '8 s'
        with self.assertRaises(ValueError):
            validate_plan(plan, 10)
