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
    StringVar,
    Tk,
    Toplevel,
    filedialog,
    messagebox,
    simpledialog,
    ttk,
)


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
        self.root.title("Auditoria Magazan — Loja 36 Paragominas")
        self.root.geometry("1280x780")
        self.root.minsize(1000, 620)
        self.root.configure(bg="#dfe8f5")
        self.style = ttk.Style(root)
        self.style.theme_use("clam")
        self.colors = {
            "navy": "#0b2a64",
            "blue": "#1f55a7",
            "bright": "#3d83c8",
            "cyan": "#55a4de",
            "pale": "#eef3fa",
            "line": "#cbd7ea",
            "text": "#10284d",
            "white": "#ffffff",
            "body": "#dfe8f5",
        }
        self.style.configure("TFrame", background="#eef3fa")
        self.style.configure("Content.TFrame", background="#dfe8f5")
        self.style.configure("Home.TFrame", background="#174f9c")
        self.style.configure("HomeCard.TFrame", background="#245b9f")
        self.style.configure("Header.TFrame", background="#ffffff")
        self.style.configure("Toolbar.TFrame", background="#ffffff")
        self.style.configure("TLabel", background="#eef3fa", foreground=self.colors["text"], font=("Segoe UI", 9))
        self.style.configure("Header.TLabel", background="#ffffff", foreground=self.colors["navy"])
        self.style.configure("Content.TLabel", background="#dfe8f5", foreground="#ffffff")
        self.style.configure("Muted.TLabel", foreground="#6b7d98")
        self.style.configure(
            "TEntry",
            fieldbackground="#ffffff",
            foreground="#10284d",
            bordercolor="#b8c6dc",
            lightcolor="#b8c6dc",
            darkcolor="#b8c6dc",
            padding=(7, 5),
        )
        self.style.configure(
            "TButton",
            padding=(10, 7),
            font=("Segoe UI", 9, "bold"),
            background="#f8fafc",
            foreground="#10284d",
            borderwidth=1,
            focusthickness=0,
        )
        self.style.map(
            "TButton",
            background=[("active", "#e7effa"), ("pressed", "#d5e2f4"), ("disabled", "#edf1f7")],
            foreground=[("disabled", "#9aa9bf")],
            bordercolor=[("active", "#88a7cf")],
        )
        self.style.configure(
            "Primary.TButton",
            background=self.colors["cyan"],
            foreground="#ffffff",
            bordercolor="#55a4de",
        )
        self.style.map("Primary.TButton", background=[("active", "#2d79b9"), ("pressed", "#1f5f9d")])
        self.style.configure(
            "Blue.TButton",
            background="#1f55a7",
            foreground="#ffffff",
            bordercolor="#1f55a7",
        )
        self.style.map("Blue.TButton", background=[("active", "#174689"), ("pressed", "#10376f")])
        self.style.configure(
            "Treeview",
            rowheight=28,
            font=("Segoe UI", 9),
            fieldbackground="#ffffff",
            background="#ffffff",
            foreground="#10284d",
            borderwidth=0,
        )
        self.style.configure(
            "Treeview.Heading",
            font=("Segoe UI", 9, "bold"),
            background="#1f55a7",
            foreground="#ffffff",
            relief="flat",
            borderwidth=0,
            padding=(6, 7),
        )
        self.style.map(
            "Treeview",
            background=[("selected", "#c8d8f2")],
            foreground=[("selected", "#061a44")],
        )
        self.style.configure(
            "TLabelframe",
            background="#ffffff",
            foreground="#10284d",
            bordercolor="#cbd7ea",
            relief="flat",
        )
        self.style.configure("TLabelframe.Label", background="#ffffff", foreground="#10284d", font=("Segoe UI", 9, "bold"))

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

    def _build_shell(self) -> None:
        header = ttk.Frame(self.root, style="Header.TFrame", padding=(18, 10))
        header.pack(fill=X)
        ttk.Label(header, text="MAGAZAN", style="Header.TLabel", font=("Arial", 28, "bold"), foreground="#0b2a64").pack()
        self.store_label = ttk.Label(
            header,
            text=str(self.config.get("loja") or DEFAULT_CONFIG["loja"]),
            style="Header.TLabel",
            font=("Segoe UI", 8, "bold"),
        )
        self.store_label.pack()

        toolbar = ttk.Frame(self.root, style="Toolbar.TFrame", padding=(12, 8))
        toolbar.pack(fill=X)
        left_actions = ttk.Frame(toolbar, style="Toolbar.TFrame")
        left_actions.pack(side=LEFT)
        right_actions = ttk.Frame(toolbar, style="Toolbar.TFrame")
        right_actions.pack(side=RIGHT)
        for label, command in (
            ("🖲\nCOLETAR\nPRODUTOS", self.show_scans),
            ("⌕\nGERAR\nCONFERÊNCIA", self.create_report),
            ("▣\nABRIR\nRELATÓRIO", self.show_report),
            ("▣\nBANCO DE\nPRODUTOS", self.show_bank),
        ):
            ttk.Button(left_actions, text=label, width=12, command=command).pack(side=LEFT, padx=5)
        self.undo_button = ttk.Button(right_actions, text="↶\nDESFAZER", width=9, command=self.undo)
        self.undo_button.pack(side=LEFT, padx=3)
        self.redo_button = ttk.Button(right_actions, text="↷\nREFAZER", width=9, command=self.redo)
        self.redo_button.pack(side=LEFT, padx=3)
        ttk.Button(right_actions, text="🧹\nLIMPAR", width=9, style="Primary.TButton", command=self.clear_data).pack(side=LEFT, padx=3)
        ttk.Button(right_actions, text="⚙\nCONFIGURAÇÕES", width=12, command=self.show_config).pack(side=LEFT, padx=3)

        self.content = ttk.Frame(self.root, style="Content.TFrame", padding=12)
        self.content.pack(fill=BOTH, expand=True)
        self.status = StringVar(value="")
        ttk.Label(self.root, textvariable=self.status, anchor="w", padding=(10, 4)).pack(fill=X)

    def _clear_content(self) -> None:
        for child in self.content.winfo_children():
            child.destroy()

    def _tree(
        self, parent: ttk.Frame, columns: tuple[tuple[str, str, int], ...]
    ) -> ttk.Treeview:
        names = [column[0] for column in columns]
        tree = ttk.Treeview(parent, columns=names, show="headings", selectmode="extended")
        for name, title, width in columns:
            tree.heading(name, text=title)
            tree.column(name, width=width, minwidth=60, anchor="w" if name in ("descricao", "obs") else "center")
        scrollbar = ttk.Scrollbar(parent, orient=VERTICAL, command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        tree.pack(side=LEFT, fill=BOTH, expand=True)
        scrollbar.pack(side=RIGHT, fill=Y)
        return tree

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
        self.store_label.configure(text=str(self.config.get("loja") or DEFAULT_CONFIG["loja"]))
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
            self.undo_button.configure(state="normal" if self.undo_stack else "disabled")
            self.redo_button.configure(state="normal" if self.redo_stack else "disabled")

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
        self.content.configure(style="Home.TFrame")
        self.style.configure("HomeLabel.TLabel", background="#174f9c", foreground="#aebed3")
        self.style.configure("HomeTitle.TLabel", background="#174f9c", foreground="#ffffff")
        ttk.Label(
            self.content,
            text="Bem-vindo à  Auditoria Magazan",
            style="HomeTitle.TLabel",
            font=("Segoe UI", 24, "bold"),
        ).pack(pady=(70, 24))
        cards = ttk.Frame(self.content, style="Home.TFrame")
        cards.pack()
        total_scanned = sum(int(item.get("qtd") or 1) for item in self.scans)
        for title, value in (
            ("Produtos no banco", len(self.products)),
            ("Unidades bipadas", total_scanned),
            ("Itens na conferência", len(self.report)),
        ):
            card = ttk.Frame(cards, style="HomeCard.TFrame", padding=(30, 20))
            card.pack(side=LEFT, padx=12)
            ttk.Label(card, text=f"{value:,}".replace(",", "."), style="HomeTitle.TLabel", font=("Segoe UI", 22, "bold")).pack()
            ttk.Label(card, text=title.upper(), style="HomeLabel.TLabel", font=("Segoe UI", 8, "bold")).pack(pady=(6, 0))
        if not self.products:
            ttk.Label(
                self.content,
                text="Configure o arquivo TXT do banco de produtos para começar.",
                font=("Segoe UI", 10),
            ).pack(pady=25)

    def show_scans(self) -> None:
        self.current_screen = "coletar"
        self._clear_content()
        self.content.configure(style="Content.TFrame")
        actions = ttk.Frame(self.content)
        actions.pack(fill=X, pady=(0, 8))
        ttk.Label(actions, text="Localizar:").pack(side=LEFT)
        ttk.Entry(actions, textvariable=self.scan_search, width=34).pack(side=LEFT, padx=5)
        ttk.Button(actions, text="ÚLTIMO", command=self.scroll_to_last_scan).pack(side=LEFT, padx=4)
        ttk.Button(actions, text="APAGAR SELECIONADOS", command=self.delete_selected_scans).pack(side=LEFT, padx=4)
        ttk.Button(actions, text="ALTERAR QTD.", command=self.edit_scan_quantity).pack(side=LEFT, padx=4)
        self.scan_count = ttk.Label(actions, text="")
        self.scan_count.pack(side=RIGHT)

        entry_bar = ttk.Frame(self.content)
        entry_bar.pack(fill=X, pady=(0, 8))
        ttk.Label(entry_bar, text="Bipar EAN ou código:").pack(side=LEFT)
        self.scan_entry = ttk.Entry(entry_bar, width=34)
        self.scan_entry.pack(side=LEFT, padx=5)
        self.scan_entry.bind("<Return>", self.register_scans)
        ttk.Label(entry_bar, text="Qtd.:").pack(side=LEFT)
        self.scan_quantity = ttk.Entry(entry_bar, width=7)
        self.scan_quantity.insert(0, "1")
        self.scan_quantity.pack(side=LEFT, padx=5)
        ttk.Button(entry_bar, text="REGISTRAR", command=self.register_scans).pack(side=LEFT, padx=4)
        self._scan_message = StringVar()
        ttk.Label(entry_bar, textvariable=self._scan_message).pack(side=LEFT, padx=8)

        table_frame = ttk.Frame(self.content)
        table_frame.pack(fill=BOTH, expand=True)
        self.scan_tree = self._tree(
            table_frame,
            (("ean", "EAN", 150), ("codigo", "Código", 130), ("descricao", "Descrição", 650), ("qtd", "Qtd.", 100)),
        )
        self.refresh_scans()
        self.scan_entry.focus_set()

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
            self.scan_quantity.focus_set()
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
        self.scan_entry.delete(0, END)
        self.scan_quantity.delete(0, END)
        self.scan_quantity.insert(0, "1")
        self.refresh_scans()
        self.scan_entry.focus_set()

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
                values=(row["ean"], row["codigo"], description, row["qtd"]),
                tags=("missing",) if not row["descricao"] else (),
            )
        self.scan_tree.tag_configure("missing", foreground="#b00020")
        if hasattr(self, "scan_count"):
            self.scan_count.configure(text=f"{len(filtered)} de {len(grouped)} itens" if query else f"{len(grouped)} itens")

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

    def edit_scan_quantity(self) -> None:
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
        self.content.configure(style="Content.TFrame")
        bar = ttk.Frame(self.content)
        bar.pack(fill=X, pady=(0, 7))
        ttk.Button(bar, text="IMPRIMIR", command=self.print_report).pack(side=LEFT, padx=3)
        ttk.Button(bar, text="SALVAR", command=self.save_report_dialog).pack(side=LEFT, padx=3)
        for status in ("sobra", "falta", "ok", "não bipado", "todos"):
            ttk.Button(
                bar,
                text=status.upper(),
                command=lambda selected=status: self.set_report_filter(selected),
            ).pack(side=LEFT, padx=2)
        ttk.Label(bar, text=datetime.now().strftime("%d/%m/%Y %H:%M")).pack(side=RIGHT)

        summary = ttk.Frame(self.content)
        summary.pack(fill=X, pady=(0, 7))
        self.report_stats_label = ttk.Label(summary, text="")
        self.report_stats_label.pack(side=LEFT)
        ttk.Label(summary, text="Pesquisar:").pack(side=LEFT, padx=(18, 4))
        ttk.Entry(summary, textvariable=self.report_search, width=38).pack(side=LEFT)
        self.report_count_label = ttk.Label(summary, text="")
        self.report_count_label.pack(side=RIGHT)

        table_frame = ttk.Frame(self.content)
        table_frame.pack(fill=BOTH, expand=True)
        self.report_tree = self._tree(
            table_frame,
            (
                ("codigo", "Código", 110),
                ("ean", "EAN", 125),
                ("descricao", "Descrição", 430),
                ("qtd_dig", "Qtd. Digt", 80),
                ("qtd_rms", "Qtd. RMS", 80),
                ("divergencia", "Divergência", 90),
                ("status", "Status", 105),
                ("obs", "OBS.", 130),
            ),
        )
        self.report_tree.tag_configure("ok", foreground="#237a31")
        self.report_tree.tag_configure("falta", foreground="#c00018")
        self.report_tree.tag_configure("sobra", foreground="#b56e00")
        self.report_tree.tag_configure("não bipado", foreground="#555555")
        self.refresh_report()

    def set_report_filter(self, status: str) -> None:
        self.filter_status = status
        self.refresh_report()

    def refresh_report(self) -> None:
        if not hasattr(self, "report_tree") or not self.report_tree.winfo_exists():
            return
        for item in self.report_tree.get_children():
            self.report_tree.delete(item)
        query = normalize_search(self.report_search.get())
        filtered = [
            row
            for row in self.report
            if (self.filter_status == "todos" or row.get("status") == self.filter_status)
            and query
            in normalize_search(
                " ".join(str(row.get(field, "")) for field in ("codigo", "ean", "descricao", "obs", "status"))
            )
        ]
        if not query:
            filtered = [
                row
                for row in self.report
                if self.filter_status == "todos" or row.get("status") == self.filter_status
            ]
        stats = self._report_stats()
        total = len(self.report)
        accuracy = round((stats["ok"] / total) * 100) if total else 0
        self.report_stats_label.configure(
            text=(
                f"Total: {stats['todos']}   OK: {stats['ok']}   "
                f"Faltas: {stats['falta']}   Sobras: {stats['sobra']}   "
                f"Não bipados: {stats['não bipado']}   Acurácia: {accuracy}%"
            )
        )
        for row in filtered[:MAX_RENDER_ROWS]:
            self.report_tree.insert(
                "",
                END,
                values=tuple(row.get(field, "") for field in REPORT_FIELDS),
                tags=(str(row.get("status", "")),),
            )
        self.report_count_label.configure(
            text=f"{len(filtered)} de {total} itens" if len(filtered) != total else f"{total} itens"
        )
        if len(filtered) > MAX_RENDER_ROWS:
            self.status.set(f"Mostrando {MAX_RENDER_ROWS} de {len(filtered)} resultados. Refine a pesquisa.")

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
            raise ImportError("A biblioteca reportlab não está instalada. Execute o script de build.") from error

        stats = self._report_stats()
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            "ReportTitle",
            parent=styles["Title"],
            textColor=colors.HexColor("#0b2a64"),
            alignment=TA_LEFT,
        )
        cell_style = ParagraphStyle("Cell", parent=styles["BodyText"], fontSize=7, leading=8)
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
            data.append(
                [
                    Paragraph(escape(str(row.get(field, ""))), cell_style)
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
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), (colors.white, colors.HexColor("#f4f6fb"))),
            ("LEFTPADDING", (0, 0), (-1, -1), 3),
            ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ]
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
                os.startfile(str(print_path), "print")
            else:
                raise OSError("A impressão direta está disponível nesta versão para Windows.")
        except (OSError, ValueError, ImportError) as error:
            messagebox.showerror("Erro ao imprimir", str(error), parent=self.root)

    def show_bank(self) -> None:
        self.current_screen = "banco"
        self._clear_content()
        self.content.configure(style="Content.TFrame")
        actions = ttk.Frame(self.content)
        actions.pack(fill=X, pady=(0, 8))
        ttk.Button(actions, text="ADICIONAR PRODUTO", command=lambda: self.edit_product(None)).pack(side=LEFT, padx=3)
        ttk.Button(actions, text="SALVAR ALTERAÇÕES", command=self.save_bank_as).pack(side=LEFT, padx=3)
        ttk.Button(actions, text="APAGAR SELECIONADOS", command=self.delete_selected_products).pack(side=LEFT, padx=3)
        ttk.Label(actions, text="Pesquisar:").pack(side=LEFT, padx=(14, 4))
        ttk.Entry(actions, textvariable=self.bank_search, width=36).pack(side=LEFT)
        self.bank_info = ttk.Label(actions, text="")
        self.bank_info.pack(side=RIGHT)
        table_frame = ttk.Frame(self.content)
        table_frame.pack(fill=BOTH, expand=True)
        self.bank_tree = self._tree(
            table_frame,
            (("ean", "EAN", 140), ("codigo", "Código", 140), ("descricao", "Descrição", 600), ("qtd", "Qtd. RMS", 100)),
        )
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
                values=(product.get("ean", ""), product.get("codigo", ""), product.get("descricao", ""), product.get("qtd", 0)),
            )
        if hasattr(self, "bank_info"):
            dirty = " • ALTERAÇÕES NÃO SALVAS" if self.bank_dirty else ""
            self.bank_info.configure(text=f"{len(self.products)} produtos{dirty}")
        if len(filtered) > MAX_RENDER_ROWS:
            self.status.set(f"Mostrando {MAX_RENDER_ROWS} de {len(filtered)} produtos. Refine a pesquisa.")

    def edit_selected_product(self, _event=None) -> None:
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
        frame = ttk.Frame(dialog, padding=16)
        frame.pack(fill=BOTH, expand=True)
        variables = {
            "EAN": StringVar(value=str((product or {}).get("ean", ""))),
            "Código": StringVar(value=str((product or {}).get("codigo", ""))),
            "Descrição": StringVar(value=str((product or {}).get("descricao", ""))),
            "Qtd RMS": StringVar(value=str((product or {}).get("qtd", 0))),
        }
        entries = []
        for row, (label, variable) in enumerate(variables.items()):
            ttk.Label(frame, text=label).grid(row=row, column=0, sticky="w", pady=5)
            entry = ttk.Entry(frame, textvariable=variable, width=42)
            entry.grid(row=row, column=1, padx=(12, 0), pady=5)
            entries.append(entry)
        error_text = StringVar()
        ttk.Label(frame, textvariable=error_text, foreground="#b00020").grid(
            row=len(variables), column=0, columnspan=2, sticky="w"
        )
        buttons = ttk.Frame(frame)
        buttons.grid(row=len(variables) + 1, column=0, columnspan=2, sticky="e", pady=(10, 0))
        ttk.Button(buttons, text="CANCELAR", command=dialog.destroy).pack(side=RIGHT, padx=3)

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

        ttk.Button(buttons, text="SALVAR", command=save).pack(side=RIGHT, padx=3)
        entries[0].focus_set()
        dialog.bind("<Return>", lambda _event: save())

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
        self.content.configure(style="Content.TFrame")
        ttk.Label(self.content, text="CONFIGURAÇÕES", font=("Segoe UI", 17, "bold")).pack(anchor="w", pady=(5, 15))
        ttk.Label(self.content, text="Arquivo do banco de produtos (.txt):").pack(anchor="w")
        path_bar = ttk.Frame(self.content)
        path_bar.pack(fill=X, pady=(5, 14))
        self.config_path = StringVar(value=str(self.config.get("banco_txt") or ""))
        ttk.Entry(path_bar, textvariable=self.config_path).pack(side=LEFT, fill=X, expand=True, padx=(0, 6))
        ttk.Button(path_bar, text="SELECIONAR…", command=self.choose_bank_file).pack(side=RIGHT)
        ttk.Label(self.content, text="Nome da loja:").pack(anchor="w")
        self.config_store = StringVar(value=str(self.config.get("loja") or ""))
        ttk.Entry(self.content, textvariable=self.config_store, width=50).pack(anchor="w", pady=(5, 14))
        ttk.Button(self.content, text="SALVAR CONFIGURAÇÕES", command=self.save_config).pack(anchor="w")
        self.config_status = StringVar(
            value=f"{len(self.products)} produtos carregados."
        )
        ttk.Label(self.content, textvariable=self.config_status).pack(anchor="w", pady=10)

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
            self.store_label.configure(text=store)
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
