"""Componentes visuais do Auditoria Magazan, desenhados com Canvas do Tkinter.

Tkinter não tem degradê, canto arredondado nem texto de exemplo em campos, por
isso esses elementos são desenhados aqui. Os ícones também são desenhados, para
aparecerem iguais em qualquer versão do Windows sem arquivos de imagem.
Tamanhos de fonte negativos são em pixels.
"""

from __future__ import annotations

from tkinter import END, Canvas, Entry, Frame, Menu, font as tkfont

AZUL = "#0b2a64"
AZUL_ESCURO = "#061a44"
AZUL_CLARO = "#1e4899"
VERMELHO = "#e30613"
VERDE = "#2e9e3d"
LARANJA = "#e38b00"
BRANCO = "#ffffff"
FUNDO_CLARO = "#f7f9fd"
LINHA = "#e5e9f2"
BORDA = "#c9d5ea"
CINZA = "#8a93a3"

FONTE = "Segoe UI"
FONTE_LOGO = "Arial Black"

# (cor do topo, cor da base) de cada tipo de botão
CORES_BOTAO = {
    "azul": ("#4a95e8", "#2b7edb"),
    "verde": ("#43b855", "#2e9e3d"),
    "vermelho": ("#d94a3a", "#c0392b"),
    "vermelho_vivo": ("#f0342e", "#e30613"),
    "laranja": ("#f0a933", "#e38b00"),
}


