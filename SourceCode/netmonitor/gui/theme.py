"""Colours, fonts, icons and table styling shared by every view.

The values come from DESIGN.md and its light and dark palettes. CustomTkinter accepts paired colors.
Tk and matplotlib resolve the same pairs for the current appearance.
"""
import functools
from pathlib import Path
import time
import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk

import customtkinter as ctk
import matplotlib
from matplotlib import font_manager
from PIL import Image, ImageDraw

RESOURCES = Path(__file__).resolve().parent.parent / "resources"
THEME_FILE = RESOURCES / "theme.json"   # under resources/, so the release build bundles it

CANVAS, SURFACE, SUBTLE = ("#F1F2EE", "#0F1113"), ("#FFFFFF", "#181B1E"), ("#F6F7F3", "#22262A")
INK, INK_HOVER = ("#16191B", "#ECEDE8"), ("#2D3337", "#D6D9D1")
BORDER, BORDER_STRONG, BORDER_CONTROL = ("#E3E5DF", "#2C3136"), ("#CBD0C7", "#3B4147"), ("#828881", "#7A828A")
TEXT, TEXT_2, MUTED = ("#16191B", "#ECEDE8"), ("#555B62", "#B3B8BE"), ("#676D75", "#9198A0")
ON_INK, LIME_ON_INK = ("#FFFFFF", "#16191B"), ("#C8F05A", "#44600F")
LIME, ON_LIME, LIME_SOFT = "#C8F05A", "#16191B", ("#EEF9CF", "#2A3314")
GREEN, AMBER, RED, BLUE = ("#1A7A46", "#5FCF8E"), ("#9B5E0A", "#F0B455"), ("#BB3636", "#F28585"), ("#2B5FCC", "#86AAF7")
GREEN_SOFT, AMBER_SOFT = ("#E1F3E8", "#11301F"), ("#FCEFD8", "#372914")
RED_SOFT, BLUE_SOFT = ("#FBE4E2", "#3A1A1A"), ("#E3EBFA", "#172440")
# Chart paper: live instruments (heart monitor, bandwidth, diagnosis) stay dark in both modes.
PAPER, PAPER_GRID, PAPER_TEXT, PAPER_MUTED = "#16191B", "#2A3034", "#FFFFFF", "#A3A9AE"
PAPER_WARN, PAPER_BAD, PAPER_SERIES_2 = "#F0B455", "#F28585", "#86AAF7"   # readable on PAPER

TAG_COLORS = {"good": GREEN, "warn": AMBER, "bad": RED}   # row and status text colours
STATUS_TAGS = {"online": "good", "degraded": "warn", "no-icmp": "warn", "offline": "bad"}
PAD = 16

# --- Buttons: the theme makes every button secondary; one per screen gets PRIMARY ------------------
PRIMARY = dict(fg_color=INK, hover_color=INK_HOVER, text_color=ON_INK, border_width=0)
DANGER = dict(fg_color=SURFACE, hover_color=RED_SOFT, text_color=RED, border_color=RED, border_width=1)
GHOST = dict(fg_color="transparent", hover_color=SUBTLE, text_color=TEXT, border_width=0)


def color(token):
    """Resolve a paired token for native Tk widgets and matplotlib."""
    return token[ctk.get_appearance_mode() == "Dark"] if isinstance(token, tuple) else token


# --- Motion (DESIGN.md): colour and opacity only. Tk repaints a moving frame in pieces, so nothing slides. ---
EASE = (0.25, 0.1, 0.25, 1)          # CSS "ease": colour changes such as hover
EASE_OUT = (0.23, 1, 0.32, 1)        # strong ease-out: pop-ups appearing
HOVER_MS, FADE_MS = 120, 160
FRAME_MS = 15                        # about 60 frames a second; Windows timers tick every 15.6 ms


