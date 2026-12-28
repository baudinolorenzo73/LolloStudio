"""LolloPhoto Optimizer: non-destructive image analysis and web exports."""
from __future__ import annotations

from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Optional
from xml.etree import ElementTree as ET
import json
import csv
import os
import tempfile
from contextlib import contextmanager
import warnings

from PIL import Image, ImageOps, features, UnidentifiedImageError

GPANO_NS = 'http://ns.google.com/photos/1.0/panorama/'
XMP_NS = 'adobe:ns:meta/'
RDF_NS = 'http://www.w3.org/1999/02/22-rdf-syntax-ns#'
EXTENSIONS = {'.jpg', '.jpeg', '.png', '.webp', '.tif', '.tiff', '.bmp'}
RESAMPLE = Image.Resampling.LANCZOS
GPANO_NUM = ('CroppedAreaImageWidthPixels', 'CroppedAreaImageHeightPixels',
             'FullPanoWidthPixels', 'FullPanoHeightPixels',
             'CroppedAreaLeftPixels', 'CroppedAreaTopPixels')
GPANO_REQUIRED = GPANO_NUM + ('ProjectionType',)
IMAGE_CLASSES = {
    'sphere_full': 'Sfera 360° completa',
    'sphere_partial_vertical': '360° con ritaglio verticale',
    'sphere_partial': 'Panoramica GPano parziale',
    'gpano_invalid': 'GPano non valido: controllare',
    'possible_sphere': 'Possibile 360° (senza GPano)',
    'wide_panorama': 'Panorama orizzontale',
    'photo': 'Foto standard',
}


@dataclass
class Config:
    source: str
    destination: str
    quality: int = 82
    photo_width: int = 1920
    panorama_width: int = 4096
    thumbnail_width: int = 640
    create_thumbnails: bool = True
    overwrite: bool = False
    trusted_large_jpeg: bool = False  # opt-in: JPEG only, 260 MP hard cap

    def validate(self) -> None:
        if not self.source.strip() or not self.destination.strip():
            raise ValueError('Specifica le cartelle di origine e destinazione.')
        a, b = Path(self.source).expanduser().resolve(), Path(self.destination).expanduser().resolve()
        if not a.is_dir():
            raise ValueError('La cartella di origine non esiste.')
        if a == b or a in b.parents or b in a.parents:
            raise ValueError('Origine e destinazione devono essere in cartelle separate (non annidate).')
        if not (1 <= self.quality <= 100):
            raise ValueError('La qualità deve essere tra 1 e 100.')
        for k in ('photo_width', 'panorama_width', 'thumbnail_width'):
            if not (128 <= getattr(self, k) <= 16384):
                raise ValueError(f'Valore non valido: {k}')
        if not features.check('webp'):
            raise RuntimeError('Pillow non supporta WebP in questa installazione.')


@dataclass
class PhotoInfo:
    relative_path: str
    width: int = 0
    height: int = 0
    bytes: int = 0
    kind: str = 'photo'
    pano: Optional[dict] = None
    warning: str = ''
    error: str = ''

    @property
    def label(self) -> str:
        return IMAGE_CLASSES[self.kind]


def _get_xml_gpano(xmp: bytes | str | None) -> Optional[dict]:
    if not xmp:
        return None
    if isinstance(xmp, bytes):
        if len(xmp) > 2_000_000:
            return None
        data = xmp
    else:
        data = xmp.encode('utf-8', 'replace')
    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        return None
    found: dict[str, str] = {}
    for node in root.iter():
        for key, val in node.attrib.items():
            if key.startswith('{' + GPANO_NS + '}'):
                found[key.partition('}')[2]] = val
        if node.tag.startswith('{' + GPANO_NS + '}') and node.text:
            found[node.tag.partition('}')[2]] = node.text.strip()
    return found or None


