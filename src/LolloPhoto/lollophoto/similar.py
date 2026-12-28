"""Visual similarity suggestions (NOT proof of duplicate content).

Only manually selected copies can be quarantined, with independently verified
SHA-256 and restorable journal. Never automatically delete near matches.
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Callable
from collections import defaultdict
import json
import os
import uuid
from PIL import Image, ImageOps, ImageStat
from .core import find_images
from .duplicates import (_sha256, _member_path, _separate_destination,
                         _copy_verified, _save_journal)


def _image_signature(path: Path) -> dict:
    # Pillow's decompression-bomb limits remain enabled for all similarity reads.
    with Image.open(path) as src:
        w, h = src.size
        # JPEG draft before decoding avoids large memory spikes on photographs.
        if src.format == 'JPEG':
            src.draft('RGB', (480,480))
        im = ImageOps.exif_transpose(src)
        thumb = im.convert('RGB')
        thumb.thumbnail((320, 320), Image.Resampling.LANCZOS)
        gray = thumb.convert('L')
        horizontal = gray.resize((9, 8), Image.Resampling.LANCZOS)
        vertical = gray.resize((8, 9), Image.Resampling.LANCZOS)
        p = list(horizontal.get_flattened_data() if hasattr(horizontal,'get_flattened_data') else horizontal.getdata())
        q = list(vertical.get_flattened_data() if hasattr(vertical,'get_flattened_data') else vertical.getdata())
        dh = 0
        for y in range(8):
            for x in range(8):
                dh = (dh << 1) | (p[y*9+x] > p[y*9+x+1])
        for y in range(8):
            for x in range(8):
                dh = (dh << 1) | (q[y*8+x] > q[(y+1)*8+x])
        avg = tuple(int(round(v)) for v in ImageStat.Stat(thumb.resize((16,16))).mean[:3])
        thumb.close(); gray.close(); horizontal.close(); vertical.close()
        if im is not src:
            im.close()
        return {'hash': dh, 'average_rgb': avg, 'ratio': round(w/h, 5), 'width':w, 'height':h}


def _similarity(a: dict, b: dict, limit: int = 12) -> tuple[bool, int]:
    if max(a['ratio'], b['ratio']) / min(a['ratio'], b['ratio']) > 1.07:
        return False, 128
    delta = (a['hash'] ^ b['hash']).bit_count()
    if delta > limit:
        return False, delta
    avg_delta = max(abs(x-y) for x,y in zip(a['average_rgb'], b['average_rgb']))
    return avg_delta <= 28, delta


def find_similar(root: str | Path, callback: Callable | None = None,
                 cancel: Callable | None = None, threshold: int = 12) -> dict:
    if not 0 <= threshold <= 32:
        raise ValueError('Soglia di somiglianza non valida (0–32).')
    folder = Path(root).expanduser().resolve()
    if not folder.is_dir():
        raise ValueError('Cartella non disponibile.')
    photos = find_images(folder)
    # Avoid system/trash markers that also appeared in screenshots.
    photos = [p for p in photos if not any(part.startswith('.') for part in p.relative_to(folder).parts)]
    entries: list[dict] = []
    errors = []
    interrupted = False
    for i, path in enumerate(photos, 1):
        if cancel and cancel():
            interrupted = True
            break
        rel = path.relative_to(folder).as_posix()
        try:
            stat = path.stat()
            sig = _image_signature(path)
            entries.append({'file':rel, 'size_bytes':stat.st_size,
                            'mtime_ns':stat.st_mtime_ns, **sig})
        except (OSError, ValueError, Image.DecompressionBombError) as exc:
            errors.append({'file':rel, 'error':str(exc)})
        if callback:
            callback(rel, i, len(photos))
    # Each candidate must resemble the representative, not merely a transitive neighbor.
    sorted_entries = sorted(entries, key=lambda e:(e['ratio'], e['file'].casefold()))
    assigned: set[str] = set()
    groups = []
    for i,a in enumerate(sorted_entries):
        if a['file'] in assigned:
            continue
        matches = [(a,0)]
        for b in sorted_entries[i+1:]:
            if b['file'] in assigned:
                continue
            if b['ratio'] > a['ratio']*1.07:
                break
            similar, distance = _similarity(a,b,threshold)
            if similar:
                matches.append((b,distance))
        if len(matches) > 1:
            for entry,_ in matches:
                assigned.add(entry['file'])
            groups.append({'representative':a['file'],
                           'files':[{'file':e['file'], 'distance':d,
                                     'size_bytes':e['size_bytes'],
                                     'mtime_ns':e['mtime_ns'],
                                     'width':e['width'],'height':e['height']}
                                    for e,d in matches], 'copies':len(matches)})
    groups.sort(key=lambda g:(-g['copies'],g['representative'].casefold()))
    return {'application':'LolloPhoto Optimizer', 'schema_version':1,
            'source':str(folder), 'method':'dHash 128 bit + colore medio + rapporto prospettico; solo suggerimenti',
            'threshold':threshold, 'total_files':len(photos), 'analyzed':len(entries),
            'potential_groups':len(groups), 'potential_matches':sum(g['copies']-1 for g in groups),
            'interrupted':interrupted, 'errors':errors, 'groups':groups,
            'action':'Nessuna eliminazione o spostamento automatico. Selezione manuale obbligatoria.'}


def move_selected_similar(report: dict, destination: str | Path,
                          keep: dict[int,str], selected: dict[int,set[str]],
                          callback:Callable|None=None, cancel:Callable|None=None) -> dict:
    """Move only explicitly selected files, preserve one chosen keeper per group.

    This is not a deduplication claim: files may differ and are copied *as is*.
    Restore uses the existing verified journal mechanism.
    """
    if report.get('interrupted'):
        raise ValueError('Ricerca incompleta: impossibile spostare. Ripeti la ricerca.')
    root = Path(report['source']).expanduser().resolve()
    target = Path(destination).expanduser().resolve()
    _separate_destination(root,target)
    plan=[]
    # Validate selection and state of *all* selected sources before writing anything.
    for idx, group in enumerate(report['groups']):
        members={m['file']:m for m in group['files']}
        guardian=keep.get(idx,group['representative'])
        if guardian not in members:
            raise ValueError('File da conservare non appartenente al gruppo.')
        chosen=set(selected.get(idx,set()))
        if not chosen.issubset(members.keys()) or guardian in chosen:
            raise ValueError('Selezione non valida: non spostare il file da conservare.')
        if not chosen:
            continue
        keep_path=_member_path(root,guardian)
        keep_stat=keep_path.stat()
        if (keep_stat.st_size!=members[guardian]['size_bytes'] or
            keep_stat.st_mtime_ns!=members[guardian]['mtime_ns']):
            raise ValueError(f'File da conservare modificato: {guardian}. Ripeti la scansione.')
        for name in sorted(chosen):
            path=_member_path(root,name)
            st=path.stat()
            if st.st_size!=members[name]['size_bytes'] or st.st_mtime_ns!=members[name]['mtime_ns']:
                raise ValueError(f'File modificato: {name}. Ripeti la scansione.')
            plan.append({'group':idx+1,'source_relative':name,'kept_relative':guardian,
                         'size_bytes':st.st_size, 'mtime_ns':st.st_mtime_ns,
                         'sha256':_sha256(path,st.st_size,cancel)})
    if not plan:
        return {'moved':0,'errors':[],'journal_path':None,'interrupted':False,'moved_bytes':0}
    target.mkdir(parents=True,exist_ok=True)
    session=target / ('LolloSimili_'+datetime.now().strftime('%Y%m%d_%H%M%S')+'_'+uuid.uuid4().hex[:8])
    session.mkdir(parents=True,exist_ok=False)
    journal_path=session/'registro-ripristino.json'
    for e in plan:
        e['destination_relative']='files/'+e['source_relative']
        e['status']='pending'; e['error']=None
    journal={'version':1,'kind':'visually_similar_user_selected',
             'source':str(root), 'session':str(session),
             'created_at_utc':datetime.now(timezone.utc).isoformat(),'entries':plan}
    _save_journal(journal_path,journal)
    moved=0; errors=[]; interrupted=False
    for idx,e in enumerate(plan,1):
        if cancel and cancel():
            interrupted=True;break
        src=_member_path(root,e['source_relative'])
        dest=_member_path(session,e['destination_relative'])
        try:
            kept=_member_path(root,e['kept_relative'])
            if not kept.is_file():
                raise OSError('File da conservare non più disponibile.')
            if src.stat().st_mtime_ns != e['mtime_ns']:
                raise OSError('Il file è cambiato dopo l’analisi.')
            if _sha256(src,e['size_bytes'],cancel)!=e['sha256']:
                raise OSError('SHA-256 del file cambiato.')
            _copy_verified(src,dest,e['size_bytes'],e['sha256'],cancel)
            src.unlink()
            e['status']='moved';moved+=1
        except InterruptedError:
            interrupted=True;break
        except (OSError,ValueError) as exc:
            e['status']='error';e['error']=str(exc)
            errors.append({'file':e['source_relative'],'error':str(exc)})
        finally:
            _save_journal(journal_path,journal)
        if callback:
            callback(e['source_relative'],idx,len(plan))
    return {'moved':moved,'errors':errors,'journal_path':str(journal_path),
            'interrupted':interrupted,'moved_bytes':sum(e['size_bytes'] for e in plan if e['status']=='moved'),
            'planned':len(plan)}


def save_similar_report(report:dict, output:str|Path) -> tuple[Path,Path]:
    from .duplicates import _separate_destination,_atomic_write
    import csv
    source=Path(report['source']).resolve()
    output=Path(output).expanduser().resolve()
    _separate_destination(source,output)
    output.mkdir(parents=True,exist_ok=True)
    json_path=output/'foto-simili.json'
    csv_path=output/'foto-simili.csv'
    _atomic_write(json_path, lambda h:json.dump(report,h,ensure_ascii=False,indent=2))
    def csv_writer(f):
        w=csv.writer(f,delimiter=';');w.writerow(['Gruppo','Nome','Distanza hash','Dimensione byte'])
        for i,g in enumerate(report['groups'],1):
            for m in g['files']:
                w.writerow([i,m['file'],m['distance'],m['size_bytes']])
    _atomic_write(csv_path,csv_writer)
    return json_path,csv_path
