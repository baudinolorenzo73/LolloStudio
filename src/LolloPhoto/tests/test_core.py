import json
from pathlib import Path

import pytest
from PIL import Image

from lollophoto.core import (Config, GPANO_NS, build_gpano_xmp, export_folder,
                             inspect_photo, scaled_geometry, _get_xml_gpano)


def make_image(path: Path, size=(1000, 500), pano=None, exif=None):
    im = Image.new('RGB', size, '#3b718c')
    kw = {}
    if pano:
        kw['xmp'] = build_gpano_xmp(pano)
    if exif:
        kw['exif'] = exif
    im.save(path, quality=91, **kw)
    im.close()


def geo(w, h, fw=None, fh=None, l=0, t=0):
    return {'crop_width': w, 'crop_height': h,
            'full_width': fw or w, 'full_height': fh or h,
            'left': l, 'top': t}


def test_full_sphere_roundtrip_and_privacy(tmp_path):
    source = tmp_path / 'source'
    destination = tmp_path / 'destination'
    source.mkdir()
    photo = source / 'sphere.jpg'
    x = Image.Exif()
    x[305] = 'test original EXIF'
    make_image(photo, (1024, 512), geo(1024, 512), exif=x)
    before = photo.read_bytes()
    inspected = inspect_photo(photo, source)
    assert inspected.kind == 'sphere_full'
    report = export_folder(Config(str(source), str(destination), panorama_width=512,
                                  thumbnail_width=256, quality=82))
    assert report['success'] == 1 and report['errors'] == 0
    assert photo.read_bytes() == before  # source untouched
    exported = destination / report['images'][0]['web']
    with Image.open(exported) as im:
        assert im.size == (512, 256)
        assert not im.getexif()  # No EXIF or GPS in public copy
        g = _get_xml_gpano(im.info.get('xmp'))
        assert g['FullPanoWidthPixels'] == '512'
        assert g['FullPanoHeightPixels'] == '256'
        assert g['CroppedAreaImageWidthPixels'] == '512'
    thumb = destination / report['images'][0]['thumbnail']
    with Image.open(thumb) as im:
        assert not im.info.get('xmp')


def test_partial_vertical_gpano_scales(tmp_path):
    s, d = tmp_path / 'source', tmp_path / 'dest'
    s.mkdir()
    make_image(s / 'partial.jpg', (1000, 450), geo(1000, 450, 1000, 500))
    info = inspect_photo(s / 'partial.jpg', s)
    assert info.kind == 'sphere_partial_vertical'
    report = export_folder(Config(str(s), str(d), panorama_width=500))
    with Image.open(d / report['images'][0]['web']) as im:
        data = _get_xml_gpano(im.info['xmp'])
    assert data['CroppedAreaImageWidthPixels'] == '500'
    assert data['CroppedAreaImageHeightPixels'] == '225'
    assert data['FullPanoHeightPixels'] == '250'


def test_partial_horizontal_omits_invented_areas(tmp_path):
    s, d = tmp_path / 's', tmp_path / 'd'
    s.mkdir()
    make_image(s / 'partial.jpg', (800, 300), geo(800, 300, 1600, 800, 200, 150))
    info = inspect_photo(s / 'partial.jpg', s)
    assert info.kind == 'sphere_partial'
    report = export_folder(Config(str(s), str(d), panorama_width=400))
    with Image.open(d / report['images'][0]['web']) as im:
        data = _get_xml_gpano(im.info['xmp'])
    assert data['CroppedAreaLeftPixels'] == '100'
    assert data['CroppedAreaTopPixels'] == '75'
    assert data['FullPanoWidthPixels'] == '800'
    assert data['FullPanoHeightPixels'] == '400'


def test_wide_and_possible_without_xmp(tmp_path):
    s = tmp_path / 's'
    s.mkdir()
    make_image(s / 'wide.jpg', (2100, 500))
    make_image(s / 'ambiguous.jpg', (3000, 1500))
    assert inspect_photo(s / 'wide.jpg', s).kind == 'wide_panorama'
    assert inspect_photo(s / 'ambiguous.jpg', s).kind == 'possible_sphere'


def test_nested_folders_and_idempotent_outputs(tmp_path):
    s, d = tmp_path / 'src', tmp_path / 'out'
    (s / 'bosco').mkdir(parents=True)
    make_image(s / 'bosco' / 'a.jpg', (500, 300))
    first = export_folder(Config(str(s), str(d)))
    assert first['processed'] == 1
    assert (d / first['images'][0]['web']).is_file()
    second = export_folder(Config(str(s), str(d)))
    assert second['images'][0]['status'] == 'già esistente'
    assert second['errors'] == 0
    report = json.loads((d / 'catalogo-foto.json').read_text(encoding='utf-8'))
    assert report['scanned'] == 1
    assert (d / 'rapporto-foto.csv').is_file()


def test_invalid_destination_rejected(tmp_path):
    src = tmp_path / 'source'
    src.mkdir()
    with pytest.raises(ValueError, match='separate'):
        Config(str(src), str(src / 'output')).validate()
    with pytest.raises(ValueError, match='separate'):
        Config(str(src), str(tmp_path)).validate()


def test_failure_is_reported_without_aborting(tmp_path):
    s, d = tmp_path / 'source', tmp_path / 'out'
    s.mkdir()
    (s / 'bad.jpg').write_bytes(b'Not really JPEG')
    make_image(s / 'okay.jpg', (500, 400))
    report = export_folder(Config(str(s), str(d)))
    assert report['success'] == 1 and report['errors'] == 1
    assert any(row['status'] == 'errore' for row in report['images'])


def test_unaligned_gpano_dimensions_are_normalized(tmp_path):
    s = tmp_path / 's'
    s.mkdir()
    # XMP incorrectly says 2000x1000 for raster 1000x500.
    make_image(s / 'old.jpg', (1000, 500), geo(2000, 1000))
    info = inspect_photo(s / 'old.jpg', s)
    assert info.kind == 'sphere_full'
    assert 'ricalcolate' in info.warning
    assert info.pano['full_width'] == 1000
