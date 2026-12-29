from __future__ import annotations

import csv
import copy
import json
import os
import re
import sys
import unicodedata
from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from tkinter import (
    BOTH,
    END,
    LEFT,
    RIGHT,
    VERTICAL,
    X,
    Y,
    Canvas,
    Entry,
    Frame,
    Menu,
    StringVar,
    Tk,
    Toplevel,
    filedialog,
    font as tkfont,
    messagebox,
    simpledialog,
    ttk,
)

if __package__:  # importado pelos testes como src.auditoria_magazan
    from . import interface as ui
else:  # executado direto ou empacotado pelo PyInstaller
    import interface as ui


APP_DIR = Path.home() / ".auditoria_magazan"
CONFIG_FILE = APP_DIR / "config.json"
BIPADOS_FILE = APP_DIR / "bipados.json"
RELATORIO_FILE = APP_DIR / "relatorio.json"
DEFAULT_CONFIG = {"banco_txt": "", "loja": "LOJA 36 - PARAGOMINAS"}
MAX_HISTORY = 5
MAX_RENDER_ROWS = 1500
MAX_PDF_ROWS = 100000
REPORT_FIELDS = (
    "codigo",
    "ean",
    "descricao",
    "qtd_dig",
    "qtd_rms",
    "divergencia",
    "status",
    "obs",
)
REPORT_FILTER_BUTTONS = (
    ("sobra", "laranja"),
    ("falta", "vermelho_vivo"),
    ("ok", "verde"),
    ("não bipado", "azul"),
    ("todos", "azul"),
)
WEEKDAYS = ("segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo")
MONTHS = (
    "janeiro", "fevereiro", "março", "abril", "maio", "junho",
    "julho", "agosto", "setembro", "outubro", "novembro", "dezembro",
)
UNCHECKED, CHECKED = "☐", "☑"


def long_date(value: datetime) -> str:
    return f"{WEEKDAYS[value.weekday()]}, {value.day} de {MONTHS[value.month - 1]} de {value.year}"


def report_title(store: str) -> str:
    """'LOJA 36 - PARAGOMINAS' vira 'AUDITORIA PARAGOMINAS'."""
    return f"AUDITORIA {store.split(' - ')[-1].strip().upper()}"


def format_number(value: int) -> str:
    return f"{value:,}".replace(",", ".")


def parse_quantity(value: object) -> int:
    text = str(value or "").strip()
    if not text:
        return 0
    if "," in text and "." in text:
        text = text.replace(".", "").replace(",", ".")
    elif "," in text:
        text = text.replace(",", ".")
    try:
        return int(Decimal(text).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    except (InvalidOperation, ValueError):
        return 0


def split_bank_line(line: str) -> list[str] | None:
    for separator in ("|", "\t", ";"):
        if separator not in line:
            continue
        fields = [part.strip() for part in line.split(separator)]
        while fields and not fields[0]:
            fields.pop(0)
        while fields and not fields[-1]:
            fields.pop()
        if len(fields) >= 3:
            return fields

    match = re.match(
        r"^(\d{6,14})\s+([A-Za-z0-9][A-Za-z0-9./-]{0,24})"
        r"\s+(.+?)\s+(-?\d+(?:[.,]\d+)?)$",
        line.strip(),
    )
    if match:
        return list(match.groups())
    return None


def parse_bank_line(line: str) -> dict[str, object] | None:
    if not line.strip():
        return None
    fields = split_bank_line(line)
    if not fields or len(fields) < 3:
        return None
    nonempty = [(value.strip(), index) for index, value in enumerate(fields) if value.strip()]
    if len(nonempty) < 3:
        return None
    if normalize_search(nonempty[0][0]) in {"ean", "codigo", "codbarra"}:
        return None

    quantity, quantity_index = nonempty[-1]
    ean_info = next(
        ((value, index) for value, index in nonempty if re.fullmatch(r"\d{6,14}", value)),
        nonempty[0],
    )
    ean, ean_index = ean_info
    code_info = next(
        (
            (value, index)
            for value, index in nonempty
            if ean_index < index < quantity_index
            and value != ean
            and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9./-]{0,24}", value)
        ),
        None,
    )
    if code_info is None and nonempty[0][1] < ean_index:
        code_info = nonempty[0]

    description_start = code_info[1] + 1 if code_info else ean_index + 1
    description = " ".join(
        value.strip()
        for index, value in enumerate(fields)
        if description_start <= index < quantity_index and value.strip()
    ).strip()
    code = code_info[0] if code_info else ""
    if not description and code_info:
        description = " ".join(
            value.strip()
            for index, value in enumerate(fields)
            if ean_index < index < quantity_index
            and index != code_info[1]
            and value.strip()
        ).strip()
    if not code:
        code_and_description = " ".join(
            value.strip()
            for index, value in enumerate(fields)
            if ean_index < index < quantity_index and value.strip()
        )
        match = re.match(r"^([A-Za-z0-9][A-Za-z0-9./-]{0,24})\s+(.+)$", code_and_description)
        if match:
            code, description = match.groups()

    if not ean or not description:
        return None
    return {
        "ean": ean,
        "codigo": code,
        "descricao": description,
        "qtd": parse_quantity(quantity),
    }


def parse_bank_text(text: str) -> list[dict[str, object]]:
    return [product for line in text.splitlines() if (product := parse_bank_line(line))]


def clean_code(value: object) -> str:
    return re.sub(r"[^a-z0-9]", "", str(value or "").lower())


def find_product(products: list[dict[str, object]], value: str) -> dict[str, object] | None:
    key = value.strip()
    for product in products:
        if key and (str(product.get("ean", "")).strip() == key or str(product.get("codigo", "")).strip() == key):
            return product
    cleaned = clean_code(key)
    if not cleaned:
        return None
    for product in products:
        if cleaned in (
            clean_code(product.get("ean")),
            clean_code(product.get("codigo")),
        ):
            return product
    return None


def normalize_search(value: object) -> str:
    decomposed = unicodedata.normalize("NFD", str(value or "").lower())
    return "".join(char for char in decomposed if unicodedata.category(char) != "Mn")


def aggregate_scans(scans: list[dict[str, object]]) -> list[dict[str, object]]:
    grouped: dict[str, dict[str, object]] = {}
    for index, scan in enumerate(scans):
        ean = str(scan.get("ean", ""))
        row = grouped.setdefault(
            ean,
            {
                "ean": ean,
                "codigo": scan.get("codigo", ""),
                "descricao": scan.get("descricao", ""),
                "qtd": 0,
                "last_index": index,
            },
        )
        row["qtd"] = int(row["qtd"]) + int(scan.get("qtd") or 1)
        row["last_index"] = index
        if not row["descricao"] and scan.get("descricao"):
            row["descricao"] = scan["descricao"]
        if not row["codigo"] and scan.get("codigo"):
            row["codigo"] = scan["codigo"]
    return sorted(grouped.values(), key=lambda row: int(row["last_index"]), reverse=True)


def generate_report(
    products: list[dict[str, object]], scans: list[dict[str, object]]
) -> list[dict[str, object]]:
    scan_counts: dict[str, int] = {}
    for scan in scans:
        ean = str(scan.get("ean", ""))
        scan_counts[ean] = scan_counts.get(ean, 0) + int(scan.get("qtd") or 1)

    report: list[dict[str, object]] = []
    product_eans: set[str] = set()
    for product in products:
        ean = str(product.get("ean", ""))
        product_eans.add(ean)
        scanned = scan_counts.get(ean, 0)
        expected = int(product.get("qtd") or 0)
        difference = scanned - expected
        if difference == 0 and scanned > 0:
            status = "ok"
        elif scanned == 0 and expected > 0:
            status = "não bipado"
        elif difference < 0:
            status = "falta"
        else:
            status = "sobra"
        if scanned > 0 or expected > 0:
            report.append(
                {
                    "codigo": product.get("codigo", ""),
                    "ean": ean,
                    "descricao": product.get("descricao", ""),
                    "qtd_dig": scanned,
                    "qtd_rms": expected,
                    "divergencia": difference,
                    "status": status,
                    "obs": "",
                }
            )

    for ean, scanned in scan_counts.items():
        if ean in product_eans:
            continue
        scan = next((item for item in scans if str(item.get("ean", "")) == ean and item.get("descricao")), None)
        report.append(
            {
                "codigo": "",
                "ean": ean,
                "descricao": (scan or {}).get("descricao") or "*** FORA DO BANCO ***",
                "qtd_dig": scanned,
                "qtd_rms": 0,
                "divergencia": scanned,
                "status": "sobra",
                "obs": "fora do banco",
            }
        )
    return report


