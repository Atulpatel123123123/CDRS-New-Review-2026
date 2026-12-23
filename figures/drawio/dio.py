"""A small writer for draw.io (diagrams.net) files.

Coordinates are given in centimetres with the y axis pointing up (as in the earlier TikZ
sources), node positions are centres. One centimetre is 40 draw.io units.
"""
from __future__ import annotations

import re
from xml.sax.saxutils import escape

CM = 40.0
FONT = "Helvetica"
FS, NS = 10, 9.9          # body and note font sizes (draw.io units; 9.9 units = 7 pt in print)

# All colours are taken from the palettes published at simplifiedsciencepublishing.com
C = {'src': ('#082A54', '#082A54'), 'tgt': ('#AE282C', '#AE282C'), 'shr': ('#1F6F6F', '#1F6F6F'), 'obj': ('#595959', '#FFFFFF'), 'neu': ('#7F7F7F', '#EDEDED')}
TXT = {'src': '#FFFFFF', 'tgt': '#FFFFFF', 'shr': '#FFFFFF', 'obj': '#262626', 'neu': '#262626'}
ITEM = {'src': '#082A54', 'tgt': '#AE282C', 'shr': '#1F6F6F'}
DARK = {'src': '#082A54', 'tgt': '#AE282C', 'shr': '#1F6F6F', 'obj': '#595959', 'neu': '#595959'}
INK = "#262626"             # text
PANEL = "#B8B8B8"           # panel borders
NOTE = "#595959"

_SIDES = {"N": (0.5, 0), "S": (0.5, 1), "E": (1, 0.5), "W": (0, 0.5),
          "NE": (1, 0), "NW": (0, 0), "SE": (1, 1), "SW": (0, 1), "C": (0.5, 0.5)}


def _plain(s: str) -> str:
    return re.sub(r"<[^>]+>", "", s).replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&")


