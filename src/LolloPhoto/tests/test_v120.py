import json
from pathlib import Path
import pytest
from PIL import Image, ImageDraw
from lollophoto.core import scan, Config, export_folder
from lollophoto.duplicates import find_duplicates, restore_duplicates
from lollophoto.similar import find_similar, move_selected_similar, save_similar_report


def make_image(path, quality=80, size=(500, 300), invert=False):
    im=Image.new('RGB',size)
    for x in range(size[0]):
        k=round(x*255/max(1,size[0]-1))
        v = (k,round((255-k)*0.45),75) if not invert else (255-k,40,245)
        for y in range(size[1]):
            im.putpixel((x,y),v)
    d=ImageDraw.Draw(im)
    d.ellipse((50,40,130,120),fill='#3366cc')
    d.rectangle((220,80,330,200),outline='#a63c22',width=11)
    im.save(path, quality=quality)


def test_exact_images_filter_and_hidden_trash(tmp_path):
    root=tmp_path/'in';root.mkdir()
    (root/'a.jpg').write_bytes(b'PIC')
    (root/'b.png').write_bytes(b'PIC')
    (root/'c.txt').write_bytes(b'PIC')
    (root/'.trashed-xx.jpg').write_bytes(b'PIC')
    report=find_duplicates(root, images_only=True)
    assert report['total_files']==2
    assert report['duplicate_groups']==1
    assert set(report['groups'][0]['files'])=={'a.jpg','b.png'}
    assert find_duplicates(root, images_only=False)['total_files']==3


def test_visual_similar_matches_redistributed_quality(tmp_path):
    root=tmp_path/'photos';root.mkdir()
    make_image(root/'one.jpg',quality=55)
    Image.open(root/'one.jpg').resize((1000,600),Image.Resampling.LANCZOS).save(root/'two.jpg',quality=94)
    make_image(root/'different.jpg',quality=82,invert=True)
    result=find_similar(root)
    assert result['total_files']==3
    assert result['analyzed']==3
    assert any({'one.jpg','two.jpg'}.issubset({m['file'] for m in g['files']}) for g in result['groups'])
    assert all(not {'one.jpg','different.jpg'}.issubset({m['file'] for m in g['files']}) for g in result['groups'])
    assert find_duplicates(root,images_only=True)['duplicate_groups']==0


def test_visual_never_moves_without_manual_selection(tmp_path):
    root=tmp_path/'photos';root.mkdir()
    make_image(root/'one.jpg',quality=55)
    make_image(root/'two.jpg',quality=94)
    data_before={x.name:x.read_bytes() for x in root.iterdir()}
    result=find_similar(root)
    assert result['potential_groups']>=1
    empty=move_selected_similar(result,tmp_path/'quarantine',{}, {})
    assert empty['moved']==0
    assert data_before == {x.name:x.read_bytes() for x in root.iterdir()}
    group=result['groups'][0]
    names=[m['file'] for m in group['files']]
    keep_name=names[0]
    move_name=names[1]
    moved=move_selected_similar(result,tmp_path/'quarantine',{0:keep_name},{0:{move_name}})
    assert moved['moved']==1 and not moved['errors']
    assert (root/keep_name).read_bytes() == data_before[keep_name]
    assert not (root/move_name).exists()
    journal=Path(moved['journal_path'])
    assert json.loads(journal.read_text(encoding='utf-8-sig'))['kind']=='visually_similar_user_selected'
    restored=restore_duplicates(journal)
    assert restored['restored']==1
    assert (root/move_name).read_bytes()==data_before[move_name]


def test_similar_disallows_keeper_and_changed_file(tmp_path):
    root=tmp_path/'photos';root.mkdir()
    make_image(root/'one.jpg',quality=55)
    make_image(root/'two.jpg',quality=94)
    rep=find_similar(root)
    group=rep['groups'][0]
    names=[m['file'] for m in group['files']]
    with pytest.raises(ValueError):
        move_selected_similar(rep,tmp_path/'quarantine',{0:names[0]},{0:{names[0]}})
    (root/names[1]).write_bytes(b'CHANGED')
    with pytest.raises(ValueError):
        move_selected_similar(rep,tmp_path/'quarantine',{0:names[0]},{0:{names[1]}})
    assert not (tmp_path/'quarantine').exists()


def test_similar_partial_scan_disallows_moves_and_reports(tmp_path):
    root=tmp_path/'photos';root.mkdir()
    make_image(root/'one.jpg',quality=55)
    make_image(root/'two.jpg',quality=94)
    rep=find_similar(root)
    assert rep['groups']
    report_dir=tmp_path/'reports'
    js,csv=save_similar_report(rep, report_dir)
    assert js.exists() and csv.exists()
    assert 'Gruppo' in csv.read_text(encoding='utf-8-sig')
    rep['interrupted']=True
    with pytest.raises(ValueError):
        move_selected_similar(rep,tmp_path/'q',{0:rep['groups'][0]['representative']},{0:{rep['groups'][0]['files'][1]['file']}})


def test_bomb_is_logged_and_scanning_continues(tmp_path, monkeypatch):
    root=tmp_path/'in';root.mkdir()
    Image.new('RGB',(8,8)).save(root/'1_ok.jpg')
    Image.new('RGB',(300,300)).save(root/'2_large.jpg')
    monkeypatch.setattr(Image,'MAX_IMAGE_PIXELS',100)
    photos=scan(root)
    assert len(photos)==2
    assert not photos[0].error
    assert 'File saltato' in photos[1].error
    cfg=Config(str(root),str(tmp_path/'out'))
    report=export_folder(cfg,photos)
    assert report['errors']==1 and report['success']==1
    assert '2_large.jpg' in (tmp_path/'out'/'rapporto-foto.csv').read_text(encoding='utf-8-sig')
