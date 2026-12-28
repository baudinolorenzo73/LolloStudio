"""Output-folder confirmation, optional previews, and source protection."""
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from lollophoto.core import Config, export_folder
from lollophoto.gui import LolloPhotoGui


def make_image(path: Path):
    Image.new('RGB', (1600, 900), (42, 75, 110)).save(path, 'JPEG')


def fake_gui():
    g = LolloPhotoGui.__new__(LolloPhotoGui)
    g.root = object()
    return g


def test_gui_asks_before_creating_missing_destination(tmp_path):
    src = tmp_path / 'originals'
    src.mkdir()
    out = tmp_path / 'new' / 'website'
    cfg = Config(str(src), str(out))
    gui = fake_gui()
    with patch('lollophoto.gui.messagebox.askyesno', return_value=False) as prompt:
        assert gui._confirm_destination(cfg) is False
    assert not out.exists()
    assert prompt.call_count == 1
    assert 'miniature' in prompt.call_args.args[1]
    with patch('lollophoto.gui.messagebox.askyesno', return_value=True) as prompt:
        assert gui._confirm_destination(cfg) is True
    assert out.is_dir()
    assert prompt.call_count == 1
    with patch('lollophoto.gui.messagebox.askyesno') as prompt:
        assert gui._confirm_destination(cfg) is True
    prompt.assert_not_called()


def test_gui_does_not_create_file_destination(tmp_path):
    src = tmp_path / 'originals'
    src.mkdir()
    file = tmp_path / 'dest'
    file.write_text('a file')
    gui = fake_gui()
    try:
        gui._confirm_destination(Config(str(src), str(file)))
    except ValueError as exc:
        assert 'non è una cartella' in str(exc)
    else:
        raise AssertionError('Expected ValueError')


def test_export_creates_web_and_thumbnails_only_when_enabled(tmp_path):
    src = tmp_path / 'originals'
    src.mkdir()
    original = src / 'lake.jpg'
    make_image(original)
    bytes_before = original.read_bytes()
    dest = tmp_path / 'new' / 'web-output'
    assert not dest.exists()
    cfg = Config(str(src), str(dest), create_thumbnails=True)
    report = export_folder(cfg)
    assert (dest / report['images'][0]['web']).is_file()
    assert (dest / report['images'][0]['thumbnail']).is_file()
    assert (dest / 'catalogo-foto.json').is_file()
    assert (dest / 'rapporto-foto.csv').is_file()
    assert report['success'] == 1
    assert original.read_bytes() == bytes_before
    report2 = export_folder(cfg)
    assert report2['images'][0]['status'] == 'già esistente'


def test_no_thumbnails_option_skips_preview_folder(tmp_path):
    src = tmp_path / 'originals'
    src.mkdir()
    make_image(src / 'mountain.jpg')
    dest = tmp_path / 'out'
    report = export_folder(Config(str(src), str(dest), create_thumbnails=False))
    assert (dest / report['images'][0]['web']).is_file()
    assert not (dest / 'miniature').exists()
    assert report['images'][0]['thumbnail'] is None


def test_blank_destination_rejected(tmp_path):
    src = tmp_path / 'originals'
    src.mkdir()
    try:
        Config(str(src), '').validate()
    except ValueError as exc:
        assert 'origine e destinazione' in str(exc)
    else:
        raise AssertionError('Empty destination should be rejected')
