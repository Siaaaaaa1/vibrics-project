import base64
import json
import os
import time
import requests

BASE = 'https://dashscope.aliyuncs.com/compatible-mode/v1'


def url(mime, data):
    return 'data:' + mime + ';base64,' + base64.b64encode(data).decode('ascii')


def post(endpoint, key, payload, consume):
    for attempt in range(3):
        try:
            with requests.post(BASE + endpoint, headers={'Authorization': 'Bearer ' + key},
                               json=payload, timeout=(15, 300), stream=True) as response:
                if response.status_code in (401, 403):
                    raise SystemExit(f'DashScope authentication rejected (HTTP {response.status_code}).')
                if response.status_code in (429, 500, 502, 503, 504) and attempt < 2:
                    time.sleep(2 ** attempt)
                    continue
                response.raise_for_status()
                return consume(response)
        except (requests.ConnectionError, requests.Timeout, requests.exceptions.ChunkedEncodingError):
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)


def observe(key, model, block, prompt):
    def consume(response):
        pieces, receipt, finished = [], None, False
        for line in response.iter_lines():
            if not line.startswith(b'data:'):
                continue
            part = line[5:].strip()
            if part == b'[DONE]':
                finished = True
                break
            event = json.loads(part)
            if event.get('error'):
                raise ValueError('Media provider returned an error event.')
            receipt = event.get('id') or receipt
            for choice in event.get('choices', []):
                pieces.append(choice.get('delta', {}).get('content') or '')
                finished |= choice.get('finish_reason') == 'stop'
        answer = ''.join(pieces).strip()
        if not (receipt and finished and answer):
            raise ValueError('Incomplete media provider response.')
        return {'receipt': receipt, 'observation': answer}

    payload = dict(model=model, messages=[dict(role='user', content=[*(block if isinstance(block, list) else [block]), dict(type='text', text=prompt)])],
                   stream=True, modalities=['text'], enable_thinking=False, temperature=0)
    return post('/chat/completions', key, payload, consume)


def decision_request(key, model, instruction, parts):
    # Some DashScope keys support Chat Completions without a Responses workspace.
    api = os.environ.get('VIBRICS_DECISION_API', 'responses')
    if api == 'chat':
        content = []
        for part in parts:
            if part['type'] == 'input_text':
                content.append(dict(type='text', text=part['text']))
            elif part['type'] == 'input_image':
                content.append(dict(type='image_url', image_url={'url': part['image_url']}))
            else:
                raise ValueError(f"Unsupported chat input: {part['type']}")
        payload = dict(model=model, messages=[dict(role='system', content=instruction),
                                              dict(role='user', content=content)],
                       enable_thinking=False, max_tokens=16384, response_format={'type': 'json_object'})
        result = post('/chat/completions', key, payload, lambda r: r.json())
        choices = result.get('choices') or []
        answer = (choices[0]['message'].get('content') or '').strip() if choices else ''
    elif api == 'responses':
        payload = dict(model=model, instructions=instruction, input=[dict(role='user', content=parts)],
                       reasoning={'effort': 'low'}, max_output_tokens=16384)
        result = post('/responses', key, payload, lambda r: r.json())
        answer = '\n'.join(c['text'] for m in result.get('output', []) if m.get('type') == 'message'
                           for c in m.get('content', []) if c.get('type') == 'output_text').strip()
    else:
        raise ValueError('VIBRICS_DECISION_API must be responses or chat')
    if result.get('error') or not result.get('id'):
        raise ValueError('Invalid decision provider receipt.')
    return result['id'], answer


def decide(key, model, instruction, parts, validate):
    for attempt in range(2):
        receipt, answer = decision_request(key, model, instruction, parts)
        try:
            if answer.startswith('```'):
                answer = answer.partition('\n')[2].rsplit('```', 1)[0]
            obj = json.loads(answer)
            validate(obj)
            return dict(receipt=receipt, data=obj)
        except (ValueError, TypeError, KeyError) as exc:
            if attempt:
                raise ValueError(f'Invalid decision after retry: {exc}') from exc
            instruction += '\nThe previous response failed validation. Return all fields. Validation error: ' + str(exc)
