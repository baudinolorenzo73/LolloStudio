"""Tkinter GUI for LolloPhoto Optimizer. No network or telemetry."""
from __future__ import annotations

from collections import Counter
from pathlib import Path
import os
import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk
from PIL import Image, ImageOps, ImageTk

from .core import Config, scan, export_folder, compare_quality, IMAGE_CLASSES
from .duplicates import (find_duplicates, save_duplicates_report, build_move_plan,
                         move_duplicates, restore_duplicates)
from .similar import find_similar, move_selected_similar, save_similar_report

BG = '#101923'
PANEL = '#172535'
FIELD = '#243549'
FG = '#ecf1f5'
SOFT = '#9bafc1'
CYAN = '#35d5e4'
ORANGE = '#f9a353'
RED = '#f17b79'


def as_mb(n: int) -> str:
    return f'{n / 1_000_000:,.2f} MB'.replace(',', 'X').replace('.', ',').replace('X', '.')


class LolloPhotoGui:
    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title('LolloPhoto Optimizer · 1.2.0 — Oltre il Sentiero')
        module = Path(__file__).resolve()
        for folder in (module.parents[1], module.parents[1] / ".." / ".."):
            icon = folder / 'assets' / 'lollophoto.ico'
            if os.name == 'nt' and icon.is_file():
                self.root.iconbitmap(default=str(icon))
                break
        self.root.geometry('1230x800')
        self.root.minsize(820, 600)
        self.root.configure(bg=BG)
        self.events: queue.Queue = queue.Queue()
        self.stop_event = threading.Event()
        self.busy = False
        self.photos = []
        self.duplicate_report = None
        self.similar_report = None
        self.similar_keep = {}
        self.similar_selected = {}
        self.duplicate_keep: dict[int, str] = {}
        self.total_source_bytes = 0
        pictures = Path.home() / 'Pictures'
        self.source = tk.StringVar(value=str(pictures if pictures.is_dir() else Path.home()))
        self.destination = tk.StringVar(value=str(Path.home() / 'LolloPhoto_Web'))
        self.quality = tk.IntVar(value=82)
        self.quality_text = tk.StringVar(value="82")
        self.photo_width = tk.StringVar(value='1920')
        self.pano_width = tk.StringVar(value='4096')
        self.thumb_width = tk.StringVar(value='640')
        self.thumbnails = tk.BooleanVar(value=True)
        self.overwrite = tk.BooleanVar(value=False)
        self.trusted_large_jpeg = tk.BooleanVar(value=False)
        self.exact_images_only = tk.BooleanVar(value=True)
        self.similar_threshold = tk.IntVar(value=12)
        self.state = tk.StringVar(value='Pronto. Seleziona una cartella e premi ANALIZZA.')
        self.summary = tk.StringVar(value='Nessuna fotografia analizzata')
        self.progress = tk.DoubleVar(value=0)
        self._style()
        self._ui()
        self.root.after(70, self._drain)

    def _style(self) -> None:
        style = ttk.Style(self.root)
        style.theme_use('clam')
        style.configure('TFrame', background=BG)
        style.configure('Panel.TFrame', background=PANEL)
        style.configure('TLabel', background=BG, foreground=FG, font=('Segoe UI', 10))
        style.configure('Soft.TLabel', background=BG, foreground=SOFT, font=('Segoe UI', 9))
        style.configure('Panel.TLabel', background=PANEL, foreground=FG, font=('Segoe UI', 10))
        style.configure('TEntry', fieldbackground=FIELD, foreground=FG, borderwidth=0, insertcolor=FG, padding=7)
        style.configure('TCombobox', fieldbackground=FIELD, foreground=FG, padding=4)
        style.map('TCombobox', fieldbackground=[('readonly', FIELD)], foreground=[('readonly', FG)])
        style.configure('TButton', background=FIELD, foreground=FG, borderwidth=0, font=('Segoe UI', 10, 'bold'), padding=(12, 9))
        style.map('TButton', background=[('active', '#37516b')])
        style.configure('Accent.TButton', background=CYAN, foreground='#08151b', borderwidth=0,
                        font=('Segoe UI', 10, 'bold'), padding=(14, 10))
        style.map('Accent.TButton', background=[('active', '#99f3fa')])
        style.configure('Orange.TButton', background=ORANGE, foreground='#17191d', borderwidth=0,
                        font=('Segoe UI', 10, 'bold'), padding=(14, 10))
        style.map('Orange.TButton', background=[('active', '#ffd4a5')])
        style.configure('TCheckbutton', background=BG, foreground=FG, font=('Segoe UI', 9))
        style.map('TCheckbutton', background=[('active', BG)], foreground=[('active', FG)])
        style.configure('Horizontal.TProgressbar', troughcolor=FIELD, background=CYAN, thickness=9)
        style.configure('Treeview', background=PANEL, fieldbackground=PANEL, foreground=FG,
                        borderwidth=0, rowheight=27, font=('Segoe UI', 9))
        style.map('Treeview', background=[('selected', '#2b6b7b')], foreground=[('selected', FG)])
        style.configure('Treeview.Heading', background=FIELD, foreground=CYAN, font=('Segoe UI', 9, 'bold'))

    def _ui(self) -> None:
        head = tk.Frame(self.root, bg=BG)
        head.pack(fill='x', padx=22, pady=(18, 10))
        tk.Label(head, text='LolloPhoto', bg=BG, fg=FG, font=('Segoe UI', 26, 'bold')).pack(side='left')
        tk.Label(head, text=' OPTIMIZER', bg=BG, fg=CYAN, font=('Segoe UI', 20, 'bold')).pack(side='left', pady=(5, 0))
        tk.Label(head, text='  v1.2.0', bg=BG, fg=SOFT, font=('Segoe UI', 10)).pack(side='left', pady=(14, 0))
        tk.Label(head, text='Oltre il Sentiero · Camminare. Osservare. Meravigliarsi.',
                 bg=BG, fg=SOFT, font=('Segoe UI', 9)).pack(side='right', pady=(15, 0))

        folderpanel = tk.Frame(self.root, bg=PANEL)
        folderpanel.pack(fill='x', padx=22, pady=(0, 10))
        folderpanel.columnconfigure(1, weight=1)
        self._folder_row(folderpanel, 0, 'ORIGINE · foto originali', self.source)
        self._folder_row(folderpanel, 1, 'DESTINAZIONE · copie WebP', self.destination)

        controls = tk.Frame(self.root, bg=BG)
        controls.pack(fill='x', padx=22, pady=(2, 12))
        opt = tk.Frame(controls, bg=BG)
        opt.pack(side='left', fill='x', expand=True)
        for col, (title, var, values) in enumerate([
            ('Foto max px', self.photo_width, ('1280', '1600', '1920', '2560')),
            ('Panorami max px', self.pano_width, ('2048', '3072', '4096', '6144')),
            ('Miniature px', self.thumb_width, ('320', '480', '640', '800')),
        ]):
            c = tk.Frame(opt, bg=BG)
            c.grid(row=0, column=col, padx=(0, 16), sticky='w')
            tk.Label(c, text=title, bg=BG, fg=SOFT, font=('Segoe UI', 9)).pack(anchor='w', pady=(0, 5))
            ttk.Combobox(c, textvariable=var, values=values, width=12, state='readonly').pack(anchor='w')

        quality_frame = tk.Frame(controls, bg=BG)
        quality_frame.pack(side='right', anchor='n')
        tk.Label(quality_frame, text='Qualità WebP', bg=BG, fg=SOFT, font=('Segoe UI', 9)).pack(anchor='w')
        qline = tk.Frame(quality_frame, bg=BG)
        qline.pack()
        tk.Label(qline, text='%', bg=BG, fg=ORANGE, font=('Segoe UI', 12, 'bold')).pack(side='right')
        qentry = ttk.Entry(qline, width=5, textvariable=self.quality_text, justify='center')
        qentry.pack(side='right', padx=(3, 0))
        qentry.bind('<FocusOut>', lambda e: self._sync_quality_entry())
        qentry.bind('<Return>', lambda e: self._sync_quality_entry())
        tk.Scale(qline, from_=1, to=100, resolution=1, variable=self.quality, orient='horizontal',
                 showvalue=False, length=160, bg=BG, fg=FG, troughcolor=FIELD,
                 activebackground=CYAN, highlightthickness=0, bd=0,
                 command=self._sync_quality_slider).pack(side='left')

        checks = tk.Frame(self.root, bg=BG)
        checks.pack(fill='x', padx=22, pady=(0, 12))
        ttk.Checkbutton(checks, text='Genera miniature per il sito leggero (consigliato)', variable=self.thumbnails).pack(side='left', padx=(0, 25))
        ttk.Checkbutton(checks, text='Sovrascrivi SOLO le copie già generate', variable=self.overwrite).pack(side='left', padx=(0, 20))
        ttk.Checkbutton(checks, text='JPEG enormi ATTENDIBILI (max 260 MP)', variable=self.trusted_large_jpeg).pack(side='left')

        actions = tk.Frame(self.root, bg=BG)
        actions.pack(fill='x', padx=22, pady=(0, 12))
        self.analyze_btn = ttk.Button(actions, text='1  ANALIZZA CARTELLA', style='Accent.TButton', command=lambda: self._start('scan'))
        self.analyze_btn.pack(side='left', padx=(0, 9))
        self.export_btn = ttk.Button(actions, text='2  ESPORTA PER IL SITO', style='Orange.TButton', command=lambda: self._start('export'))
        self.export_btn.pack(side='left', padx=(0, 9))
        self.stop_btn = ttk.Button(actions, text='INTERROMPI', command=self._cancel, state='disabled')
        self.stop_btn.pack(side='left', padx=(0, 9))
        ttk.Button(actions, text='APRI CARTELLA RISULTATI', command=self._open_destination).pack(side='right')
        additions = tk.Frame(self.root, bg=BG)
        additions.pack(fill='x', padx=22, pady=(0, 9))
        self.preview_btn = ttk.Button(additions, text='ANTEPRIMA E CONFRONTO', command=self._start_preview)
        self.preview_btn.pack(side='left', padx=(0, 9))
        self.duplicate_btn = ttk.Button(additions, text='3  CERCA DUPLICATI IDENTICI', command=lambda: self._start('duplicates'))
        self.duplicate_btn.pack(side='left', padx=(0, 8))
        self.similar_btn = ttk.Button(additions, text='4  CERCA FOTO SIMILI', command=lambda: self._start('similar'))
        self.similar_btn.pack(side='left', padx=(0, 8))
        ttk.Checkbutton(additions, text='Solo fotografie (duplicati)', variable=self.exact_images_only).pack(side='left')
        tk.Label(additions, text='· Similarità dHash (0–32)', bg=BG, fg=SOFT).pack(side='left', padx=(9, 3))
        ttk.Combobox(additions, width=4, textvariable=self.similar_threshold, state='readonly',
                     values=(4,6,8,10,12,16,20,24,28,32)).pack(side='left')
        tk.Label(self.root, text='SHA-256: file identici · dHash: fotografie potenzialmente simili, sempre da verificare visivamente',
                 bg=BG, fg=SOFT, font=('Segoe UI', 9), anchor='w').pack(fill='x', padx=22, pady=(0, 7))

        tk.Label(self.root, textvariable=self.summary, bg=BG, fg=FG,
                 font=('Segoe UI', 11, 'bold'), anchor='w').pack(fill='x', padx=22, pady=(0, 7))
        content = tk.Frame(self.root, bg=PANEL)
        content.pack(fill='both', expand=True, padx=22, pady=(0, 12))
        content.grid_columnconfigure(0, weight=1)
        content.grid_rowconfigure(0, weight=1)
        cols = ('file', 'kind', 'size', 'weight', 'status')
        self.tree = ttk.Treeview(content, columns=cols, show='headings', selectmode='browse')
        columns = [('file', 'File', 280), ('kind', 'Tipo rilevato', 250),
                   ('size', 'Pixel', 130), ('weight', 'Originale', 110), ('status', 'Esito', 130)]
        for col, caption, w in columns:
            self.tree.heading(col, text=caption)
            self.tree.column(col, width=w, minwidth=75, anchor='w' if col in ('file','kind','status') else 'center')
        self.tree.tag_configure('problem', foreground=RED)
        self.tree.tag_configure('pano', foreground=CYAN)
        self.tree.grid(row=0, column=0, sticky='nsew')
        scroll = ttk.Scrollbar(content, orient='vertical', command=self.tree.yview)
        scroll.grid(row=0, column=1, sticky='ns')
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.bind('<<TreeviewSelect>>', self._select_file)
        self.detail = tk.Label(self.root, text='I metadati GPano vengono aggiornati nelle copie; gli EXIF/GPS non vengono esportati.',
                               bg=BG, fg=SOFT, font=('Segoe UI', 9), anchor='w', wraplength=950)
        self.detail.pack(fill='x', padx=22, pady=(0, 9))
        ttk.Progressbar(self.root, variable=self.progress, maximum=100, style='Horizontal.TProgressbar').pack(fill='x', padx=22)
        tk.Label(self.root, textvariable=self.state, bg=BG, fg=CYAN, font=('Segoe UI', 9), anchor='w').pack(fill='x', padx=22, pady=(7, 14))

    def _folder_row(self, panel: tk.Frame, r: int, title: str, var: tk.StringVar) -> None:
        tk.Label(panel, text=title, bg=PANEL, fg=SOFT, font=('Segoe UI', 9, 'bold'),
                 width=27, anchor='w').grid(row=r, column=0, padx=(16, 5), pady=11, sticky='w')
        ttk.Entry(panel, textvariable=var).grid(row=r, column=1, padx=6, pady=9, sticky='ew')
        ttk.Button(panel, text='SFOGLIA', command=lambda: self._choose(var)).grid(row=r, column=2, padx=(5, 16), pady=7)

    def _choose(self, variable: tk.StringVar) -> None:
        initial = variable.get()
        if not Path(initial).is_dir():
            initial = str(Path.home())
        chosen = filedialog.askdirectory(initialdir=initial, title='Scegli una cartella')
        if chosen:
            variable.set(chosen)

    def _sync_quality_slider(self, value: str) -> None:
        self.quality_text.set(str(int(float(value))))

    def _sync_quality_entry(self) -> None:
        try:
            quality = int(self.quality_text.get().strip())
        except ValueError:
            return
        if 1 <= quality <= 100:
            self.quality.set(quality)

    def _get_quality(self) -> int:
        try:
            quality = int(self.quality_text.get().strip())
        except ValueError:
            raise ValueError('Inserisci la qualità WebP come numero intero da 1 a 100.')
        if not (1 <= quality <= 100):
            raise ValueError('La qualità WebP deve essere tra 1 e 100%.')
        return quality

    def _config(self) -> Config:
        return Config(source=self.source.get().strip(), destination=self.destination.get().strip(),
                      quality=self._get_quality(), photo_width=int(self.photo_width.get()),
                      panorama_width=int(self.pano_width.get()), thumbnail_width=int(self.thumb_width.get()),
                      create_thumbnails=self.thumbnails.get(), overwrite=self.overwrite.get(),
                      trusted_large_jpeg=self.trusted_large_jpeg.get())

    def _start(self, mode: str) -> None:
        if self.busy:
            return
        try:
            cfg = self._config()
            if mode == 'export':
                cfg.validate()
                if cfg.trusted_large_jpeg and not messagebox.askyesno('JPEG molto grandi',
                    'Modalità JPEG enormi: usala solo su file attendibili. Immagini oltre 260 MP\n'
                    'o non ridimensionabili in sicurezza saranno saltate. Continuare?',
                    default=messagebox.NO,parent=self.root):
                    return
                if not self._confirm_destination(cfg):
                    self.state.set('Esportazione annullata: nessuna cartella creata.')
                    return
            elif not Path(cfg.source).is_dir():
                raise ValueError('Seleziona una cartella di origine valida.')
        except (ValueError, RuntimeError) as e:
            messagebox.showerror('Controlla le cartelle', str(e))
            return
        self.busy = True
        self.stop_event.clear()
        self.progress.set(0)
        if mode not in ('duplicates', 'similar'):
            self.photos = []
            for row in self.tree.get_children():
                self.tree.delete(row)
        self.analyze_btn.configure(state='disabled')
        self.export_btn.configure(state='disabled')
        self.duplicate_btn.configure(state='disabled')
        self.similar_btn.configure(state='disabled')
        self.preview_btn.configure(state='disabled')
        self.stop_btn.configure(state='normal')
        self.state.set('Analisi delle immagini in corso…')
        scan_options = (self.exact_images_only.get(), self.similar_threshold.get())
        threading.Thread(target=self._worker, args=(mode, cfg, scan_options), daemon=True).start()

    def _confirm_destination(self, cfg: Config) -> bool:
        """Ask before creating an absent output directory (called on Tk main thread)."""
        dest = Path(cfg.destination).expanduser().resolve()
        if dest.is_dir():
            return True
        if dest.exists():
            raise ValueError('La destinazione esiste, ma non è una cartella.')
        children = 'web/ e miniature/' if cfg.create_thumbnails else 'web/'
        confirmed = messagebox.askyesno(
            'Creare cartella di destinazione?',
            f'La cartella di destinazione non esiste:\n\n{dest}\n\n'
            f'Vuoi crearla? Verranno generate le sottocartelle {children} '
            'e i file di catalogo e rapporto.\n\n'
            'Le fotografie originali non saranno modificate.',
            parent=self.root,
            default=messagebox.NO,
        )
        if not confirmed:
            return False
        try:
            dest.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise ValueError(f'Impossibile creare la cartella di destinazione: {exc}') from exc
        if not dest.is_dir():
            raise ValueError('La destinazione non è una cartella.')
        return True

    def _worker(self, mode: str, cfg: Config, scan_options: tuple[bool,int]) -> None:
        try:
            if mode == 'duplicates':
                report = find_duplicates(cfg.source, callback=lambda name, i, n:
                                         self.events.put(('dup_progress', name, i, n)),
                                         cancel=self.stop_event.is_set, images_only=scan_options[0])
                self.events.put(('duplicates_done', report))
                return
            if mode == 'similar':
                report = find_similar(cfg.source, callback=lambda name, i, n:
                                     self.events.put(('similar_progress', name, i, n)),
                                     cancel=self.stop_event.is_set, threshold=scan_options[1])
                self.events.put(('similar_done', report))
                return
            photos = scan(cfg.source, callback=lambda info, i, n:
                          self.events.put(('scanned', info, i, n)), cancel=self.stop_event.is_set,
                          trusted_large_jpeg=cfg.trusted_large_jpeg)
            if self.stop_event.is_set():
                self.events.put(('done', None, 'Analisi interrotta.'))
                return
            if mode == 'scan':
                self.events.put(('done', photos, 'Analisi completata. Nessun originale modificato.'))
                return
            self.events.put(('phase', 'Ottimizzazione e creazione copie WebP in corso…'))
            manifest = export_folder(cfg, photos, callback=lambda row, i, n:
                                     self.events.put(('exported', row, i, n)), cancel=self.stop_event.is_set)
            self.events.put(('done', photos, f"Esportate {manifest['success']} foto, errori {manifest['errors']} · "
                            f"Dimensione copie: {as_mb(manifest['output_bytes'])}. "
                            f"Catalogo: catalogo-foto.json"))
        except Exception as e:
            self.events.put(('error', str(e)))

    def _drain(self) -> None:
        try:
            while True:
                event = self.events.get_nowait()
                t = event[0]
                if t == 'scanned':
                    _, info, i, n = event
                    self.photos.append(info)
                    tag = 'problem' if info.error or info.kind == 'gpano_invalid' else ('pano' if info.pano else '')
                    self.tree.insert('', 'end', iid=str(i-1), values=(info.relative_path, info.label,
                                     f'{info.width}×{info.height}', as_mb(info.bytes),
                                     'ERRORE' if info.error else 'Rilevata'), tags=(tag,))
                    self.progress.set(i / max(n, 1) * 100)
                    if i % 2 == 0 or i == n:
                        self._update_summary()
                elif t == 'phase':
                    self.progress.set(0)
                    self.state.set(event[1])
                elif t == 'exported':
                    _, row, i, n = event
                    if self.tree.exists(str(i-1)):
                        self.tree.set(str(i-1), 'status', row.get('status', ''))
                        if row.get('status') == 'errore':
                            self.tree.item(str(i-1), tags=('problem',))
                    self.progress.set(i / max(n, 1) * 100)
                    self.state.set(f'Elaborazione {i}/{n}: {row.get("source", "")}')
                elif t == 'dup_progress':
                    _, name, i, n = event
                    self.progress.set(100 * i / max(n, 1))
                    self.state.set(f'Confronto SHA-256 {i}/{n}: {name}')
                elif t == 'similar_progress':
                    _, name, i, n = event
                    self.progress.set(100 * i / max(n, 1))
                    self.state.set(f'Analisi fotografica visiva {i}/{n}: {name}')
                elif t == 'similar_done':
                    self.similar_report = event[1]
                    self._finished()
                    r = self.similar_report
                    self.state.set(f'Possibili gruppi visivi: {r["potential_groups"]}; '
                                   f'foto da verificare: {r["potential_matches"]}; '
                                   f'errori/immagini saltate: {len(r["errors"])}.')
                    self._show_similar(r)
                elif t == 'similar_move_done':
                    result = event[1]
                    self._finished()
                    self.similar_report = None
                    self.state.set(f'Foto simili spostate su selezione esplicita: {result["moved"]}.')
                    messagebox.showinfo('Foto simili', f'Spostati: {result["moved"]}\n'
                        f'Errori: {len(result["errors"])}\n'
                        f'Registro ripristino: {result["journal_path"]}\n'
                        'Gli originali selezionati restano nella cartella di origine.')
                elif t == 'duplicates_done':
                    self.duplicate_report = event[1]
                    self.duplicate_keep = {}
                    r = self.duplicate_report
                    self.state.set(f'Duplicati: {r["duplicate_groups"]} gruppi, '
                                   f'{r["duplicate_copies"]} copie aggiuntive, '
                                   f'{as_mb(r["reclaimable_bytes"])} potenzialmente recuperabili.'
                                   + (' SCANSIONE INTERROTTA: risultati incompleti.' if r['interrupted'] else ''))
                    self._finished()
                    self._show_duplicates(r)
                elif t == 'dup_move_done':
                    result = event[1]
                    self._finished()
                    self.state.set(f"Spostati {result['moved']} duplicati · "
                                   f"{as_mb(result.get('moved_bytes', 0))} liberati in origine. "
                                   f"Errori: {len(result['errors'])}.")
                    messagebox.showinfo('Spostamento duplicati',
                        f"File spostati: {result['moved']}\n"
                        f"Errori: {len(result['errors'])}\n"
                        f"Interrotto: {'sì' if result['interrupted'] else 'no'}\n\n"
                        f"Registro di ripristino:\n{result['journal_path']}\n\n"
                        'La scansione dei duplicati va ripetuta prima di un altro spostamento.')
                    self.duplicate_report = None
                elif t == 'dup_restore_done':
                    result = event[1]
                    self._finished()
                    self.state.set(f"Ripristinati {result['restored']} file; "
                                   f"errori: {len(result['errors'])}.")
                    messagebox.showinfo('Ripristino duplicati',
                        f"File ripristinati: {result['restored']}\n"
                        f"Errori: {len(result['errors'])}\n"
                        f"Interrotto: {'sì' if result['interrupted'] else 'no'}\n\n"
                        f"Registro:\n{result['journal_path']}")
                    self.duplicate_report = None
                elif t == 'dup_action_error':
                    self._finished()
                    self.state.set('Operazione duplicati non completata: ' + event[1])
                    messagebox.showerror('Duplicati', event[1])
                elif t == 'preview_ready':
                    self._display_preview(event[1], event[2], event[3])
                elif t == 'preview_error':
                    window, reason = event[1], event[2]
                    if window.winfo_exists():
                        for child in window.winfo_children():
                            child.destroy()
                        ttk.Label(window, text='Errore: ' + reason, wraplength=500).pack(padx=20, pady=20)
                elif t == 'done':
                    self.state.set(event[2])
                    self._finished()
                elif t == 'error':
                    self.state.set('Errore: ' + event[1])
                    self._finished()
                    messagebox.showerror('LolloPhoto', event[1])
        except queue.Empty:
            pass
        self.root.after(70, self._drain)

    def _update_summary(self) -> None:
        counts = Counter(p.kind for p in self.photos)
        spheres = sum(counts[k] for k in ('sphere_full', 'sphere_partial_vertical', 'sphere_partial'))
        pano = counts['wide_panorama'] + counts['possible_sphere']
        self.summary.set(f'{len(self.photos)} foto · {spheres} GPano · {pano} panorami/possibili 360° · '
                         f'{as_mb(sum(p.bytes for p in self.photos))} originali')

    def _select_file(self, _event=None) -> None:
        selected = self.tree.selection()
        if not selected:
            return
        index = int(selected[0])
        if 0 <= index < len(self.photos):
            info = self.photos[index]
            extra = info.warning or info.error or 'Pronta per conversione in WebP.'
            if info.pano:
                p = info.pano
                extra += f' | Sfera equivalente: {p["full_width"]}×{p["full_height"]}, ritaglio ({p["left"]},{p["top"]})'
            self.detail.configure(text=f'{info.relative_path}: {extra}')

    def _cancel(self) -> None:
        self.stop_event.set()
        self.state.set('Interruzione richiesta: termina la fotografia in corso…')

    def _finished(self) -> None:
        self.busy = False
        self._update_summary()
        self.analyze_btn.configure(state='normal')
        self.export_btn.configure(state='normal')
        self.duplicate_btn.configure(state='normal')
        self.similar_btn.configure(state='normal')
        self.preview_btn.configure(state='normal')
        self.stop_btn.configure(state='disabled')

    def _open_destination(self) -> None:
        dest = Path(self.destination.get()).expanduser()
        if not dest.is_dir():
            messagebox.showinfo('Nessuna esportazione', 'La cartella di destinazione non è ancora stata creata.')
            return
        if os.name == 'nt':
            os.startfile(str(dest))
        else:
            messagebox.showinfo('Cartella risultati', str(dest))

    def _start_preview(self) -> None:
        selected = self.tree.selection()
        if not selected or not self.photos:
            messagebox.showinfo('Anteprima', 'Prima analizza una cartella e seleziona una fotografia.')
            return
        try:
            info = self.photos[int(selected[0])]
            cfg = self._config()
            cfg.validate()
        except (ValueError, RuntimeError) as exc:
            messagebox.showerror('Anteprima', str(exc))
            return
        window = tk.Toplevel(self.root)
        window.title('Confronto originale / WebP · LolloPhoto')
        window.geometry('1020x550')
        window.configure(bg=BG)
        tk.Label(window, text='Elaborazione della fotografia con le impostazioni selezionate…',
                 bg=BG, fg=FG).pack(pady=25)
        def worker():
            try:
                result = compare_quality(info, cfg, (450, 340))
                self.events.put(('preview_ready', window, info, result))
            except Exception as exc:
                self.events.put(('preview_error', window, str(exc)))
        threading.Thread(target=worker, daemon=True).start()

    def _display_preview(self, window: tk.Toplevel, info, result: dict) -> None:
        if not window.winfo_exists():
            return
        for child in window.winfo_children():
            child.destroy()
        tk.Label(window, text=info.relative_path, bg=BG, fg=FG,
                 font=('Segoe UI', 13, 'bold')).pack(pady=(15, 5))
        width, height = result['web_pixels']
        saving = result['saving_percent']
        text = (f"Originale {as_mb(result['source_bytes'])}   →   "
                f"WebP {as_mb(result['web_bytes'])} · Q {result['quality']}% · "
                f"{width}×{height} px   |   Risparmio reale {saving:+.1f}%")
        tk.Label(window, text=text, bg=BG, fg=ORANGE,
                 font=('Segoe UI', 11, 'bold')).pack(pady=(0, 10))
        images = tk.Frame(window, bg=BG)
        images.pack(fill='both', expand=True, padx=10)
        window._lollo_images = []  # Keep references for Tkinter.
        for label, key in [('ORIGINALE', 'original'), ('COPIA WEBP', 'compressed')]:
            frame = tk.Frame(images, bg=PANEL)
            frame.pack(side='left', expand=True, fill='both', padx=7)
            tk.Label(frame, text=label, bg=PANEL, fg=CYAN,
                     font=('Segoe UI', 11, 'bold')).pack(pady=(12, 4))
            tk_img = ImageTk.PhotoImage(result[key], master=window)
            window._lollo_images.append(tk_img)
            tk.Label(frame, image=tk_img, bg=PANEL).pack(expand=True)
        tk.Label(window, text='Simulazione reale senza creare file. Per salvare, usa ESPORTA PER IL SITO. '
                 'Se la copia esiste già, abilita la sovrascrittura per applicare una nuova qualità.',
                 bg=BG, fg=SOFT, wraplength=960).pack(pady=12)

    def _show_duplicates(self, report: dict) -> None:
        window = tk.Toplevel(self.root)
        window.title('Duplicati identici · SHA-256 — LolloPhoto')
        window.geometry('1110x650')
        window.configure(bg=BG)
        tk.Label(window, text=(f"{report['total_files']} file esaminati · "
                              f"{report['duplicate_groups']} gruppi · "
                              f"{report['duplicate_copies']} copie aggiuntive · "
                              f"{as_mb(report['reclaimable_bytes'])} recuperabili (teorici)"),
                 bg=BG, fg=CYAN, font=('Segoe UI', 12, 'bold')).pack(fill='x', padx=17, pady=12)
        if report['interrupted']:
            tk.Label(window, text='ATTENZIONE: scansione interrotta. Spostamento disabilitato.',
                     bg=BG, fg=RED).pack(anchor='w', padx=18)
        tk.Label(window, text='Predefinito: conserva il primo file per ogni gruppo. Seleziona un altro file e premi CONSERVA SELEZIONATO per cambiarlo.',
                 bg=BG, fg=SOFT, wraplength=1000).pack(anchor='w', padx=18, pady=(0, 7))
        pane = tk.Frame(window, bg=BG)
        pane.pack(fill='both', expand=True, padx=18, pady=(0, 8))
        columns = ('group', 'action', 'file', 'mb', 'sha')
        table = ttk.Treeview(pane, columns=columns, show='headings', selectmode='browse')
        for key, label, width in [('group','Gruppo',70), ('action','Azione',110),
                                  ('file','File (percorso relativo)',525),
                                  ('mb','MB/file',100), ('sha','SHA-256',160)]:
            table.heading(key, text=label)
            table.column(key, width=width, anchor='w')
        table.pack(side='left', fill='both', expand=True)
        bar = ttk.Scrollbar(pane, orient='vertical', command=table.yview)
        bar.pack(side='right', fill='y')
        table.configure(yscrollcommand=bar.set)
        table.tag_configure('keep', foreground=CYAN)
        table.tag_configure('move', foreground=ORANGE)
        rows = {}
        for i, group in enumerate(report['groups']):
            self.duplicate_keep[i] = group['files'][0]
            for j, filename in enumerate(group['files']):
                iid = f'{i}:{j}'
                rows[iid] = (i, filename)
                keep = j == 0
                table.insert('', 'end', iid=iid, values=(i+1, 'CONSERVA' if keep else 'SPOSTA',
                              filename, as_mb(group['size_bytes']), group['sha256'][:20] + '…'),
                              tags=('keep' if keep else 'move',))

        def set_keeper():
            selected = table.selection()
            if not selected:
                messagebox.showinfo('Seleziona file', 'Seleziona il file da conservare.', parent=window)
                return
            group_index, filename = rows[selected[0]]
            self.duplicate_keep[group_index] = filename
            for rowid, (idx, member) in rows.items():
                if idx != group_index:
                    continue
                retain = member == filename
                table.set(rowid, 'action', 'CONSERVA' if retain else 'SPOSTA')
                table.item(rowid, tags=('keep' if retain else 'move',))

        controls = tk.Frame(window, bg=BG)
        controls.pack(fill='x', padx=18, pady=10)
        ttk.Button(controls, text='CONSERVA SELEZIONATO', command=set_keeper).pack(side='left', padx=(0,8))
        ttk.Button(controls, text='SALVA REPORT JSON + CSV',
                   command=lambda: self._save_duplicate_report(window, report)).pack(side='left', padx=(0,8))
        move_btn = ttk.Button(controls, text='SPOSTA COPIE IN ECCESSO', style='Orange.TButton',
                   command=lambda: self._ask_move_duplicates(window, report))
        move_btn.pack(side='left', padx=(0,8))
        if report['interrupted'] or not report['groups']:
            move_btn.configure(state='disabled')
        ttk.Button(controls, text='RIPRISTINA DA REGISTRO',
                   command=lambda: self._ask_restore_duplicates(window)).pack(side='right')
        tk.Label(window, text='Nessuna eliminazione definitiva. Quarantena esterna all’origine, con struttura e nomi conservati. Il ripristino non sovrascrive i file.',
                 bg=BG, fg=SOFT, wraplength=1040).pack(anchor='w', padx=18, pady=(0, 13))

    def _duplicate_action_worker(self, operation: str, *args) -> None:
        try:
            if operation == 'similar_move':
                result = move_selected_similar(*args, callback=lambda name, i, n:
                         self.events.put(('dup_progress', name, i, n)), cancel=self.stop_event.is_set)
                self.events.put(('similar_move_done', result))
            elif operation == 'move':
                result = move_duplicates(*args, callback=lambda name, i, n:
                     self.events.put(('dup_progress', name, i, n)), cancel=self.stop_event.is_set)
                self.events.put(('dup_move_done', result))
            else:
                result = restore_duplicates(*args, callback=lambda name, i, n:
                     self.events.put(('dup_progress', name, i, n)), cancel=self.stop_event.is_set)
                self.events.put(('dup_restore_done', result))
        except Exception as exc:
            self.events.put(('dup_action_error', str(exc)))

    def _launch_duplicate_action(self, operation: str, *args) -> None:
        self.busy = True
        self.stop_event.clear()
        self.analyze_btn.configure(state='disabled')
        self.export_btn.configure(state='disabled')
        self.duplicate_btn.configure(state='disabled')
        self.similar_btn.configure(state='disabled')
        self.preview_btn.configure(state='disabled')
        self.stop_btn.configure(state='normal')
        self.state.set('Verifica e spostamento delle copie selezionate…' if operation in ('move', 'similar_move')
                       else 'Ripristino dei duplicati…')
        threading.Thread(target=self._duplicate_action_worker,
                         args=(operation, *args), daemon=True).start()

    def _ask_move_duplicates(self, window, report: dict) -> None:
        if self.busy or report is not self.duplicate_report:
            messagebox.showwarning('Nuova scansione necessaria',
                                   'Ripeti la ricerca dei duplicati prima di spostare.', parent=window)
            return
        source = Path(report['source']).expanduser().resolve()
        suggested = source.parent / 'LolloPhoto_Duplicati'
        value = simpledialog.askstring('Destinazione duplicati',
                        'Dove spostare i duplicati? La cartella deve essere FUORI dall’origine.\n'
                        'Verrà creata una sottocartella datata con registro di ripristino.',
                        initialvalue=str(suggested), parent=window)
        if value is None or not value.strip():
            return
        destination = Path(value.strip()).expanduser().resolve()
        if destination == source or destination in source.parents or source in destination.parents:
            messagebox.showerror('Destinazione non sicura',
                'La quarantena deve essere esterna alla cartella di origine e non contenerla.',
                parent=window)
            return
        if destination.exists() and not destination.is_dir():
            messagebox.showerror('Destinazione non valida',
                                 'Il percorso esiste, ma non è una cartella.', parent=window)
            return
        if not destination.exists():
            if not messagebox.askyesno('Creare la cartella?',
                f'Vuoi creare questa cartella?\n{destination}',
                default=messagebox.NO, parent=window):
                return
        try:
            plan = build_move_plan(report, self.duplicate_keep)
        except ValueError as exc:
            messagebox.showerror('Rapporto non valido', str(exc), parent=window)
            return
        count = sum(len(g['moved']) for g in plan)
        bytes_count = sum(g['size_bytes'] * len(g['moved']) for g in plan)
        if not count:
            messagebox.showinfo('Nessuna copia', 'Non ci sono copie da spostare.', parent=window)
            return
        if not messagebox.askyesno('Confermi lo spostamento?',
                f'Spostare {count} copie identiche ({as_mb(bytes_count)}) in:\n{destination}\n\n'
                f'Per ciascuno dei {len(plan)} gruppi resterà almeno un file in origine.\n'
                'I file saranno verificati nuovamente tramite SHA-256.\n'
                'Le copie spostate saranno ripristinabili.\n\nProcedere?',
                default=messagebox.NO, parent=window):
            return
        window.destroy()
        self._launch_duplicate_action('move', report, destination, dict(self.duplicate_keep))

    def _ask_restore_duplicates(self, window=None) -> None:
        if self.busy:
            return
        journal = filedialog.askopenfilename(title='Seleziona registro-ripristino.json',
                 filetypes=[('Registro JSON', '*.json')], parent=window or self.root)
        if not journal:
            return
        if not messagebox.askyesno('Conferma ripristino',
                    'Ripristinare i file dal registro selezionato?\n'
                    'I file già presenti nella cartella originale NON verranno sovrascritti.',
                    default=messagebox.NO, parent=window or self.root):
            return
        if window is not None:
            window.destroy()
        self._launch_duplicate_action('restore', journal)

    def _save_duplicate_report(self, window, report: dict) -> None:
        destination = Path(self.destination.get().strip()).expanduser().resolve()
        source = Path(report['source']).resolve()
        if destination == source or destination in source.parents or source in destination.parents:
            messagebox.showerror('Cartelle separate', 'Il rapporto deve essere salvato in una cartella distinta dagli originali.', parent=window)
            return
        if not destination.exists():
            if not messagebox.askyesno('Creare destinazione?',
                                       f'Vuoi creare la cartella per i rapporti?\n{destination}',
                                       parent=window, default=messagebox.NO):
                return
        try:
            json_path, csv_path = save_duplicates_report(report, destination)
        except OSError as exc:
            messagebox.showerror('Salvataggio', str(exc), parent=window)
            return
        messagebox.showinfo('Rapporti salvati', f'{json_path.name}\n{csv_path.name}\n\nCartella: {destination}', parent=window)

    def _show_similar(self, report: dict) -> None:
        window = tk.Toplevel(self.root)
        window.title('Possibili fotografie simili — confronto manuale · LolloPhoto')
        window.geometry('1190x800')
        window.configure(bg=BG)
        tk.Label(window, text=(f"{report['total_files']} fotografie · {report['potential_groups']} gruppi possibili · "
            f"{report['potential_matches']} confronti da verificare · {len(report['errors'])} file saltati"),
            bg=BG,fg=CYAN,font=('Segoe UI',12,'bold')).pack(fill='x',padx=15,pady=(12,5))
        tk.Label(window,text='Somiglianza NON significa duplicato. Nessun file verrà spostato senza selezione manuale.',
                 bg=BG,fg=SOFT).pack(anchor='w',padx=15,pady=(0,8))
        pane=tk.Frame(window,bg=BG);pane.pack(fill='both',expand=True,padx=15)
        cols=('group','action','filename','distance','size')
        table=ttk.Treeview(pane,columns=cols,show='headings',selectmode='browse',height=10)
        for k,title,width in [('group','Gruppo',70),('action','Decisione',140),
                              ('filename','Fotografia',605),('distance','dHash (0 = identica)',170),
                              ('size','MB',90)]:
            table.heading(k,text=title);table.column(k,width=width)
        table.pack(side='left',fill='both',expand=True)
        scroll=ttk.Scrollbar(pane,orient='vertical',command=table.yview);scroll.pack(side='right',fill='y')
        table.configure(yscrollcommand=scroll.set)
        table.tag_configure('keep',foreground=CYAN)
        table.tag_configure('move',foreground=ORANGE)
        rows={}
        self.similar_keep={};self.similar_selected={}
        for idx,g in enumerate(report['groups']):
            keeper=g['representative'];self.similar_keep[idx]=keeper;self.similar_selected[idx]=set()
            for k,entry in enumerate(g['files']):
                file=entry['file'];iid=f'{idx}:{k}';rows[iid]=(idx,file)
                table.insert('', 'end',iid=iid,values=(idx+1,
                    'CONSERVA' if file==keeper else 'DA VALUTARE',file,entry['distance'],
                    as_mb(entry['size_bytes'])),tags=('keep' if file==keeper else '',))
        compare=tk.Frame(window,bg=BG);compare.pack(fill='x',padx=15,pady=(10,6))
        left=tk.Label(compare,text='File da conservare',bg=FIELD,fg=FG,width=70,height=10)
        right=tk.Label(compare,text='File selezionato',bg=FIELD,fg=FG,width=70,height=10)
        left.pack(side='left',fill='both',expand=True,padx=(0,5))
        right.pack(side='left',fill='both',expand=True,padx=(5,0))
        refs=[]
        def preview(path,widget):
            try:
                with Image.open(path) as original:
                    if original.format=='JPEG':
                        original.draft('RGB',(650,350))
                    im=ImageOps.exif_transpose(original)
                    im.thumbnail((525,250),Image.Resampling.LANCZOS)
                    picture=ImageTk.PhotoImage(im.copy(),master=window)
                    refs.append(picture)
                    widget.configure(image=picture,text='',height=260)
            except (OSError,ValueError,Image.DecompressionBombError) as exc:
                widget.configure(image='',text='Anteprima non disponibile: '+str(exc)[:65])
        def update_preview(_e=None):
            selected=table.selection()
            if not selected:return
            idx,file=rows[selected[0]]
            refs.clear()
            origin=Path(report['source'])
            preview(origin/self.similar_keep[idx],left)
            preview(origin/file,right)
        table.bind('<<TreeviewSelect>>',update_preview)
        def refresh(idx):
            keeper=self.similar_keep[idx]
            for rowid,(g,file) in rows.items():
                if g!=idx:continue
                action='CONSERVA' if file==keeper else ('SPOSTA' if file in self.similar_selected[idx] else 'DA VALUTARE')
                table.set(rowid,'action',action)
                table.item(rowid,tags=('keep' if file==keeper else 'move' if file in self.similar_selected[idx] else '',))
        def set_keeper():
            selected=table.selection()
            if not selected:return
            idx,file=rows[selected[0]]
            self.similar_keep[idx]=file
            self.similar_selected[idx].discard(file)
            refresh(idx);update_preview()
        def toggle_move():
            selected=table.selection()
            if not selected:return
            idx,file=rows[selected[0]]
            if file==self.similar_keep[idx]:
                messagebox.showinfo('Conservazione','Il file scelto come originale deve rimanere.',parent=window)
                return
            target=self.similar_selected[idx]
            if file in target:target.remove(file)
            else:target.add(file)
            refresh(idx)
        actions=tk.Frame(window,bg=BG);actions.pack(fill='x',padx=15,pady=8)
        ttk.Button(actions,text='CONSERVA SELEZIONATO',command=set_keeper).pack(side='left',padx=(0,6))
        ttk.Button(actions,text='SELEZIONA / DESELEZIONA DA SPOSTARE',command=toggle_move).pack(side='left',padx=(0,6))
        def save_report():
            dest=Path(self.destination.get().strip()).expanduser().resolve()
            if not dest.exists() and not messagebox.askyesno('Crea cartella?',f'Creare {dest}?',parent=window):return
            try:
                a,b=save_similar_report(report,dest)
                messagebox.showinfo('Rapporti',f'Salvati: {a.name}, {b.name}',parent=window)
            except (ValueError,OSError) as exc:messagebox.showerror('Errore',str(exc),parent=window)
        ttk.Button(actions,text='SALVA REPORT',command=save_report).pack(side='left')
        def ask_move():
            if self.busy or self.similar_report is not report:return
            if report['interrupted']:
                messagebox.showerror('Ricerca incompleta','Ripeti la ricerca prima di spostare.',parent=window);return
            total=sum(len(v) for v in self.similar_selected.values())
            if not total:
                messagebox.showinfo('Selezione','Seleziona manualmente le foto da spostare.',parent=window);return
            suggested=Path(report['source']).parent/'LolloPhoto_Simili'
            dest=filedialog.askdirectory(title='Destinazione quarantena foto simili',initialdir=str(suggested.parent),parent=window)
            if not dest:return
            source=Path(report['source']).resolve();d=Path(dest).resolve()
            if d==source or d in source.parents or source in d.parents:
                messagebox.showerror('Cartelle','Destinazione e origine devono essere separate.',parent=window);return
            if not messagebox.askyesno('CONFERMA FILE SIMILI',
                f'ATTENZIONE: {total} file sono solo visivamente SIMILI, non identici.\n'
                'Potrebbero essere fotografie diverse e importanti.\n\n'
                'Spostare SOLO i file che hai marcato manualmente?\n'
                'Sarà conservato un file per gruppo e creato un registro di ripristino.',
                default=messagebox.NO,parent=window):return
            choices={idx:set(v) for idx,v in self.similar_selected.items() if v}
            keep=dict(self.similar_keep)
            window.destroy()
            self._launch_duplicate_action('similar_move',report,d,keep,choices)
        movebtn=ttk.Button(actions,text='SPOSTA SOLO SELEZIONATE',style='Orange.TButton',command=ask_move)
        movebtn.pack(side='right',padx=(8,0))
        if report['interrupted'] or not report['groups']:movebtn.configure(state='disabled')
        ttk.Button(actions,text='RIPRISTINA DA REGISTRO',command=lambda:self._ask_restore_duplicates(window)).pack(side='right')
        tk.Label(window,text='Attenzione: valutare sempre visivamente. Se non sei sicuro non selezionare la copia.',
                 bg=BG,fg=SOFT).pack(anchor='w',padx=15,pady=(3,14))
        if rows:
            first=next(iter(rows));table.selection_set(first);table.focus(first);update_preview()

    def run(self) -> None:
        self.root.mainloop()


def main() -> None:
    LolloPhotoGui().run()