def ease(curve, x):
    """The CSS cubic-bezier(curve) at time x (0 to 1): how far along the change is."""
    x1, y1, x2, y2 = curve
    def at(t, a, b):
        return 3 * a * t * (1 - t) ** 2 + 3 * b * t * t * (1 - t) + t ** 3
    low, high = 0.0, 1.0
    for _ in range(25):                  # x grows with t, so halving the interval finds t
        t = (low + high) / 2
        low, high = (t, high) if at(t, x1, x2) < x else (low, t)
    return at((low + high) / 2, y1, y2)


def animate(widget, ms, curve, step, done=None):
    """Call step(eased progress from 0 to 1) every frame for ms milliseconds, then done(). ms=0 jumps to the end.

    Driven by the clock, not a frame count, so a slow frame skips ahead instead of stretching the motion.
    Returns a function that stops it early; done is then not called.
    """
    root, start, job = widget._root(), time.perf_counter(), None

    def frame():
        nonlocal job
        job = None
        if not widget.winfo_exists():
            return
        progress = min(1.0, (time.perf_counter() - start) * 1000 / ms) if ms else 1.0
        step(ease(curve, progress))
        if progress < 1:
            job = root.after(FRAME_MS, frame)
        elif done:
            done()

    def stop():
        if job:
            root.after_cancel(job)

    frame()
    return stop


def fade_in(window):
    """Call right after creating a pop-up: it stays invisible while Windows paints it, then fades in.

    Without this, the empty window shows first, so it flashes white and fills in piece by piece.
    Painting is done when no part of the window has repainted for two frames.
    """
    root, job, started = window._root(), None, False
    window.attributes("-alpha", 0.0)

    def start():
        nonlocal started
        if not started and window.winfo_exists():
            started = True
            animate(window, FADE_MS, EASE_OUT, lambda p: window.attributes("-alpha", p))

    def painted(_event):
        nonlocal job
        if not started:
            if job:
                root.after_cancel(job)
            job = root.after(2 * FRAME_MS, start)

    window.bind("<Expose>", painted, add="+")   # a toplevel's binding also sees its children's events
    root.after(300, start)                       # never leave a modal window invisible


def centre(window):
    """Centre a pop-up, title bar included, on the window it belongs to. Call it before deiconify().

    The frame's size is only known once Windows shows it, so it is centred again then, while fade_in
    still keeps it invisible.
    """
    def place(event=None):
        if event is not None and event.widget is not window:
            return
        parent = window.master
        border, title = window.winfo_rootx() - window.winfo_x(), window.winfo_rooty() - window.winfo_y()
        width, height = window.winfo_reqwidth() + 2 * border, window.winfo_reqheight() + title + border
        window.geometry(f"+{parent.winfo_rootx() + (parent.winfo_width() - width) // 2}"
                        f"+{parent.winfo_rooty() + (parent.winfo_height() - height) // 2}")
    window.update_idletasks()
    place()
    window.bind("<Map>", place, add="+")


def appearance_callback(widget, callback):
    """Refresh native drawing when the theme changes and unsubscribe on destroy."""
    def unsubscribe(event):
        if event.widget is widget:
            ctk.AppearanceModeTracker.remove(callback)

    ctk.AppearanceModeTracker.add(callback, widget)
    tk.Misc.bind(widget, "<Destroy>", unsubscribe, add="+")


