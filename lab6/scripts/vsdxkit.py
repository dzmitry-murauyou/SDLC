"""Минимальный набор средств для сборки страниц Visio (.vsdx) и их SVG-превью.

Модуль создан для лабораторной работы №6 «Моделирование статической структуры
системы на языке UML». Он не является библиотекой Visio: страницы собираются как
XML-фрагменты формата VSDX (Open Packaging Conventions), а SVG-представление
строится из той же геометрической модели, чтобы превью точно повторяло то, что
увидит пользователь в Visio.

Система координат сцены — дюймы, начало в левом верхнем углу страницы (как при
вёрстке). В формат Visio координаты переводятся (ось Y направлена вверх).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from xml.sax.saxutils import escape

VISIO_NS = "http://schemas.microsoft.com/office/visio/2012/main"
REL_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"

# Шрифт шаблонов БГУИР: «GOST type B» (в SVG-превью подменяется на DejaVu Sans).
UML_FONT = "GOST type B"
GEN_SIZE = 0.13                     # длина стороны полого треугольника
GEN_SPREAD = 19.0                  # полуугол при вершине, градусы
GEN_BASE = GEN_SIZE * math.cos(math.radians(GEN_SPREAD))   # высота треугольника
SVG_FONT = "DejaVu Sans"

# Размеры в дюймах (1 пт = 1/72 дюйма).
PT = 1.0 / 72.0

FONT_NAME = 0.1969      # 14 пт — имя класса
FONT_BODY = 0.1120      # 8.1 пт — атрибуты, операции, метки
FONT_SMALL = 0.1060     # 7.6 пт — стереотипы, примечания


def esc(text: str) -> str:
    return escape(text, {"'": "&apos;", '"': "&quot;"})


def text_width(text: str, size: float) -> float:
    """Оценка ширины строки в дюймах (средняя ширина глифа DejaVu Sans ≈ 0.545 em)."""
    return len(text) * size * 0.545


def wrap_text(text: str, width: float, size: float) -> list[str]:
    """Перенос текста по словам под заданную ширину фигуры."""
    usable = max(width - 0.10, 0.2)
    result: list[str] = []
    for paragraph in text.split("\n"):
        if not paragraph:
            result.append("")
            continue
        words = paragraph.split(" ")
        line = ""
        for word in words:
            candidate = f"{line} {word}".strip()
            if line and text_width(candidate, size) > usable:
                result.append(line)
                line = word
            else:
                line = candidate
        result.append(line)
    return result


def text_height(lines: int, size: float) -> float:
    return max(lines, 1) * size * 1.34


@dataclass
class Box:
    """Габариты и точки подключения нарисованной фигуры."""

    x: float
    y: float
    w: float
    h: float

    @property
    def left(self) -> tuple[float, float]:
        return (self.x, self.y + self.h / 2)

    @property
    def right(self) -> tuple[float, float]:
        return (self.x + self.w, self.y + self.h / 2)

    @property
    def top(self) -> tuple[float, float]:
        return (self.x + self.w / 2, self.y)

    @property
    def bottom(self) -> tuple[float, float]:
        return (self.x + self.w / 2, self.y + self.h)

    @property
    def cx(self) -> float:
        return self.x + self.w / 2

    @property
    def cy(self) -> float:
        return self.y + self.h / 2


class Page:
    """Страница диаграммы: копит фигуры VSDX и зеркальный SVG."""

    def __init__(self, width: float = 16.5354, height: float = 11.6929, name: str = "Page"):
        self.width = width
        self.height = height
        self.name = name
        self._shapes: list[str] = []
        self._svg: list[str] = []
        self._next_id = 1
        # name -> Box, для связей между элементами диаграммы
        self.nodes: dict[str, Box] = {}
        # прямоугольники-препятствия: примечания и ярлыки пакетов
        self.obstacles: list[tuple[float, float, float, float]] = []
        # зарегистрированные связи: (имя A, имя B, ломаная) — для контроля качества
        self.links: list[tuple[str, str, list[tuple[float, float]]]] = []
        # рамки подписей кратности — не препятствия, а объект контроля
        self.label_boxes: list[Box] = []
        self.label_texts: list[str] = []
        # горизонтальные полосы между ярлыками пакетов: (x0, x1, y_ярлыка)
        self.band_tops: list[tuple[float, float, float]] = []

    # ------------------------------------------------------------------ утилиты
    def _id(self) -> int:
        sid = self._next_id
        self._next_id += 1
        return sid

    def _vy(self, y: float) -> float:
        return self.height - y

    def svg_body(self) -> str:
        return "\n".join(self._svg)

    def shapes_xml(self) -> str:
        return "".join(self._shapes)

    def page_xml(self) -> str:
        return (
            "<?xml version='1.0' encoding='utf-8' ?>\n"
            f"<PageContents xmlns='{VISIO_NS}' xmlns:r='{REL_NS}' xml:space='preserve'>"
            f"<Shapes>{self.shapes_xml()}</Shapes><Connects/></PageContents>"
        )

    def svg_document(self) -> str:
        w = self.width * 96
        h = self.height * 96
        # физический размер листа A3 в мм — чтобы PDF-превью печаталось в масштабе 1:1
        mm_w = self.width * 25.4
        mm_h = self.height * 25.4
        return (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{mm_w:.2f}mm" height="{mm_h:.2f}mm" '
            f'viewBox="0 0 {w:.2f} {h:.2f}" font-family="{SVG_FONT}">\n'
            f'<rect x="0" y="0" width="{w:.2f}" height="{h:.2f}" fill="#ffffff"/>\n'
            f"{self.svg_body()}\n</svg>\n"
        )

    def sheet_frame(self, *, weight: float = 0.0118, inset: float = 0.12) -> None:
        """Рамка листа как в шаблоне Visio: прямоугольник по контуру страницы A3.

        В шаблоне это отдельная фигура на весь лист (16.54 x 11.69 дюйма, линия
        0.0118 дюйма). Оставляем поля ~3 мм, иначе линия попадает на край листа
        и обрезается при печати. Рисуем рамку первой — остальное ложится поверх.
        """
        self.rect(inset, inset, self.width - 2 * inset, self.height - 2 * inset,
                  fill=None, line="#000000", weight=weight)

    # ------------------------------------------------------------- примитивы
    def rect(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        *,
        fill: str | None = "#FFFFFF",
        line: str | None = "#000000",
        weight: float = 0.0104,
        dash: bool = False,
        radius: float = 0.0,
        text: str | None = None,
        size: float = FONT_BODY,
        bold: bool = False,
        italic: bool = False,
        align: str = "center",
        valign: str = "middle",
        color: str = "#000000",
        indent: float = 0.0,
        tag: str | None = None,
    ) -> Box:
        sid = self._id()
        pin_x, pin_y = x + w / 2, self._vy(y + h / 2)
        cells = [
            f"<Cell N='PinX' V='{pin_x:.6f}'/>",
            f"<Cell N='PinY' V='{pin_y:.6f}'/>",
            f"<Cell N='Width' V='{w:.6f}'/>",
            f"<Cell N='Height' V='{h:.6f}'/>",
            f"<Cell N='LocPinX' V='{w / 2:.6f}' F='Width*0.5'/>",
            f"<Cell N='LocPinY' V='{h / 2:.6f}' F='Height*0.5'/>",
            "<Cell N='Angle' V='0'/>",
            "<Cell N='FlipX' V='0'/><Cell N='FlipY' V='0'/>",
            "<Cell N='ResizeMode' V='0'/>",
            f"<Cell N='LineWeight' V='{weight:.6f}'/>",
            f"<Cell N='LineColor' V='{line or '#000000'}'/>",
            f"<Cell N='LinePattern' V='{0 if line is None else (2 if dash else 1)}'/>",
            f"<Cell N='FillForegnd' V='{fill or '#FFFFFF'}'/>",
            f"<Cell N='FillBkgnd' V='{fill or '#FFFFFF'}'/>",
            f"<Cell N='FillPattern' V='{1 if fill else 0}'/>",
            f"<Cell N='Rounding' V='{radius:.4f}'/>",
            "<Cell N='LineGradientEnabled' V='0'/>",
            "<Cell N='FillGradientEnabled' V='0'/>",
            "<Cell N='RotateGradientWithShape' V='0'/>",
            "<Cell N='UseGroupGradient' V='0'/>",
            "<Cell N='ObjType' V='1'/>",
        ]
        character = (
            "<Section N='Character'><Row IX='0'>"
            f"<Cell N='Font' V='{UML_FONT}'/><Cell N='Color' V='{color}'/>"
            f"<Cell N='Size' V='{size:.6f}'/>"
            f"<Cell N='Style' V='{(1 if bold else 0) | (2 if italic else 0)}'/>"
            f"<Cell N='LangID' V='ru-RU'/>"
            "</Row></Section>"
        )
        horz = {"left": 0, "center": 1, "right": 2}[align]
        vert = {"top": 0, "middle": 1, "bottom": 2}[valign]
        paragraph = (
            "<Section N='Paragraph'><Row IX='0'>"
            f"<Cell N='HorzAlign' V='{horz}'/>"
            "<Cell N='SpLine' V='-1.2'/>"
            "</Row></Section>"
        )
        # ВАЖНО: по схеме Visio все Cell идут до Section, иначе файл не открывается
        cells.append(f"<Cell N='VerticalAlign' V='{vert}'/>")
        if indent:
            cells.append(f"<Cell N='LeftMargin' V='{indent:.4f}'/>")
        cells.append(character)
        cells.append(paragraph)
        geometry = (
            "<Section N='Geometry' IX='0'><Cell N='NoFill' V='0'/><Cell N='NoLine' V='0'/>"
            "<Cell N='NoShow' V='0'/><Cell N='NoSnap' V='0'/><Cell N='NoQuickDrag' V='0'/>"
            "<Row T='RelMoveTo' IX='1'><Cell N='X' V='0'/><Cell N='Y' V='0'/></Row>"
            "<Row T='RelLineTo' IX='2'><Cell N='X' V='1'/><Cell N='Y' V='0'/></Row>"
            "<Row T='RelLineTo' IX='3'><Cell N='X' V='1'/><Cell N='Y' V='1'/></Row>"
            "<Row T='RelLineTo' IX='4'><Cell N='X' V='0'/><Cell N='Y' V='1'/></Row>"
            "<Row T='RelLineTo' IX='5'><Cell N='X' V='0'/><Cell N='Y' V='0'/></Row>"
            "</Section>"
        )
        cells.append(geometry)
        text_xml = ""
        if text is not None:
            text_xml = f"<Text><cp IX='0'/><pp IX='0'/>{esc(text)}</Text>"
        self._shapes.append(
            f"<Shape ID='{sid}' Type='Shape' LineStyle='3' FillStyle='3' TextStyle='3'>"
            + "".join(cells)
            + text_xml
            + "</Shape>"
        )
        # --- SVG
        stroke = "none" if line is None else line
        dash_attr = ' stroke-dasharray="6 4"' if dash else ""
        parts = []
        if fill or line:
            parts.append(
                f'<rect x="{x * 96:.2f}" y="{y * 96:.2f}" width="{w * 96:.2f}" height="{h * 96:.2f}" '
                f'rx="{radius * 96:.2f}" fill="{fill or "none"}" stroke="{stroke}" '
                f'stroke-width="{weight * 96:.2f}"{dash_attr}/>'
            )
        if text is not None:
            parts.append(self._svg_text(x, y, w, h, text, size, bold, italic, align, valign, color, indent))
        self._svg.append("".join(parts))
        box = Box(x, y, w, h)
        if tag:
            self.nodes[tag] = box
        return box

    def _svg_text(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        text: str,
        size: float,
        bold: bool,
        italic: bool,
        align: str,
        valign: str,
        color: str,
        indent: float = 0.0,
    ) -> str:
        lines = wrap_text(text, w, size) if "\n" not in text else text.split("\n")
        lh = size * 1.34 * 96
        total = lh * len(lines)
        if valign == "middle":
            first = (y * 96) + (h * 96 - total) / 2 + lh * 0.78
        elif valign == "top":
            first = (y * 96) + lh * 0.9
        else:
            first = (y * 96) + (h * 96 - total) + lh * 0.78
        if align == "left":
            tx = x * 96 + (indent or 0.05) * 96
            anchor = "start"
        elif align == "right":
            tx = (x + w) * 96 - 0.05 * 96
            anchor = "end"
        else:
            tx = (x + w / 2) * 96
            anchor = "middle"
        weight_attr = ' font-weight="bold"' if bold else ""
        style_attr = ' font-style="italic"' if italic else ""
        spans = []
        for i, line in enumerate(lines):
            spans.append(
                f'<tspan x="{tx:.2f}" y="{first + i * lh:.2f}">{escape(line)}</tspan>'
            )
        return (
            f'<text font-size="{size * 96:.2f}" fill="{color}" text-anchor="{anchor}"'
            f"{weight_attr}{style_attr}>{''.join(spans)}</text>"
        )

    def _poly(self, points: list[tuple[float, float]], *, closed: bool, fill: str | None, line: str | None,
              weight: float, dash: bool) -> None:
        sid = self._id()
        xs = [p[0] for p in points]
        ys = [p[1] for p in points]
        minx, maxx = min(xs), max(xs)
        miny, maxy = min(ys), max(ys)
        w = max(maxx - minx, 0.0008)
        h = max(maxy - miny, 0.0008)
        pin_x = minx + w / 2
        pin_y = self._vy(miny + h / 2)
        pts = list(points)
        if closed and (abs(pts[0][0] - pts[-1][0]) > 1e-6 or abs(pts[0][1] - pts[-1][1]) > 1e-6):
            pts.append(pts[0])   # Visio рисует фигуру только при замкнутом контуре
        rows = []
        for idx, (px, py) in enumerate(pts):
            local_x = px - minx
            local_y = (maxy - py)
            kind = "MoveTo" if idx == 0 else "LineTo"
            rows.append(
                f"<Row T='{kind}' IX='{idx + 1}'><Cell N='X' V='{local_x:.6f}'/>"
                f"<Cell N='Y' V='{local_y:.6f}'/></Row>"
            )
        cells = [
            f"<Cell N='PinX' V='{pin_x:.6f}'/>",
            f"<Cell N='PinY' V='{pin_y:.6f}'/>",
            f"<Cell N='Width' V='{w:.6f}'/>",
            f"<Cell N='Height' V='{h:.6f}'/>",
            f"<Cell N='LocPinX' V='{w / 2:.6f}' F='Width*0.5'/>",
            f"<Cell N='LocPinY' V='{h / 2:.6f}' F='Height*0.5'/>",
            "<Cell N='Angle' V='0'/>",
            "<Cell N='FlipX' V='0'/><Cell N='FlipY' V='0'/>",
            "<Cell N='ResizeMode' V='0'/>",
            f"<Cell N='LineWeight' V='{weight:.6f}'/>",
            f"<Cell N='LineColor' V='{line or '#000000'}'/>",
            f"<Cell N='LinePattern' V='{0 if line is None else (2 if dash else 1)}'/>",
            f"<Cell N='FillPattern' V='{1 if fill else 0}'/>",
            "<Cell N='LineGradientEnabled' V='0'/>",
            "<Cell N='FillGradientEnabled' V='0'/>",
            "<Cell N='RotateGradientWithShape' V='0'/>",
            "<Cell N='UseGroupGradient' V='0'/>",
            "<Cell N='ObjType' V='1'/>",
        ]
        if fill:
            cells.append(f"<Cell N='FillForegnd' V='{fill}'/>")
        cells.append(
            "<Section N='Geometry' IX='0'>"
            f"<Cell N='NoFill' V='{0 if fill else 1}'/><Cell N='NoLine' V='{0 if line else 1}'/>"
            "<Cell N='NoShow' V='0'/><Cell N='NoSnap' V='0'/><Cell N='NoQuickDrag' V='0'/>"
            + "".join(rows)
            + "</Section>"
        )
        self._shapes.append(
            f"<Shape ID='{sid}' Type='Shape' LineStyle='3' FillStyle='3' TextStyle='3'>"
            + "".join(cells)
            + "</Shape>"
        )
        pts = " ".join(f"{px * 96:.2f},{py * 96:.2f}" for px, py in points)
        tag = "polygon" if closed else "polyline"
        fill_attr = fill if (closed and fill) else "none"
        dash_attr = ' stroke-dasharray="6 4"' if dash else ""
        self._svg.append(
            f'<{tag} points="{pts}" fill="{fill_attr}" stroke="{line or "none"}" '
            f'stroke-width="{weight * 96:.2f}" stroke-linejoin="round"{dash_attr}/>'
        )

    def line(self, points: list[tuple[float, float]], *, dash: bool = False, weight: float = 0.0104,
             line: str = "#000000") -> None:
        self._poly(points, closed=False, fill=None, line=line, weight=weight, dash=dash)

    def polygon(self, points: list[tuple[float, float]], *, fill: str | None = "#FFFFFF",
                line: str | None = "#000000", weight: float = 0.0104) -> None:
        self._poly(points, closed=True, fill=fill, line=line, weight=weight, dash=False)

    def circle(self, cx: float, cy: float, r: float, *, fill: str | None = "#FFFFFF",
               line: str = "#000000", weight: float = 0.0104) -> None:
        sid = self._id()
        cells = [
            f"<Cell N='PinX' V='{cx:.6f}'/>",
            f"<Cell N='PinY' V='{self._vy(cy):.6f}'/>",
            f"<Cell N='Width' V='{2 * r:.6f}'/>",
            f"<Cell N='Height' V='{2 * r:.6f}'/>",
            f"<Cell N='LocPinX' V='{r:.6f}' F='Width*0.5'/>",
            f"<Cell N='LocPinY' V='{r:.6f}' F='Height*0.5'/>",
            "<Cell N='Angle' V='0'/>",
            "<Cell N='FlipX' V='0'/><Cell N='FlipY' V='0'/>",
            "<Cell N='ResizeMode' V='0'/>",
            "<Cell N='LockAspect' V='1'/>",
            f"<Cell N='LineWeight' V='{weight:.6f}'/>",
            f"<Cell N='LineColor' V='{line}'/>",
            "<Cell N='LinePattern' V='1'/>",
            f"<Cell N='FillForegnd' V='{fill or '#FFFFFF'}'/>",
            f"<Cell N='FillPattern' V='{1 if fill else 0}'/>",
            "<Section N='Geometry' IX='0'><Cell N='NoFill' V='0'/><Cell N='NoLine' V='0'/>"
            "<Cell N='NoShow' V='0'/><Cell N='NoSnap' V='0'/><Cell N='NoQuickDrag' V='0'/>"
            f"<Row T='Ellipse' IX='1'><Cell N='X' V='{r:.6f}' F='Width*0.5'/>"
            f"<Cell N='Y' V='{r:.6f}' F='Height*0.5'/>"
            f"<Cell N='A' V='{2 * r:.6f}' U='DL' F='Width*1'/>"
            f"<Cell N='B' V='{r:.6f}' U='DL' F='Height*0.5'/>"
            f"<Cell N='C' V='{r:.6f}' U='DL' F='Width*0.5'/>"
            f"<Cell N='D' V='{2 * r:.6f}' U='DL' F='Height*1'/></Row></Section>",
        ]
        self._shapes.append(
            f"<Shape ID='{sid}' Type='Shape' LineStyle='3' FillStyle='3' TextStyle='3'>"
            + "".join(cells)
            + "</Shape>"
        )
        self._svg.append(
            f'<circle cx="{cx * 96:.2f}" cy="{cy * 96:.2f}" r="{r * 96:.2f}" '
            f'fill="{fill or "none"}" stroke="{line}" stroke-width="{weight * 96:.2f}"/>'
        )

    # --------------------------------------------------------------- декор UML
    def arrow_head(self, tip: tuple[float, float], from_point: tuple[float, float], *,
                   kind: str = "open", size: float = 0.13) -> None:
        """Стрелка на конце связи: open (навигация), triangle (обобщение), none."""
        ang = math.atan2(tip[1] - from_point[1], tip[0] - from_point[0])
        if kind == "open":
            spread = math.radians(24)
            p1 = (tip[0] - size * math.cos(ang - spread), tip[1] - size * math.sin(ang - spread))
            p2 = (tip[0] - size * math.cos(ang + spread), tip[1] - size * math.sin(ang + spread))
            self.line([p1, tip, p2], weight=0.0104)
        elif kind == "triangle":
            spread = math.radians(GEN_SPREAD)
            p1 = (tip[0] - size * math.cos(ang - spread), tip[1] - size * math.sin(ang - spread))
            p2 = (tip[0] - size * math.cos(ang + spread), tip[1] - size * math.sin(ang + spread))
            # контур замыкается по основанию: иначе в Visio у треугольника нет основания
            self.polygon([tip, p1, p2, tip], fill="#FFFFFF")

    def diamond(self, at: tuple[float, float], towards: tuple[float, float], *, filled: bool = True,
                size: float = 0.20) -> None:
        ang = math.atan2(towards[1] - at[1], towards[0] - at[0])
        dx, dy = math.cos(ang), math.sin(ang)
        half = size / 2
        side = size * 0.32
        p1 = (at[0] + dx * half, at[1] + dy * half)
        p2 = (at[0] + dx * half - dy * side, at[1] + dy * half + dx * side)
        p3 = (at[0] - dx * half, at[1] - dy * half)
        p4 = (at[0] + dx * half + dy * side, at[1] + dy * half - dx * side)
        self.polygon([p1, p2, p3, p4], fill="#000000" if filled else "#FFFFFF")

    def label(self, x: float, y: float, text: str, *, size: float = FONT_SMALL,
              align: str = "center", w: float = 1.05, color: str = "#000000",
              bold: bool = False, upper: float = 0.10) -> Box:
        lines = wrap_text(text, w, size)
        h = text_height(len(lines), size) + 0.04
        return self.rect(x - w / 2, y - h / 2, w, h, fill="#FFFFFF", line=None,
                         text="\n".join(lines), size=size, align=align, color=color, bold=bold)

    # ------------------------------------------------------------ связи
    def connect(
        self,
        a: Box,
        b: Box,
        *,
        kind: str = "assoc",
        side_a: str | None = None,
        side_b: str | None = None,
        ps: list[tuple[float, float]] | None = None,
        mult_a: str | None = None,
        mult_b: str | None = None,
        label: str | None = None,
        label_pos: tuple[float, float] | None = None,
        start: tuple[float, float] | None = None,
        end: tuple[float, float] | None = None,
    ) -> None:
        """Связь между двумя фигурами с ортогональной трассировкой.

        kind: assoc | dep | compose | aggr | gen | real
        ps — дополнительные точки излома (без крайних точек).
        """
        sa = side_a or self._nearest(a, b)
        sb = side_b or self._nearest(b, a)
        if start is None:
            start = getattr(a, sa)
        if end is None:
            end = getattr(b, sb)
        points = [start] + list(ps or []) + [end]
        self.draw_link(points, kind=kind, mult_a=mult_a, mult_b=mult_b, label=label,
                       label_pos=label_pos, name=("?", "?"))

    def draw_link(
        self,
        points: list[tuple[float, float]],
        *,
        kind: str = "assoc",
        mult_a: str | None = None,
        mult_b: str | None = None,
        label: str | None = None,
        label_pos: tuple[float, float] | None = None,
        name: tuple[str, str] | None = None,
    ) -> None:
        """Рисует готовую ломаную со стрелкой, ромбом и подписями."""
        if len(points) < 2:
            return
        if name:
            self.links.append((name[0], name[1], list(points)))
        dash = kind in ("dep", "real")
        _ = kind
        # линия не должна проходить сквозь полую стрелку: у треугольников
        # обобщения/реализации она обрывается у основания треугольника
        head = {"gen": "triangle", "real": "triangle",
                "assoc": "open", "dep": "open"}.get(kind)
        draw_pts = list(points)
        if head == "triangle":
            tail, tip = points[-2], points[-1]
            norm = math.hypot(tip[0] - tail[0], tip[1] - tail[1]) or 1.0
            ux, uy = (tip[0] - tail[0]) / norm, (tip[1] - tail[1]) / norm
            base = (tip[0] - ux * GEN_BASE, tip[1] - uy * GEN_BASE)
            if norm <= GEN_BASE + 0.01:
                draw_pts = points[:-1]          # отрезок короче стрелки — не рисуем
            else:
                draw_pts[-1] = base
        self.line(draw_pts, dash=dash)
        if head == "open":
            self.arrow_head(points[-1], points[-2], kind="open")
        elif head == "triangle":
            self.arrow_head(points[-1], points[-2], kind="triangle")
        if kind in ("compose", "aggr"):
            # ромб композиции/агрегации целиком лежит у владельца, не «срезаясь» гранью
            p0, p1 = points[0], points[1]
            norm = math.hypot(p1[0] - p0[0], p1[1] - p0[1]) or 1.0
            ux, uy = (p1[0] - p0[0]) / norm, (p1[1] - p0[1]) / norm
            self.diamond((p0[0] + ux * 0.10, p0[1] + uy * 0.10), p1,
                         filled=(kind == "compose"))

        def mult_point(pt: tuple[float, float], toward: tuple[float, float], second: bool
                       ) -> tuple[float, float, float, float]:
            """Позиция подписи кратности: (x, y, кегль, ширина).

            Подпись стоит у своего конца связи, отступя от грани фигуры. На коротком
            зазоре две подписи ставятся одна над линией, другая под ней — посередине
            зазора, чтобы не наезжать ни на фигуры, ни друг на друга.
            """
            dx, dy = toward[0] - pt[0], toward[1] - pt[1]
            if abs(dx) >= abs(dy):                     # горизонтальный участок
                length = abs(dx)
                if length < 1.20:                      # тесный зазор: над/под линией
                    # подложка подписи не должна «резать» саму линию
                    return (pt[0] + dx * 0.5,
                            pt[1] - 0.150 if not second else pt[1] + 0.150,
                            FONT_SMALL, 0.42)
                step = min(0.30, length * 0.22)
                return (pt[0] + (step if dx > 0 else -step), pt[1] - 0.155,
                        FONT_SMALL, 0.42)
            length = abs(dy)                           # вертикальный участок
            if length < 1.20:                          # тесный зазор: по бокам линии
                # 1/4 и 3/4 длины: подписи не ложатся на границы полос
                return (pt[0] - 0.30 if not second else pt[0] + 0.30,
                        pt[1] + dy * (0.20 if not second else 0.74), FONT_SMALL, 0.42)
            step = min(0.30, length * 0.22)
            return (pt[0] + 0.26, pt[1] + (step if dy > 0 else -step), FONT_SMALL, 0.42)

        if mult_a:
            x, y, size, width = mult_point(points[0], points[1], second=False)
            self.label_boxes.append(self.label(x, y, mult_a, size=size, w=width))
            self.label_texts.append(mult_a)
        if mult_b:
            x, y, size, width = mult_point(points[-1], points[-2], second=True)
            self.label_boxes.append(self.label(x, y, mult_b, size=size, w=width))
            self.label_texts.append(mult_b)

        if label:
            if label_pos is None:
                # подпись — на середине самого длинного участка, чуть выше линии
                seg = max(zip(points, points[1:]), key=lambda s: abs(s[0][0] - s[1][0])
                          + abs(s[0][1] - s[1][1]))
                lab = ((seg[0][0] + seg[1][0]) / 2, (seg[0][1] + seg[1][1]) / 2 - 0.13)
            else:
                lab = label_pos
            self.label(lab[0], lab[1], label, size=FONT_SMALL, w=2.2)

    @staticmethod
    def _nearest(a: Box, b: Box) -> str:
        dx = b.cx - a.cx
        dy = b.cy - a.cy
        if abs(dx) >= abs(dy):
            return "right" if dx > 0 else "left"
        return "bottom" if dy > 0 else "top"


# --------------------------------------------------------------------- UML-блоки


def fit_font(text: str, width: float, size: float, minimum: float = 0.098) -> float:
    """Уменьшает кегль подписи, пока она не помещается в ширину фигуры."""
    while size > minimum and text_width(text, size) > width - 0.12:
        size -= 0.004
    return size


def _class_parts(name: str, w: float, stereotype: str | None, attrs, ops, values, font_name, font_body):
    name_size = fit_font(name, w, font_name)
    name_h = text_height(1, name_size) + 0.07
    if stereotype:
        name_h += text_height(1, FONT_SMALL) + 0.01
    blocks: list[tuple[str, list[str], float]] = []
    if values is not None:
        blocks.append(("values", list(values), text_height(len(values), font_body) + 0.12))
    else:
        if attrs:
            wrapped = [lb for a in attrs for lb in wrap_text(a, w - 0.12, font_body)]
            blocks.append(("attrs", wrapped, text_height(len(wrapped), font_body) + 0.12))
        if ops:
            wrapped = [lb for o in ops for lb in wrap_text(o, w - 0.12, font_body)]
            blocks.append(("ops", wrapped, text_height(len(wrapped), font_body) + 0.12))
    total = name_h + sum(b[2] for b in blocks)
    return name_size, name_h, blocks, total


def uml_class(
    page: Page,
    tag: str,
    xc: float,
    ytop: float,
    w: float,
    name: str,
    *,
    stereotype: str | None = None,
    attrs: list[str] | None = None,
    ops: list[str] | None = None,
    values: list[str] | None = None,
    font_name: float = FONT_NAME,
    font_body: float = FONT_BODY,
    fill: str | None = "#FFFFFF",
) -> Box:
    """Класс/интерфейс/перечисление в стиле шаблона: имя, атрибуты, операции."""
    name_size, name_h, blocks, total = _class_parts(
        name, w, stereotype, attrs, ops, values, font_name, font_body
    )
    x = xc - w / 2
    y = ytop
    page.rect(x, y, w, total, fill=fill)  # корпус целиком
    # разделители секций рисуем тонкими линиями поверх корпуса
    if stereotype:
        page.rect(x, y + 0.02, w, text_height(1, FONT_SMALL) + 0.01, fill=None, line=None,
                  text=f"«{stereotype}»", size=FONT_SMALL, italic=True)
        page.rect(x, y + text_height(1, FONT_SMALL) + 0.02, w, name_h - text_height(1, FONT_SMALL) - 0.02,
                  fill=None, line=None, text=name, size=name_size)
    else:
        page.rect(x, y, w, name_h, fill=None, line=None, text=name, size=name_size)
    cursor = y + name_h
    page.line([(x, cursor), (x + w, cursor)], weight=0.0087)
    for kind, lines, height in blocks:
        page.rect(x, cursor + 0.02, w, height - 0.02, fill=None, line=None,
                  text="\n".join(lines), size=font_body,
                  align="center" if kind == "values" else "left")
        cursor += height
        if kind == "attrs" and len(blocks) > 1:
            page.line([(x, cursor), (x + w, cursor)], weight=0.0087)
    box = Box(x, ytop, w, total)
    page.nodes[tag] = box
    return box


def uml_class_height(name: str, w: float, *, stereotype: str | None = None, attrs=None, ops=None,
                     values=None, font_name: float = FONT_NAME, font_body: float = FONT_BODY) -> float:
    """Высота блока класса без рисования — для планировки полос диаграммы."""
    return _class_parts(name, w, stereotype, attrs, ops, values, font_name, font_body)[3]


def component(page: Page, tag: str, x: float, y: float, w: float, h: float, name: str,
              *, stereotype: str = "component", fill: str | None = "#FFFFFF") -> Box:
    """Компонент UML: прямоугольник, два «усика» слева и стереотип «component»."""
    page.rect(x, y, w, h, fill=fill)
    tab_w, tab_h = 0.20, 0.13
    for frac in (0.22, 0.72):
        page.rect(x - tab_w / 2, y + h * frac, tab_w, tab_h, fill="#FFFFFF")
    page.rect(x, y + 0.08, w, text_height(1, FONT_SMALL), fill=None, line=None,
              text=f"«{stereotype}»", size=FONT_SMALL, italic=True)
    page.rect(x, y + 0.08 + text_height(1, FONT_SMALL), w, h - text_height(1, FONT_SMALL) - 0.16,
              fill=None, line=None, text=name, size=FONT_BODY)
    box = Box(x, y, w, h)
    page.nodes[tag] = box
    return box


def node3d(page: Page, tag: str, x: float, y: float, w: float, h: float, title: str,
           *, depth: float = 0.22, stereotype: str | None = None, fill: str = "#FFFFFF",
           subtitle: str | None = None, title_h: float = 0.60) -> Box:
    """Узел развёртывания в нотации UML (объёмный блок 3D).

    Подпись узла прижата к верхней кромке, чтобы вложенные узлы не перекрывали её.
    """
    d = depth
    if d > 0:
        page.polygon([(x, y), (x + d, y - d), (x + w + d, y - d), (x + w, y)], fill=fill)
        page.polygon([(x + w, y), (x + w + d, y - d), (x + w + d, y + h - d), (x + w, y + h)],
                     fill=fill)
    page.rect(x, y, w, h, fill=fill)
    text = f"«{stereotype}»\n{title}" if stereotype else title
    if subtitle:
        text = f"{text}\n{subtitle}"
    page.rect(x, y + 0.05, w, title_h, fill=None, line=None, text=text, size=FONT_BODY,
              valign="top")
    box = Box(x, y - d, w + d, h + d)
    page.nodes[tag] = box
    return box


def lollipop(page: Page, sx: float, sy: float, ex: float, ey: float, label: str | None = None,
             r: float = 0.085) -> None:
    """Предоставляемый интерфейс: «леденец» на линии."""
    page.line([(sx, sy), (ex, ey)])
    page.circle(ex, ey, r)
    if label:
        page.label(ex, ey - 0.30, label, size=FONT_SMALL, w=1.8)
