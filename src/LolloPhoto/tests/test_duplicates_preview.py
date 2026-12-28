import json
from pathlib import Path
from PIL import Image
import pytest
from lollophoto.core import Config, inspect_photo, compare_quality, build_gpano_xmp
from lollophoto.duplicates import find_duplicates, save_duplicates_report
from lollophoto.gui import LolloPhotoGui


def test_exact_duplicates_and_different_content(tmp_path):
    root = tmp_path / 'src'
    (root / 'nested').mkdir(parents=True)
    (root / 'first.jpg').write_bytes(b'\x00same data with opaque payload')
    (root / 'nested' / 'renamed.PNG').write_bytes(b'\x00same data with opaque payload')
    (root / 'same_size_different.jpg').write_bytes(b'\x00same data with opaque payloae')
    (root / 'other.txt').write_bytes(b'OTHER')
    result = find_duplicates(root)
    assert result['total_files'] == 4
    assert result['potential_candidates'] == 3
    assert result['hashed_files'] == 3
    assert result['duplicate_groups'] == 1
    assert result['duplicate_copies'] == 1
    assert result['reclaimable_bytes'] == len(b'\x00same data with opaque payload')
    assert set(result['groups'][0]['files']) == {'first.jpg','nested/renamed.PNG'}
    assert result['errors'] == []


def test_zero_length_duplicates_are_found(tmp_path):
    root = tmp_path/'s'
    root.mkdir()
    (root/'a.txt').write_bytes(b'')
    (root/'b.bin').write_bytes(b'')
    result = find_duplicates(root)
    assert result['duplicate_groups'] == 1
    assert result['reclaimable_bytes'] == 0


def test_no_duplicate_different_compression(tmp_path):
    root = tmp_path/'s'
    root.mkdir()
    Image.new('RGB',(140,70),'blue').save(root/'a.jpg', quality=72)
    Image.new('RGB',(140,70),'blue').save(root/'b.jpg', quality=95)
    result = find_duplicates(root)
    assert result['duplicate_groups'] == 0


def test_reports_are_saved_only_to_separate_location(tmp_path):
    root = tmp_path/'s'
    root.mkdir()
    (root/'a').write_bytes(b'hello world')
    (root/'b').write_bytes(b'hello world')
    rep = find_duplicates(root)
    with pytest.raises(ValueError):
        save_duplicates_report(rep, root/'out')
    dest=tmp_path/'reports'
    a,b=save_duplicates_report(rep,dest)
    assert a.is_file() and b.is_file()
    assert json.loads(a.read_text(encoding='utf-8-sig'))['duplicate_groups'] == 1
    assert 'hello world' == (root/'a').read_text()


def test_cancelled_scan_warns_incomplete(tmp_path):
    root=tmp_path/'s'
    root.mkdir()
    for i in range(3):
        (root/f'{i}.bin').write_bytes(b'abc')
    calls=[]
    result=find_duplicates(root, callback=lambda a,b,c:calls.append(a),cancel=lambda:len(calls)>=1)
    assert result['interrupted']
    assert result['duplicate_groups'] == 0  # one file hashed: cannot prove another is equal


def test_comparison_real_encoded_size_and_non_destructive(tmp_path):
    src=tmp_path/'s'
    src.mkdir()
    path=src/'pano.jpg'
    Image.new('RGB',(1024,512),'#006988').save(path,quality=95)
    raw=path.read_bytes()
    cfg=Config(str(src),str(tmp_path/'dest'),quality=80,photo_width=512)
    item=inspect_photo(path,src)
    result=compare_quality(item,cfg)
    assert result['web_pixels']==(512,256)
    assert result['quality']==80
    assert result['web_bytes']>0
    assert result['source_bytes']==len(raw)
    assert path.read_bytes()==raw
    assert result['original'].width<=460
    assert result['compressed'].width<=460
    result['original'].close()
    result['compressed'].close()


def test_compare_gpano_and_precision_quality_validation(tmp_path):
    src=tmp_path/'s'
    src.mkdir()
    path=src/'sphere.jpg'
    Image.new('RGB',(1000,500),'green').save(path,xmp=build_gpano_xmp({
        'crop_width':1000,'crop_height':500,'full_width':1000,'full_height':500,'left':0,'top':0}))
    item=inspect_photo(path,src)
    assert item.kind=='sphere_full'
    cfg=Config(str(src),str(tmp_path/'dest'),quality=82,panorama_width=500)
    result=compare_quality(item,cfg)
    assert result['web_pixels']==(500,250)
    assert result['web_bytes']>0
    gui=LolloPhotoGui.__new__(LolloPhotoGui)
    class Dummy:
        def __init__(self,val):self.value=val
        def get(self):return self.value
    gui.quality_text=Dummy('72')
    assert gui._get_quality()==72
    gui.quality_text=Dummy('120')
    with pytest.raises(ValueError):gui._get_quality()
    gui.quality_text=Dummy('q')
    with pytest.raises(ValueError):gui._get_quality()