class ActionButton(ctk.CTkButton):
    """A button that participates in Tk's keyboard focus and activation, and eases its hover colour."""

    _stop_hover = staticmethod(lambda: None)

    def __init__(self, parent, **kwargs):
        super().__init__(parent, **kwargs)
        # The CustomTkinter button is a Tk frame with its mouse targets inside it.
        tk.Frame.configure(self, takefocus=lambda _: int(self.winfo_viewable() and self.cget("state") != "disabled"))
        tk.Frame.bind(self, "<Return>", self._activate)
        tk.Frame.bind(self, "<space>", self._activate)
        tk.Frame.bind(self, "<FocusIn>", self._focus_in)
        tk.Frame.bind(self, "<FocusOut>", self._focus_out)

    def _activate(self, event):
        self.invoke()
        return "break"

    def _on_enter(self, event=None):
        self._ease_colour(super()._on_enter, event)

    def _on_leave(self, event=None):
        self._ease_colour(super()._on_leave, event)   # also the dip CustomTkinter shows on a click

    def _ease_colour(self, apply, event):
        """Let CustomTkinter pick the new colour, then move to it over HOVER_MS instead of snapping."""
        self._stop_hover()
        before = self._canvas.itemcget("inner_parts", "fill")
        apply(event)
        after = self._canvas.itemcget("inner_parts", "fill")
        if not before or not after or before == after:
            return
        start, end = self.winfo_rgb(before), self.winfo_rgb(after)

        def paint(p):
            colour = "#" + "".join(f"{round(a + (b - a) * p) >> 8:02x}" for a, b in zip(start, end))
            self._canvas.itemconfig("inner_parts", outline=colour, fill=colour)
            for label in (self._text_label, self._image_label):
                if label is not None:
                    label.configure(bg=colour)
        self._stop_hover = animate(self, HOVER_MS, EASE, paint)

    def _draw(self, no_color_updates=False):
        if not no_color_updates:          # configure() repaints the colours itself: a running ease must not undo it
            self._stop_hover()
        super()._draw(no_color_updates)

    def _focus_in(self, event):
        self._resting_border = self.cget("border_width"), self.cget("border_color")
        self.configure(border_width=2, border_color=ON_INK if self.cget("fg_color") == INK else INK)
        parent = self.master
        while parent and not isinstance(parent, ctk.CTkScrollableFrame):
            parent = parent.master
        if parent:
            canvas = parent._parent_canvas
            top = self.winfo_rooty() - canvas.winfo_rooty()
            bottom = top + self.winfo_height() - canvas.winfo_height()
            delta = top if top < 0 else max(0, bottom)
            region = canvas.bbox("all")
            if delta and region:
                canvas.yview_moveto(canvas.yview()[0] + delta / max(1, region[3] - region[1]))

    def _focus_out(self, event):
        if hasattr(self, "_resting_border"):
            width, color = self._resting_border
            self.configure(border_width=width, border_color=color)
            del self._resting_border


def _keyboard_control(widget, keys):
    """A single tab stop and a focus outline for a composite control."""
    tk.Frame.configure(widget, takefocus=lambda _: int(widget.winfo_viewable() and widget.cget("state") != "disabled"))
    for key, action in keys.items():
        def activate(event, action=action):
            if widget.cget("state") != "disabled":
                action()
            return "break"
        tk.Frame.bind(widget, key, activate)
    tk.Frame.bind(widget, "<FocusIn>", lambda _: tk.Frame.configure(
        widget, highlightthickness=2, highlightcolor=color(INK), highlightbackground=color(INK)))
    tk.Frame.bind(widget, "<FocusOut>", lambda _: tk.Frame.configure(widget, highlightthickness=0))


def _keyboard_segments(widget):
    def change(step):
        values = widget.cget("values")
        if values:
            current = widget.get()
            index = values.index(current) if current in values else -1
            widget.set(values[(index + step) % len(values)], from_button_callback=True)
    _keyboard_control(widget, {"<Left>": lambda: change(-1), "<Right>": lambda: change(1)})


class SegmentedButton(ctk.CTkSegmentedButton):
    def __init__(self, parent, **kwargs):
        super().__init__(parent, **kwargs)
        _keyboard_segments(self)


class Switch(ctk.CTkSwitch):
    def __init__(self, parent, **kwargs):
        super().__init__(parent, **kwargs)
        _keyboard_control(self, {"<space>": self.toggle, "<Return>": self.toggle})


class ComboBox(ctk.CTkComboBox):
    def __init__(self, parent, **kwargs):
        super().__init__(parent, **kwargs)
        self.bind("<Alt-Down>", self._show_choices)

    def _show_choices(self, event):
        if self.cget("state") != "disabled":
            self._open_dropdown_menu()
        return "break"


