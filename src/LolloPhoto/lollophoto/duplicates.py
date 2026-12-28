"""Ricerca prudente di file identici: SHA-256, streaming e nessuna cancellazione."""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable
import csv
import hashlib
import json
import os
import tempfile
from .core import EXTENSIONS

BLOCK = 1024 * 1024


def _files(folder: Path, images_only: bool = False) -> tuple[list[tuple[Path, int]], list[dict]]:
    found = []
    errors = []
    def walk_error(exc):
        errors.append({'file': str(exc.filename), 'error': str(exc)})
    for base, dirs, names in os.walk(folder, followlinks=False, onerror=walk_error):
        dirs[:] = [d for d in dirs if not d.startswith('.') and not d.startswith('$') and not (Path(base) / d).is_symlink()]
        for name in names:
            path = Path(base) / name
            if (name.startswith('.') or name.lower().startswith(('thumbs.db', 'desktop.ini', '.trashed'))
                    or (images_only and path.suffix.lower() not in EXTENSIONS)
                    or path.is_symlink() or not path.is_file()):
                continue
            try:
                found.append((path, path.stat().st_size))
            except OSError as exc:
                errors.append({'file': str(path), 'error': str(exc)})
    return found, errors


def _sha256(path: Path, expected_size: int, cancel=None) -> str:
    before = path.stat()
    if before.st_size != expected_size:
        raise OSError('File modificato durante la scansione (dimensione).')
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        while True:
            if cancel and cancel():
                raise InterruptedError('Interrotto')
            chunk = stream.read(BLOCK)
            if not chunk:
                break
            digest.update(chunk)
    after = path.stat()
    if before.st_size != after.st_size or before.st_mtime_ns != after.st_mtime_ns:
        raise OSError('File modificato durante la scansione (dimensione/data).')
    return digest.hexdigest()


def find_duplicates(root: str | Path, callback: Callable | None = None,
                    cancel: Callable | None = None, images_only: bool = False) -> dict:
    """Trova file esattamente uguali nei byte, di qualunque formato.

    Calcola SHA-256 *solo* per gruppi con uguale dimensione. Non tocca i file.
    I risultati incompleti vengono marcati interrupted=True.
    """
    folder = Path(root).expanduser().resolve()
    if not folder.is_dir():
        raise ValueError('Cartella da analizzare inesistente.')
    files, errors = _files(folder, images_only=images_only)
    by_size: dict[int, list[Path]] = defaultdict(list)
    for path, size in files:
        by_size[size].append(path)
    candidates = [(path, size) for size, paths in by_size.items() if len(paths) > 1 for path in paths]
    candidates.sort(key=lambda t: str(t[0]).lower())
    by_hash: dict[tuple[int, str], list[Path]] = defaultdict(list)
    processed = 0
    interrupted = False
    for i, (path, size) in enumerate(candidates, 1):
        if cancel and cancel():
            interrupted = True
            break
        try:
            digest = _sha256(path, size, cancel)
            by_hash[(size, digest)].append(path)
        except InterruptedError:
            interrupted = True
            break
        except OSError as exc:
            errors.append({'file': str(path), 'error': str(exc)})
        processed += 1
        if callback:
            callback(path.relative_to(folder).as_posix(), i, len(candidates))
    groups = []
    for (size, digest), paths in by_hash.items():
        if len(paths) >= 2:
            rel = [p.relative_to(folder).as_posix() for p in paths]
            groups.append({'sha256': digest, 'size_bytes': size,
                           'copies': len(rel), 'reclaimable_bytes': size * (len(rel)-1),
                           'files': sorted(rel, key=str.lower)})
    groups.sort(key=lambda g: (-g['reclaimable_bytes'], g['files'][0]))
    return {
        'application': 'LolloPhoto Optimizer', 'schema_version': 1,
        'generated_at_utc': datetime.now(timezone.utc).isoformat(),
        'source': str(folder), 'images_only': images_only, 'total_files': len(files),
        'potential_candidates': len(candidates), 'hashed_files': processed,
        'duplicate_groups': len(groups),
        'duplicate_copies': sum(g['copies'] - 1 for g in groups),
        'reclaimable_bytes': sum(g['reclaimable_bytes'] for g in groups),
        'interrupted': interrupted, 'errors': errors, 'groups': groups,
        'method': 'Stessa dimensione e stesso SHA-256: identici byte, NON foto solo visivamente simili.',
        'action': 'Nessuna eliminazione o spostamento automatico.',
    }