def _normalized_geometry(raw: dict, raster_w: int, raster_h: int) -> tuple[Optional[dict], str]:
    try:
        if raw.get('ProjectionType', '').strip().lower() != 'equirectangular':
            return None, 'Proiezione GPano non equirettangolare.'
        vals = {k: int(raw[k]) for k in GPANO_NUM}
        cw, ch = vals['CroppedAreaImageWidthPixels'], vals['CroppedAreaImageHeightPixels']
        fw, fh = vals['FullPanoWidthPixels'], vals['FullPanoHeightPixels']
        left, top = vals['CroppedAreaLeftPixels'], vals['CroppedAreaTopPixels']
        if min(cw, ch, fw, fh) <= 0 or left < 0 or top < 0:
            return None, 'Misure o ritagli GPano non validi.'
        if left + cw > fw + 1 or top + ch > fh + 1:
            return None, 'Area GPano ritagliata oltre la sfera.'
        if not (1.90 <= fw / fh <= 2.10):
            return None, 'Rapporto della sfera completa diverso da 2:1.'
        mismatch = abs(cw-raster_w) > 1 or abs(ch-raster_h) > 1
        normalized = {
            'crop_width': raster_w, 'crop_height': raster_h,
            'full_width': max(raster_w, round(fw * raster_w / cw)),
            'full_height': max(raster_h, round(fh * raster_h / ch)),
            'left': round(left * raster_w / cw),
            'top': round(top * raster_h / ch),
        }
        if normalized['left']+raster_w > normalized['full_width']:
            normalized['full_width'] = normalized['left']+raster_w
        if normalized['top']+raster_h > normalized['full_height']:
            normalized['full_height'] = normalized['top']+raster_h
        warning = 'Metadati GPano non allineati ai pixel; dimensioni ricalcolate.' if mismatch else ''
        return normalized, warning
    except (ValueError, KeyError, TypeError, OverflowError):
        return None, 'Metadati GPano incompleti o non leggibili.'


def _classify(w: int, h: int, raw_xmp: Optional[dict]) -> tuple[str, Optional[dict], str]:
    ratio = w / h
    if raw_xmp:
        geo, warning = _normalized_geometry(raw_xmp, w, h)
        if geo is None:
            return 'gpano_invalid', None, warning
        hfull = geo['left'] == 0 and abs(geo['full_width']-w) <= 1
        vfull = geo['top'] == 0 and abs(geo['full_height']-h) <= 1
        if hfull and vfull:
            return 'sphere_full', geo, warning
        if hfull:
            return 'sphere_partial_vertical', geo, warning
        return 'sphere_partial', geo, warning
    if 1.94 <= ratio <= 2.06 and w >= 3000:
        return 'possible_sphere', None, 'Proporzioni 2:1 senza metadati GPano: non considerata una vera sfera.'
    if ratio >= 2.35 and w >= 1600:
        return 'wide_panorama', None, ''
    return 'photo', None, ''


@contextmanager
def open_photo_safely(path: Path, trusted_large_jpeg: bool = False, decode_width: int = 0):
    """Use Pillow's safety check by default. Allow an explicitly trusted gigantic
    JPEG only up to 260 MP, and reduce the JPEG decoding workload via draft().
    PNG/TIFF bombs stay rejected. Does not silently disable Pillow protection.
    """
    if not trusted_large_jpeg:
        with Image.open(path) as im:
            if decode_width and im.format == 'JPEG':
                im.draft('RGB', (decode_width, decode_width))
            yield im
        return
    if path.suffix.lower() not in ('.jpg', '.jpeg'):
        with Image.open(path) as im:
            yield im
        return
    previous = Image.MAX_IMAGE_PIXELS
    try:
        # Pillow raises above 2*MAX_IMAGE_PIXELS; hard stop at 260 MP.
        Image.MAX_IMAGE_PIXELS = 130_000_000
        with warnings.catch_warnings():
            warnings.simplefilter('ignore', Image.DecompressionBombWarning)
            with Image.open(path) as im:
                if im.width * im.height > 260_000_000:
                    raise ValueError('JPEG oltre il limite di 260 megapixel.')
                if decode_width and im.format == 'JPEG':
                    # Decode at reduced resolution BEFORE copy() / exif_transpose().
                    im.draft('RGB', (decode_width, decode_width))
                    if im.width * im.height > 50_000_000:
                        raise ValueError('JPEG troppo grande dopo draft: elaborazione saltata.')
                yield im
    finally:
        Image.MAX_IMAGE_PIXELS = previous


def inspect_photo(path: Path, source: Path, trusted_large_jpeg: bool = False) -> PhotoInfo:
    rel = path.relative_to(source).as_posix()
    info = PhotoInfo(rel, bytes=path.stat().st_size)
    try:
        with open_photo_safely(path, trusted_large_jpeg) as im:
            info.width, info.height = im.size
            raw = _get_xml_gpano(im.info.get('xmp') or im.info.get('XML:com.adobe.xmp'))
            info.kind, info.pano, info.warning = _classify(*im.size, raw)
            orient = im.getexif().get(274, 1)
            if orient not in (0, 1, None) and info.pano is not None:
                info.kind, info.pano = 'gpano_invalid', None
                info.warning = 'Orientamento EXIF non standard: correggere prima la foto sferica.'
    except (OSError, ValueError, UnidentifiedImageError, SyntaxError, Image.DecompressionBombError) as exc:
        info.error = 'File saltato in sicurezza: ' + str(exc)
    return info