class WrappedLabel(ctk.CTkLabel):
    """A label whose text wraps to the space its layout actually provides."""

    def __init__(self, parent, **kwargs):
        super().__init__(parent, anchor="w", justify="left", wraplength=300, **kwargs)
        tk.Misc.bind(self, "<Configure>", self._wrap, add="+")

    def _wrap(self, event):
        width = max(40, int(event.width / ctk.ScalingTracker.get_widget_scaling(self)) - 4)
        if self.cget("wraplength") != width:
            self.configure(wraplength=width)


class ErrorBanner(ctk.CTkFrame):
    """A problem the user must notice: red, with an icon and readable text, right below the control that failed.

    pack: where show() packs it, e.g. after=the action bar. It stays until hide(), the × or the next action.
    """

    def __init__(self, parent, **pack):
        super().__init__(parent, fg_color=RED_SOFT, corner_radius=12, border_width=1, border_color=RED)
        self._pack = pack
        ctk.CTkLabel(self, text="", image=icon("alert", RED, 18), width=22).pack(side="left", anchor="n",
                                                                               padx=(12, 8), pady=11)
        ActionButton(self, text="", image=icon("x", RED, 14), width=28, height=28, corner_radius=14,
                     command=self.hide, **dict(GHOST, hover_color=RED_SOFT)).pack(side="right", anchor="n",
                                                                                padx=6, pady=6)
        self.message = WrappedLabel(self, text="", text_color=RED, font=BODY_FONT)
        self.message.pack(side="left", fill="x", expand=True, pady=10)

    def show(self, message):
        self.message.configure(text=str(message))
        if not self.winfo_manager():
            self.pack(**self._pack)

    def hide(self):
        self.pack_forget()


def page_heading(parent, title, subtitle):
    """Lay out a page title and subtitle with its primary actions at the right."""
    header = ctk.CTkFrame(parent, fg_color="transparent")
    header.pack(fill="x", padx=PAD, pady=(12, 12))
    actions = ctk.CTkFrame(header, width=1, height=1, fg_color="transparent")
    actions.pack(side="right", anchor="n", padx=(8, 0))
    ctk.CTkLabel(header, text=title, font=TITLE_FONT, anchor="w").pack(fill="x")
    caption = WrappedLabel(header, text=subtitle, text_color=MUTED)
    caption.pack(fill="x")
    return actions, caption


def tooltip(widget, title):
    """Label an icon when it receives pointer hover or keyboard focus."""
    job = tip = None

    def hide(event=None):
        nonlocal job, tip
        if job:
            widget.after_cancel(job)
            job = None
        if tip:
            tip.destroy()
            tip = None

    def show():
        nonlocal job, tip
        job = None
        tip = tk.Toplevel(widget)
        tip.wm_overrideredirect(True)
        tip.wm_geometry(f"+{widget.winfo_rootx()}+{widget.winfo_rooty() + widget.winfo_height() + 4}")
        tk.Label(tip, text=title, font=CAPTION_FONT, background=color(INK), foreground=color(ON_INK),
                 padx=8, pady=4).pack()

    def schedule(event=None):
        nonlocal job
        hide()
        job = widget.after(450, show)

    widget.bind("<Enter>", schedule, add="+")
    widget.bind("<Leave>", hide, add="+")
    tk.Misc.bind(widget, "<FocusIn>", schedule, add="+")
    tk.Misc.bind(widget, "<FocusOut>", hide, add="+")
    tk.Misc.bind(widget, "<Destroy>", hide, add="+")


def locked_button(parent, text, command, **kwargs):
    """A clickable admin action for guests, distinct from a disabled control."""
    return ActionButton(parent, text=text, command=command, image=icon("lock", MUTED), compound="left",
                        height=40, corner_radius=20, fg_color=SUBTLE, hover_color=BORDER,
                        border_color=BORDER, text_color=MUTED, font=BODY_FONT, **kwargs)