def _atomic_write(path: Path, writer) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = None
    try:
        with tempfile.NamedTemporaryFile('w', encoding='utf-8-sig', newline='',
                                         suffix=path.suffix, dir=path.parent,
                                         prefix='.lollophoto-', delete=False) as handle:
            tmp = Path(handle.name)
            writer(handle)
        os.replace(tmp, path)
        tmp = None
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)


def save_duplicates_report(report: dict, output: str | Path) -> tuple[Path, Path]:
    """Esporta report JSON/CSV senza mai toccare la cartella di origine."""
    target = Path(output).expanduser().resolve()
    source = Path(report['source']).resolve()
    if target == source or target in source.parents or source in target.parents:
        raise ValueError('Salva il rapporto in una cartella separata dagli originali.')
    json_path, csv_path = target / 'duplicati-identici.json', target / 'duplicati-identici.csv'
    _atomic_write(json_path, lambda h: json.dump(report, h, ensure_ascii=False, indent=2))
    def write_csv(handle):
        writer = csv.writer(handle, delimiter=';')
        writer.writerow(('Gruppo', 'File', 'MB per file', 'SHA-256', 'Copie nel gruppo',
                         'Risparmio potenziale MB'))
        for i, group in enumerate(report['groups'], 1):
            for filename in group['files']:
                writer.writerow((i, filename, round(group['size_bytes'] / 1e6, 3),
                                 group['sha256'], group['copies'],
                                 round(group['reclaimable_bytes'] / 1e6, 3)))
    _atomic_write(csv_path, write_csv)
    return json_path, csv_path


def _separate_destination(source: Path, destination: Path) -> None:
    """Never quarantine into an analyzed source tree (or its ancestors)."""
    if destination == source or destination in source.parents or source in destination.parents:
        raise ValueError('La cartella per duplicati deve essere separata da quella originale.')
    if destination.exists() and not destination.is_dir():
        raise ValueError('La destinazione esiste ma non è una cartella.')


def _member_path(root: Path, relative: str) -> Path:
    """Reject crafted/stale reports with paths outside of the original source."""
    from pathlib import PurePosixPath
    value = PurePosixPath(relative)
    if (value.is_absolute() or not value.parts or
        any(part in ('..', '.', '') for part in value.parts) or
        ':' in value.parts[0]):
        raise ValueError(f'Percorso non sicuro nel rapporto: {relative}')
    candidate = root.joinpath(*value.parts)
    # Path.resolve also checks junctions/symlinks in existing parents.
    if not candidate.resolve().is_relative_to(root):
        raise ValueError(f'Percorso fuori dalla cartella originale: {relative}')
    if candidate.is_symlink():
        raise ValueError(f'Collegamento simbolico non ammesso: {relative}')
    return candidate


def build_move_plan(report: dict, keep: dict[int, str] | None = None) -> list[dict]:
    """One original is always retained per SHA-256 group; choices are explicit."""
    if report.get('interrupted'):
        raise ValueError('La ricerca duplicati è incompleta. Esegui una nuova scansione.')
    source = Path(report['source']).expanduser().resolve()
    if not source.is_dir():
        raise ValueError('La cartella di origine non è più disponibile.')
    chosen = keep or {}
    result = []
    for i, group in enumerate(report['groups']):
        members = group['files']
        if len(members) < 2 or len(set(members)) != len(members):
            raise ValueError('Gruppo duplicati non valido.')
        kept = chosen.get(i, members[0])
        if kept not in members:
            raise ValueError(f'File da conservare non appartenente al gruppo {i+1}.')
        # Validate all names before planning any writes.
        for member in members:
            _member_path(source, member)
        result.append({'group': i + 1, 'kept': kept,
                       'moved': [m for m in members if m != kept],
                       'sha256': group['sha256'], 'size_bytes': group['size_bytes']})
    return result


