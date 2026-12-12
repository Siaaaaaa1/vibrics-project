"""Prepare PDF, office, and AIFF references before freezing a Vibrics rubric."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from order_review.media import sha

NATIVE = {
    '.md', '.txt', '.json', '.csv', '.jpg', '.jpeg', '.png', '.webp', '.bmp',
    '.mp4', '.mov', '.webm', '.mkv', '.mp3', '.wav', '.m4a', '.aac', '.flac', '.ogg', '.opus',
}
OFFICE = {'.doc','.docx','.ppt','.pptx','.xls','.xlsx','.odt','.odp','.ods'}


def convert(path, folder, ffmpeg):
    ext = path.suffix.lower()
    if ext == '.aiff':
        video = folder / 'audio.mp4'
        subprocess.run([ffmpeg,'-nostdin','-v','error','-f','lavfi','-i','color=c=black:s=256x144:r=2',
                        '-i',str(path),'-map','0:v:0','-map','1:a:0','-c:v','libx264','-threads','1',
                        '-c:a','aac','-b:a','128k','-shortest','-movflags','+faststart',str(video)],check=True)
        note = folder / 'source_type.txt'
        note.write_text('The next item is an audio reference from the original request. A black frame carries the original audio.',encoding='utf8')
        return [note,video]
    if ext in OFFICE:
        office = shutil.which('libreoffice') or shutil.which('soffice')
        if not office:
            raise ValueError('Office rendering requires LibreOffice, or first export this reference to PDF.')
        with tempfile.TemporaryDirectory() as temp:
            cmd = [office,'-env:UserInstallation='+Path(temp).as_uri(),'--headless','--convert-to','pdf',
                   '--outdir',str(folder),str(path)]
            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL)
        path = folder / (path.stem+'.pdf')
    elif ext != '.pdf':
        raise ValueError('Unsupported reference format: ' + ext)
    subprocess.run(['pdftoppm','-jpeg','-scale-to','1280',str(path),str(folder/'page')],check=True)
    pages = sorted(folder.glob('page-*.jpg'),key=lambda p:int(p.stem.rpartition('-')[2]))
    if not pages:
        raise ValueError('Reference document produced no pages')
    return pages


def prepare(manifest, dest, ffmpeg):
    src = manifest.resolve().parent
    dest = dest.resolve()
    raw = json.loads(manifest.read_bytes())
    frozen = raw.get('standard') and (src / raw['standard']).is_file()
    if dest.exists():
        raise ValueError('Choose a new conversion directory.')
    dest.parent.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        work = Path(tmp)/'compiled'
        work.mkdir()
        def relocated(s):
            return os.path.relpath((src/s).resolve(),dest)
        for row in raw.get('candidates', []):
            for field in ['video','report','judge']:
                if row.get(field):
                    row[field] = relocated(row[field])
        if raw.get('construction_videos'):
            raw['construction_videos'] = [relocated(path) for path in raw['construction_videos']]
        if raw.get('standard'):
            raw['standard'] = relocated(raw['standard'])
        entries, references = [], []
        for index, s in enumerate(raw.get('references', [])):
            path = (src/s).resolve()
            if path.suffix.lower() in NATIVE:
                outputs = [relocated(s)]
            else:
                if frozen:
                    raise ValueError('Convert original references before freezing the rubric.')
                folder = work/f'ref_{index+1}'
                folder.mkdir()
                outputs = [str(f.relative_to(work)) for f in convert(path, folder, ffmpeg)]
            entries.append(dict(source=s,sha256=sha(path),outputs=outputs))
            references.extend(outputs)
        raw['references'] = references
        for name,data in [('manifest.json',raw),('reference_sources.json',entries)]:
            (work/name).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
        work.rename(dest)
    print(dest/'manifest.json')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('manifest',type=Path)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--ffmpeg',default='ffmpeg')
    a=p.parse_args()
    prepare(a.manifest,a.out,a.ffmpeg)
