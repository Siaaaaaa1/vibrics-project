"""Create the two synthetic MP4s referenced by examples/request.json (no API)."""
import argparse
from pathlib import Path
import subprocess


def prepare(folder: Path, ffmpeg: str = 'ffmpeg'):
    folder.mkdir(parents=True, exist_ok=True)
    common = [ffmpeg, '-nostdin', '-v', 'error', '-y', '-threads', '1', '-filter_threads', '1']
    encoding = ['-c:v', 'libx264', '-threads', '1', '-pix_fmt', 'yuv420p', '-movflags', '+faststart']
    subprocess.run([*common, '-f', 'lavfi', '-i', 'color=black:s=640x360:r=25:d=1',
                    '-f', 'lavfi', '-i', 'color=white:s=640x360:r=25:d=1',
                    '-filter_complex', '[0:v][1:v]concat=n=2:v=1:a=0',
                    *encoding, str(folder / 'demo.mp4')], check=True)
    subprocess.run([*common, '-f', 'lavfi', '-i', 'color=white:s=640x360:r=25:d=2',
                    *encoding, str(folder / 'static.mp4')], check=True)
    return folder


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ffmpeg', default='ffmpeg')
    args = parser.parse_args()
    print(prepare(Path(__file__).resolve().parent, args.ffmpeg))