def _save_journal(journal_path: Path, journal: dict) -> None:
    _atomic_write(journal_path, lambda h: json.dump(journal, h, ensure_ascii=False, indent=2))


def _copy_verified(src: Path, dest: Path, expected_size: int, expected_sha: str,
                   cancel: Callable | None = None) -> None:
    """Copy to a temp file, verify, and publish without overwriting existing files."""
    import shutil
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() or dest.is_symlink():
        raise FileExistsError(f'Esiste già una copia nella destinazione: {dest}')
    with tempfile.NamedTemporaryFile('wb', prefix='.lollophoto-move-',
                                     dir=dest.parent, delete=False) as out:
        tmp = Path(out.name)
        try:
            with src.open('rb') as inp:
                while True:
                    if cancel and cancel():
                        raise InterruptedError('Operazione interrotta')
                    block = inp.read(BLOCK)
                    if not block:
                        break
                    out.write(block)
            out.flush()
            os.fsync(out.fileno())
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
    try:
        if _sha256(tmp, expected_size, cancel) != expected_sha:
            raise OSError(f'Integrità della copia non verificata: {src.name}')
        if _sha256(src, expected_size, cancel) != expected_sha:
            raise OSError(f'L’originale è cambiato: {src.name}')
        if dest.exists() or dest.is_symlink():
            raise FileExistsError(f'Il file ora esiste nella destinazione: {dest}')
        os.replace(tmp, dest)
        try:
            shutil.copystat(src, dest, follow_symlinks=False)
        except OSError:
            pass  # Timestamps/permissions aren't required for integrity.
    finally:
        tmp.unlink(missing_ok=True)


def move_duplicates(report: dict, destination: str | Path,
                    keep: dict[int, str] | None = None,
                    callback: Callable | None = None,
                    cancel: Callable | None = None) -> dict:
    """Move *extra* byte-identical copies to a dated quarantine session.

    Leaves one original in each group. Copies each extra to a verified temp file
    before deleting the source, so cross-volume moves are safe. Writes a journal
    before any moves, then after every operation. No automatic permanent delete.
    """
    import uuid
    source = Path(report['source']).expanduser().resolve()
    target_root = Path(destination).expanduser().resolve()
    _separate_destination(source, target_root)
    plan = build_move_plan(report, keep)
    if not plan:
        return {'moved': 0, 'errors': [], 'journal_path': None, 'interrupted': False}
    # Check every representative again before touching the files.
    for group in plan:
        reference = _member_path(source, group['kept'])
        if (not reference.is_file() or
            _sha256(reference, group['size_bytes'], cancel) != group['sha256']):
            raise ValueError(f'La copia da conservare non è più identica: {group["kept"]}. Nuova scansione necessaria.')
    if cancel and cancel():
        return {'moved': 0, 'errors': [], 'journal_path': None, 'interrupted': True}
    from datetime import datetime
    session = datetime.now().strftime('%Y%m%d_%H%M%S') + '_' + uuid.uuid4().hex[:8]
    session_dir = target_root / f'LolloDuplicati_{session}'
    session_dir.mkdir(parents=True, exist_ok=False)
    journal_path = session_dir / 'registro-ripristino.json'
    entries = []
    for group in plan:
        for member in group['moved']:
            entries.append({'group': group['group'], 'source_relative': member,
                            'destination_relative': 'files/' + member,
                            'kept_relative': group['kept'],
                            'sha256': group['sha256'], 'size_bytes': group['size_bytes'],
                            'status': 'pending', 'error': None})
    journal = {'version': 1, 'source': str(source), 'session': str(session_dir),
               'created_at_utc': datetime.now(timezone.utc).isoformat(),
               'entries': entries}
    _save_journal(journal_path, journal)
    moved = 0
    errors = []
    interrupted = False
    for i, entry in enumerate(entries, 1):
        if cancel and cancel():
            interrupted = True
            break
        src = _member_path(source, entry['source_relative'])
        dst = _member_path(session_dir, entry['destination_relative'])
        kept = next(g['kept'] for g in plan if g['group'] == entry['group'])
        kept_path = _member_path(source, kept)
        try:
            # Keep one verified original at all times, even if the files have changed.
            if _sha256(kept_path, entry['size_bytes'], cancel) != entry['sha256']:
                raise OSError('La copia da conservare è cambiata. File lasciato in origine.')
            if _sha256(src, entry['size_bytes'], cancel) != entry['sha256']:
                raise OSError('Il duplicato è cambiato. File lasciato in origine.')
            _copy_verified(src, dst, entry['size_bytes'], entry['sha256'], cancel)
            # After complete verification, only now remove the extra source copy.
            src.unlink()
            entry['status'] = 'moved'
            moved += 1
        except InterruptedError:
            interrupted = True
            # A fully verified destination may be present while source remains.
            entry['error'] = 'Interrotto: file originale eventualmente ancora presente.'
            break
        except (OSError, ValueError) as exc:
            entry['status'] = 'error'
            entry['error'] = str(exc)
            errors.append({'file': entry['source_relative'], 'error': str(exc)})
        finally:
            _save_journal(journal_path, journal)
        if callback:
            callback(entry['source_relative'], i, len(entries))
    return {'moved': moved, 'errors': errors, 'journal_path': str(journal_path),
            'interrupted': interrupted, 'planned': len(entries),
            'moved_bytes': sum(e['size_bytes'] for e in entries if e['status'] == 'moved')}