def icon_badge(parent, name, size, background, foreground, icon_size):
    """Center an icon in a fixed-size circle."""
    badge = ctk.CTkFrame(parent, width=size, height=size, corner_radius=size // 2, fg_color=background)
    ctk.CTkLabel(badge, text="", image=icon(name, foreground, icon_size)).place(relx=0.5, rely=0.5, anchor="center")
    return badge


def device_icon(device):
    """Choose a bundled icon from the device role or its advertised name."""
    if device.is_gateway:
        return "router"
    if device.is_self:
        return "laptop"
    name = (device.alias or device.hostname).lower()
    for icon_name, words in (
        ("printer", ("printer", "laserjet", "deskjet")),
        ("phone", ("phone", "galaxy", "pixel")),
        ("tablet", ("ipad", "tablet")),
        ("tv", ("tv", "television")),
        ("server", ("nas", "server")),
        ("laptop", ("laptop", "notebook", "macbook")),
    ):
        if any(word in name for word in words):
            return icon_name
    return "devices"

# --- Fonts: setup() swaps in Segoe UI / Consolas if the bundled or system fonts are missing ---------
SANS, SANS_MEDIUM, SANS_SEMIBOLD, MONO = "Plus Jakarta Sans", "Plus Jakarta Sans Medium", "Plus Jakarta Sans SemiBold", "Cascadia Mono"
TITLE_FONT = (SANS_SEMIBOLD, 24)      # page titles
CARD_FONT = (SANS_SEMIBOLD, 15)       # card and section titles
STAT_FONT = (SANS_SEMIBOLD, 24)       # big numbers in tiles
BODY_FONT = (SANS_MEDIUM, 13)         # emphasised body text
CAPTION_FONT = (SANS_MEDIUM, 12)      # group labels, metadata
MONO_FONT = (MONO, 12)                # IPs, MACs, times, ping output


def load():
    """Register bundled fonts and follow the Windows app appearance preference."""
    for path in sorted((RESOURCES / "fonts").glob("*.ttf")):
        ctk.FontManager.load_font(str(path))       # Windows: private to this process
        font_manager.fontManager.addfont(str(path))   # so matplotlib can use it too
    ctk.set_appearance_mode("system")
    ctk.set_default_color_theme(str(THEME_FILE))


def setup(root):
    """Once the window exists: fall back to Windows fonts where needed, then style tables and charts."""
    global SANS, SANS_MEDIUM, SANS_SEMIBOLD, MONO, TITLE_FONT, CARD_FONT, STAT_FONT, BODY_FONT, CAPTION_FONT, MONO_FONT
    have = lambda family: tkfont.Font(root=root, family=family, size=12).actual("family") == family
    if not have(SANS):                              # the font files were deleted or could not load
        SANS = SANS_MEDIUM = SANS_SEMIBOLD = "Segoe UI"
    if not have(MONO):
        MONO = "Consolas"
    ctk.ThemeManager.theme["CTkFont"]["family"] = SANS   # load_theme already picked this platform's entry
    TITLE_FONT, CARD_FONT, STAT_FONT = (SANS_SEMIBOLD, 24), (SANS_SEMIBOLD, 15), (SANS_SEMIBOLD, 24)
    BODY_FONT, CAPTION_FONT, MONO_FONT = (SANS_MEDIUM, 13), (SANS_MEDIUM, 12), (MONO, 12)
    matplotlib.rcParams["font.family"] = [SANS, "DejaVu Sans"]
    style_tables(root)
    appearance_callback(root, lambda _: style_tables(root))


def style_tables(root):
    """ttk.Treeview is not a CustomTkinter widget, so it is styled here to match the cards it sits in."""
    style = ttk.Style(root)
    style.theme_use("clam")
    surface, subtle = color(SURFACE), color(SUBTLE)
    style.configure("Treeview", background=surface, fieldbackground=surface, foreground=color(TEXT), rowheight=34,
                    borderwidth=0, font=(SANS, 10), bordercolor=surface, lightcolor=surface, darkcolor=surface)
    style.configure("Treeview.Heading", background=subtle, foreground=color(MUTED), relief="flat",
                    font=(SANS_MEDIUM, 9), padding=(6, 6), bordercolor=subtle, lightcolor=subtle, darkcolor=subtle)
    style.map("Treeview", background=[("selected", color(LIME_SOFT))], foreground=[("selected", color(TEXT))])
    style.map("Treeview.Heading", background=[("active", color(BORDER))])


@functools.lru_cache(maxsize=None)
def icon(name, color=TEXT, size=18):
    """A Lucide icon from resources/icons in any colour. The PNGs hold only the shape (alpha), drawn at 3x."""
    return _tinted(Image.open(RESOURCES / "icons" / f"{name}.png").getchannel("A"), color, size)


def _tinted(shape, color, size):
    def tinted(value):
        image = Image.new("RGBA", shape.size, value)
        image.putalpha(shape)
        return image
    light, dark = color if isinstance(color, tuple) else (color, color)
    light_image = tinted(light)
    return ctk.CTkImage(light_image=light_image, dark_image=tinted(dark) if light != dark else light_image,
                        size=(size, size))


# --- Loading: anything the user waits for shows a turning spinner, on the button pressed or the status line ---
SPIN_STEPS, SPIN_MS = 16, 60          # one turn a second


@functools.lru_cache(maxsize=None)
def spinner(step, color=TEXT, size=16):
    """One frame of the loading spinner: a three-quarter ring turned step / SPIN_STEPS of a circle."""
    ring = Image.new("L", (60, 60), 0)                 # 3x, like the icons
    ImageDraw.Draw(ring).arc((5, 5, 55, 55), 0, 270, fill=255, width=5)
    return _tinted(ring.rotate(-360 * step / SPIN_STEPS, resample=Image.Resampling.BICUBIC), color, size)


def loading(widget, text=None):
    """Show that work is running on a button or label: a turning spinner, and text such as "Scanning…".

    A button keeps its colours, so it stays readable, but cannot be pressed again. Calling this again only
    changes the text, for progress. loaded(widget) ends it.
    """
    if not hasattr(widget, "_before_loading"):
        widget._before_loading = {"image": widget.cget("image"), "compound": widget.cget("compound")}
        if isinstance(widget, ctk.CTkButton):
            widget._before_loading.update(text=widget.cget("text"), state=widget.cget("state"),
                                          text_color_disabled=widget.cget("text_color_disabled"))
            widget.configure(state="disabled", text_color_disabled=widget.cget("text_color"))
        widget.configure(compound="left")
        _spin(widget, 0)
    if text is not None:
        widget.configure(text=text)


def loaded(widget):
    """End loading(widget): the spinner goes and a button gets its label back. Safe when nothing is loading."""
    before = widget.__dict__.pop("_before_loading", None)
    if before is not None:
        widget._root().after_cancel(widget._spin_job)
        widget.configure(**before)
        if before["image"] is None and isinstance(widget, ctk.CTkLabel):
            widget._label.configure(image="")   # CTkLabel ignores image=None and would keep the last spinner frame


def _spin(widget, step):
    if hasattr(widget, "_before_loading") and widget.winfo_exists():
        def hex_color(name):              # Tk knows names such as "gray10" that PIL does not
            return "#" + "".join(f"{value >> 8:02x}" for value in widget.winfo_rgb(name))
        color = widget.cget("text_color")
        color = tuple(map(hex_color, color)) if isinstance(color, (list, tuple)) else hex_color(color)
        widget.configure(image=spinner(step, color))
        widget._spin_job = widget._root().after(SPIN_MS, _spin, widget, (step + 1) % SPIN_STEPS)
