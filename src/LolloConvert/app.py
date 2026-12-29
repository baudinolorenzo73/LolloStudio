from __future__ import annotations

import ctypes
import os
import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageTk

from converter import convert

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "assets"
if not ASSETS.is_dir():
    ASSETS = ROOT.parents[1] / "assets"
SURFACE = "#101923"
PANEL = "#172731"
FIELD = "#20343f"
INK = "#e9f4f3"
MUTED = "#a9bec5"
MINT = "#63e6b2"

PDF = [("PDF", "*.pdf")]
IMAGES = [("Immagini", "*.jpg *.jpeg *.png *.webp *.bmp *.tif *.tiff")]
DOCUMENTS = [("Documenti di testo", "*.docx *.txt")]
OPERATIONS = {
    "merge": ("Unisci PDF", "Combina almeno due PDF nell’ordine della lista.", PDF, True),
    "extract": ("Estrai pagine", "Salva le pagine selezionate in un nuovo PDF.", PDF, False),
    "rotate": ("Ruota pagine", "Ruota tutto il PDF o un gruppo di pagine.", PDF, False),
    "text": ("PDF → TXT", "Estrai il testo già presente nel PDF.", PDF, False),
    "images": ("Immagini → PDF", "Crea un PDF con una pagina per immagine.", IMAGES, True),
    "document": ("DOCX / TXT → PDF", "Crea un PDF dai paragrafi e dal testo delle tabelle.", DOCUMENTS, False),
}


