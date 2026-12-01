"""Traceroute as a picture: this PC, then each router on the path as an icon, joined by arrows."""
import tkinter as tk

import customtkinter as ctk

from netmonitor import config
from netmonitor.core import tracer
from netmonitor.gui import theme

# segment (core.tracer.segment) -> (icon, plain name for people who do not know what a hop is)
SEGMENTS = {"your router": ("router", "Your router"), "ISP access network": ("server", "Your ISP"),
            "internet": ("globe", "Internet"), "unknown": (None, "No reply")}


def route_positions(count, width, spacing, row_height, margin):
    """Centres for count nodes in rows that snake (left to right, then right to left), so every arrow stays short."""
    per_row = max(2, int((width - 2 * margin) // spacing) + 1)
    gap = (width - 2 * margin) / (per_row - 1)
    positions = []
    for index in range(count):
        row, column = divmod(index, per_row)
        if row % 2:
            column = per_row - 1 - column
        positions.append((margin + column * gap, margin + row * row_height))
    return positions


def latency_color(ms):
    """Green, amber or red, with the thresholds the diagnosis uses for the router and the internet."""
    if ms is None:
        return theme.MUTED
    return theme.GREEN if ms <= config.GATEWAY_SLOW_MS else theme.AMBER if ms <= config.INTERNET_SLOW_MS else theme.RED


class RouteCanvas(tk.Canvas):
    def __init__(self, parent):
        super().__init__(parent, highlightthickness=0, background=theme.color(theme.SURFACE), height=1)
        self.hops, self.reached = [], False
        self.bind("<Configure>", lambda _: self._draw())
        theme.appearance_callback(self, lambda _: self._draw())

    def show(self, hops, reached=False):
        """hops so far; reached: the trace ended at its target, so the last hop is drawn as the destination."""
        self.hops, self.reached = list(hops), reached
        self._draw()

    def _draw(self):
        self.delete("all")
        self.configure(background=theme.color(theme.SURFACE))
        width = self.winfo_width()
        if width <= 1:
            return
        scale = ctk.ScalingTracker.get_widget_scaling(self.master)
        radius = 22 * scale
        nodes = [("laptop", "This PC", "", None, None, False)] + [self._describe(hop, index == len(self.hops) - 1)
                                                                for index, hop in enumerate(self.hops)]
        points = route_positions(len(nodes), width, 150 * scale, 128 * scale, 64 * scale)
        for (x1, y1), (x2, y2), (_, _, _, ms, _, _) in zip(points, points[1:], nodes[1:]):
            length = max(1.0, ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5)
            dx, dy = (x2 - x1) / length * (radius + 4), (y2 - y1) / length * (radius + 4)
            self.create_line(x1 + dx, y1 + dy, x2 - dx, y2 - dy, fill=theme.color(latency_color(ms)),
                             width=max(2, round(2 * scale)), arrow=tk.LAST, arrowshape=(10, 12, 4),
                             dash=() if ms is not None else (4, 4))
        surface, text, muted = theme.color(theme.SURFACE), theme.color(theme.TEXT), theme.color(theme.MUTED)
        for (x, y), (icon, title, address, ms, detail, destination) in zip(points, nodes):
            self.create_oval(x - radius, y - radius, x + radius, y + radius,
                             fill=theme.color(theme.INK if destination else theme.SUBTLE if icon else theme.SURFACE),
                             outline=theme.color(theme.BORDER_STRONG if icon else theme.BORDER_CONTROL),
                             width=max(1, round(1.5 * scale)), dash=() if icon else (3, 3))
            if icon:
                glyph = theme.icon(icon, theme.LIME_ON_INK if destination else theme.TEXT, 20)
                self.create_image(x, y, image=glyph.create_scaled_photo_image(scale, ctk.get_appearance_mode().lower()))
            else:
                self.create_text(x, y, text="?", fill=muted, font=(theme.SANS_SEMIBOLD, 12))
            top = y + radius + 6 * scale
            labels = [self.create_text(x, top, text=title, fill=text, font=(theme.SANS_SEMIBOLD, 10), anchor="n"),
                      self.create_text(x, top + 18 * scale, text=address, fill=muted, font=(theme.MONO, 8), anchor="n")]
            if detail:
                labels.append(self.create_text(x, top + 34 * scale, text=detail, fill=theme.color(latency_color(ms)),
                                               font=(theme.SANS_MEDIUM, 9), anchor="n"))
            # A backing under the text, so the arrow down to the next row does not run through it.
            x0, y0, x1, y1 = self.bbox(*labels)
            self.tag_lower(self.create_rectangle(x0 - 3, y0 - 1, x1 + 3, y1 + 1, fill=surface, outline=""), labels[0])
        bottom = points[-1][1] + radius + 64 * scale
        self.configure(scrollregion=(0, 0, width, bottom))

    def _describe(self, hop, last):
        """(icon, title, address, average ms, time line, is the destination) for one hop."""
        icon, name = SEGMENTS[tracer.segment(hop)]
        destination = last and self.reached
        if destination:
            icon, name = icon or "globe", "Destination"
        address = hop.address or ""
        if len(address) > 22:                        # IPv6: keep both ends so neighbouring hops do not overlap
            address = f"{address[:10]}…{address[-9:]}"
        if hop.avg_ms is None:
            return icon if hop.address else None, f"{hop.number} · {name}", address, None, "No reply", False
        lost = f" · {hop.loss_pct:g}% lost" if hop.loss_pct else ""
        return icon, f"{hop.number} · {name}", address, hop.avg_ms, f"{hop.avg_ms:g} ms{lost}", destination
