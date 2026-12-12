#!/usr/bin/env python3
"""Optional HappyWan text-to-video adapter for the supplementary market example."""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import time
from urllib.parse import urlsplit

import requests

BASE = 'https://dashscope.aliyuncs.com/api/v1'


def payload(spec):
    generator = spec['generator']
    if generator.get('name') != 'happywan' or spec.get('references'):
        raise ValueError('This adapter supports HappyWan text-to-video only')
    if generator.get('seed_control') != 'unavailable' or {'seed', 'candidate_seed'} & generator.keys():
        raise ValueError('HappyWan does not accept a fixed seed in this adapter')
    settings = generator['settings'].copy()
    duration = settings.pop('duration_s')
    if type(duration) is not int or not 2 <= duration <= 45:
        raise ValueError('Set an explicit integer duration of 2 to 45 seconds')
    if set(settings) != {'reference_task_type', 'resolution', 'ratio', 'audio'}:
        raise ValueError('Expected reference_task_type, resolution, ratio and audio')
    if settings['reference_task_type'] != 'auto' or settings['resolution'] not in {'480P', '720P', '1080P'}:
        raise ValueError('Check the HappyWan text-to-video settings')
    prompt = spec['prompt']
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 25000:
        raise ValueError('Expected a prompt of 1 to 25,000 characters')
    return dict(model='happywan', input=dict(prompt=prompt), parameters=dict(settings, duration=duration))


def render(source, target):
    request = payload(json.loads(source.read_text(encoding='utf-8')))
    digest = sha256(json.dumps(request, sort_keys=True).encode()).hexdigest()
    state = target.with_suffix('.task.json')
    headers = {'Authorization': 'Bearer ' + os.environ['DASHSCOPE_API_KEY']}
    if not state.exists():
        # Save intent before the paid POST. A timeout must not cause another purchase.
        with state.open('x', encoding='utf-8') as stream:
            json.dump(dict(request_sha256=digest), stream)
        response = requests.post(BASE + '/services/aigc/video-generation/video-synthesis',
                                 json=request, headers={**headers, 'X-DashScope-Async': 'enable'},
                                 timeout=60, allow_redirects=False)
        response.raise_for_status()
        task_id = response.json()['output']['task_id']
        temp = state.with_suffix('.new')
        temp.write_text(json.dumps(dict(request_sha256=digest, task_id=task_id)), encoding='utf-8')
        temp.replace(state)
    record = json.loads(state.read_text(encoding='utf-8'))
    if record.get('request_sha256') != digest or not record.get('task_id'):
        raise ValueError('Changed inputs or unconfirmed submission. Check the provider task list before retrying.')
    deadline = time.monotonic() + 2400
    while time.monotonic() < deadline:
        response = requests.get(BASE + '/tasks/' + record['task_id'], headers=headers,
                                timeout=45, allow_redirects=False)
        response.raise_for_status()
        result = response.json()['output']
        status = result['task_status']
        if status == 'SUCCEEDED':
            link = result['video_url']
            if urlsplit(link).scheme != 'https':
                raise ValueError('Expected an HTTPS video URL')
            # The temporary download URL is signed separately. Never forward the API key.
            try:
                with requests.get(link, timeout=120, stream=True) as video:
                    video.raise_for_status()
                    with target.open('xb') as stream:
                        for chunk in video.iter_content(1024 * 256):
                            stream.write(chunk)
            except requests.RequestException:
                raise ValueError('Download failed. Retry the same run to resume the submitted task.') from None
            return
        if status not in ('PENDING', 'RUNNING', 'QUEUED'):
            raise ValueError('HappyWan task ended with status ' + str(status))
        time.sleep(8)
    raise ValueError('HappyWan is still processing. Resume the same run to poll the saved task.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error('Output already exists')
    if not os.environ.get('DASHSCOPE_API_KEY'):
        parser.error('Set DASHSCOPE_API_KEY')
    try:
        render(args.input, args.output)
    except (KeyError, ValueError, OSError) as error:
        parser.error(str(error))
