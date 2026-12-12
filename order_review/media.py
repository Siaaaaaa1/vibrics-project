import hashlib
import io
import json
import math
from pathlib import Path
import re
import subprocess
import tempfile

from PIL import Image, ImageDraw
from . import prompts
from .provider import observe, url


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def save(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w', dir=path.parent, encoding='utf8', delete=False) as tmp:
        json.dump(obj, tmp, ensure_ascii=False, indent=2, allow_nan=False)
    Path(tmp.name).replace(path)


def cached(path, make):
    if not path.exists():
        save(path, make())
    return read(path)


def inspect(ffmpeg, path):
    proc = subprocess.run([ffmpeg, '-hide_banner', '-i', str(path)], capture_output=True)
    meta = proc.stderr.decode(errors='replace')
    match = re.search(r'Duration:\s*(\d+):(\d+):([\d.]+)', meta)
    if not match or not re.search(r'Stream #.*Video:', meta):
        raise ValueError(f'No video or duration available for {path.name}')
    seconds = int(match[1]) * 3600 + int(match[2]) * 60 + float(match[3])
    if seconds <= 0:
        raise ValueError(f'Empty video {path.name}')
    return seconds, bool(re.search(r'Stream #.*Audio:', meta))


def render(ffmpeg, args):
    return subprocess.run([ffmpeg, '-nostdin', '-v', 'error', '-threads', '1', '-filter_threads', '1', *args],
                          stdout=subprocess.PIPE, check=True).stdout


def evidence(path, dest, ffmpeg, key, model):
    seconds, audio = inspect(ffmpeg, path)
    dest.mkdir(parents=True, exist_ok=True)
    sheet = dest / 'overview.jpg'
    if not sheet.exists():
        canvas = Image.new('RGB', (852, 280), '#151515')
        draw = ImageDraw.Draw(canvas)
        for index in range(6):
            t = max(0, seconds - min(.15, seconds * .1)) * index / 5
            frame = render(ffmpeg, ['-ss', str(t), '-i', str(path), '-frames:v', '1', '-vf',
                           'scale=280:116:force_original_aspect_ratio=decrease', '-c:v', 'mjpeg', '-threads', '1',
                           '-f', 'image2pipe', 'pipe:1'])
            if not frame:
                continue
            with Image.open(io.BytesIO(frame)) as im:
                x, y = index % 3 * 284, index // 3 * 140
                canvas.paste(im, (x + (284-im.width)//2, y + 18))
                draw.text((x+3, y+2), f'{t:.1f}s', fill='white')
        tmp = sheet.with_suffix('.tmp')
        canvas.save(tmp, format='JPEG', quality=87)
        tmp.replace(sheet)
    segments = []
    for i in range(math.ceil(seconds / 24)):
        start, length = i * 24, min(24, seconds - i * 24)
        args = ['-ss', str(start), '-i', str(path), '-t', str(length)]
        def watch():
            with tempfile.TemporaryDirectory() as temp:
                out = Path(temp) / 'segment.mp4'
                render(ffmpeg, [*args, '-map', '0:v:0', '-an', '-map_metadata', '-1', '-vf',
                       'scale=640:640:force_original_aspect_ratio=decrease:force_divisible_by=2',
                       '-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '25', '-threads', '1',
                       '-movflags', '+faststart', str(out)])
                return observe(key, model, dict(type='video_url', video_url={'url': url('video/mp4', out.read_bytes())}), prompts.WATCH)
        def listen():
            mp3 = render(ffmpeg, [*args, '-map', '0:a:0', '-vn', '-ac', '1', '-ar', '16000',
                                  '-b:a', '48k', '-f', 'mp3', 'pipe:1'])
            return observe(key, model, dict(type='input_audio', input_audio=dict(data=url('audio/mpeg', mp3), format='mp3')), prompts.LISTEN)
        visual = cached(dest / f'watch_{i}.json', watch)['observation']
        sound = cached(dest / f'listen_{i}.json', listen)['observation'] if audio else 'No audio track'
        segments.append(dict(start_s=start, end_s=round(start+length, 3), visual=visual, audio=sound))
    return dict(duration_s=seconds, has_audio=audio, segments=segments)


def audio_reference(path, ffmpeg, key, model):
    probe = subprocess.run([ffmpeg, '-hide_banner', '-i', str(path)], capture_output=True)
    metadata = probe.stderr.decode(errors='replace')
    match = re.search(r'Duration:\s*(\d+):(\d+):([\d.]+)', metadata)
    if not match or not re.search(r'Stream #.*Audio:', metadata):
        raise ValueError(f'No audio or duration available for {path.name}')
    duration = int(match[1]) * 3600 + int(match[2]) * 60 + float(match[3])
    observations = []
    for start in range(0, math.ceil(duration), 24):
        length = min(24, duration - start)
        data = render(ffmpeg, [
            '-ss', str(start), '-i', str(path), '-t', str(length), '-map', '0:a:0',
            '-vn', '-ac', '1', '-ar', '16000', '-f', 'mp3', 'pipe:1',
        ])
        block = dict(type='input_audio', input_audio=dict(data=url('audio/mpeg', data), format='mp3'))
        record = observe(key, model, block, prompts.LISTEN)
        observations.append(dict(start_s=start, end_s=start + length, **record))
    return observations


def image_part(path):
    with Image.open(path) as img:
        img.thumbnail((1280, 1280))
        buf = io.BytesIO()
        img.convert('RGB').save(buf, format='JPEG', quality=88)
    return dict(type='input_image', image_url=url('image/jpeg', buf.getvalue()))
