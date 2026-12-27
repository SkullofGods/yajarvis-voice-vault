"""Download pinned community RVC archives, verify integrity, never load model code."""
from pathlib import Path
from urllib.parse import quote
import hashlib, os, shutil, subprocess, zipfile

root = Path('/opt/yajarvis-voices/models/dota2')
ru='Andrys23/PudgeRuRVC/resolve/b2ae2b88a039d3f3749497160c290e770deee09d/'
other='Swordsmagus/DOTA-2-RVC/resolve/d98be5775620ab7a31f9f3fa4f2519670cd3413b/'
sources = [
    (ru+'pudgeModel.rar','2ba8674ecb6fc7b1a9015eec5a3fa729442a29ad762cb0739a6dd4a868830c05'),
    (ru+'invocerRu.zip','52cab509d7bd72b8cdd26dbdbb2ce3b4428f68c4d2fcb8448f87aa478a9d6968'),
    ('hedfkoa/rvc-dota-2/resolve/9899ed483e2081cd33258eb2a946263cf42b61fd/treant-protector-ru 100 epochs 40k v2.zip','5b86fbb48cebe510f423347c3b7863046c602783e5d1899185b88ead23d29c12'),
    (other+'Dota2-Vengeful-Spirit-Arcana.zip','c43b6f515a789dbf63865f21040ef19684cdcc2ef579bace2be0c4717622dd39'),
    (other+'Dota2-Primal-Beast_e375.zip','8f9329b3992967a6414f5c6b64fbe1f52ae5951ebd2a131f03f541993515f4cc'),
    (other+'dota-2-pangolier-450epoch.zip','d9424c87cbb09ace4aa210f153f9c268451c44de69b09ef5c6e09d70cb808900'),
    ('DotaVoices/Hoodwink/resolve/ebb57868aa6e1554153c898a4f3423e2a0e55db4/Hoodwink_v2_360e.zip','16b1837761ca69533ad72fd3deab252baafb53bd005d4a54061e38c7cebee59a'),
]

def verify(path,expected):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(1048576),b''):
            h.update(block)
    if h.hexdigest()!=expected:
        raise ValueError('Digest mismatch')

if __name__=='__main__':
    os.umask(0o077)
    root.mkdir(exist_ok=True)
    failures=0
    for src,expected in sources:
        dest=root/Path(src).name
        temp=dest.with_suffix(dest.suffix+'.partial')
        try:
            if not dest.exists():
                if shutil.disk_usage(root).free<3*1024**3:
                    raise OSError('Low disk space')
                subprocess.run(['curl','-q','-fsSL','--proto','=https','--max-time','300','--limit-rate','8M',
                                '--retry','2','--max-filesize','350000000','-o',str(temp),'https://huggingface.co/'+quote(src)],check=True)
                verify(temp,expected)
                temp.rename(dest)
            else:
                verify(dest,expected)
            print(dest.name, dest.stat().st_size, 'SHA-256 OK',flush=True)
            if dest.suffix=='.zip':
                with zipfile.ZipFile(dest) as z:
                    print('Extensions:',sorted({Path(i).suffix for i in z.namelist()}),flush=True)
        except (ValueError,OSError,subprocess.CalledProcessError,zipfile.BadZipFile) as e:
            print(dest.name,type(e).__name__,flush=True)
            failures+=1
        finally:
            temp.unlink(missing_ok=True)
    raise SystemExit(bool(failures))
