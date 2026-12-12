"""Model and media access for the paper workflow."""

from pathlib import Path
import io
import json
import os
import subprocess
from fractions import Fraction

from PIL import Image

from order_review.cli import reference_parts, text
from order_review.media import evidence, render
from order_review.provider import decide, observe, url
from order_review.prompts import LISTEN
from rubric import ROLE_MODELS


class Runtime:
    def __init__(self, out, ffmpeg, ffprobe):
        key = os.environ.get('DASHSCOPE_API_KEY')
        if not key:
            raise ValueError('Set DASHSCOPE_API_KEY in the environment')
        self.out = out
        self.ffmpeg = ffmpeg
        self.ffprobe = ffprobe
        self.key = key
        self.media_model = ROLE_MODELS['audio']

    def model(self, role, prompt, parts, validate):
        if role != 'audio':
            return decide(self.key, ROLE_MODELS[role], prompt, parts, validate)
        evidence = [part['text'] for part in parts if part['type'] == 'input_text']
        visual = [part for part in parts if part['type'] == 'input_image']
        blocks = [dict(type='image_url', image_url={'url': part['image_url']}) for part in visual]
        blocks.append(dict(type='text', text=json.dumps(evidence, ensure_ascii=False)))
        for _ in range(2):
            result = observe(self.key, ROLE_MODELS[role], blocks, prompt)
            raw = result['observation'].strip()
            if raw.startswith('```'):
                raw = raw.partition('\n')[2].rsplit('```', 1)[0]
            try:
                value = json.loads(raw)
                validate(value)
                return dict(receipt=result['receipt'], data=value)
            except (ValueError, TypeError, KeyError) as error:
                last_error = error
                prompt += f' Return a valid JSON object. Validation error: {error}'
        raise ValueError(f'Audio judgment failed validation: {last_error}')

    def references(self, paths):
        return reference_parts(paths, self.out / 'references', self, self.key)

    def video(self, path, folder):
        return evidence(path, self.out / folder, self.ffmpeg, self.key, self.media_model)

    def audio_windows(self, path, times, duration):
        if not self.properties(path)['has_audio']:
            return []
        windows = []
        for seconds in times[:6]:
            start = max(0.0, seconds - 1.5)
            end = min(duration, seconds + 1.5)
            data = render(self.ffmpeg, [
                '-ss', str(start), '-i', str(path), '-t', str(end-start),
                '-map', '0:a:0', '-vn', '-ac', '1', '-ar', '16000', '-f', 'mp3', 'pipe:1',
            ])
            if data:
                audio = dict(type='input_audio', input_audio=dict(data=url('audio/mpeg', data), format='mp3'))
                result = observe(self.key, self.media_model, audio, LISTEN)
                windows.append(dict(start_s=start, end_s=end, **result))
        return windows

    def frames(self, path, times):
        for seconds in times:
            raw = render(self.ffmpeg, [
                '-ss', str(seconds), '-i', str(path), '-frames:v', '1', '-vf',
                'scale=640:640:force_original_aspect_ratio=decrease', '-c:v', 'mjpeg',
                '-threads', '1', '-f', 'image2pipe', 'pipe:1',
            ])
            if raw:
                with Image.open(io.BytesIO(raw)) as image:
                    image.load()
                yield text({'timestamp_s': seconds})
                yield dict(type='input_image', image_url=url('image/jpeg', raw))

    def properties(self, path: Path):
        result = subprocess.run(
            [self.ffprobe, '-v', 'error', '-show_format', '-show_streams', '-of', 'json', str(path)],
            check=True, capture_output=True,
        )
        data = json.loads(result.stdout)
        video = next((stream for stream in data['streams'] if stream['codec_type'] == 'video'), None)
        if not video:
            raise ValueError(f'No video stream in {path.name}')
        width, height = int(video['width']), int(video['height'])
        side_data = video.get('side_data_list', [])
        rotation = next((int(item['rotation']) for item in side_data if 'rotation' in item), 0)
        if rotation % 180:
            width, height = height, width
        fps = video.get('avg_frame_rate')
        return dict(
            duration_s=float(data['format']['duration']), width=width, height=height,
            fps=float(Fraction(fps)) if fps and fps != '0/0' else None,
            aspect_ratio=width/height,
            has_audio=any(stream['codec_type'] == 'audio' for stream in data['streams']),
        )