class Diagram:
    def __init__(self, name: str):
        self.name = name
        self.cells: list[str] = []
        self.geo: dict[str, tuple[float, float, float, float]] = {}
        self.n = 1

    # ------------------------------------------------------------------ helpers
    def _id(self) -> str:
        self.n += 1
        return f"n{self.n}"

    @staticmethod
    def size(text: str, fs: float = FS, padw: float = 0.3, padh: float = 0.2):
        lines = text.split("<br>")
        w = max(len(_plain(l)) for l in lines) * fs * 0.0135 + padw
        h = len(lines) * fs * 0.031 + padh
        return w, h

    def _vertex(self, cx, cy, w, h, value, style, cid=None):
        cid = cid or self._id()
        x, y = (cx - w / 2) * CM, (-cy - h / 2) * CM
        self.cells.append(
            f'<mxCell id="{cid}" value="{escape(value, {chr(34): "&quot;"})}" style="{style}" vertex="1" parent="1">'
            f'<mxGeometry x="{x:.1f}" y="{y:.1f}" width="{w * CM:.1f}" height="{h * CM:.1f}" as="geometry"/></mxCell>')
        self.geo[cid] = (cx, cy, w, h)
        return cid

    def anchor(self, cid, side="C"):
        cx, cy, w, h = self.geo[cid]
        fx, fy = _SIDES[side]
        return cx - w / 2 + fx * w, cy + h / 2 - fy * h

    # ------------------------------------------------------------------ shapes
    def box(self, cx, cy, text, kind="neu", w=None, h=None, fs=FS, bold=False, align="center",
            dashed=None, fill=None, stroke=None, sw=1.2, rounded=True, fc=None, extra="", fixed=False):
        ew, eh = self.size(text, fs)
        if fixed:
            ew, eh = 0, 0
        if align == "left" and w is not None:      # fixed text width: wrap inside it
            lines = sum(max(1, -(-len(_plain(l)) * fs * 0.0135 // (w - 0.3))) for l in text.split("<br>"))
            eh = 0 if fixed else lines * fs * 0.031 + 0.2
        else:
            w = max(w or 0, ew)
        h = max(h or 0.55, eh)
        st, fl = C[kind]
        dashed = (kind == "obj") if dashed is None else dashed
        style = (f"rounded={1 if rounded else 0};arcSize=8;whiteSpace=wrap;html=1;fontFamily={FONT};fontSize={fs};"
                 f"strokeColor={stroke or st};fillColor={fill or fl};strokeWidth={sw};align={align};"
                 f"spacingLeft={4 if align == 'left' else 2};spacingRight=2;"
                 f"fontStyle={1 if bold else 0};fontColor={fc or (INK if fill else TXT[kind])};dashed={1 if dashed else 0};{extra}")
        return self._vertex(cx, cy, w, h, text, style)

    def frame(self, x0, y0, x1, y1, color=PANEL, dashed=False, sw=1.0):
        """Rounded rectangle given by two corners (cm)."""
        style = (f"rounded=1;arcSize=6;whiteSpace=wrap;html=1;fillColor=none;strokeColor={color};"
                 f"strokeWidth={sw};dashed={1 if dashed else 0};")
        return self._vertex((x0 + x1) / 2, (y0 + y1) / 2, abs(x1 - x0), abs(y1 - y0), "", style)

    def user(self, cx, cy, kind=None, dashed=False, d=0.32, sw=0.8):
        st, fl = (C["neu"][0], "#FFFFFF") if kind is None else (C[kind][0], "#FFFFFF")
        if kind == "shr":
            fl, sw = ITEM["shr"], 1.1
        style = f"ellipse;perimeter=ellipsePerimeter;html=1;strokeColor={st};fillColor={fl};strokeWidth={sw};dashed={1 if dashed else 0};"
        return self._vertex(cx, cy, d, d, "", style)

    def item(self, cx, cy, kind="src", d=0.28, sw=0.8):
        st = C[kind][0]
        style = f"rounded=0;html=1;strokeColor={st};fillColor={ITEM[kind]};strokeWidth={sw};"
        return self._vertex(cx, cy, d, d, "", style)

    def circle(self, cx, cy, text, kind="shr", d=1.5, fs=FS):
        st, fl = C[kind]
        style = (f"ellipse;perimeter=ellipsePerimeter;whiteSpace=wrap;html=1;fontFamily={FONT};fontSize={fs};fontColor={TXT[kind]};"
                 f"strokeColor={st};fillColor={fl};strokeWidth=1.2;")
        return self._vertex(cx, cy, d, d, text, style)

    def text(self, x, y, text, fs=NS, color=NOTE, bold=False, anchor="C", align=None, bg=False, w=None,
             italic=False, vertical=False):
        ew, eh = self.size(text, fs, padw=0.12, padh=0.06)
        w = w or ew
        h = eh
        if vertical:
            w, h = h, w
        dx = {"W": w / 2, "E": -w / 2}.get(anchor[-1] if anchor[-1] in "WE" else "", 0)
        dy = {"N": -h / 2, "S": h / 2}.get(anchor[0] if anchor[0] in "NS" else "", 0)
        align = align or {"W": "left", "E": "right"}.get(anchor[-1], "center")
        style = (f"text;html=1;whiteSpace=wrap;fontFamily={FONT};fontSize={fs};fontColor={color};align={align};"
                 f"verticalAlign=middle;spacing=0;fontStyle={(1 if bold else 0) | (2 if italic else 0)};"
                 f"{'labelBackgroundColor=#FFFFFF;fillColor=#FFFFFF;' if bg else ''}"
                 f"{'horizontal=0;' if vertical else ''}")
        return self._vertex(x + dx, y + dy, w, h, text, style)

    def title(self, x, y, text, color=INK, anchor="C"):
        return self.text(x, y, text, fs=FS, color=color, bold=True, anchor=anchor)

    # ------------------------------------------------------------------ edges
    def _estyle(self, kind, both, arrow, dashed, sw, curved):
        col = {"arr": C["neu"][0], "sarr": C["src"][0], "tarr": C["tgt"][0], "garr": C["shr"][0],
               "darr": C["obj"][0], "src": C["src"][0], "tgt": C["tgt"][0], "neu": "#999999",
               "shr": C["shr"][0]}[kind]
        dashed = (kind == "darr") if dashed is None else dashed
        sw = sw or (1.2 if kind == "garr" else 1.0)
        end = "endArrow=block;endFill=1;endSize=5;" if arrow else "endArrow=none;"
        start = "startArrow=block;startFill=1;startSize=5;" if both else "startArrow=none;"
        return (f"html=1;rounded=0;{end}{start}strokeColor={col};strokeWidth={sw};dashed={1 if dashed else 0};"
                f"{'curved=1;' if curved else ''}")

    def edge(self, a, b, kind="arr", both=False, arrow=True, exit=None, entry=None, pts=(), dashed=None,
             sw=None, curved=False):
        style = self._estyle(kind, both, arrow, dashed, sw, curved)
        for side, pre in ((exit, "exit"), (entry, "entry")):
            if side:
                fx, fy = _SIDES[side] if isinstance(side, str) else side
                style += f"{pre}X={fx:.3f};{pre}Y={fy:.3f};{pre}Dx=0;{pre}Dy=0;"
        arr = "".join(f'<mxPoint x="{x * CM:.1f}" y="{-y * CM:.1f}"/>' for x, y in pts)
        arr = f'<Array as="points">{arr}</Array>' if pts else ""
        self.cells.append(f'<mxCell id="{self._id()}" style="{style}" edge="1" parent="1" source="{a}" target="{b}">'
                          f'<mxGeometry relative="1" as="geometry">{arr}</mxGeometry></mxCell>')

    def line(self, p, q, kind="arr", both=False, arrow=True, pts=(), dashed=None, sw=None, curved=False):
        style = self._estyle(kind, both, arrow, dashed, sw, curved)
        arr = "".join(f'<mxPoint x="{x * CM:.1f}" y="{-y * CM:.1f}"/>' for x, y in pts)
        arr = f'<Array as="points">{arr}</Array>' if pts else ""
        self.cells.append(f'<mxCell id="{self._id()}" style="{style}" edge="1" parent="1">'
                          f'<mxGeometry relative="1" as="geometry">'
                          f'<mxPoint x="{p[0] * CM:.1f}" y="{-p[1] * CM:.1f}" as="sourcePoint"/>'
                          f'<mxPoint x="{q[0] * CM:.1f}" y="{-q[1] * CM:.1f}" as="targetPoint"/>{arr}'
                          f'</mxGeometry></mxCell>')

    # ------------------------------------------------------------------ output
    def xml(self) -> str:
        edges = [c for c in self.cells if 'edge="1"' in c]
        body = "".join(edges + [c for c in self.cells if 'edge="1"' not in c])  # lines below shapes and labels
        return ('<mxfile host="drawio"><diagram name="' + escape(self.name) + '" id="d1">'
                '<mxGraphModel dx="800" dy="600" grid="0" gridSize="5" guides="1" tooltips="1" connect="1" '
                'arrows="1" fold="1" page="0" pageScale="1" math="0" shadow="0" background="#FFFFFF"><root>'
                '<mxCell id="0"/><mxCell id="1" parent="0"/>' + body + '</root></mxGraphModel></diagram></mxfile>\n')
