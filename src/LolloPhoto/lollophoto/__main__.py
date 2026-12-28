"""Run as `python -m lollophoto` (GUI), or use CLI flags."""
import argparse
import json
from pathlib import Path

from .core import Config, scan, export_folder
from .duplicates import find_duplicates, save_duplicates_report
from .similar import find_similar, save_similar_report


def main() -> None:
    parser = argparse.ArgumentParser(description='LolloPhoto Optimizer — foto e 360° per siti web')
    parser.add_argument('--analizza', metavar='CARTELLA', help='Analizza senza esportare')
    parser.add_argument('--esporta', metavar='CARTELLA', help='Origine da convertire in WebP')
    parser.add_argument('--duplicati', metavar='CARTELLA', help='Ricerca file identici di ogni tipo tramite SHA-256')
    parser.add_argument('--simili', metavar='CARTELLA', help='Cerca immagini visivamente simili; nessuno spostamento automatico')
    parser.add_argument('--soglia-simili', type=int, default=12, help='Soglia dHash da 0 a 32 (12 predefinito)')
    parser.add_argument('--solo-immagini', action='store_true', help='Duplicati SHA-256 limitati ai file immagine')
    parser.add_argument('--jpeg-enormi-attendibili', action='store_true', help='Opt-in per JPEG enormi attendibili, max 260 MP')
    parser.add_argument('--destinazione', metavar='CARTELLA', help='Cartella distinta per risultati')
    parser.add_argument('--qualita', type=int, default=82)
    parser.add_argument('--larghezza-foto', type=int, default=1920)
    parser.add_argument('--larghezza-pano', type=int, default=4096)
    parser.add_argument('--larghezza-miniatura', type=int, default=640)
    parser.add_argument('--no-miniature', action='store_true')
    parser.add_argument('--sovrascrivi', action='store_true', help='Sovrascrive soltanto i file web già generati')
    args = parser.parse_args()
    if sum(bool(x) for x in (args.analizza, args.esporta, args.duplicati, args.simili)) > 1:
        parser.error('Usa soltanto una modalità: --analizza, --esporta, --duplicati o --simili.')
    if args.analizza:
        info = scan(args.analizza, trusted_large_jpeg=args.jpeg_enormi_attendibili)
        print(json.dumps([{'file': x.relative_path, 'tipo': x.label,
                           'pixel': [x.width, x.height], 'nota': x.warning, 'errore': x.error}
                          for x in info], indent=2, ensure_ascii=False))
    elif args.duplicati:
        report = find_duplicates(args.duplicati, callback=lambda name, i, n:
                                 print(f'[{i}/{n}] SHA-256: {name}'),images_only=args.solo_immagini)
        print(json.dumps({k: v for k, v in report.items() if k != 'groups'}, ensure_ascii=False, indent=2))
        for i, group in enumerate(report['groups'], 1):
            print(f'Gruppo {i}: {group["copies"]} file identici, {group["size_bytes"]} byte ciascuno')
            for name in group['files']:
                print(f'  {name}')
        if args.destinazione:
            paths = save_duplicates_report(report, args.destinazione)
            print('Rapporti:', *paths)
    elif args.simili:
        report = find_similar(args.simili, threshold=args.soglia_simili,
                              callback=lambda name,i,n: print(f'[{i}/{n}] Immagine: {name}'))
        print(json.dumps({k:v for k,v in report.items() if k != 'groups'},ensure_ascii=False,indent=2))
        for i,group in enumerate(report['groups'],1):
            print('Gruppo suggerito',i,':',', '.join(e['file'] for e in group['files']))
        if args.destinazione:
            paths=save_similar_report(report,args.destinazione)
            print('Rapporti:',*paths)
    elif args.esporta:
        if not args.destinazione:
            parser.error('--destinazione è obbligatorio per --esporta.')
        cfg = Config(source=args.esporta, destination=args.destinazione,
                     quality=args.qualita, photo_width=args.larghezza_foto,
                     panorama_width=args.larghezza_pano, thumbnail_width=args.larghezza_miniatura,
                     create_thumbnails=not args.no_miniature, overwrite=args.sovrascrivi,
                     trusted_large_jpeg=args.jpeg_enormi_attendibili)
        manifest = export_folder(cfg, callback=lambda row, i, n:
                                 print(f'[{i}/{n}] {row.get("status")}: {row.get("source")}'))
        print(f"Fatto: {manifest['success']} riusciti, {manifest['errors']} errori. "
              f"Catalogo: {Path(cfg.destination) / 'catalogo-foto.json'}")
    else:
        from .gui import main as gui_main
        gui_main()


if __name__ == '__main__':
    main()