def mix(start: str, end: str, ratio: float) -> str:
    """Mistura duas cores #rrggbb."""
    first = [int(start[i : i + 2], 16) for i in (1, 3, 5)]
    second = [int(end[i : i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(a + (b - a) * ratio):02x}" for a, b in zip(first, second))


def _inset(row: int, height: int, radius: int) -> int:
    distance = min(row, height - 1 - row)
    if distance >= radius:
        return 0
    return round(radius - (radius**2 - (radius - distance - 0.5) ** 2) ** 0.5)


def rounded_rect(canvas, x1, y1, x2, y2, radius, top, bottom=None, outline="", tags=()):
    """Retângulo arredondado, liso ou com degradê vertical."""
    x1, y1, x2, y2 = int(x1), int(y1), int(x2), int(y2)
    height = y2 - y1
    if height <= 0 or x2 <= x1:
        return
    bottom = bottom or top
    radius = min(radius, height // 2, (x2 - x1) // 2)
    if outline:
        rounded_rect(canvas, x1, y1, x2, y2, radius, outline, tags=tags)
        rounded_rect(canvas, x1 + 1, y1 + 1, x2 - 1, y2 - 1, max(radius - 1, 0), top, bottom, tags=tags)
        return
    for row in range(height):
        inset = _inset(row, height, radius)
        color = mix(top, bottom, row / max(height - 1, 1))
        canvas.create_line(x1 + inset, y1 + row, x2 - inset, y1 + row, fill=color, tags=tags)


def draw_icon(canvas, name, cx, cy, size=26, color=AZUL, tags=()):
    """Desenha um ícone centrado em (cx, cy)."""
    unit = size / 24

    def pts(*values):
        return [(cx if i % 2 == 0 else cy) + (v - 12) * unit for i, v in enumerate(values)]

    def line(*values, fill=color, width=2.0, **options):
        canvas.create_line(
            *pts(*values), fill=fill, width=max(1, width * unit),
            capstyle="round", joinstyle="round", tags=tags, **options,
        )

    def polygon(*values, fill, outline=""):
        canvas.create_polygon(*pts(*values), fill=fill, outline=outline, tags=tags)

    def oval(*values, fill="", outline=color, width=2.0):
        canvas.create_oval(*pts(*values), fill=fill, outline=outline, width=max(1, width * unit), tags=tags)

    if name == "coletar":
        polygon(3, 14, 21, 14, 23, 18, 23, 22, 1, 22, 1, 18, fill="#2f3b4c")
        polygon(5, 15, 19, 15, 20, 18, 4, 18, fill="#9fc3ee")
        polygon(9.5, 2, 14.5, 2, 14.5, 9, 18, 9, 12, 16, 6, 9, 9.5, 9, fill="#d5202c")
    elif name == "lupa":
        line(15, 15, 22, 22, fill="#3b4250", width=4)
        oval(3, 3, 17, 17, fill="#bfe0fb", outline="#56616f", width=2.4)
        line(6.5, 9, 9, 6.5, fill=BRANCO, width=1.6)
    elif name == "relatorio":
        polygon(5, 1, 15, 1, 21, 7, 21, 23, 5, 23, fill=BRANCO, outline="#2f3b4c")
        line(15, 1, 15, 7, 21, 7, fill="#2f3b4c", width=1.2)
        for y in (10, 13, 16, 19):
            line(8, y, 18, y, fill="#6d7787", width=1.2)
    elif name == "caixa":
        polygon(12, 2, 22, 6, 12, 11, 2, 6, fill="#e8c9a0", outline="#7a5530")
        polygon(2, 6, 12, 11, 12, 23, 2, 18, fill="#c4955f", outline="#7a5530")
        polygon(22, 6, 12, 11, 12, 23, 22, 18, fill="#d9ae7a", outline="#7a5530")
        polygon(6, 4.4, 8.4, 3.4, 18.4, 7.8, 16, 9, fill="#f4e3c8")
        polygon(3.5, 13, 7, 14.7, 7, 17.7, 3.5, 16, fill="#d5202c")
    elif name == "desfazer":
        line(5, 10, 8, 7.5, 12, 6.5, 17, 8, 19.5, 12, 19.5, 15, smooth=True)
        line(4, 4.5, 4.5, 11, 11, 11)
    elif name == "limpar":
        line(21, 2, 13, 11, fill="#8a4b22", width=3.4)
        polygon(10, 8, 16, 14, 14, 16, 8, 10, fill="#c0392b")
        polygon(8, 10, 14, 16, 10, 23, 7, 20, 5, 21, 4, 18, 1, 17, fill="#f2b632", outline="#8a5a10")
    elif name == "engrenagem":
        for dx, dy in ((0, 1), (0.71, 0.71), (1, 0), (0.71, -0.71), (0, -1), (-0.71, -0.71), (-1, 0), (-0.71, 0.71)):
            line(12 + 6.5 * dx, 12 + 6.5 * dy, 12 + 9.5 * dx, 12 + 9.5 * dy, width=2.4)
        oval(5.5, 5.5, 18.5, 18.5)
        oval(10, 10, 14, 14, fill=color)
    elif name == "voltar":
        line(21, 12, 3, 12, width=3.4)
        line(10, 5, 3, 12, 10, 19, width=3.4)
    elif name == "ultimo":
        line(12, 21, 12, 3, width=3.4)
        line(5, 10, 12, 3, 19, 10, width=3.4)
    elif name == "imprimir":
        polygon(2, 9, 22, 9, 22, 18, 2, 18, fill=color)
        line(6, 8, 6, 3, 18, 3, 18, 8, width=2.4)
        canvas.create_rectangle(*pts(6, 14, 18, 22), fill=BRANCO, outline=color, tags=tags)
    elif name == "salvar":
        polygon(3, 3, 17, 3, 21, 7, 21, 21, 3, 21, fill=color)
        canvas.create_rectangle(*pts(7, 3, 16, 9), fill="#7f2a22", outline="", tags=tags)
        canvas.create_rectangle(*pts(6, 13, 18, 21), fill="#f3d4d0", outline="", tags=tags)
    elif name == "apagar":
        polygon(5, 8, 19, 8, 17.5, 23, 6.5, 23, fill=color)
        line(3, 5, 21, 5, width=3)
        line(9, 2, 15, 2, width=2.4)
    elif name == "mais":
        line(12, 3, 12, 21, width=4.4)
        line(3, 12, 21, 12, width=4.4)
    elif name == "ponto":
        oval(7, 7, 17, 17, fill=color, width=1)
    elif name == "fechar":
        line(6, 6, 18, 18, width=3)
        line(18, 6, 6, 18, width=3)


class Button(Canvas):
    """Botão arredondado com degradê, ícone opcional e estado desabilitado."""

    def __init__(self, parent, text, command, kind="azul", icon=None, height=32, padx=18, size=12, width=None):
        self.font = tkfont.Font(family=FONTE, size=-size, weight="bold")
        self.icon_space = 18 if icon else 0
        width = width or self.font.measure(text) + self.icon_space + 2 * padx
        background = parent.cget("bg")
        super().__init__(
            parent, width=width + 4, height=height + 6, bg=background,
            highlightthickness=0, borderwidth=0, takefocus=1, cursor="hand2",
        )
        self.text, self.command, self.kind, self.icon = text, command, kind, icon
        self.button_width, self.button_height = width, height
        self.enabled, self.active, self.hover = True, False, False
        self.bind("<Button-1>", self.invoke)
        self.bind("<Return>", self.invoke)
        self.bind("<space>", self.invoke)
        self.bind("<Enter>", lambda _e: self._set_hover(True))
        self.bind("<Leave>", lambda _e: self._set_hover(False))
        self.bind("<FocusIn>", lambda _e: self.draw())
        self.bind("<FocusOut>", lambda _e: self.draw())
        self.draw()

    def invoke(self, _event=None):
        if self.enabled:
            self.command()
        return "break"

    def _set_hover(self, value):
        self.hover = value
        self.draw()

    def set_enabled(self, enabled):
        self.enabled = enabled
        self.configure(cursor="hand2" if enabled else "arrow")
        self.draw()

    def set_active(self, active):
        self.active = active
        self.draw()

    def draw(self):
        self.delete("all")
        background = self.cget("bg")
        top, bottom = CORES_BOTAO[self.kind]
        text_color = BRANCO
        if not self.enabled:
            top, bottom = mix(top, "#d6d2d4", 0.65), mix(bottom, "#d6d2d4", 0.65)
        elif self.hover:
            top, bottom = mix(top, BRANCO, 0.1), mix(bottom, BRANCO, 0.1)
        width, height = self.button_width, self.button_height
        if self.active or self.focus_displayof() is self:
            rounded_rect(self, 0, 0, width + 4, height + 4, 8, "#8fa3cc")
        else:
            rounded_rect(self, 3, 5, width + 1, height + 5, 6, mix(background, "#0b2a64", 0.14))
        rounded_rect(self, 2, 2, width + 2, height + 2, 6, top, bottom)
        text_width = self.font.measure(self.text)
        start = 2 + (width - text_width - self.icon_space) / 2
        middle = 2 + height / 2
        if self.icon:
            draw_icon(self, self.icon, start + 6, middle, 12, text_color)
        self.create_text(start + self.icon_space, middle, text=self.text, anchor="w", fill=text_color, font=self.font)


class MenuButton(Canvas):
    """Botão do menu principal: quadro com ícone e legenda embaixo."""

    def __init__(self, parent, text, icon, command, kind="claro"):
        font = tkfont.Font(family=FONTE, size=-11, weight="bold")
        width = max(96, max(font.measure(part) for part in text.split("\n")) + 14)
        super().__init__(
            parent, width=width, height=82, bg=parent.cget("bg"),
            highlightthickness=0, borderwidth=0, takefocus=1, cursor="hand2",
        )
        self.text, self.icon, self.command, self.kind, self.font = text, icon, command, kind, font
        self.tile_width, self.enabled, self.hover = width, True, False
        self.bind("<Button-1>", self.invoke)
        self.bind("<Return>", self.invoke)
        self.bind("<space>", self.invoke)
        self.bind("<Enter>", lambda _e: self._set_hover(True))
        self.bind("<Leave>", lambda _e: self._set_hover(False))
        self.bind("<FocusIn>", lambda _e: self.draw())
        self.bind("<FocusOut>", lambda _e: self.draw())
        self.draw()

    def invoke(self, _event=None):
        if self.enabled:
            self.command()
        return "break"

    def _set_hover(self, value):
        self.hover = value
        self.draw()

    def set_enabled(self, enabled):
        self.enabled = enabled
        self.configure(cursor="hand2" if enabled else "arrow")
        self.draw()

    def draw(self):
        self.delete("all")
        top, bottom, border = "#f0f5ff", "#d9e5fa", "#b7c9ec"
        if self.kind == "azul":
            top, bottom, border = "#4a95e8", "#2b7edb", "#205da4"
        if self.hover and self.enabled:
            top, bottom = mix(top, BRANCO, 0.2), mix(bottom, BRANCO, 0.2)
        if self.focus_displayof() is self:
            border = AZUL
        left = (self.tile_width - 66) // 2
        rounded_rect(self, left, 4, left + 66, 53, 8, "#c3d0ea")
        rounded_rect(self, left, 2, left + 66, 48, 8, top, bottom, outline=border)
        color = AZUL if self.enabled else "#8b9abb"
        draw_icon(self, self.icon, left + 33, 25, 24, color)
        self.create_text(
            self.tile_width / 2, 57, text=self.text, anchor="n", justify="center",
            fill=color, font=self.font,
        )


class SelectableLabel(Entry):
    """Rótulo somente leitura que permite arrastar o mouse e copiar o texto."""

    def __init__(self, parent, text="", textvariable=None, **kwargs):
        kwargs = dict(kwargs)
        kwargs.pop("anchor", None)
        kwargs.pop("padx", None)
        kwargs.pop("pady", None)
        kwargs.pop("wraplength", None)
        kwargs.pop("borderwidth", None)
        kwargs.pop("highlightthickness", None)
        kwargs.pop("relief", None)
        kwargs.pop("cursor", None)
        bg = kwargs.pop("bg", BRANCO)
        fg = kwargs.pop("fg", AZUL)
        font = kwargs.pop("font", (FONTE, -12))
        initial = str(textvariable.get()) if textvariable is not None else str(text)
        width = max(1, len(initial))
        super().__init__(
            parent,
            textvariable=textvariable,
            bg=bg,
            fg=fg,
            font=font,
            relief="flat",
            borderwidth=0,
            highlightthickness=0,
            cursor="xterm",
            readonlybackground=bg,
            width=width,
            justify=kwargs.pop("justify", "left"),
            **kwargs,
        )
        if textvariable is None:
            self.insert(0, initial)
        self.configure(state="readonly")
        self.bind("<Control-a>", self._select_all)
        self.bind("<Double-1>", self._double_click_word)
        self.bind("<Button-3>", self._show_context_menu)

    def _select_all(self, _event):
        self.selection_range(0, END)
        return "break"

    def _double_click_word(self, event):
        self.selection_range(0, END)
        index = self.index("@%d,%d" % (event.x, event.y))
        if len(self.get()) <= 1:
            return "break"
        start = index
        end = index
        value = self.get()
        while start > 0 and not value[start - 1].isspace():
            start -= 1
        while end < len(value) and not value[end].isspace():
            end += 1
        self.selection_range(start, end)
        return "break"

    def _show_context_menu(self, event):
        self.focus_set()
        menu = Menu(self, tearoff=0)
        menu.add_command(label="Copiar", command=lambda: self.event_generate("<<Copy>>"), state="normal")
        menu.add_separator()
        menu.add_command(label="Selecionar tudo", command=lambda: self.selection_range(0, END))
        menu.tk_popup(event.x_root, event.y_root)


class Pill(Canvas):
    """Etiqueta arredondada (contador e data)."""

    def __init__(self, parent, text="", italic=False, bold=True):
        self.font = tkfont.Font(
            family=FONTE, size=-12, weight="bold" if bold else "normal", slant="italic" if italic else "roman"
        )
        super().__init__(parent, height=28, bg=parent.cget("bg"), highlightthickness=0, borderwidth=0)
        self.set_text(text)

    def set_text(self, text):
        self.delete("all")
        width = self.font.measure(text) + 24
        self.configure(width=width)
        rounded_rect(self, 0, 1, width, 27, 13, mix(self.cget("bg"), AZUL, 0.07))
        self.create_text(width / 2, 14, text=text, fill=AZUL, font=self.font)


class Field(Canvas):
    """Campo de texto com borda arredondada, lupa e texto de exemplo opcionais."""

    def __init__(
        self, parent, variable=None, width=260, height=34, radius=6, placeholder="",
        icon=False, justify="left", size=13, italic=False,
    ):
        super().__init__(
            parent, width=width, height=height, bg=parent.cget("bg"),
            highlightthickness=0, borderwidth=0,
        )
        self.radius, self.field_height, self.icon, self.variable = radius, height, icon, variable
        font = (FONTE, -size, "italic") if italic else (FONTE, -size)
        self.entry = Entry(
            self, textvariable=variable, relief="flat", borderwidth=0, highlightthickness=0,
            bg=BRANCO, fg=AZUL, insertbackground=AZUL, font=font, justify=justify,
        )
        self.entry.bind("<Control-a>", lambda _event: (self.entry.select_range(0, END), "break")[1])
        self.entry.bind("<Button-3>", lambda event: self._show_entry_context_menu(event))
        self.hint = None
        if placeholder:
            self.hint = SelectableLabel(
                self.entry, text=placeholder, bg=BRANCO, fg=CINZA, font=font,
                borderwidth=0, padx=0, pady=0, anchor="w", cursor="xterm",
            )
            self.hint.bind("<Button-1>", lambda _e: self.entry.focus_set())
            self.entry.bind("<KeyRelease>", self._update_hint, add="+")
            if variable is not None:
                trace = variable.trace_add("write", self._update_hint)
                self.bind("<Destroy>", lambda _e: variable.trace_remove("write", trace), add="+")
            self._update_hint()
        self.entry.bind("<FocusIn>", lambda _e: self.draw(), add="+")
        self.entry.bind("<FocusOut>", lambda _e: self.draw(), add="+")
        self.bind("<Configure>", lambda _e: self.draw())

    def _update_hint(self, *_args):
        if not self.hint or not self.hint.winfo_exists():
            return
        if (self.variable.get() if self.variable is not None else self.entry.get()):
            self.hint.place_forget()
        else:
            self.hint.place(x=3, rely=0.5, anchor="w", relwidth=1)

    def draw(self):
        self.delete("all")
        width = self.winfo_width() if self.winfo_width() > 1 else int(self.cget("width"))
        height = self.field_height
        focused = self.focus_displayof() is self.entry
        if focused:
            rounded_rect(self, 0, 0, width, height, self.radius + 2, "#bcd7f5")
        rounded_rect(self, 2, 2, width - 2, height - 2, self.radius, BRANCO, outline="#2b7edb" if focused else BORDA)
        left = 12
        if self.icon:
            draw_icon(self, "lupa", 20, height / 2, 15)
            left = 34
        self.create_window(
            left, height / 2, window=self.entry, anchor="w",
            width=max(width - left - 12, 10), height=height - 10,
        )

    def get(self):
        return self.entry.get()

    def set(self, value):
        self.entry.delete(0, END)
        self.entry.insert(0, value)
        self._update_hint()

    def _show_entry_context_menu(self, event):
        self.entry.focus_set()
        menu = Menu(self.entry, tearoff=0)
        menu.add_command(
            label="Recortar",
            command=lambda: self.entry.event_generate("<<Cut>>"),
            state="normal" if self.entry.selection_present() else "disabled",
        )
        menu.add_command(
            label="Copiar",
            command=lambda: self.entry.event_generate("<<Copy>>"),
            state="normal" if self.entry.selection_present() else "disabled",
        )
        menu.add_command(label="Colar", command=lambda: self.entry.event_generate("<<Paste>>"))
        menu.add_separator()
        menu.add_command(label="Selecionar tudo", command=lambda: self.entry.select_range(0, END))
        menu.tk_popup(event.x_root, event.y_root)


class Gradient(Canvas):
    """Fundo azul em degradê, como o da área principal."""

    def __init__(self, parent, **options):
        super().__init__(parent, bg=AZUL, highlightthickness=0, borderwidth=0, **options)
        self.painter = None
        self.bind("<Configure>", lambda _e: self.redraw())

    def redraw(self):
        self.delete("all")
        width, height = self.winfo_width(), self.winfo_height()
        # O degradê acompanha a área principal inteira, mesmo quando o canvas ocupa só a parte de baixo.
        offset = self.winfo_y()
        total = max(offset + height, 1)
        for row in range(height):
            self.create_line(0, row, width, row, fill=mix(AZUL_ESCURO, "#0b2a64", (offset + row) / total))
        if self.painter:
            self.painter(self, width, height)


def paint_stripe(canvas, x1, y1, x2, height):
    for x in range(int(x1), int(x2), 3):
        ratio = min((x - x1) / max((x2 - x1) * 0.75, 1), 1)
        canvas.create_rectangle(x, y1, min(x + 3, x2), y1 + height, fill=mix(VERMELHO, AZUL, ratio), outline="")


def stripe(parent, height=5):
    """Faixa vermelho → azul."""
    canvas = Canvas(parent, height=height, bg=AZUL, highlightthickness=0, borderwidth=0)

    def draw(_event=None):
        canvas.delete("all")
        paint_stripe(canvas, 0, 0, canvas.winfo_width(), height)

    canvas.bind("<Configure>", draw)
    return canvas


def separator(parent, color=AZUL, height=2):
    return Frame(parent, bg=color, height=height)