def test_move_duplicates_keeps_one_and_restores(tmp_path):
    from lollophoto.duplicates import move_duplicates, restore_duplicates
    root = tmp_path / 'photos'
    (root / 'nested').mkdir(parents=True)
    content = b'IDENTICAL-photo-content' * 8192
    (root / 'one.jpg').write_bytes(content)
    (root / 'two.jpg').write_bytes(content)
    (root / 'nested' / 'three.jpeg').write_bytes(content)
    original_bytes = {(root / p).read_bytes() for p in ['one.jpg','two.jpg','nested/three.jpeg']}
    report = find_duplicates(root)
    assert report['duplicate_copies'] == 2
    result = move_duplicates(report, tmp_path / 'quarantine', keep={0:'nested/three.jpeg'})
    assert result['moved'] == 2 and not result['errors']
    assert (root / 'nested' / 'three.jpeg').read_bytes() == content
    assert not (root / 'one.jpg').exists()
    assert not (root / 'two.jpg').exists()
    journal = Path(result['journal_path'])
    j = json.loads(journal.read_text(encoding='utf-8-sig'))
    assert all(v['status']=='moved' for v in j['entries'])
    assert len(original_bytes) == 1
    assert not find_duplicates(root)['groups']
    undo = restore_duplicates(journal)
    assert undo['restored'] == 2 and not undo['errors']
    for p in ('one.jpg','two.jpg','nested/three.jpeg'):
        assert (root / p).read_bytes() == content
    assert restore_duplicates(journal)['restored'] == 0


def test_move_rejects_inside_source_and_outside_and_incomplete(tmp_path):
    from lollophoto.duplicates import move_duplicates, build_move_plan
    root = tmp_path/'s'
    root.mkdir()
    (root/'a').write_bytes(b'yes')
    (root/'b').write_bytes(b'yes')
    report=find_duplicates(root)
    with pytest.raises(ValueError):
        move_duplicates(report, root/'quarantine')
    with pytest.raises(ValueError):
        move_duplicates(report, tmp_path)
    report['interrupted'] = True
    with pytest.raises(ValueError):
        build_move_plan(report)


def test_move_rechecks_integrity_and_never_acts_on_changed_file(tmp_path):
    from lollophoto.duplicates import move_duplicates
    root=tmp_path/'s'; root.mkdir()
    (root/'a').write_bytes(b'AAA')
    (root/'b').write_bytes(b'AAA')
    report=find_duplicates(root)
    # File is no longer an exact match; MUST NOT be moved.
    (root/'b').write_bytes(b'BBB')
    if report['groups'][0]['files'][0] == 'b':
        with pytest.raises(ValueError):
            move_duplicates(report, tmp_path/'q')
    else:
        result=move_duplicates(report, tmp_path/'q')
        assert result['moved']==0 and result['errors']
    assert (root/'a').read_bytes() == b'AAA'
    assert (root/'b').read_bytes() == b'BBB'


def test_restore_never_overwrites_existing_file(tmp_path):
    from lollophoto.duplicates import move_duplicates, restore_duplicates
    root=tmp_path/'s'; root.mkdir()
    (root/'a').write_bytes(b'AAA')
    (root/'b').write_bytes(b'AAA')
    report=find_duplicates(root)
    result=move_duplicates(report,tmp_path/'q')
    assert result['moved']==1
    missing=[p for p in ('a','b') if not (root/p).exists()][0]
    (root/missing).write_bytes(b'NEW user data')
    restored=restore_duplicates(result['journal_path'])
    assert restored['restored']==0 and len(restored['errors'])==1
    assert (root/missing).read_bytes()==b'NEW user data'
    journal=json.loads(Path(result['journal_path']).read_text(encoding='utf-8-sig'))
    assert journal['entries'][0]['status']=='moved'


def test_restore_recovers_pending_journal_after_crash(tmp_path):
    from lollophoto.duplicates import move_duplicates, restore_duplicates
    root=tmp_path/'s'; root.mkdir()
    (root/'a').write_bytes(b'AAA')
    (root/'b').write_bytes(b'AAA')
    result=move_duplicates(find_duplicates(root),tmp_path/'q')
    journal=Path(result['journal_path'])
    report=json.loads(journal.read_text(encoding='utf-8-sig'))
    report['entries'][0]['status']='pending'   # Interrupted between unlink and journal save
    journal.write_text(json.dumps(report),encoding='utf-8')
    restored=restore_duplicates(journal)
    assert restored['restored']==1
    assert (root/'a').read_bytes()==(root/'b').read_bytes()==b'AAA'