def find_images(source: Path) -> list[Path]:
    paths: list[Path] = []
    for base, dirs, filenames in os.walk(source, followlinks=False):
        dirs[:] = [d for d in dirs if not (Path(base) / d).is_symlink() and not d.startswith('.')]
        for fname in filenames:
            path = Path(base) / fname
            if not fname.startswith('.') and path.suffix.lower() in EXTENSIONS and not path.is_symlink():
                paths.append(path)
    return sorted(paths, key=lambda p: str(p).lower())


def scan(source: Path | str, callback: Optional[Callable[[PhotoInfo, int, int], None]] = None,
         cancel: Optional[Callable[[], bool]] = None, trusted_large_jpeg: bool = False) -> list[PhotoInfo]:
    folder = Path(source).expanduser().resolve()
    if not folder.is_dir():
        raise ValueError('Cartella di origine non valida.')
    candidates = find_images(folder)
    photos = []
    for index, path in enumerate(candidates, 1):
        if cancel and cancel():
            break
        info = inspect_photo(path, folder, trusted_large_jpeg=trusted_large_jpeg)
        photos.append(info)
        if callback:
            callback(info, index, len(candidates))
    return photos


def scaled_geometry(src: dict, new_w: int, new_h: int) -> dict:
    sx, sy = new_w / src['crop_width'], new_h / src['crop_height']
    left, top = round(src['left'] * sx), round(src['top'] * sy)
    fw = max(new_w + left, round(src['full_width'] * sx))
    fh = max(new_h + top, round(src['full_height'] * sy))
    return {'crop_width': new_w, 'crop_height': new_h,
            'full_width': fw, 'full_height': fh, 'left': left, 'top': top}


def build_gpano_xmp(geo: dict) -> bytes:
    """Produce minimal privacy-safe XMP with correct GPano crop dimensions."""
    ET.register_namespace('x', XMP_NS)
    ET.register_namespace('rdf', RDF_NS)
    ET.register_namespace('GPano', GPANO_NS)
    xmp = ET.Element('{' + XMP_NS + '}xmpmeta')
    rdf = ET.SubElement(xmp, '{' + RDF_NS + '}RDF')
    desc = ET.SubElement(rdf, '{' + RDF_NS + '}Description')
    desc.set('{' + RDF_NS + '}about', '')
    fields = {'UsePanoramaViewer': 'True', 'ProjectionType': 'equirectangular',
              'CroppedAreaImageWidthPixels': str(geo['crop_width']),
              'CroppedAreaImageHeightPixels': str(geo['crop_height']),
              'FullPanoWidthPixels': str(geo['full_width']),
              'FullPanoHeightPixels': str(geo['full_height']),
              'CroppedAreaLeftPixels': str(geo['left']),
              'CroppedAreaTopPixels': str(geo['top'])}
    for k, v in fields.items():
        desc.set('{' + GPANO_NS + '}' + k, v)
    return ET.tostring(xmp, encoding='utf-8', xml_declaration=False)


def _safe_stem(path: Path) -> str:
    # The original extension is retained in the derived name to avoid JPG/JPEG collisions.
    return f'{path.stem}__{path.suffix.lower().lstrip(".")}'


def _convert_mode(im: Image.Image) -> Image.Image:
    if im.mode in ('RGB', 'RGBA'):
        return im
    if im.mode in ('P', 'LA') and 'transparency' in im.info:
        return im.convert('RGBA')
    return im.convert('RGB')


def _atomic_save_webp(im: Image.Image, dest: Path, *, quality: int,
                      xmp: bytes | None = None, icc: bytes | None = None) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    temp = None
    try:
        with tempfile.NamedTemporaryFile(prefix='.lollophoto-', suffix='.webp',
                                         dir=str(dest.parent), delete=False) as handle:
            temp = Path(handle.name)
        opts = {'format': 'WEBP', 'quality': quality, 'method': 5}
        if xmp:
            opts['xmp'] = xmp
        if icc:
            opts['icc_profile'] = icc
        im.save(temp, **opts)
        # Verify the WebP file really contains GPano before it is committed.
        with Image.open(temp) as check:
            check.load()
            if check.size != im.size:
                raise RuntimeError('Verifica dimensioni WebP fallita.')
            if xmp and not _get_xml_gpano(check.info.get('xmp')):
                raise RuntimeError('Il file WebP ha perso i metadati GPano.')
        os.replace(temp, dest)
        temp = None
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