def restore_duplicates(journal_file: str | Path,
                       callback: Callable | None = None,
                       cancel: Callable | None = None) -> dict:
    """Restore moved copies without ever replacing a file already at source."""
    journal_path = Path(journal_file).expanduser().resolve()
    journal = json.loads(journal_path.read_text(encoding='utf-8-sig'))
    source = Path(journal['source']).resolve()
    session = Path(journal['session']).resolve()
    if not source.is_dir() or not session.is_dir() or journal_path.parent != session:
        raise ValueError('Cartelle di origine o registro non disponibili.')
    _separate_destination(source, session)
    restored, errors = 0, []
    entries = []
    for e in journal['entries']:
        if e['status'] == 'moved':
            entries.append(e)
        elif e['status'] == 'pending':
            # Power loss between successful move and the next journal write:
            # recover if the original is gone and the quarantined copy exists.
            q = _member_path(session, e['destination_relative'])
            original = _member_path(source, e['source_relative'])
            if not original.exists() and q.is_file():
                entries.append(e)
    interrupted = False
    for i, entry in enumerate(entries, 1):
        if cancel and cancel():
            interrupted = True
            break
        src = _member_path(session, entry['destination_relative'])
        dest = _member_path(source, entry['source_relative'])
        try:
            if dest.exists() or dest.is_symlink():
                raise FileExistsError('Destinazione occupata: impossibile sovrascrivere.')
            if _sha256(src, entry['size_bytes'], cancel) != entry['sha256']:
                raise OSError('Copia in quarantena alterata. Nessun ripristino eseguito.')
            _copy_verified(src, dest, entry['size_bytes'], entry['sha256'], cancel)
            src.unlink()
            entry['status'] = 'restored'
            entry['error'] = None
            restored += 1
        except InterruptedError:
            interrupted = True
            break
        except (OSError, ValueError) as exc:
            entry['error'] = str(exc)
            errors.append({'file': entry['source_relative'], 'error': str(exc)})
        finally:
            _save_journal(journal_path, journal)
        if callback:
            callback(entry['source_relative'], i, len(entries))
    return {'restored': restored, 'errors': errors,
            'journal_path': str(journal_path), 'interrupted': interrupted}