class ConverterApp:
    def __init__(self) -> None:
        if os.name == "nt":
            ctypes.windll.user32.SetProcessDPIAware()
        self.root = tk.Tk()
        self.root.title("LolloConvert 1.0.0 · by Lollo")
        self.root.geometry("940x630")
        self.root.minsize(790, 560)
        self.root.configure(bg=SURFACE)
        icon = ASSETS / "lolloconvert.ico"
        if os.name == "nt" and icon.is_file():
            self.root.iconbitmap(default=str(icon))

        self.operation = tk.StringVar(value="merge")
        self.pages = tk.StringVar()
        self.angle = tk.StringVar(value="90°")
        self.status = tk.StringVar(value="Seleziona i file da elaborare.")
        self.files: list[Path] = []
        self.pending = queue.Queue()
        self.last_output: Path | None = None
        self.busy = False
        self.configure_style()
        self.build_ui()
        self.select_operation()
        self.root.bind("<F1>", lambda _: self.show_help())
        self.root.protocol("WM_DELETE_WINDOW", self.close)

    def configure_style(self) -> None:
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure("TFrame", background=SURFACE)
        style.configure("Panel.TFrame", background=PANEL)
        style.configure("TLabel", background=SURFACE, foreground=INK, font=("Segoe UI", 10))
        style.configure("Header.TLabel", background=PANEL, foreground=MINT, font=("Segoe UI", 26, "bold"))
        style.configure("Brand.TLabel", background=PANEL, foreground=MUTED, font=("Segoe UI", 10))
        style.configure("Title.TLabel", foreground=INK, font=("Segoe UI", 19, "bold"))
        style.configure("Note.TLabel", foreground=MUTED)
        style.configure("TButton", background=FIELD, foreground=INK, padding=(12, 8), borderwidth=0,
                        font=("Segoe UI", 10))
        style.map("TButton", background=[("active", "#35515c")], foreground=[("disabled", MUTED)])
        style.configure("Accent.TButton", background=MINT, foreground="#10271e", font=("Segoe UI", 11, "bold"))
        style.map("Accent.TButton", background=[("active", "#94f4cd"), ("disabled", FIELD)])
        style.configure("Operation.TRadiobutton", background=PANEL, foreground=INK, padding=(14, 11),
                        font=("Segoe UI", 10, "bold"), indicatorcolor=FIELD)
        style.map("Operation.TRadiobutton", background=[("selected", "#265448"), ("active", FIELD)],
                  indicatorcolor=[("selected", MINT)])
        style.configure("TEntry", fieldbackground=FIELD, foreground=INK, insertcolor=INK, padding=6)
        style.configure("Treeview", background=PANEL, fieldbackground=PANEL, foreground=INK,
                        rowheight=32, borderwidth=0, font=("Segoe UI", 10))
        style.map("Treeview", background=[("selected", "#2b6255")], foreground=[("selected", INK)])
        style.configure("Treeview.Heading", background=FIELD, foreground=INK, padding=6)

    def build_ui(self) -> None:
        header = ttk.Frame(self.root, style="Panel.TFrame", padding=(22, 12))
        header.pack(fill="x", padx=20, pady=(18, 12))
        with Image.open(ASSETS / "marchio-lollo.png") as original:
            mark = original.convert("RGBA")
            mark.thumbnail((58, 58), Image.Resampling.LANCZOS)
            self.logo = ImageTk.PhotoImage(mark)
        ttk.Label(header, image=self.logo, style="Brand.TLabel").pack(side="left", padx=(0, 14))
        headings = ttk.Frame(header, style="Panel.TFrame")
        headings.pack(side="left")
        ttk.Label(headings, text="LolloConvert", style="Header.TLabel").pack(anchor="w")
        ttk.Label(headings, text="Oltre il Sentiero — con Lollo", style="Brand.TLabel").pack(anchor="w")
        ttk.Button(header, text="?  Aiuto", command=self.show_help).pack(side="right")

        body = ttk.Frame(self.root)
        body.pack(fill="both", expand=True, padx=20, pady=(0, 10))
        sidebar = ttk.Frame(body, style="Panel.TFrame", padding=8)
        sidebar.pack(side="left", fill="y", padx=(0, 18))
        self.choices = []
        for key, (title, _, _, _) in OPERATIONS.items():
            button = ttk.Radiobutton(sidebar, text=title, variable=self.operation, value=key,
                                     style="Operation.TRadiobutton", command=self.select_operation)
            button.pack(fill="x", pady=2)
            self.choices.append(button)
        content = ttk.Frame(body)
        content.pack(side="left", fill="both", expand=True)
        self.title = ttk.Label(content, style="Title.TLabel")
        self.title.pack(anchor="w")
        self.description = ttk.Label(content, style="Note.TLabel", wraplength=500)
        self.description.pack(anchor="w", pady=(2, 10))

        bar = ttk.Frame(content)
        bar.pack(fill="x", pady=(0, 7))
        self.add = ttk.Button(bar, text="Aggiungi file…", command=self.add_files)
        self.add.pack(side="left")
        self.file_actions = []
        for label, action in [("Su", lambda: self.move(-1)), ("Giù", lambda: self.move(1)), ("Rimuovi", self.remove)]:
            button = ttk.Button(bar, text=label, command=action)
            button.pack(side="left", padx=(6, 0))
            self.file_actions.append(button)

        listing = ttk.Frame(content)
        listing.pack(fill="both", expand=True)
        self.table = ttk.Treeview(listing, columns=("name", "folder"), show="headings", selectmode="browse", height=5)
        self.table.heading("name", text="File")
        self.table.heading("folder", text="Cartella")
        self.table.column("name", width=185, minwidth=120)
        self.table.column("folder", width=300, minwidth=120)
        scroll = ttk.Scrollbar(listing, orient="vertical", command=self.table.yview)
        self.table.configure(yscrollcommand=scroll.set)
        self.table.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

        options = ttk.Frame(content)
        options.pack(fill="x", pady=8)
        self.page_label = ttk.Label(options, text="Pagine")
        self.page_entry = ttk.Entry(options, textvariable=self.pages, width=17)
        self.page_help = ttk.Label(options, text="Es. 1,3-5", style="Note.TLabel")
        self.angle_choice = ttk.Combobox(options, textvariable=self.angle, values=("90°", "180°", "270°"),
                                          state="readonly", width=6)
        for column, control in enumerate((self.page_label, self.page_entry, self.page_help, self.angle_choice)):
            control.grid(row=0, column=column, padx=(0, 8), sticky="w")
        self.save = ttk.Button(content, text="Salva risultato…", style="Accent.TButton", command=self.save_output)
        self.save.pack(anchor="e")
        footer = ttk.Frame(self.root)
        footer.pack(fill="x", padx=20, pady=(0, 13))
        self.open_result = ttk.Button(footer, text="Apri risultato", command=self.show_output, state="disabled")
        self.open_result.pack(side="right")
        ttk.Label(footer, textvariable=self.status, style="Note.TLabel", wraplength=525).pack(side="left")

    def select_operation(self) -> None:
        title, note, _, _ = OPERATIONS[self.operation.get()]
        self.title.configure(text=title)
        self.description.configure(text=note)
        self.files.clear()
        self.pages.set("")
        self.refresh()
        needs_pages = self.operation.get() in ("extract", "rotate", "text")
        for control in (self.page_label, self.page_entry, self.page_help):
            control.grid() if needs_pages else control.grid_remove()
        self.angle_choice.grid() if self.operation.get() == "rotate" else self.angle_choice.grid_remove()
        self.status.set("Seleziona i file da elaborare.")

    def add_files(self) -> None:
        _, _, filters, multiple = OPERATIONS[self.operation.get()]
        if multiple:
            names = filedialog.askopenfilenames(parent=self.root, filetypes=filters)
            self.files.extend(Path(name) for name in names)
        else:
            name = filedialog.askopenfilename(parent=self.root, filetypes=filters)
            if name:
                self.files = [Path(name)]
        self.refresh()

    def refresh(self, selected: int | None = None) -> None:
        self.table.delete(*self.table.get_children())
        for index, path in enumerate(self.files):
            self.table.insert("", "end", iid=str(index), values=(path.name, str(path.parent)))
        if selected is not None and 0 <= selected < len(self.files):
            self.table.selection_set(str(selected))
            self.table.see(str(selected))

    def move(self, offset: int) -> None:
        selection = self.table.selection()
        if selection:
            index = int(selection[0])
            target = index + offset
            if 0 <= target < len(self.files):
                self.files[index], self.files[target] = self.files[target], self.files[index]
                self.refresh(target)

    def remove(self) -> None:
        selection = self.table.selection()
        if selection:
            self.files.pop(int(selection[0]))
            self.refresh()

    def save_output(self) -> None:
        if not self.files:
            messagebox.showinfo("LolloConvert", "Aggiungi almeno un file.", parent=self.root)
            return
        operation = self.operation.get()
        suffix = ".txt" if operation == "text" else ".pdf"
        dest = filedialog.asksaveasfilename(parent=self.root, defaultextension=suffix,
            initialfile=self.files[0].stem + "-convertito" + suffix,
            filetypes=[("Documento di testo" if suffix == ".txt" else "PDF", "*" + suffix)],
            confirmoverwrite=False)
        if not dest:
            return

        sources, pages, angle = self.files.copy(), self.pages.get(), int(self.angle.get().rstrip("°"))
        output = Path(dest)
        self.set_busy(True)
        self.status.set("Elaborazione in corso…")

        def worker() -> None:
            try:
                convert(operation, sources, output, pages, angle)
                self.pending.put((output, None))
            except Exception as error:
                self.pending.put((None, str(error)))

        threading.Thread(target=worker, daemon=True).start()
        self.root.after(100, self.check_result)

    def set_busy(self, busy: bool) -> None:
        self.busy = busy
        for button in (self.save, self.add, *self.file_actions, *self.choices):
            button.state(["disabled"] if busy else ["!disabled"])

    def check_result(self) -> None:
        try:
            output, error = self.pending.get_nowait()
        except queue.Empty:
            self.root.after(100, self.check_result)
            return
        self.set_busy(False)
        if error is not None:
            self.status.set("Nessun nuovo file salvato.")
            messagebox.showerror("LolloConvert", error, parent=self.root)
        else:
            self.last_output = output
            self.status.set(f"Salvato: {output.name}")
            self.open_result.state(["!disabled"])

    def show_output(self) -> None:
        try:
            if self.last_output is not None:
                os.startfile(self.last_output)
        except OSError as error:
            messagebox.showerror("LolloConvert", str(error), parent=self.root)

    def show_help(self) -> None:
        messagebox.showinfo("Aiuto · LolloConvert",
            "Usa Su e Giù per ordinare i file. Le pagine partono da 1.\n\n"
            "Per estrarre pagine indica un intervallo, per esempio 1,3-5. Per ruotare o estrarre il testo "
            "puoi lasciare il campo vuoto per elaborare tutto il PDF.\n\n"
            "DOCX → PDF esporta il testo con una nuova impaginazione. PDF → TXT richiede un PDF "
            "con testo selezionabile. Scegli un nome di destinazione nuovo.", parent=self.root)

    def close(self) -> None:
        if not self.busy:
            self.root.destroy()
        else:
            messagebox.showinfo("LolloConvert", "Attendi la conclusione dell’elaborazione.", parent=self.root)


if __name__ == "__main__":
    ConverterApp().root.mainloop()