def read_json(path: Path, default: object) -> object:
    failures: list[str] = []
    for candidate in (path, Path(f"{path}.bak")):
        try:
            with candidate.open("r", encoding="utf-8") as file:
                return json.load(file)
        except FileNotFoundError:
            continue
        except (OSError, json.JSONDecodeError) as error:
            failures.append(f"{candidate.name}: {error}")
    if failures:
        raise ValueError("Não foi possível ler os dados salvos. " + "; ".join(failures))
    return copy.deepcopy(default)


def write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = Path(f"{path}.tmp")
    backup = Path(f"{path}.bak")
    if path.exists():
        backup.write_bytes(path.read_bytes())
    try:
        temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        temporary.replace(path)
    except OSError:
        temporary.unlink(missing_ok=True)
        raise


def read_text_file(path: Path) -> str:
    raw = path.read_bytes()
    for encoding in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise UnicodeError(f"Não foi possível decodificar o arquivo: {path}")


class AuditoriaApp:
    def __init__(self, root: Tk) -> None:
        self.root = root
        self.root.title("Auditoria Magazan")
        screen_width = root.winfo_screenwidth()
        screen_height = root.winfo_screenheight()
        window_width = max(900, min(1280, round(screen_width * 0.65)))
        window_height = max(620, min(820, round(screen_height * 0.65)))
        self.root.geometry(f"{window_width}x{window_height}")
        self.root.minsize(900, 620)
        self.root.configure(bg=ui.BRANCO)
        self._setup_styles()

        self.config = copy.deepcopy(DEFAULT_CONFIG)
        self.scans: list[dict[str, object]] = []
        self.report: list[dict[str, object]] = []
        self.products: list[dict[str, object]] = []
        self.bank_load_error = ""
        self.bank_dirty = False
        self.undo_stack: list[tuple[str, dict[str, object]]] = []
        self.redo_stack: list[tuple[str, dict[str, object]]] = []
        self.current_screen = "home"
        self.filter_status = "todos"
        self.scan_search = StringVar()
        self.report_search = StringVar()
        self.bank_search = StringVar()
        self.scan_search.trace_add("write", lambda *_: self.refresh_scans())
        self.report_search.trace_add("write", lambda *_: self.refresh_report())
        self.bank_search.trace_add("write", lambda *_: self.refresh_bank())

        try:
            config = read_json(CONFIG_FILE, DEFAULT_CONFIG)
            scans = read_json(BIPADOS_FILE, [])
            report = read_json(RELATORIO_FILE, [])
            if not isinstance(config, dict):
                raise ValueError("O arquivo de configurações não contém um objeto JSON.")
            if not isinstance(scans, list) or not all(isinstance(item, dict) for item in scans):
                raise ValueError("O arquivo de bipagens não contém uma lista válida.")
            if not isinstance(report, list) or not all(isinstance(item, dict) for item in report):
                raise ValueError("O arquivo de relatório não contém uma lista válida.")
            self.config = config
            self.scans = scans
            self.report = report
        except (OSError, ValueError, TypeError) as error:
            messagebox.showerror("Erro ao carregar dados", str(error), parent=root)
            self.config = copy.deepcopy(DEFAULT_CONFIG)
            self.scans = []
            self.report = []

        self._load_configured_bank()
        self._build_shell()
        self.show_home()
        if self.bank_load_error:
            self.show_config()
            message = f"Banco não encontrado: {self.bank_load_error}. Selecione o TXT atual e salve."
            self.config_status.set(message)
            self.status.set(message)
        self.update_history_buttons()
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.root.bind("<Control-z>", lambda _event: self.undo())
        self.root.bind("<Control-y>", lambda _event: self.redo())
        self.root.bind("<Control-f>", lambda _event: self.focus_search())
        self.root.bind("<Escape>", lambda _event: self.clear_search())

    def _setup_styles(self) -> None:
        self.style = ttk.Style(self.root)
        self.style.theme_use("clam")
        self.style.configure(
            "Treeview", rowheight=31, font=(ui.FONTE, -13), background=ui.BRANCO,
            fieldbackground=ui.BRANCO, foreground=ui.AZUL, borderwidth=0,
        )
        self.style.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
        self.style.configure(
            "Treeview.Heading", font=(ui.FONTE, -12, "bold"), background=ui.AZUL, foreground=ui.BRANCO,
            padding=(6, 11), relief="flat", borderwidth=1, bordercolor="#2a4a86",
            lightcolor=ui.AZUL, darkcolor=ui.AZUL,
        )
        self.style.map("Treeview.Heading", background=[("active", ui.AZUL_CLARO)])
        self.style.map("Treeview", background=[("selected", "#c8d8f2")], foreground=[("selected", ui.AZUL_ESCURO)])
        self.style.configure(
            "Vertical.TScrollbar", background="#c3d0ea", troughcolor=ui.FUNDO_CLARO, borderwidth=0,
            arrowcolor=ui.AZUL,
        )

    def _build_shell(self) -> None:
        ui.stripe(self.root).pack(fill=X)
        header = Frame(self.root, bg=ui.FUNDO_CLARO)
        header.pack(fill=X)
        self.logo = Canvas(header, height=68, bg=ui.FUNDO_CLARO, highlightthickness=0)
        self.logo.pack(fill=X)
        self.logo.bind("<Configure>", lambda _event: self._draw_logo())
        ui.separator(self.root, height=4).pack(fill=X)

        toolbar = Frame(self.root, bg=ui.BRANCO, padx=30, pady=5)
        toolbar.pack(fill=X)
        for label, icon, command in (
            ("COLETAR\nPRODUTOS", "coletar", self.show_scans),
            ("GERAR\nCONFERÊNCIA", "lupa", self.create_report),
            ("ABRIR\nRELATÓRIO", "relatorio", self.show_report),
            ("BANCO DE\nPRODUTOS", "caixa", self.show_bank),
        ):
            ui.MenuButton(toolbar, label, icon, command).pack(side=LEFT, padx=8)
        ui.MenuButton(toolbar, "CONFIGURAÇÕES", "engrenagem", self.show_config).pack(side=RIGHT, padx=8)
        ui.MenuButton(toolbar, "LIMPAR", "limpar", self.clear_data, kind="azul").pack(side=RIGHT, padx=8)
        self.undo_button = ui.MenuButton(toolbar, "DESFAZER", "desfazer", self.undo)
        self.undo_button.pack(side=RIGHT, padx=8)
        ui.separator(self.root, height=3).pack(fill=X)

        self.status = StringVar(value="")
        status_label = ui.SelectableLabel(
            self.root, textvariable=self.status, anchor="w", padx=14, pady=4,
            bg=ui.BRANCO, fg=ui.AZUL, font=(ui.FONTE, -12),
        )
        self.content = Frame(self.root, bg=ui.AZUL)
        self.content.pack(fill=BOTH, expand=True)

        # A barra de aviso só aparece quando há mensagem.
        def toggle_status(*_args) -> None:
            if self.status.get():
                status_label.pack(side="bottom", fill=X, before=self.content)
            else:
                status_label.pack_forget()

        self.status.trace_add("write", toggle_status)

    def _draw_logo(self) -> None:
        canvas = self.logo
        canvas.delete("all")
        center = canvas.winfo_width() / 2
        regular = tkfont.Font(family=ui.FONTE_LOGO, size=-34, weight="bold")
        slanted = tkfont.Font(family=ui.FONTE_LOGO, size=-34, weight="bold", slant="italic")
        parts = (("MAGA", regular, ui.AZUL), ("Z", slanted, ui.VERMELHO), ("AN", regular, ui.AZUL))
        letters = [(letter, font, color) for text, font, color in parts for letter in text]
        x = center - sum(font.measure(letter) + 2 for letter, font, _ in letters) / 2
        for letter, font, color in letters:
            canvas.create_text(x, 28, text=letter, font=font, fill=color, anchor="w")
            x += font.measure(letter) + 2

        store = " ".join(str(self.config.get("loja") or DEFAULT_CONFIG["loja"]).upper())
        font = tkfont.Font(family=ui.FONTE, size=-11, weight="bold")
        half = font.measure(store) / 2 + 16
        ui.rounded_rect(canvas, center - half, 48, center + half, 62, 7, "#e9ecf4")
        canvas.create_text(center, 55, text=store, font=font, fill=ui.AZUL)

    def _clear_content(self) -> None:
        for child in self.content.winfo_children():
            child.destroy()
        self.search_field = None
        self.status.set("")

    def focus_search(self) -> None:
        if self.search_field is not None:
            self.search_field.entry.focus_set()
            self.search_field.entry.select_range(0, END)

    def clear_search(self) -> None:
        if self.search_field is not None:
            self.search_field.set("")

    def _subbar(self) -> Frame:
        bar = Frame(self.content, bg=ui.BRANCO, padx=16, pady=9)
        bar.pack(fill=X)
        ui.Button(bar, "VOLTAR", self.show_home, icon="voltar").pack(side=LEFT, padx=(0, 6))
        return bar

    def _table(
        self, columns: tuple[tuple[str, str, int], ...], empty_icon: str, selectable: bool
    ) -> ttk.Treeview:
        """Tabela com cabeçalho azul, caixas de seleção e aviso de lista vazia."""
        area = Frame(self.content, bg=ui.BRANCO, padx=16, pady=13)
        area.pack(fill=X)
        if selectable:
            columns = (("sel", UNCHECKED, 42), *columns)
        frame = Frame(area, bg=ui.BRANCO)
        frame.pack(fill=BOTH, expand=True)
        tree = ttk.Treeview(
            frame, columns=[name for name, _, _ in columns], show="headings", selectmode="extended", height=1
        )
        for name, title, width in columns:
            fixed = name in ("sel", "acoes") and width < 100
            tree.heading(name, text=title)
            tree.column(
                name, width=width, minwidth=width if fixed else 40, stretch=not fixed,
                anchor="w" if name in ("descricao", "obs") else "center",
            )
        scrollbar = ttk.Scrollbar(frame, orient=VERTICAL, command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side=RIGHT, fill=Y)
        tree.pack(side=LEFT, fill=BOTH, expand=True)

        cell_editor = Entry(
            tree,
            relief="flat",
            borderwidth=0,
            highlightthickness=1,
            highlightbackground=ui.AZUL_CLARO,
            highlightcolor=ui.AZUL_CLARO,
            bg=ui.BRANCO,
            fg=ui.AZUL,
            font=(ui.FONTE, -13),
            readonlybackground=ui.BRANCO,
        )
        cell_editor.configure(state="readonly")
        cell_editor.place_forget()

        def hide_cell_editor(_event=None):
            cell_editor.place_forget()

        def show_cell_editor(event):
            hide_cell_editor()
            iid = tree.identify_row(event.y)
            column_id = tree.identify_column(event.x)
            if not iid or not column_id:
                return
            column_name = tree.column(column_id, "id")
            if column_name in ("sel", "acoes"):
                return
            bbox = tree.bbox(iid, column_id)
            if not bbox:
                return
            values = tree.item(iid, "values")
            column_names = [name for name, _, _ in columns]
            try:
                value_index = column_names.index(column_name)
            except ValueError:
                return
            if value_index >= len(values):
                return
            text = str(values[value_index])
            cell_editor.configure(state="normal")
            cell_editor.delete(0, END)
            cell_editor.insert(0, text)
            cell_editor.configure(state="readonly")
            cell_editor.place(in_=tree, x=bbox[0], y=bbox[1], width=bbox[2], height=bbox[3])
            cell_editor.focus_set()
            cell_editor.icursor("@%d,%d" % (event.x - bbox[0], event.y - bbox[1]))

        def copy_editor(_event=None):
            if cell_editor.selection_present():
                self.root.clipboard_clear()
                self.root.clipboard_append(cell_editor.selection_get())
            return "break"

        def select_editor_word(event):
            value = cell_editor.get()
            index = cell_editor.index("@%d,%d" % (event.x, event.y))
            start, end = index, index
            while start > 0 and not value[start - 1].isspace():
                start -= 1
            while end < len(value) and not value[end].isspace():
                end += 1
            cell_editor.selection_range(start, end)
            return "break"

        def show_editor_context_menu(event):
            if not cell_editor.selection_present():
                return
            menu = Menu(cell_editor, tearoff=0)
            menu.add_command(label="Copiar", command=copy_editor)
            menu.add_separator()
            menu.add_command(label="Selecionar tudo", command=lambda: cell_editor.selection_range(0, END))
            menu.tk_popup(event.x_root, event.y_root)

        cell_editor.bind("<Control-c>", copy_editor)
        cell_editor.bind("<Control-a>", lambda _event: (cell_editor.selection_range(0, END), "break")[1])
        cell_editor.bind("<Double-1>", select_editor_word)
        cell_editor.bind("<Button-3>", show_editor_context_menu)
        cell_editor.bind("<FocusOut>", lambda _event: self.root.after_idle(hide_cell_editor))
        tree.bind("<Button-1>", show_cell_editor, add="+")
        tree.bind("<Button-3>", hide_cell_editor, add="+")
        tree.bind("<Configure>", hide_cell_editor, add="+")

        # Divide a largura disponível na proporção das colunas, para nenhuma ficar fora da tela.
        fixed_width = sum(width for name, _, width in columns if name in ("sel", "acoes") and width < 100)
        flexible = [(name, width) for name, _, width in columns if not (name in ("sel", "acoes") and width < 100)]

        def fit_columns(event) -> None:
            available = event.width - fixed_width - 2
            total = sum(width for _, width in flexible)
            for name, width in flexible:
                tree.column(name, width=max(available * width // total, 40))

        def copy_rows(_event=None):
            iids = tree.selection()
            if not iids:
                focused = tree.focus()
                iids = (focused,) if focused else ()
            lines = [
                "\t".join(str(value) for value in tree.item(iid, "values"))
                for iid in iids
            ]
            if lines:
                self.root.clipboard_clear()
                self.root.clipboard_append("\n".join(lines))
            return "break"

        def show_cell_context_menu(event):
            iid = tree.identify_row(event.y)
            column_id = tree.identify_column(event.x)
            if not iid:
                return
            tree.focus(iid)
            tree.selection_set(iid)
            column_name = tree.column(column_id, "id")
            values = tree.item(iid, "values")
            names = [name for name, _, _ in columns]
            try:
                column_index = names.index(column_name)
            except ValueError:
                column_index = -1

            def copy_text(text):
                self.root.clipboard_clear()
                self.root.clipboard_append(text)

            menu = Menu(tree, tearoff=0)
            if 0 <= column_index < len(values):
                menu.add_command(
                    label="Copiar célula",
                    command=lambda: copy_text(str(values[column_index])),
                )
            menu.add_command(
                label="Copiar linha",
                command=lambda: copy_text("\t".join(str(value) for value in values)),
            )
            menu.add_separator()
            menu.add_command(label="Selecionar linha", command=lambda: tree.selection_set(iid))
            menu.tk_popup(event.x_root, event.y_root)

        tree.bind("<Control-c>", copy_rows)
        tree.bind("<Button-3>", show_cell_context_menu)
        tree.bind("<Configure>", fit_columns)

        empty = Canvas(area, height=160, bg=ui.BRANCO, highlightthickness=0)
        filler = ui.Gradient(self.content)

        def set_empty(message: str) -> None:
            """Com mensagem: tabela só com cabeçalho e fundo azul embaixo. Sem: tabela ocupa tudo."""
            if message:
                area.pack_configure(fill=X, expand=False)
                frame.pack_configure(fill=X, expand=False)
                tree.configure(height=0)
                scrollbar.pack_forget()
                empty.pack(fill=X)
                filler.pack(fill=BOTH, expand=True)
                empty.delete("all")
                empty.message = message
                draw_empty()
            else:
                empty.pack_forget()
                filler.pack_forget()
                area.pack_configure(fill=BOTH, expand=True)
                frame.pack_configure(fill=BOTH, expand=True)
                scrollbar.pack(side=RIGHT, fill=Y, before=tree)

        def draw_empty(_event=None) -> None:
            empty.delete("all")
            middle = empty.winfo_width() / 2
            ui.draw_icon(empty, empty_icon, middle, 65, 50)
            empty.create_text(
                middle, 112, text=getattr(empty, "message", ""), fill=ui.CINZA, font=(ui.FONTE, -13, "italic")
            )
            empty.create_line(0, 159, empty.winfo_width(), 159, fill=ui.LINHA)

        empty.bind("<Configure>", draw_empty)
        tree.set_empty = set_empty
        return tree

    def _bind_selection(self, tree: ttk.Treeview, button, on_action=None) -> None:
        """Liga as caixas de seleção e os ícones da coluna de ações."""

        def sync(_event=None) -> None:
            selected = set(tree.selection())
            children = tree.get_children()
            for iid in children:
                tree.set(iid, "sel", CHECKED if iid in selected else UNCHECKED)
            tree.heading("sel", text=CHECKED if children and len(selected) == len(children) else UNCHECKED)
            button.set_enabled(bool(selected))

        def toggle_all() -> None:
            children = tree.get_children()
            tree.selection_set(() if len(tree.selection()) == len(children) else children)

        def click(event):
            iid = tree.identify_row(event.y)
            if not iid or tree.identify_region(event.x, event.y) != "cell":
                return None
            column = tree.column(tree.identify_column(event.x), "id")
            if column == "sel":
                tree.selection_toggle(iid)
                return "break"
            if column == "acoes" and on_action:
                left, _, width, _ = tree.bbox(iid, column)
                tree.selection_set(iid)
                on_action(iid, (event.x - left) / max(width, 1))
                return "break"
            return None

        tree.heading("sel", command=toggle_all)
        tree.bind("<<TreeviewSelect>>", sync)
        tree.bind("<Button-1>", click)
        tree.sync_selection = sync

    def _snapshot(self) -> dict[str, object]:
        return copy.deepcopy(
            {
                "config": self.config,
                "scans": self.scans,
                "report": self.report,
                "products": self.products,
                "bank_dirty": self.bank_dirty,
            }
        )

    def _restore(self, snapshot: dict[str, object]) -> None:
        current = self._snapshot()
        self.config = copy.deepcopy(snapshot["config"])
        self.scans = copy.deepcopy(snapshot["scans"])
        self.report = copy.deepcopy(snapshot["report"])
        self.products = copy.deepcopy(snapshot["products"])
        self.bank_dirty = bool(snapshot["bank_dirty"])
        try:
            self._persist()
        except (OSError, ValueError, TypeError):
            self.config = current["config"]
            self.scans = current["scans"]
            self.report = current["report"]
            self.products = current["products"]
            self.bank_dirty = bool(current["bank_dirty"])
            raise
        self._draw_logo()
        self.refresh_current()
        self.update_history_buttons()

    def _persist(self) -> None:
        write_json(CONFIG_FILE, self.config)
        write_json(BIPADOS_FILE, self.scans)
        write_json(RELATORIO_FILE, self.report)

    def _apply(self, label: str, mutation) -> bool:
        before = self._snapshot()
        try:
            mutation()
            self._persist()
        except (OSError, ValueError, TypeError) as error:
            self.config = before["config"]
            self.scans = before["scans"]
            self.report = before["report"]
            self.products = before["products"]
            self.bank_dirty = bool(before["bank_dirty"])
            messagebox.showerror("Não foi possível salvar", str(error), parent=self.root)
            return False
        self.undo_stack.append((label, before))
        self.undo_stack = self.undo_stack[-MAX_HISTORY:]
        self.redo_stack.clear()
        self.update_history_buttons()
        return True

    def undo(self) -> None:
        if not self.undo_stack:
            return
        label, snapshot = self.undo_stack.pop()
        current = self._snapshot()
        try:
            self._restore(snapshot)
        except (OSError, ValueError, TypeError) as error:
            self.undo_stack.append((label, snapshot))
            messagebox.showerror("Erro ao desfazer", str(error), parent=self.root)
            return
        self.redo_stack.append((label, current))
        self.update_history_buttons()
        self.status.set(f"Ação desfeita: {label}")

    def redo(self) -> None:
        if not self.redo_stack:
            return
        label, snapshot = self.redo_stack.pop()
        current = self._snapshot()
        try:
            self._restore(snapshot)
        except (OSError, ValueError, TypeError) as error:
            self.redo_stack.append((label, snapshot))
            messagebox.showerror("Erro ao refazer", str(error), parent=self.root)
            return
        self.undo_stack.append((label, current))
        self.undo_stack = self.undo_stack[-MAX_HISTORY:]
        self.update_history_buttons()
        self.status.set(f"Ação refeita: {label}")

    def update_history_buttons(self) -> None:
        if hasattr(self, "undo_button"):
            self.undo_button.set_enabled(bool(self.undo_stack))

    def refresh_current(self) -> None:
        {
            "home": self.show_home,
            "coletar": self.show_scans,
            "relatorio": self.show_report,
            "banco": self.show_bank,
            "config": self.show_config,
        }[self.current_screen]()

    def show_home(self) -> None:
        self.current_screen = "home"
        self._clear_content()
        canvas = ui.Gradient(self.content)
        canvas.pack(fill=BOTH, expand=True)
        cards = (
            ("PRODUTOS NO BANCO", len(self.products)),
            ("BIPAGENS", sum(int(item.get("qtd") or 1) for item in self.scans)),
            ("ITENS NA CONFERÊNCIA", len(self.report)),
        )

        def paint(target, width, _height) -> None:
            light = tkfont.Font(family=ui.FONTE, size=-40)
            bold = tkfont.Font(family=ui.FONTE, size=-40, weight="bold")
            welcome, name = "Bem-vindo à ", "Auditoria Magazan"
            x = (width - light.measure(welcome) - bold.measure(name)) / 2
            target.create_text(x, 90, text=welcome, font=light, fill=ui.BRANCO, anchor="w")
            target.create_text(x + light.measure(welcome), 90, text=name, font=bold, fill="#c6cde0", anchor="w")
            left = (width - (3 * 240 + 2 * 20)) / 2
            for title, value in cards:
                ui.rounded_rect(target, left, 154, left + 240, 275, 14, "#2a3d68", "#162a58", outline="#42537d")
                target.create_text(
                    left + 120, 206, text=format_number(value), font=(ui.FONTE, -42, "bold"), fill=ui.BRANCO
                )
                target.create_text(left + 120, 244, text=title, font=(ui.FONTE, -12, "bold"), fill="#aeb8d0")
                left += 260

        canvas.painter = paint

    def show_scans(self) -> None:
        self.current_screen = "coletar"
        self._clear_content()
        bar = self._subbar()
        ui.Button(bar, "ÚLTIMO", self.scroll_to_last_scan, icon="ultimo").pack(side=LEFT, padx=(0, 6))
        delete_button = ui.Button(
            bar, "APAGAR SELECIONADOS", self.delete_selected_scans, kind="vermelho", icon="apagar"
        )
        delete_button.set_enabled(False)
        delete_button.pack(side=LEFT, padx=(0, 6))
        self.search_field = ui.Field(
            bar, self.scan_search, width=430, radius=16, icon=True, size=12,
            placeholder="Localizar bipado por EAN, código ou descrição...",
        )
        self.search_field.pack(side=LEFT, padx=(0, 8))
        self.scan_count = ui.Pill(bar)
        self.scan_count.pack(side=LEFT)

        entry_row = Frame(self.content, bg=ui.BRANCO, padx=18)
        entry_row.pack(fill=X)
        box = Frame(
            entry_row, bg="#eff3fb", padx=12, pady=5, highlightthickness=1,
            highlightbackground=ui.BORDA, highlightcolor=ui.BORDA,
        )
        box.pack(side=RIGHT, pady=(0, 12))
        label_style = {"bg": "#eff3fb", "fg": ui.AZUL, "font": (ui.FONTE, -12, "bold")}
        ui.SelectableLabel(box, text="Bipar (EAN ou Código):", **label_style).pack(side=LEFT)
        self.scan_entry = ui.Field(box, width=264, size=14)
        self.scan_entry.pack(side=LEFT, padx=(5, 7))
        ui.SelectableLabel(box, text="Qtd:", **label_style).pack(side=LEFT)
        self.scan_quantity = ui.Field(box, width=62, justify="center", size=14)
        self.scan_quantity.set("1")
        self.scan_quantity.pack(side=LEFT, padx=(5, 0))
        for field in (self.scan_entry, self.scan_quantity):
            field.entry.bind("<Return>", self.register_scans)
        self._scan_message = StringVar()
        ui.SelectableLabel(
            entry_row, textvariable=self._scan_message, bg=ui.BRANCO, fg=ui.VERDE, font=(ui.FONTE, -12, "bold")
        ).pack(side=LEFT, pady=(0, 12))
        ui.separator(self.content).pack(fill=X)

        self.scan_tree = self._table(
            (("ean", "EAN", 260), ("descricao", "DESCRIÇÃO", 560), ("qtd", "QTD", 240), ("acoes", "", 90)),
            "lupa",
            selectable=True,
        )

        def remove_row(iid, _position) -> None:
            self.delete_selected_scans()

        self._bind_selection(self.scan_tree, delete_button, remove_row)
        self.scan_tree.bind("<Double-1>", self.edit_scan_quantity)
        self.refresh_scans()
        self.scan_entry.entry.focus_set()

    def register_scans(self, _event=None) -> None:
        codes = [item for item in re.split(r"[\s,;]+", self.scan_entry.get().strip()) if item]
        if not codes:
            return
        try:
            quantity = int(self.scan_quantity.get())
            if quantity < 1:
                raise ValueError
        except ValueError:
            messagebox.showwarning("Quantidade inválida", "Informe uma quantidade maior que zero.", parent=self.root)
            self.scan_quantity.entry.focus_set()
            return
        added: list[dict[str, object]] = []
        found = 0
        for code in codes:
            product = find_product(self.products, code)
            if product:
                added.append(
                    {
                        "ean": str(product["ean"]),
                        "codigo": str(product.get("codigo", "")),
                        "descricao": str(product.get("descricao", "")),
                        "qtd": quantity,
                    }
                )
                found += 1
            else:
                added.append({"ean": code, "codigo": "", "descricao": "", "qtd": quantity})

        if not self._apply("bipagem adicionada", lambda: self.scans.extend(added)):
            return
        missing = len(codes) - found
        self._scan_message.set(f"{len(codes)} código(s): {found} encontrado(s), {missing} fora do banco.")
        self.scan_entry.set("")
        self.scan_quantity.set("1")
        self.refresh_scans()
        self.scan_entry.entry.focus_set()

    def refresh_scans(self) -> None:
        if not hasattr(self, "scan_tree") or not self.scan_tree.winfo_exists():
            return
        for item in self.scan_tree.get_children():
            self.scan_tree.delete(item)
        grouped = aggregate_scans(self.scans)
        query = normalize_search(self.scan_search.get())
        filtered = [
            row
            for row in grouped
            if query
            in normalize_search(f"{row['ean']} {row['codigo']} {row['descricao']}")
        ]
        if not query:
            filtered = grouped
        self._scan_rows = {}
        for index, row in enumerate(filtered):
            iid = f"scan-{index}"
            self._scan_rows[iid] = str(row["ean"])
            description = row["descricao"] or "*** PRODUTO NÃO ENCONTRADO NO BANCO ***"
            self.scan_tree.insert(
                "",
                END,
                iid=iid,
                values=(UNCHECKED, row["ean"], description, row["qtd"], "✕"),
                tags=("missing",) if not row["descricao"] else (),
            )
        self.scan_tree.tag_configure("missing", foreground="#b00020")
        self.scan_count.set_text(f"{len(filtered)} de {len(grouped)} itens" if query else f"{len(grouped)} itens")
        empty = "Nenhuma bipagem lançada." if not grouped else "Nenhum item encontrado."
        self.scan_tree.set_empty("" if filtered else empty)
        self.scan_tree.sync_selection()

    def scroll_to_last_scan(self) -> None:
        children = self.scan_tree.get_children()
        if children:
            self.scan_tree.see(children[0])

    def delete_selected_scans(self) -> None:
        selected = {self._scan_rows[iid] for iid in self.scan_tree.selection()}
        if not selected:
            messagebox.showinfo("Remover bipagens", "Selecione ao menos um item.", parent=self.root)
            return
        if not messagebox.askyesno(
            "Confirmar exclusão", f"Remover as bipagens de {len(selected)} produto(s)?", parent=self.root
        ):
            return
        self._apply(
            "bipagens excluídas",
            lambda: setattr(self, "scans", [scan for scan in self.scans if str(scan.get("ean", "")) not in selected]),
        )
        self.refresh_scans()

    def edit_scan_quantity(self, event=None) -> None:
        if event is not None and (
            not self.scan_tree.identify_row(event.y)
            or self.scan_tree.identify_column(event.x) in ("#1", "#5")
        ):
            return
        selection = self.scan_tree.selection()
        if len(selection) != 1:
            messagebox.showinfo("Alterar quantidade", "Selecione um único produto.", parent=self.root)
            return
        ean = self._scan_rows[selection[0]]
        current = next((row for row in aggregate_scans(self.scans) if row["ean"] == ean), None)
        if not current:
            return
        quantity = simpledialog.askinteger(
            "Alterar quantidade",
            f"Nova quantidade para {ean}:",
            initialvalue=int(current["qtd"]),
            minvalue=1,
            parent=self.root,
        )
        if quantity is None:
            return
        base = next((scan for scan in self.scans if str(scan.get("ean", "")) == ean), {})
        replacement = {
            "ean": ean,
            "codigo": base.get("codigo", current.get("codigo", "")),
            "descricao": base.get("descricao", current.get("descricao", "")),
            "qtd": quantity,
        }

        def mutate() -> None:
            self.scans = [scan for scan in self.scans if str(scan.get("ean", "")) != ean]
            self.scans.append(replacement)

        if self._apply("quantidade bipada alterada", mutate):
            self.refresh_scans()

    def create_report(self) -> None:
        if not self.products:
            messagebox.showwarning(
                "Banco não carregado",
                "Vá em CONFIGURAÇÕES e selecione o arquivo TXT do banco de produtos.",
                parent=self.root,
            )
            return
        new_report = generate_report(self.products, self.scans)
        if self._apply("conferência gerada", lambda: setattr(self, "report", new_report)):
            self.show_report()

    def _report_stats(self) -> dict[str, int]:
        stats = {"todos": len(self.report), "ok": 0, "falta": 0, "sobra": 0, "não bipado": 0}
        for row in self.report:
            if row.get("status") in stats:
                stats[str(row["status"])] += 1
        return stats

    def show_report(self) -> None:
        self.current_screen = "relatorio"
        self._clear_content()
        bar = self._subbar()
        ui.Button(bar, "IMPRIMIR", self.print_report, icon="imprimir").pack(side=LEFT, padx=(0, 6))
        ui.Button(bar, "SALVAR", self.save_report_dialog, kind="vermelho", icon="salvar").pack(side=LEFT)
        Frame(bar, bg=ui.LINHA, width=2, height=30).pack(side=LEFT, padx=10)
        self.filter_buttons = {}
        for status, kind in REPORT_FILTER_BUTTONS:
            button = ui.Button(
                bar,
                status.upper(),
                lambda selected=status: self.set_report_filter(selected),
                kind=kind,
                icon="ponto",
                padx=15,
            )
            button.pack(side=LEFT, padx=(0, 2))
            self.filter_buttons[status] = button
        ui.Pill(bar, long_date(datetime.now()), italic=True, bold=False).pack(side=RIGHT)
        ui.separator(self.content).pack(fill=X)

        search_row = Frame(self.content, bg=ui.FUNDO_CLARO, padx=16, pady=10)
        search_row.pack(fill=X)
        self.search_field = ui.Field(
            search_row, self.report_search, width=644, height=44, radius=20, icon=True, italic=True,
            placeholder="Pesquisar por EAN, código, descrição ou observação... (Ctrl+F)",
        )
        self.search_field.pack(side=LEFT)
        ui.SelectableLabel(
            search_row, text="Atalho:  Ctrl + F  para pesquisar  •  Esc  para limpar",
            bg=ui.FUNDO_CLARO, fg=ui.CINZA, font=(ui.FONTE, -11, "italic"),
        ).pack(side=LEFT, padx=12)

        self.summary = Canvas(self.content, height=96, bg=ui.BRANCO, highlightthickness=0)
        self.summary.pack(fill=X)
        self.summary.bind("<Configure>", lambda _event: self._draw_summary())

        title_row = Frame(self.content, bg=ui.FUNDO_CLARO, padx=26, pady=8)
        title_row.pack(fill=X)
        ui.SelectableLabel(
            title_row, text=report_title(str(self.config.get("loja") or DEFAULT_CONFIG["loja"])),
            bg=ui.FUNDO_CLARO, fg="#c9c9c9", font=(ui.FONTE, -30, "bold"),
        ).pack(side=LEFT)
        self.report_count_label = ui.Pill(title_row)
        self.report_count_label.pack(side=RIGHT)
        ui.separator(self.content, ui.LINHA, 1).pack(fill=X)

        self.report_tree = self._table(
            (
                ("codigo", "CÓDIGO", 150),
                ("ean", "EAN", 150),
                ("descricao", "DESCRIÇÃO", 300),
                ("qtd_dig", "QTD. DIGT", 110),
                ("qtd_rms", "QTD. RMS", 110),
                ("divergencia", "DIVERGÊNCIA", 120),
                ("status", "STATUS", 110),
                ("obs", "OBS.:", 130),
            ),
            "lupa",
            selectable=False,
        )
        self.report_tree.tag_configure("ok", foreground="#237a31")
        self.report_tree.tag_configure("falta", foreground="#c00018")
        self.report_tree.tag_configure("sobra", foreground="#b56e00")
        self.report_tree.tag_configure("não bipado", foreground="#555555")
        self.refresh_report()

    def _draw_summary(self) -> None:
        """Cartões de totais; os cinco primeiros também filtram a tabela."""
        canvas = self.summary
        canvas.delete("all")
        stats = self._report_stats()
        accuracy = round((stats["ok"] / stats["todos"]) * 100) if stats["todos"] else 0
        cards = (
            ("todos", "TOTAL", stats["todos"], ui.AZUL),
            ("ok", "OK", stats["ok"], ui.VERDE),
            ("falta", "FALTAS", stats["falta"], ui.VERMELHO),
            ("sobra", "SOBRAS", stats["sobra"], ui.LARANJA),
            ("não bipado", "NÃO BIPADOS", stats["não bipado"], "#777777"),
            (None, "ACURÁCIA", f"{accuracy}%", ui.AZUL_CLARO),
        )
        width = (canvas.winfo_width() - 36 - 5 * 10) / 6
        if width <= 0:
            return
        for index, (status, title, value, color) in enumerate(cards):
            left = 18 + index * (width + 10)
            active = status == self.filter_status
            top = 10 if active else 12
            tag = f"card-{index}"
            ui.rounded_rect(
                canvas, left, top, left + width, top + 72, 12, ui.BRANCO,
                "#eef4fd" if status is None else "#f7faff",
                outline="#2b7edb" if active else "#d8e0ee", tags=tag,
            )
            text = format_number(value) if isinstance(value, int) else value
            canvas.create_text(
                left + 15, top + 26, text=text, anchor="w", fill=color, font=(ui.FONTE, -24, "bold"), tags=tag
            )
            canvas.create_text(
                left + 15, top + 52, text=title, anchor="w", fill="#667995",
                font=(ui.FONTE, -11, "bold"), tags=tag,
            )
            if status:
                canvas.tag_bind(tag, "<Button-1>", lambda _event, chosen=status: self.set_report_filter(chosen))

    def set_report_filter(self, status: str) -> None:
        self.filter_status = status
        self.refresh_report()

    def refresh_report(self) -> None:
        if not hasattr(self, "report_tree") or not self.report_tree.winfo_exists():
            return
        for item in self.report_tree.get_children():
            self.report_tree.delete(item)
        filtered = self._filtered_report()
        total = len(self.report)
        for status, button in self.filter_buttons.items():
            button.set_active(status == self.filter_status)
        self._draw_summary()
        for row in filtered[:MAX_RENDER_ROWS]:
            self.report_tree.insert(
                "",
                END,
                values=tuple(row.get(field, "") for field in REPORT_FIELDS),
                tags=(str(row.get("status", "")),),
            )
        self.report_count_label.set_text(
            f"— {len(filtered)} de {total} itens" if len(filtered) != total else f"— {total} itens"
        )
        self.report_tree.set_empty("" if filtered else "Nenhum item encontrado.")
        self.status.set(
            f"Mostrando {MAX_RENDER_ROWS} de {len(filtered)} resultados. Refine a pesquisa."
            if len(filtered) > MAX_RENDER_ROWS
            else ""
        )

    def _filtered_report(self) -> list[dict[str, object]]:
        query = normalize_search(self.report_search.get())
        return [
            row
            for row in self.report
            if (self.filter_status == "todos" or row.get("status") == self.filter_status)
            and query
            in normalize_search(
                " ".join(str(row.get(field, "")) for field in ("codigo", "ean", "descricao", "obs", "status"))
            )
        ] if query else [
            row for row in self.report if self.filter_status == "todos" or row.get("status") == self.filter_status
        ]

    def save_report_dialog(self) -> None:
        rows = self._filtered_report()
        if not rows:
            messagebox.showinfo("Salvar relatório", "Não há itens para salvar com o filtro atual.", parent=self.root)
            return
        filename = filedialog.asksaveasfilename(
            parent=self.root,
            title="Salvar relatório",
            initialfile=f"auditoria_{datetime.now():%Y%m%d_%H%M}",
            defaultextension=".pdf",
            filetypes=(("PDF", "*.pdf"), ("CSV", "*.csv"), ("Texto", "*.txt")),
        )
        if not filename:
            return
        try:
            self.export_report(Path(filename), rows)
        except (OSError, ValueError, ImportError) as error:
            messagebox.showerror("Erro ao salvar relatório", str(error), parent=self.root)
            return
        self.status.set(f"Relatório salvo: {filename}")
        messagebox.showinfo("Relatório salvo", f"{len(rows)} itens gravados em:\n{filename}", parent=self.root)

    def export_report(self, path: Path, rows: list[dict[str, object]]) -> None:
        if path.suffix.lower() == ".pdf":
            self.create_pdf(path, rows)
            return
        delimiter = ";" if path.suffix.lower() == ".csv" else "|"
        with path.open("w", newline="", encoding="utf-8-sig") as file:
            writer = csv.writer(file, delimiter=delimiter)
            writer.writerow(("Codigo", "EAN", "Descricao", "QtdDig", "QtdRMS", "Divergencia", "Status", "OBS"))
            for row in rows:
                writer.writerow(row.get(field, "") for field in REPORT_FIELDS)

    def create_pdf(self, path: Path, rows: list[dict[str, object]]) -> None:
        if len(rows) > MAX_PDF_ROWS:
            raise ValueError(f"O relatório excede o limite de {MAX_PDF_ROWS:,} itens para PDF.")
        try:
            from reportlab.lib import colors
            from reportlab.lib.enums import TA_LEFT
            from reportlab.lib.pagesizes import A4, landscape
            from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
            from reportlab.lib.units import mm
            from reportlab.platypus import (
                Paragraph,
                SimpleDocTemplate,
                Spacer,
                Table,
                TableStyle,
            )
            from xml.sax.saxutils import escape
        except ImportError as error:
            raise ImportError(f"A biblioteca reportlab não está instalada. Execute o script de build.\nDetalhe: {error}") from error

        stats = self._report_stats()
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            "ReportTitle",
            parent=styles["Title"],
            textColor=colors.HexColor("#0b2a64"),
            alignment=TA_LEFT,
        )
        cell_style = ParagraphStyle("Cell", parent=styles["BodyText"], fontSize=7, leading=8)
        status_styles = {
            status: ParagraphStyle(
                f"ReportStatus-{status}",
                parent=cell_style,
                fontName="Helvetica-Bold",
                textColor=colors.HexColor(ui.mix(ui.CORES_BOTAO[kind][1], "#000000", 0.25)),
            )
            for status, kind in REPORT_FILTER_BUTTONS
            if status != "todos"
        }
        story = [
            Paragraph("AUDITORIA MAGAZAN", title_style),
            Paragraph(escape(str(self.config.get("loja") or DEFAULT_CONFIG["loja"])), styles["Normal"]),
            Paragraph(datetime.now().strftime("%d/%m/%Y %H:%M"), styles["Normal"]),
            Paragraph(
                f"Total: {stats['todos']} | OK: {stats['ok']} | Faltas: {stats['falta']} | "
                f"Sobras: {stats['sobra']} | Não bipados: {stats['não bipado']}",
                styles["Normal"],
            ),
            Spacer(1, 5 * mm),
        ]
        headers = ("Código", "EAN", "Descrição", "Qtd. Digt", "Qtd. RMS", "Diverg.", "Status", "OBS.")
        data = [headers]
        for row in rows:
            status_style = status_styles.get(str(row.get("status", "")).casefold(), cell_style)
            data.append(
                [
                    Paragraph(
                        escape(str(row.get(field, ""))),
                        status_style if field in ("status", "descricao") else cell_style,
                    )
                    for field in REPORT_FIELDS
                ]
            )
        table = Table(data, repeatRows=1, colWidths=(22 * mm, 25 * mm, 88 * mm, 18 * mm, 18 * mm, 20 * mm, 25 * mm, 25 * mm))
        table_style = [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0b2a64")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 7),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#d4dae5")),
            ("LEFTPADDING", (0, 0), (-1, -1), 3),
            ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ]
        status_button_kinds = dict(REPORT_FILTER_BUTTONS)
        for table_row, row in enumerate(rows, start=1):
            status = str(row.get("status", "")).casefold()
            kind = status_button_kinds.get(status)
            row_color = (
                ui.mix(ui.CORES_BOTAO[kind][1], ui.BRANCO, 0.9)
                if kind and status != "todos"
                else ("#ffffff" if table_row % 2 else "#f4f6fb")
            )
            table_style.append(
                ("BACKGROUND", (0, table_row), (-1, table_row), colors.HexColor(row_color))
            )
        table.setStyle(TableStyle(table_style))
        story.append(table)
        path.parent.mkdir(parents=True, exist_ok=True)
        document = SimpleDocTemplate(
            str(path),
            pagesize=landscape(A4),
            rightMargin=10 * mm,
            leftMargin=10 * mm,
            topMargin=10 * mm,
            bottomMargin=10 * mm,
            title="Auditoria Magazan",
        )
        document.build(story)

    def print_report(self) -> None:
        rows = self._filtered_report()
        if not rows:
            messagebox.showinfo("Imprimir relatório", "Não há itens para imprimir com o filtro atual.", parent=self.root)
            return
        print_path = APP_DIR / "relatorio_impressao.pdf"
        try:
            self.create_pdf(print_path, rows)
            if sys.platform == "win32":
                try:
                    os.startfile(str(print_path), "print")
                except OSError as error:
                    if getattr(error, "winerror", None) != 1155:
                        raise
                    os.startfile(str(print_path))
                    messagebox.showinfo(
                        "Imprimir relatório",
                        "O relatório foi aberto no aplicativo padrão. "
                        "Pressione Ctrl+P para imprimir.",
                        parent=self.root,
                    )
            else:
                raise OSError("A impressão direta está disponível nesta versão para Windows.")
        except (OSError, ValueError, ImportError) as error:
            messagebox.showerror("Erro ao imprimir", str(error), parent=self.root)

    def show_bank(self) -> None:
        self.current_screen = "banco"
        self._clear_content()
        bar = self._subbar()
        ui.Button(
            bar, "ADICIONAR PRODUTO", lambda: self.edit_product(None), kind="verde", icon="mais"
        ).pack(side=LEFT, padx=(0, 6))
        ui.Button(bar, "SALVAR ALTERAÇÕES", self.save_bank_as, kind="vermelho", icon="salvar").pack(
            side=LEFT, padx=(0, 6)
        )
        delete_button = ui.Button(
            bar, "APAGAR SELECIONADOS", self.delete_selected_products, kind="vermelho", icon="apagar"
        )
        delete_button.set_enabled(False)
        delete_button.pack(side=LEFT, padx=(0, 14))
        self.bank_info = ui.SelectableLabel(bar, bg=ui.BRANCO, fg=ui.AZUL, font=(ui.FONTE, -12), justify="right")
        self.bank_info.pack(side=RIGHT)
        self.search_field = ui.Field(
            bar, self.bank_search, width=240, radius=16, icon=True, size=12,
            placeholder="Pesquisar EAN, código ou descrição...",
        )
        self.search_field.pack(side=LEFT, fill=X, expand=True, padx=(0, 18))
        ui.separator(self.content).pack(fill=X)

        self.bank_tree = self._table(
            (
                ("ean", "EAN", 190),
                ("codigo", "CÓDIGO", 270),
                ("descricao", "DESCRIÇÃO", 370),
                ("qtd", "QTD RMS", 310),
                ("acoes", "AÇÕES", 190),
            ),
            "caixa",
            selectable=True,
        )

        def act(iid, position) -> None:
            if position < 0.5:
                self.edit_product(self._bank_rows[iid])
            else:
                self.delete_selected_products()

        self._bind_selection(self.bank_tree, delete_button, act)
        self.bank_tree.bind("<Double-1>", self.edit_selected_product)
        self.refresh_bank()

    def refresh_bank(self) -> None:
        if not hasattr(self, "bank_tree") or not self.bank_tree.winfo_exists():
            return
        for item in self.bank_tree.get_children():
            self.bank_tree.delete(item)
        query = normalize_search(self.bank_search.get())
        filtered = [
            product
            for product in self.products
            if query
            in normalize_search(
                f"{product.get('ean', '')} {product.get('codigo', '')} {product.get('descricao', '')}"
            )
        ]
        if not query:
            filtered = self.products
        self._bank_rows = {}
        for index, product in enumerate(filtered[:MAX_RENDER_ROWS]):
            iid = f"product-{index}"
            self._bank_rows[iid] = product
            self.bank_tree.insert(
                "",
                END,
                iid=iid,
                values=(
                    UNCHECKED, product.get("ean", ""), product.get("codigo", ""),
                    product.get("descricao", ""), product.get("qtd", 0), "✎ Editar     ✕ Apagar",
                ),
            )
        filename = Path(str(self.config.get("banco_txt") or "")).name or "(nenhum arquivo)"
        if len(filename) > 28:
            filename = f"{filename[:25]}..."
        dirty = "\nALTERAÇÕES NÃO SALVAS" if self.bank_dirty else ""
        self.bank_info.configure(text=f"Banco: {filename} • {len(self.products)} produtos{dirty}")
        empty = (
            'Nenhum produto no banco. Clique em "ADICIONAR PRODUTO" para começar.'
            if not self.products
            else "Nenhum produto encontrado."
        )
        self.bank_tree.set_empty("" if filtered else empty)
        self.bank_tree.sync_selection()
        self.status.set(
            f"Mostrando {MAX_RENDER_ROWS} de {len(filtered)} produtos. Refine a pesquisa."
            if len(filtered) > MAX_RENDER_ROWS
            else ""
        )

    def edit_selected_product(self, event=None) -> None:
        if event is not None and (
            not self.bank_tree.identify_row(event.y)
            or self.bank_tree.identify_column(event.x) in ("#1", "#6")
        ):
            return
        selection = self.bank_tree.selection()
        if selection:
            self.edit_product(self._bank_rows[selection[0]])

    def edit_product(self, product: dict[str, object] | None) -> None:
        editing = product is not None
        dialog = Toplevel(self.root)
        dialog.title("Editar produto" if editing else "Adicionar produto")
        dialog.transient(self.root)
        dialog.grab_set()
        dialog.resizable(False, False)
        dialog.configure(bg=ui.BRANCO)
        ui.stripe(dialog).pack(fill=X)
        frame = Frame(dialog, bg=ui.BRANCO, padx=22, pady=16)
        frame.pack(fill=BOTH, expand=True)
        variables = {
            "EAN": StringVar(value=str((product or {}).get("ean", ""))),
            "Código": StringVar(value=str((product or {}).get("codigo", ""))),
            "Descrição": StringVar(value=str((product or {}).get("descricao", ""))),
            "Qtd RMS": StringVar(value=str((product or {}).get("qtd", 0))),
        }
        entries = []
        for row, (label, variable) in enumerate(variables.items()):
            ui.SelectableLabel(frame, text=label, bg=ui.BRANCO, fg=ui.AZUL, font=(ui.FONTE, -13, "bold")).grid(
                row=row, column=0, sticky="w", pady=3
            )
            field = ui.Field(frame, variable, width=330)
            field.grid(row=row, column=1, padx=(12, 0), pady=3)
            entries.append(field.entry)
        error_text = StringVar()
        ui.SelectableLabel(frame, textvariable=error_text, bg=ui.BRANCO, fg=ui.VERMELHO, font=(ui.FONTE, -12)).grid(
            row=len(variables), column=0, columnspan=2, sticky="w"
        )
        buttons = Frame(frame, bg=ui.BRANCO)
        buttons.grid(row=len(variables) + 1, column=0, columnspan=2, sticky="e", pady=(8, 0))
        ui.Button(buttons, "CANCELAR", dialog.destroy).pack(side=RIGHT, padx=3)

        def save() -> None:
            ean = variables["EAN"].get().strip()
            code = variables["Código"].get().strip()
            description = variables["Descrição"].get().strip()
            try:
                quantity = int(variables["Qtd RMS"].get() or "0")
                if quantity < 0:
                    raise ValueError
            except ValueError:
                error_text.set("A quantidade deve ser um inteiro igual ou maior que zero.")
                return
            if not ean:
                error_text.set("EAN é obrigatório.")
                return
            if not description:
                error_text.set("Descrição é obrigatória.")
                return
            if any(
                other is not product and str(other.get("ean", "")) == ean
                for other in self.products
            ):
                error_text.set("Já existe outro produto com este EAN.")
                return

            updated = {"ean": ean, "codigo": code, "descricao": description, "qtd": quantity}

            def mutate() -> None:
                if product is None:
                    self.products.append(updated)
                else:
                    product.update(updated)
                self.bank_dirty = True

            if self._apply("produto editado" if editing else "produto adicionado", mutate):
                dialog.destroy()
                self.refresh_bank()

        ui.Button(buttons, "SALVAR", save, kind="verde").pack(side=RIGHT, padx=3)
        entries[0].focus_set()
        dialog.bind("<Return>", lambda _event: save())
        dialog.bind("<Escape>", lambda _event: dialog.destroy())

    def delete_selected_products(self) -> None:
        selected = [self._bank_rows[iid] for iid in self.bank_tree.selection()]
        if not selected:
            messagebox.showinfo("Excluir produtos", "Selecione ao menos um produto.", parent=self.root)
            return
        if not messagebox.askyesno(
            "Confirmar exclusão", f"Excluir {len(selected)} produto(s) do banco em memória?", parent=self.root
        ):
            return
        targets = {id(product) for product in selected}

        def mutate() -> None:
            self.products = [product for product in self.products if id(product) not in targets]
            self.bank_dirty = True

        if self._apply("produtos excluídos", mutate):
            self.refresh_bank()

    def save_bank_as(self) -> None:
        if not self.bank_dirty:
            messagebox.showinfo("Salvar banco", "Nenhuma alteração para salvar.", parent=self.root)
            return
        source = Path(str(self.config.get("banco_txt") or "banco_produtos.txt"))
        suggestion = f"{source.stem}_editado_{datetime.now():%Y%m%d_%H%M}{source.suffix or '.txt'}"
        filename = filedialog.asksaveasfilename(
            parent=self.root,
            title="Salvar banco como",
            initialfile=suggestion,
            defaultextension=".txt",
            filetypes=(("Texto", "*.txt"),),
        )
        if not filename:
            return
        try:
            with Path(filename).open("w", encoding="utf-8", newline="") as file:
                for product in self.products:
                    file.write(
                        "|".join(
                            str(product.get(field, ""))
                            for field in ("ean", "codigo", "descricao", "qtd")
                        )
                        + "\n"
                    )
        except OSError as error:
            messagebox.showerror("Erro ao salvar banco", str(error), parent=self.root)
            return
        self.bank_dirty = False
        self.refresh_bank()
        messagebox.showinfo(
            "Banco salvo",
            f"{len(self.products)} produtos gravados em:\n{filename}\n\nO arquivo original não foi alterado.",
            parent=self.root,
        )

    def show_config(self) -> None:
        self.current_screen = "config"
        self._clear_content()
        background = ui.Gradient(self.content)
        background.pack(fill=BOTH, expand=True)

        card = Frame(background, bg=ui.BRANCO)
        body = Frame(card, bg=ui.BRANCO, padx=36)
        body.pack(fill=BOTH, expand=True, pady=(20, 8))
        ui.SelectableLabel(
            body, text="\u2009".join("CONFIGURAÇÕES"), bg=ui.BRANCO, fg=ui.AZUL, font=(ui.FONTE, -22, "bold")
        ).pack()
        Frame(body, bg=ui.VERMELHO, width=60, height=3).pack(pady=(8, 20))

        label_style = {"bg": ui.BRANCO, "fg": ui.AZUL, "font": (ui.FONTE, -13, "bold")}
        ui.SelectableLabel(body, text="Arquivo do banco de produtos (.txt):", **label_style).pack(anchor="w")
        hint = Frame(body, bg="#2b7edb")
        hint.pack(fill=X, pady=(5, 8))
        ui.SelectableLabel(
            hint, text='Formato: EAN|Código|Descrição|Qtd (aceita colunas vazias e "1,000")',
            bg=ui.FUNDO_CLARO, fg="#6b7689", font=(ui.FONTE, -11, "italic"), anchor="w", padx=10, pady=5,
        ).pack(fill=X, padx=(3, 0))
        path_bar = Frame(body, bg=ui.BRANCO)
        path_bar.pack(fill=X, pady=(0, 18))
        self.config_path = StringVar(value=str(self.config.get("banco_txt") or ""))
        ui.Button(path_bar, "SELECIONAR...", self.choose_bank_file).pack(side=RIGHT, padx=(6, 0))
        ui.Field(path_bar, self.config_path, width=300, height=39).pack(side=LEFT, fill=X, expand=True)

        ui.SelectableLabel(body, text="Nome da loja:", **label_style).pack(anchor="w")
        self.config_store = StringVar(value=str(self.config.get("loja") or ""))
        ui.Field(body, self.config_store, width=300, height=39).pack(fill=X, pady=(5, 20))
        ui.Button(
            body, "SALVAR CONFIGURAÇÕES", self.save_config, kind="verde", height=38, padx=33, size=13
        ).pack()
        self.config_status = StringVar(value="")
        ui.SelectableLabel(
            body, textvariable=self.config_status, bg=ui.BRANCO, fg=ui.AZUL, font=(ui.FONTE, -12),
            wraplength=600,
        ).pack(pady=(8, 0))

        def paint(canvas, width, _height) -> None:
            left, top = (width - 720) // 2, 14
            ui.rounded_rect(canvas, left, top, left + 720, top + card.winfo_reqheight() + 28, 14, ui.BRANCO)
            ui.paint_stripe(canvas, left + 30, top, left + 690, 4)
            canvas.create_window(width / 2, top + 14, window=card, anchor="n", width=692)

        background.painter = paint
        # A mensagem de status muda a altura do cartão, então o fundo é redesenhado.
        drawn_height = [0]

        def resize(event) -> None:
            if event.height != drawn_height[0]:
                drawn_height[0] = event.height
                background.after_idle(lambda: background.winfo_exists() and background.redraw())

        card.bind("<Configure>", resize)

    def choose_bank_file(self) -> None:
        path = filedialog.askopenfilename(
            parent=self.root,
            title="Selecionar banco de produtos",
            filetypes=(("Arquivos de texto", "*.txt"), ("Todos os arquivos", "*.*")),
        )
        if path:
            self.config_path.set(path)

    def save_config(self) -> None:
        path_text = self.config_path.get().strip()
        store = self.config_store.get().strip() or DEFAULT_CONFIG["loja"]
        try:
            products = parse_bank_text(read_text_file(Path(path_text))) if path_text else []
        except (OSError, UnicodeError) as error:
            messagebox.showerror("Erro ao carregar banco", str(error), parent=self.root)
            return

        def mutate() -> None:
            self.config = {"banco_txt": path_text, "loja": store}
            self.products = products
            self.bank_load_error = ""
            self.bank_dirty = False

        if self._apply("configurações alteradas", mutate):
            self._draw_logo()
            self.config_status.set(f"Configurações salvas. {len(products)} produtos carregados.")
            self.status.set("Configurações salvas.")

    def _load_configured_bank(self) -> None:
        path_text = str(self.config.get("banco_txt") or "")
        if not path_text:
            return
        path = Path(path_text)
        if not path.is_file():
            self.bank_load_error = path_text
            return
        try:
            self.products = parse_bank_text(read_text_file(path))
        except (OSError, UnicodeError) as error:
            self.products = []
            self.bank_load_error = f"{path_text}: {error}"

    def clear_data(self) -> None:
        if not messagebox.askyesno(
            "Confirmar limpeza",
            "Apagar todas as bipagens e o relatório? O banco de produtos será mantido.",
            parent=self.root,
        ):
            return

        def mutate() -> None:
            self.scans = []
            self.report = []

        if self._apply("limpeza de bipagens e relatório", mutate):
            self.show_home()

    def close(self) -> None:
        if self.bank_dirty and not messagebox.askyesno(
            "Alterações não salvas",
            "O banco foi alterado e ainda não foi salvo em um arquivo. Deseja fechar mesmo assim?",
            parent=self.root,
        ):
            return
        self.root.destroy()


def main() -> None:
    root = Tk()
    AuditoriaApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