def _save_json_atomic(data: dict, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    temp = None
    try:
        with tempfile.NamedTemporaryFile('w', encoding='utf-8', prefix='.lollophoto-',
                                         suffix='.json', dir=destination.parent, delete=False) as f:
            temp = Path(f.name)
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(temp, destination)
        temp = None
    finally:
        if temp:
            temp.unlink(missing_ok=True)


def _save_csv_atomic(entries: list[dict], destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    temp = None
    try:
        with tempfile.NamedTemporaryFile('w', encoding='utf-8-sig', newline='',
                                         prefix='.lollophoto-', suffix='.csv',
                                         dir=destination.parent, delete=False) as handle:
            temp = Path(handle.name)
            writer = csv.writer(handle, delimiter=';')
            writer.writerow(('File', 'Tipo', 'Dimensioni originali', 'MB originali',
                             'MB WebP', 'Risparmio %', 'Stato', 'WebP', 'Miniatura', 'Note'))
            for e in entries:
                source_bytes = int(e.get('source_bytes') or 0)
                web_bytes = int(e.get('web_bytes') or 0)
                saved = round((1-web_bytes/source_bytes)*100, 1) if source_bytes else ''
                writer.writerow((e.get('source', ''), e.get('kind_label', e.get('kind', '')),
                                 'x'.join(str(x) for x in e.get('source_pixels', [])),
                                 round(source_bytes/1e6, 3) if source_bytes else '',
                                 round(web_bytes/1e6, 3) if web_bytes else '',
                                 saved, e.get('status', ''), e.get('web', ''),
                                 e.get('thumbnail', ''), e.get('warning', e.get('error', ''))))
        os.replace(temp, destination)
        temp = None
    finally:
        if temp:
            temp.unlink(missing_ok=True)


def export_one(info: PhotoInfo, config: Config) -> dict:
    source, dest = Path(config.source).expanduser().resolve(), Path(config.destination).expanduser().resolve()
    orig = source / Path(info.relative_path)
    rel = Path(info.relative_path)
    web_rel = Path('web') / rel.parent / (_safe_stem(rel) + '.webp')
    thumb_rel = Path('miniature') / rel.parent / (_safe_stem(rel) + '.webp')
    web_path = dest / web_rel
    thumb_path = dest / thumb_rel
    if info.error:
        raise ValueError(info.error)
    needs_web = config.overwrite or not web_path.exists()
    needs_thumb = config.create_thumbnails and (config.overwrite or not thumb_path.exists())
    info_kind = info.kind
    is_panorama = info_kind in ('sphere_full', 'sphere_partial_vertical', 'sphere_partial',
                               'wide_panorama', 'possible_sphere', 'gpano_invalid')
    max_w = config.panorama_width if is_panorama else config.photo_width
    with open_photo_safely(orig, config.trusted_large_jpeg, decode_width=max(4096, max_w * 2)) as initial:
        icc = initial.info.get('icc_profile')
        # Do not silently rotate a GPano projection and invalidate its spatial coordinates.
        if info.pano is not None:
            im = initial.copy()
        else:
            im = ImageOps.exif_transpose(initial)
        im = _convert_mode(im)
        # Downscale first and never keep separate full-resolution copies for web/thumbnail.
        cap = max(max_w if needs_web else 0,
                  config.thumbnail_width if needs_thumb else 0)
        if cap and im.width > cap:
            im.thumbnail((cap, cap * 100), RESAMPLE)
        if needs_web:
            if im.width > max_w:
                web_img = im.copy()
                web_img.thumbnail((max_w, max_w * 100), RESAMPLE)
            else:
                web_img = im
            xmp = build_gpano_xmp(scaled_geometry(info.pano, *web_img.size)) if info.pano else None
            _atomic_save_webp(web_img, web_path, quality=config.quality, xmp=xmp, icc=icc)
            if web_img is not im:
                web_img.close()
        if needs_thumb:
            thumb = im.copy()
            if thumb.width > config.thumbnail_width:
                thumb.thumbnail((config.thumbnail_width, config.thumbnail_width * 100), RESAMPLE)
            # Thumbnails deliberately carry NO EXIF and NO GPano: static previews only.
            _atomic_save_webp(thumb, thumb_path, quality=config.quality, icc=icc)
            thumb.close()
        im.close()
    with Image.open(web_path) as actual:
        web_size = list(actual.size)
    output = {
        'source': info.relative_path,
        'kind': info.kind,
        'kind_label': info.label,
        'source_pixels': [info.width, info.height],
        'source_bytes': info.bytes,
        'web': web_rel.as_posix(),
        'web_pixels': web_size,
        'web_bytes': web_path.stat().st_size,
        'thumbnail': thumb_rel.as_posix() if config.create_thumbnails and thumb_path.exists() else None,
        'thumbnail_bytes': thumb_path.stat().st_size if config.create_thumbnails and thumb_path.exists() else None,
        'gpano': scaled_geometry(info.pano, *web_size) if info.pano else None,
        'warning': info.warning,
        'status': 'creato' if (needs_web or needs_thumb) else 'già esistente',
    }
    return output


def export_folder(config: Config, photos: Optional[list[PhotoInfo]] = None,
                  callback: Optional[Callable[[dict, int, int], None]] = None,
                  cancel: Optional[Callable[[], bool]] = None) -> dict:
    config.validate()
    photos = photos if photos is not None else scan(config.source, cancel=cancel, trusted_large_jpeg=config.trusted_large_jpeg)
    dest = Path(config.destination).expanduser().resolve()
    dest.mkdir(parents=True, exist_ok=True)
    entries = []
    for index, info in enumerate(photos, 1):
        if cancel and cancel():
            break
        try:
            row = export_one(info, config)
        except Exception as exc:
            row = {'source': info.relative_path, 'kind': info.kind,
                   'status': 'errore', 'error': str(exc)}
        entries.append(row)
        if callback:
            callback(row, index, len(photos))
    total_in = sum(x.bytes for x in photos)
    total_out = sum(int(e.get('web_bytes') or 0) + int(e.get('thumbnail_bytes') or 0)
                    for e in entries)
    manifest = {
        'application': 'LolloPhoto Optimizer', 'schema_version': 1,
        'generated_at_utc': datetime.now(timezone.utc).isoformat(),
        'settings': {'quality': config.quality, 'trusted_large_jpeg': config.trusted_large_jpeg, 'photo_width': config.photo_width,
                     'panorama_width': config.panorama_width,
                     'thumbnail_width': config.thumbnail_width},
        'scanned': len(photos), 'processed': len(entries),
        'success': sum(e.get('status') != 'errore' for e in entries),
        'errors': sum(e.get('status') == 'errore' for e in entries),
        'source_bytes': total_in, 'output_bytes': total_out,
        'interrupted': len(entries) < len(photos),
        'images': entries,
    }
    _save_json_atomic(manifest, dest / 'catalogo-foto.json')
    _save_csv_atomic(entries, dest / 'rapporto-foto.csv')
    return manifest


def compare_quality(info: PhotoInfo, config: Config, preview_box=(460, 310)) -> dict:
    """Produce un confronto reale JPEG/originale-WebP senza scrivere output su disco.

    Il conteggio delle dimensioni è quello del WebP *effettivamente codificato* con
    le impostazioni correnti, senza salvare né modificare i file originali.
    """
    from io import BytesIO
    config.validate()
    path = Path(config.source).expanduser().resolve() / Path(info.relative_path)
    if info.error:
        raise ValueError(info.error)
    with open_photo_safely(path, config.trusted_large_jpeg, decode_width=max(4096, config.panorama_width * 2)) as src:
        icc = src.info.get('icc_profile')
        if info.pano is not None:
            im = src.copy()
        else:
            im = ImageOps.exif_transpose(src)
        im = _convert_mode(im)
        original = im.copy()
        original.thumbnail(preview_box, RESAMPLE)
        is_panorama = info.kind in ('sphere_full', 'sphere_partial_vertical', 'sphere_partial',
                                    'wide_panorama', 'possible_sphere', 'gpano_invalid')
        max_w = config.panorama_width if is_panorama else config.photo_width
        if im.width > max_w:
            im.thumbnail((max_w, max_w * 100), RESAMPLE)
        geom = scaled_geometry(info.pano, *im.size) if info.pano else None
        kwargs = {'format': 'WEBP', 'quality': config.quality, 'method': 5}
        if geom:
            kwargs['xmp'] = build_gpano_xmp(geom)
        if icc:
            kwargs['icc_profile'] = icc
        encoded = BytesIO()
        im.save(encoded, **kwargs)
        encoded.seek(0)
        with Image.open(encoded) as webp:
            result = webp.copy()
            result.thumbnail(preview_box, RESAMPLE)
        web_bytes = encoded.getbuffer().nbytes
        size = im.size
        im.close()
        return {
            'original': original, 'compressed': result,
            'source_bytes': info.bytes, 'web_bytes': web_bytes,
            'saving_percent': round((1 - web_bytes / max(info.bytes, 1)) * 100, 1),
            'web_pixels': size, 'quality': config.quality,
        }
