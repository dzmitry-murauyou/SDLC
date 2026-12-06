"""Построение статических UML-диаграмм Guardian 1.0 для отчёта по ЛР №6.

Скрипт создаёт:
  * lab6/diagrams/class-diagram.vsdx    + .svg/.png  (диаграмма классов)
  * lab6/diagrams/components.vsdx       + .svg/.png  (диаграмма компонентов)
  * lab6/diagrams/deployment.vsdx       + .svg/.png  (диаграмма развёртывания)

Запуск:  python3 lab6/scripts/build_static.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from vsdxkit import (  # noqa: E402
    FONT_BODY,
    FONT_SMALL,
    Box,
    Page,
    component,
    lollipop,
    node3d,
    text_height,
    uml_class,
    uml_class_height,
)
from vsdxpkg import TEMPLATE_DEPLOYMENT, write_svg, write_vsdx  # noqa: E402
import orthoroute  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "lab6" / "diagrams"

A3_W, A3_H = 16.5354, 11.6929

# =============================================================== вёрстка классов
FRAME_X = 0.32
FRAME_W = 15.87
COL_W = 1.78
COL_GAP = 0.52
COL_X0 = 0.60
TAB_H = 0.23
BAND_PAD_TOP = 0.05
BAND_PAD_BOT = 0.05
BAND_GAP = 0.22

BIG = 1e6
AC_EPS = 1e-4  # «до края»: перегрузка Box координат не требуется


def col_x(index: int) -> float:
    return COL_X0 + index * (COL_W + COL_GAP)


def col_c(index: int) -> float:
    return col_x(index) + COL_W / 2


def gap_x(index: int) -> float:
    """Осевая линия свободного коридора между колонками index и index+1."""
    return col_x(index) + COL_W + COL_GAP / 2


def band(page: Page, y: float, h: float, name: str, *, stereotype: str = "package") -> float:
    """Рамка пакета UML с ярлыком-«ушком» внутри верхней кромки.

    Ярлык не выходит в межполосный зазор, поэтому горизонтальные участки связей
    прокладываются в свободном коридоре между пакетами, не пересекая подписи.
    """
    page.rect(FRAME_X, y, FRAME_W, h, fill=None, line="#000000", weight=0.0104)
    return y


def band_tab(page: Page, y: float, name: str, *, stereotype: str = "package",
             occupied: list[float] | None = None) -> None:
    """Ярлык-«ушко» пакета ставится в свободном от вертикальных связей месте кромки."""
    label = f"«{stereotype}» {name}"
    tab_w = max(1.75, len(label) * 0.056 + 0.66)
    occupied = occupied or []
    # кандидаты: левый угол, затем сдвиги вправо с шагом 0.6
    best_x = FRAME_X
    best_gap = -1.0
    x = FRAME_X
    while x + tab_w <= FRAME_X + FRAME_W:
        if all(not (x - 0.06 <= v <= x + tab_w + 0.06) for v in occupied):
            best_x = x
            break
        gap = min((abs(v - (x + tab_w / 2)) for v in occupied), default=99)
        if gap > best_gap:
            best_gap, best_x = gap, x
        x += 0.35
    page.rect(best_x, y - TAB_H, tab_w, TAB_H, fill="#FFFFFF", line="#000000")
    page.rect(best_x, y - TAB_H, tab_w, TAB_H, fill=None, line=None, text=label, size=0.098)
    page.obstacles.append((best_x, y - TAB_H, tab_w, TAB_H))


def note(page: Page, x: float, y: float, w: float, text: str) -> Box:
    lines = text.split("\n")
    height = text_height(len(lines), FONT_SMALL) + 0.17
    fold = 0.18
    page.polygon([(x, y), (x + w - fold, y), (x + w, y + fold), (x + w, y + height), (x, y + height)],
                 fill="#FFFFFF")
    page.line([(x + w - fold, y), (x + w - fold, y + fold), (x + w, y + fold)])
    page.rect(x + 0.05, y + 0.05, w - 0.10, height - 0.10, fill=None, line=None,
              text=text, size=FONT_SMALL, align="left")
    box = Box(x, y, w, height)
    page.obstacles.append((x, y, w, height))
    return box


def cl(col: int, row: int, name: str, attrs=None, ops=None, values=None,
       stereotype=None) -> dict:
    return dict(col=col, row=row, name=name, attrs=attrs or [], ops=ops or [], values=values,
                stereotype=stereotype)


BAND_RECTS: list[tuple[float, float, float, float]] = []
TABS: list[tuple[float, float, float, float]] = []


def lay_out_bands(page: Page, bands: list[tuple[str, list[dict]]], y_start: float,
                  pad_top: dict[int, float] | None = None,
                  extra_after: dict[int, float] | None = None) -> list[tuple[float, float]]:
    """Размещает полосы пакетов и классы.

    Возвращает для каждой полосы пару (Y верха рамки, Y верха блоков классов).
    """
    pad_top = pad_top or {}
    extra_after = extra_after or {}
    heights = [
        max(uml_class_height(c["name"], COL_W, stereotype=c["stereotype"], attrs=c["attrs"],
                             ops=c["ops"], values=c["values"]) for c in items)
        for _, items in bands
    ]
    y = y_start
    pending_tabs: list[tuple[float, str]] = []
    result = []
    for idx, (title, items) in enumerate(bands):
        pad = pad_top.get(idx, 0.0)
        band_h = BAND_PAD_TOP + pad + heights[idx] + extra_after.get(idx, 0.0) + BAND_PAD_BOT
        frame_top = band(page, y, band_h, title)
        box_top = frame_top + BAND_PAD_TOP + pad
        for c in items:
            uml_class(page, c["name"], col_c(c["col"]), box_top, COL_W, c["name"],
                      stereotype=c["stereotype"], attrs=c["attrs"], ops=c["ops"],
                      values=c["values"])
        result.append((frame_top, box_top))
        BAND_RECTS.append((FRAME_X, frame_top, FRAME_W, band_h))
        pending_tabs.append((frame_top, title))
        band_tab(page, frame_top, title)
        y += band_h + BAND_GAP
    globals()["PENDING_TABS"] = pending_tabs
    print(f"  нижняя граница диаграммы классов: {y - BAND_GAP:.2f} из {A3_H:.2f} дюйма")
    return result


BANDS: list[tuple[str, list[dict]]] = [
    ("ui — представление", [
        cl(0, 0, "MainWindow",
           ["- owner: VaultViewModel", "- state: WindowState"],
           ["+ onUnlockRequested()", "+ onLockRequested()", "+ render(v: View)"]),
        cl(1, 0, "VaultViewModel",
           ["- records: List<…>", "- selected: RecordView"],
           ["+ unlock(pwd: char[])", "+ lock(): void", "+ reveal(id): Secret"]),
    ]),
    ("application — сервисы приложения", [
        cl(0, 0, "VaultService",
           ["- vault: Vault", "- repo: VaultRepository"],
           ["+ unlock(pwd, a)", "+ lock(): void"]),
        cl(1, 0, "RecordService",
           ["- vault: Vault", "- audit: AuditLog"],
           ["+ create(d): RecordId", "+ find(q)"]),
        cl(2, 0, "PasswordGenerator",
           ["- random: SecureRandom"], ["+ generate(cfg): String"]),
        cl(3, 0, "TotpService",
           ["- clock: Clock"], ["+ code(s): String", "+ left(): int"]),
        cl(4, 0, "BackupService",
           ["- codec: BackupCodec"], ["+ export(p)", "+ restore(p)"]),
        cl(5, 0, "AutofillService",
           ["- adapter: AutofillPort"], ["+ fill(id, o): void"]),
    ]),
    # колонки домена: перечисление состояния и специализации стоят прямо под
    # владельцем, поэтому связи идут короткими вертикалями и горизонталями
    ("domain — модель предметной области", [
        cl(0, 0, "Vault", ["- id: UUID"],
           ["+ add(r: VaultRecord)", "+ search(q): List<…>"]),
        cl(1, 0, "VaultRecord",
           ["# id: RecordId", "# title: String"],
           ["+ masked(): RecordView", "+ reveal(): Secret"]),
        cl(2, 0, "Category", ["- name: String"], ["+ rename(n: String): void"]),
        cl(3, 0, "TotpSecret", ["- secret: Secret", "- period: int"],
           ["+ code(at: Instant): String"]),
        cl(0, 1, "VaultState", stereotype="enumeration",
           values=["NotCreated", "SetupPending", "Locked", "Authenticating", "Unlocked",
                   "Locking"]),
        cl(1, 1, "WalletRecord", ["- network: String", "- secret: Secret"],
           ["+ revealSecret(): Secret"]),
        cl(2, 1, "Note", ["- text: Secret"], ["+ masked(): RecordView"]),
    ]),
    ("security — криптография и аутентификация", [
        cl(0, 0, "CryptoProvider", stereotype="interface",
           ops=["+ encrypt(p, k): byte[]", "+ decrypt(c, k): byte[]"]),
        cl(1, 0, "JceCryptoProvider", ["- transformation: String"],
           ["+ encrypt(…): byte[]", "+ decrypt(…): byte[]"]),
        cl(2, 0, "MasterPasswordVerifier", ["- crypto: CryptoProvider"],
           ["+ verify(pwd)", "+ enroll(pwd)"]),
        cl(4, 0, "Fido2Authenticator", stereotype="interface",
           ops=["+ requestAssertion(ch)"]),
        cl(5, 0, "UsbFido2Authenticator", ["- device: HidDevice"],
           ["+ requestAssertion(ch)"]),
    ]),
    ("infrastructure — хранение и интеграция", [
        cl(1, 0, "VaultRepository", stereotype="interface",
           ops=["+ load()", "+ save(s)"]),
        cl(2, 0, "FileVaultRepository", ["- path: Path"], ["+ load()", "+ save(s)"]),
        cl(0, 0, "WindowsSessionListener", ["- handler: LockHandler"],
           ["+ start(): void", "+ onSessionLock(e)"]),
        cl(3, 0, "ClipboardGuard", ["- ttl: Duration"],
           ["+ copy(s)", "+ clear(): void"]),
        cl(4, 0, "BrowserAutofillAdapter", ["- browser: String"], ["+ send(f): void"]),
        cl(5, 0, "BackupCodec", ["- crypto: CryptoProvider"],
           ["+ encode(v, pwd)", "+ validate(b)"]),
    ]),
]

HEAD_H = 0.22
LANE_H = {0: 0.12, 1: 0.30, 2: 0.22, 3: 0.26, 4: 0.24}
ROW_GAP = 0.26


def class_diagram() -> Page:
    """Диаграмма классов Guardian 1.0.

    Полосы-пакеты идут сверху вниз по направлению зависимостей. Колонки выбраны так,
    чтобы сервис, его порт и адаптер стояли друг под другом: тогда связи — короткие
    вертикали и горизонтали, а длинные маршруты остаются только у боковых коридоров.
    Заголовок пакета — «ушко» в левом верхнем углу: кромка полосы свободна для связей.
    """
    page = Page(A3_W, A3_H, "Диаграмма классов")
    page.sheet_frame()   # рамка листа, как в шаблоне Visio
    tops: list[tuple[float, float, float]] = []
    y = 0.26
    for idx, (title, items) in enumerate(BANDS):
        rows = sorted({c["row"] for c in items})
        row_h = {r: max(uml_class_height(c["name"], COL_W, stereotype=c["stereotype"],
                                         attrs=c["attrs"], ops=c["ops"], values=c["values"])
                        for c in items if c["row"] == r) for r in rows}
        lane_h = LANE_H[idx]
        body_h = sum(row_h.values()) + ROW_GAP * (len(rows) - 1)
        band_h = HEAD_H + lane_h + body_h + 0.05
        page.rect(FRAME_X, y, FRAME_W, band_h, fill=None, line="#000000", weight=0.0104)
        label = f"«package» {title}"
        tab_w = len(label) * 0.058 + 0.30
        # «ушко» ставится с той стороны полосы, где нет вертикальных связей
        tab_x = FRAME_X + FRAME_W - tab_w if idx == 2 else FRAME_X
        page.rect(tab_x, y, tab_w, HEAD_H, fill="#FFFFFF", line="#000000", weight=0.0087)
        page.rect(tab_x, y, tab_w, HEAD_H, fill=None, line=None, text=label, size=0.096)
        TABS.append((tab_x, y, tab_w, HEAD_H))
        row_top: dict[int, float] = {}
        cursor = y + HEAD_H + lane_h
        for r in rows:
            row_top[r] = cursor
            cursor += row_h[r] + ROW_GAP
        for c in items:
            uml_class(page, c["name"], col_c(c["col"]), row_top[c["row"]], COL_W, c["name"],
                      stereotype=c["stereotype"], attrs=c["attrs"], ops=c["ops"],
                      values=c["values"])
        tops.append((y, y + HEAD_H + lane_h, y + HEAD_H + lane_h * 0.5, band_h))
        y += band_h + BAND_GAP
    print(f"  нижняя граница диаграммы классов: {y - BAND_GAP:.2f} из {A3_H:.2f} дюйма")

    (f_ui, y_ui, l_ui, _h), (f_app, y_app, l_app, _h), (f_dom, y_dom, l_dom, _h), \
        (f_sec, y_sec, l_sec, _h), (f_inf, y_inf, l_inf, _h) = tops
    n = page.nodes

    def B(tag: str) -> Box:
        return n[tag]

    # ---------------------------------------------------------------- примечания
    page.obstacles = list(TABS)
    note(page, col_x(4) + 0.10, y_ui, 5.50,
         "Пакеты соответствуют модульной архитектуре ADR-0001: слой ui не обращается\n"
         "к domain напрямую — только через сервисы application (DES-CMP-001).\n"
         "Все секретные поля хранятся внутри домена как Secret (REQ-SEC-006).")
    note(page, col_x(6) + 0.02, y_app, 1.68,
         "Криптоалгоритмы и KDF —\nпредмет ADR-0002 (PoC).")
    note(page, col_x(3) + 0.02, y_sec, 1.94,
         "Адаптеры скрывают\nдетали Windows, FIDO2\nи браузера (REQ-PORT-001).\n"
         "Мастер-пароль проверяет\nMasterPasswordVerifier,\n"
         "второй фактор — assertion.")

    # ---------------------------------------------------------------- трассировка
    def col_gap(c: int) -> float:
        """Ось коридора справа от колонки c."""
        return col_x(c) + COL_W + COL_GAP / 2

    def face(box: Box, side: str, offset: float) -> tuple[float, float]:
        if side == "left":
            return (box.x, box.cy + offset)
        if side == "right":
            return (box.x + box.w, box.cy + offset)
        if side == "top":
            return (box.cx + offset, box.y)
        return (box.cx + offset, box.y + box.h)

    obstacles = [(b.x - 0.03, b.y - 0.03, b.w + 0.06, b.h + 0.06) for b in n.values()] \
        + list(page.obstacles)
    drawn: list[list[tuple[float, float]]] = []

    def draw(a_tag: str, b_tag: str, pts: list[tuple[float, float]], kind: str, **kw) -> None:
        page.draw_link(pts, kind=kind, name=(a_tag, b_tag), **kw)
        drawn.append(pts)

    def horiz(a_tag: str, b_tag: str, kind: str, *, dy: float = 0.20, **kw) -> None:
        """Горизонтальная связь между соседними блоками — на высоте заголовка."""
        a, b = B(a_tag), B(b_tag)
        ya, yb = a.y + dy, b.y + dy
        a_is_left = a.x < b.x
        pa = (a.x + a.w, ya) if a_is_left else (a.x, ya)
        pb = (b.x, yb) if a_is_left else (b.x + b.w, yb)
        draw(a_tag, b_tag, [pa, pb] if abs(ya - yb) < 1e-6 else
             [pa, ((pa[0] + pb[0]) / 2, ya), ((pa[0] + pb[0]) / 2, yb), pb], kind, **kw)

    def vert(a_tag: str, b_tag: str, kind: str, *, dx: float = 0.0, **kw) -> None:
        """Вертикальная связь между блоками одной колонки."""
        draw(a_tag, b_tag, [face(B(a_tag), "bottom", dx), face(B(b_tag), "top", dx)], kind, **kw)

    def gen(parent_tag: str, children: list[str], gap: float | None = None,
            spread: float = 0.30) -> None:
        """Обобщение по шаблону UML: у каждого ребёнка свой ствол с треугольником
        в нижнюю грань родителя; перекладина проходит между рядами полосы."""
        parent = B(parent_tag)
        top_child = min(B(c).y for c in children)
        trunk_y = (parent.y + parent.h + top_child) / 2 if gap is None else parent.y + parent.h + gap
        for i, child_tag in enumerate(children):
            child = B(child_tag)
            x_child = child.cx - spread
            off = parent.cx + (i - (len(children) - 1) / 2) * 2 * spread * 1.6
            pts = orthoroute._simplify([(x_child, child.y), (x_child, trunk_y),
                                        (off, trunk_y), (off, parent.y + parent.h)])
            draw(child_tag, parent_tag, pts, "gen")

    def lane_top(a_tag: str, a_off: float, b_tag: str, b_off: float, kind: str, **kw) -> None:
        """Связь по дорожке над блоками полосы (в обход промежуточных фигур)."""
        p, q = face(B(a_tag), "top", a_off), face(B(b_tag), "top", b_off)
        band_lane = min(B(a_tag).y, B(b_tag).y) - 0.10
        draw(a_tag, b_tag, orthoroute._simplify([p, (p[0], band_lane),
                                                 (q[0], band_lane), q]), kind, **kw)

    def routed(a_tag: str, a_side: str, a_off: float, b_tag: str, b_side: str, b_off: float,
               kind: str, **kw) -> None:
        """Длинная связь через боковой коридор листа."""
        pts = orthoroute.route(face(B(a_tag), a_side, a_off), a_side,
                               face(B(b_tag), b_side, b_off), b_side, obstacles,
                               x_lanes=tuple([0.18, 0.24, 4.94] + [col_gap(i) for i in range(6)]
                                             + [FRAME_X + FRAME_W + 0.20]),
                               y_lanes=tuple([l_ui, l_app, l_dom, l_sec, l_inf]
                                             + [f + 0.09 for f in (f_app, f_dom, f_sec, f_inf)]),
                               existing=drawn, cross_cost=25.0)
        draw(a_tag, b_tag, pts, kind, **kw)

    # ---------------------------------------------------------------- связи
    # ui: представление — модель представления; затем вход в сервис хранилища
    horiz("MainWindow", "VaultViewModel", "assoc", dy=0.26, mult_a="1", mult_b="1")
    routed("VaultViewModel", "bottom", 0.30, "VaultService", "top", 0.60, "dep")

    # application → domain
    vert("VaultService", "Vault", "assoc", dx=-0.10, mult_a="1", mult_b="1")
    vert("RecordService", "VaultRecord", "dep", dx=0.10)
    vert("TotpService", "TotpSecret", "dep", dx=0.22, label="code()",
         label_pos=(B("TotpSecret").cx + 0.22 + 0.34, f_dom - 0.14))

    # domain: перечисление, композиция, ассоциации и специализации
    vert("Vault", "VaultState", "assoc", dx=0.10, mult_a="1", mult_b="1")
    horiz("Vault", "VaultRecord", "compose", dy=0.60, mult_a="1", mult_b="0..*")
    horiz("VaultRecord", "Category", "assoc", dy=0.24, mult_a="0..*", mult_b="1")
    horiz("Category", "TotpSecret", "assoc", dy=0.62, mult_a="0..*", mult_b="0..1")
    gen("VaultRecord", ["WalletRecord", "Note"], spread=0.34)

    # security: реализации портов
    horiz("CryptoProvider", "JceCryptoProvider", "real", dy=0.24)
    horiz("Fido2Authenticator", "UsbFido2Authenticator", "real", dy=0.24)
    horiz("VaultRepository", "FileVaultRepository", "real", dy=0.24)

    # application → порты security: боковые коридоры
    routed("VaultService", "left", 0.30, "CryptoProvider", "left", 0.30, "dep")
    routed("VaultService", "right", 0.40, "Fido2Authenticator", "top", -0.40, "dep",
           label="assertion", label_pos=(B("Fido2Authenticator").cx - 0.40, f_sec - 0.14))

    # application → infrastructure: порт хранилища (левое поле листа, под полосами)
    vs, repo = B("VaultService"), B("VaultRepository")
    draw("VaultService", "VaultRepository",
         [(vs.x, vs.y + 0.62), (0.20, vs.y + 0.62), (0.20, f_inf - 0.10),
          (repo.cx, f_inf - 0.10), (repo.cx, repo.y)], "dep")

    # infrastructure → application: блокировка сеанса закрывает хранилище
    routed("WindowsSessionListener", "left", -0.10, "VaultService", "left", 0.52, "assoc",
           label="lock()", label_pos=(0.95, f_sec - 0.13))
    return page


def draw_generalizations(page: Page, parent: Box, children: list[Box], y_trunk: float) -> None:
    """Общий ствол обобщения: от родителя вверх, затем горизонталь и стрелки вниз."""
    x_stem = parent.cx - 0.45
    page.draw_link([(x_stem, parent.y), (x_stem, y_trunk)], kind="plain",
                   name=(parent_tag(page, parent), "trunk"))
    page.line([(x_stem, y_trunk), (max(c.cx for c in children), y_trunk)])
    for child in children:
        page.draw_link([(child.cx, y_trunk), (child.cx, child.y)], kind="gen",
                       name=("trunk", "child"))
        # закрашиваем общий отрезок ствола только один раз
        page.line([(child.cx, y_trunk), (child.cx, child.y)])


def parent_tag(page: Page, box: Box) -> str:
    for name, candidate in page.nodes.items():
        if candidate is box:
            return name
    return "?"


def report(page: Page) -> None:
    problems = orthoroute.audit(page)
    print(f"  пересечений связей: {orthoroute.crossings(page)}")
    if problems:
        print(f"  ВНИМАНИЕ: {len(problems)} замечаний к трассировке ({page.name}):")
        for p in problems[:40]:
            print("   ", p)
    else:
        print(f"  трассировка {page.name}: без замечаний")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    page = class_diagram()
    report(page)
    write_vsdx(OUT / "Диаграмма классов.vsdx", "Guardian 1.0 — диаграмма классов", [page])
    write_svg(OUT / "Диаграмма классов.svg", page)
    print("class diagram written")

    page = components_diagram()
    report(page)
    write_vsdx(OUT / "Диаграмма компонентов.vsdx", "Guardian 1.0 — диаграмма компонентов", [page])
    write_svg(OUT / "Диаграмма компонентов.svg", page)
    print("components diagram written")

    page = deployment_diagram()
    report(page)
    write_vsdx(OUT / "Диаграмма развертывания.vsdx", "Guardian 1.0 — диаграмма развёртывания", [page],
               template=TEMPLATE_DEPLOYMENT)
    write_svg(OUT / "Диаграмма развертывания.svg", page)
    print("deployment diagram written")

    # пакеты .vsdx проверяем теми же условиями, что и Visio
    import vsdxcheck
    bad = 0
    for path in sorted(OUT.glob("*.vsdx")):
        problems = vsdxcheck.check(path)
        if problems:
            bad += len(problems)
            print(f"  ВНИМАНИЕ: {path.name} — пакет не откроется в Visio:")
            for problem in problems[:20]:
                print("   ", problem)
    print("  пакеты .vsdx: " + ("без замечаний" if not bad else f"{bad} замечаний"))




# ============================================================ диаграмма компонентов
GROUPS = [
    ("Vault, MFA и блокировка",
     ["VaultService", "JceCryptoProvider", "UsbFido2Authenticator",
      "WindowsSessionListener", "ClipboardGuard"]),
    ("Записи и хранение", ["RecordService", "FileVaultRepository"]),
    ("Резервное копирование", ["BackupService", "BackupCodec"]),
    ("Автозаполнение", ["AutofillService", "BrowserAutofillAdapter"]),
    ("TOTP и генератор", ["TotpService", "PasswordGenerator"]),
]


def components_diagram() -> Page:
    """Диаграмма компонентов: пять функциональных групп, фасад, внешние системы."""
    page = Page(A3_W, A3_H, "Диаграмма компонентов")
    page.sheet_frame()   # рамка листа, как в шаблоне Visio
    n_cols = len(GROUPS)
    cw = 2.72
    gap = (15.42 - n_cols * cw) / (n_cols - 1)
    col_xs = [0.56 + i * (cw + gap) for i in range(n_cols)]
    ch = 0.70
    row_step = 1.06

    def comp_dir(name: str) -> int:
        """Колонка, в которой находится компонент."""
        for gi, (_t, members) in enumerate(GROUPS):
            if name in members:
                return gi
        return 0

    # ---------- уровень клиента
    page.rect(0.36, 0.30, 15.78, 1.18, fill=None, line="#000000", weight=0.0087)
    page.rect(0.36, 0.30, 2.30, 0.23, fill="#FFFFFF", line="#000000")
    page.rect(0.36, 0.30, 2.30, 0.23, fill=None, line=None,
              text="«subsystem» Guardian.Client", size=0.096)
    component(page, "ui", 1.20, 0.66, 2.45, ch, "GuardianUI (Swing)", fill="#FFFFFF")
    component(page, "viewmodel", 5.60, 0.66, 2.45, ch, "VaultViewModel", fill="#FFFFFF")
    note(page, 9.60, 0.50, 6.35,
         "Компоненты соответствуют DES-CMP-001: ui зависит только от VaultViewModel,\n"
         "сервисы — от интерфейсов инфраструктуры; конкретные адаптеры подставляются\n"
         "при сборке (инъекция зависимостей).")

    # ---------- слой приложения (фасад)
    y_facade = 1.72
    page.rect(0.36, y_facade, 15.78, 1.34, fill=None, line="#000000", weight=0.0087)
    page.rect(0.36, y_facade, 3.05, 0.23, fill="#FFFFFF", line="#000000")
    page.rect(0.36, y_facade, 3.05, 0.23, fill=None, line=None,
              text="«subsystem» Guardian.Desktop", size=0.096)
    component(page, "app", 0.96, y_facade + 0.44, 4.55, ch, "ApplicationServices")
    note(page, 6.05, y_facade + 0.40, 4.90,
         "Фасад проверяет состояние хранилища\nи маршрутизирует команды. Событие\n"
         "блокировки сеанса (WindowsSessionListener)\nи очистка буфера (ClipboardGuard)\n"
         "вызывают VaultService.lock().")

    # ---------- колонки «сервис + его зависимости»
    y_services = 3.86
    for gi, (title, members) in enumerate(GROUPS):
        page.rect(col_xs[gi] - 0.06, y_services - 0.36, cw + 0.10, 0.22, fill=None, line=None,
                  text=title, size=0.096, bold=True, align="left")
        for ri, name in enumerate(members):
            y = y_services + ri * row_step
            page.nodes[name] = component(page, name, col_xs[gi], y, cw, ch, name)

    # ---------- внешние системы (по одной на колонку)
    y_ext = 9.02
    ext = {}
    for tag, col, w, text in [
        ("key", 0, 2.86, "«device»\nUSB-ключ FIDO2/WebAuthn"),
        ("fs", 1, 2.86, "«device»\nФайловая система /\nвнешний накопитель"),
        ("browser", 3, 2.86, "«system»\nБраузер Windows\n(утверждённый)"),
        ("win", 4, 2.86, "«system»\nWindows 10+\n(сеанс, буфер обмена)"),
    ]:
        x = col_xs[col] + cw / 2 - w / 2
        page.rect(x, y_ext, w, 0.92, fill="#FFFFFF")
        page.rect(x, y_ext, w, 0.92, fill=None, line=None, text=text, size=FONT_BODY)
        ext[tag] = Box(x, y_ext, w, 0.92)

    n = page.nodes

    def ortho(a: Box, b: Box, *, sa: str, sb: str, stub: float = 0.09,
              xa: float = 0.0, xb: float = 0.0):
        """Ортогональная ломаная между гранями двух фигур (xa/xb — сдвиг точки вдоль грани)."""
        def point(box: Box, side: str, off: float = 0.0) -> tuple[float, float]:
            if side == "left":
                return (box.x, box.cy + off)
            if side == "right":
                return (box.x + box.w, box.cy + off)
            if side == "top":
                return (box.cx + off, box.y)
            return (box.cx + off, box.y + box.h)

        sx, sy = point(a, sa, xa)
        ex, ey = point(b, sb, xb)
        vx = {"left": -stub, "right": stub, "top": 0.0, "bottom": 0.0}[sa]
        vy = {"top": -stub, "bottom": stub, "left": 0.0, "right": 0.0}[sa]
        vxb = {"left": -stub, "right": stub, "top": 0.0, "bottom": 0.0}[sb]
        vyb = {"top": -stub, "bottom": stub, "left": 0.0, "right": 0.0}[sb]
        pts = [(sx, sy), (sx + vx, sy + vy)]
        if sa in ("left", "right") and sb in ("left", "right"):
            mid = (sx + ex) / 2
            pts += [(mid, sy + vy), (mid, ey + vyb)]
        elif sa in ("top", "bottom") and sb in ("top", "bottom"):
            mid = (sy + ey) / 2
            pts += [(sx + vx, mid), (ex + vxb, mid)]
        elif sa in ("left", "right"):
            pts.append((sx + vx, ey + vyb))
        else:
            pts.append((ex + vxb, sy + vy))
        pts += [(ex + vxb, ey + vyb), (ex, ey)]
        cleaned = []
        for p in pts:
            if not cleaned or abs(cleaned[-1][0] - p[0]) > 1e-4 or abs(cleaned[-1][1] - p[1]) > 1e-4:
                cleaned.append(p)
        return cleaned

    # клиент → фасад
    page.draw_link(ortho(n["ui"], n["viewmodel"], sa="right", sb="left"), kind="assoc",
                   mult_a="1", mult_b="1", name=("GuardianUI", "VaultViewModel"))
    page.draw_link(ortho(n["viewmodel"], n["app"], sa="bottom", sb="top"), kind="dep",
                   name=("VaultViewModel", "ApplicationServices"))

    # фасад → сервисы: общая шина зависимостей
    bus_y = y_facade + 1.46
    start_x = n["app"].cx
    first = n[GROUPS[0][1][0]].cx
    last = n[GROUPS[-1][1][0]].cx
    page.line([(start_x, n["app"].y + n["app"].h), (start_x, bus_y)], dash=True)
    page.line([(first, bus_y), (last, bus_y)], dash=True)
    for title, members in GROUPS:
        svc = n[members[0]]
        page.line([(svc.cx, bus_y), (svc.cx, svc.y)], dash=True)
        page.arrow_head((svc.cx, svc.y), (svc.cx, bus_y), kind="open")

    LOLLI = {
        "JceCryptoProvider": "«ICryptoProvider»",
        "UsbFido2Authenticator": "«IFido2Authenticator»",
        "FileVaultRepository": "«IVaultRepository»",
        "BrowserAutofillAdapter": "«IAutofillTransport»",
    }

    # сервис → его зависимости (вертикально внутри колонки)
    for title, members in GROUPS:
        for upper, lower in zip(members, members[1:]):
            if title.startswith("Vault"):
                continue
            off = -0.96 if lower in LOLLI else 0.0
            page.draw_link(ortho(n[upper], n[lower], sa="bottom", sb="top", xa=off, xb=off),
                           kind="dep", name=(upper, lower))
    page.draw_link(ortho(n["VaultService"], n["JceCryptoProvider"], sa="bottom", sb="top",
                         xa=-0.96, xb=-0.96),
                   kind="dep", name=("VaultService", "JceCryptoProvider"))
    # второй адаптер той же колонки — связь справа, в обход первого
    a, b = n["VaultService"], n["UsbFido2Authenticator"]
    xs = a.x + a.w + 0.16
    page.draw_link([(a.x + a.w, a.cy), (xs, a.cy), (xs, b.cy), (b.x + b.w, b.cy)],
                   kind="dep", name=("VaultService", "UsbFido2Authenticator"))

    # событие блокировки сеанса: слушатель уведомляет VaultService по левому полю
    wsl = n["WindowsSessionListener"]
    vs = n["VaultService"]
    page.draw_link([(wsl.x + wsl.w, wsl.cy), (3.62, wsl.cy), (3.62, vs.cy + 0.20),
                    (vs.x + vs.w, vs.cy + 0.20)],
                   kind="dep", name=("WindowsSessionListener", "VaultService"))

    # внешние системы: горизонтальная линия под адаптерами, затем вертикаль вниз
    # каждая линия идёт от своего адаптера вниз и входит в свой внешний узел сверху;
    # файловые адаптеры — в общий узел «Файловая система» с разными точками входа
    def to_external(points, ext_tag: str, label: str, label_at) -> None:
        page.draw_link(points, kind="assoc", name=(points[0], ext_tag))
        page.label(label_at[0], label_at[1], label, size=FONT_SMALL, w=2.1)

    key = ext["key"]
    usb = n["UsbFido2Authenticator"]
    xu = 0.30
    to_external([(usb.x, usb.cy), (xu, usb.cy), (xu, key.y + 0.24),
                 (key.x, key.y + 0.24)],
                "key", "CTAP2 / HID", (key.x + 0.22, key.y - 0.16))

    fs = ext["fs"]
    fv = n["FileVaultRepository"]
    bk = n["BackupCodec"]
    to_external([(fv.x + 0.55, fv.y + fv.h), (fv.x + 0.55, fs.y - 0.44),
                 (fs.x + fs.w * 0.30, fs.y - 0.44), (fs.x + fs.w * 0.30, fs.y)],
                "fs", "файл vault", (fv.x + 0.55 + 0.62, fs.y - 0.52))
    to_external([(bk.x + 0.60, bk.y + bk.h), (bk.x + 0.60, fs.y - 0.22),
                 (fs.x + fs.w * 0.74, fs.y - 0.22), (fs.x + fs.w * 0.74, fs.y)],
                "fs", "файл Guardian", (bk.x - 0.60, fs.y - 0.30))

    br = ext["browser"]
    ba = n["BrowserAutofillAdapter"]
    lane_br = br.y - 0.30
    to_external([(ba.cx, ba.y + ba.h), (ba.cx, lane_br), (br.cx, lane_br), (br.cx, br.y)],
                "browser", "локальный протокол", (br.cx + 0.80, lane_br - 0.12))

    win = ext["win"]
    cg = n["ClipboardGuard"]
    # буфер обмена: линия идёт под рядом внешних узлов и входит в узел Windows слева
    lane_bottom = 10.04
    to_external([(cg.x + cg.w, cg.cy - 0.26), (3.48, cg.cy - 0.26), (3.48, lane_bottom),
                 (win.x - 0.18, lane_bottom), (win.x - 0.18, win.cy), (win.x, win.cy)],
                "win", "Clipboard API", (win.x + 0.10, win.y + win.h + 0.12))

    # предоставляемые интерфейсы («леденцы»)
    # «леденец» ставится на линию зависимости, в её середине, и подписывается рядом
    for tag, iface in LOLLI.items():
        b = n[tag]
        bx = b.x + 0.40
        page.circle(bx, b.y - 0.10, 0.072)
        page.label(bx + 0.62, b.y - 0.21, iface, size=FONT_SMALL, w=1.05, align="left")

    # ---------- условные обозначения
    page.rect(0.40, 10.12, 9.40, 1.02, fill=None, line="#000000", weight=0.0087)
    page.rect(0.40, 10.12, 1.75, 0.23, fill="#FFFFFF", line="#000000")
    page.rect(0.40, 10.12, 1.75, 0.23, fill=None, line=None, text="Условные обозначения",
              size=0.096)
    page.rect(0.65, 10.47, 0.45, 0.30, fill="#FFFFFF", line="#000000", weight=0.0087)
    page.rect(0.42, 10.54, 0.12, 0.07, fill="#FFFFFF", line="#000000", weight=0.0087)
    page.rect(0.42, 10.68, 0.12, 0.07, fill="#FFFFFF", line="#000000", weight=0.0087)
    page.rect(1.20, 10.45, 3.10, 0.36, fill=None, line=None,
              text="«component» — компонент; зависимости показаны\nпунктирной стрелкой", size=FONT_SMALL,
              align="left")
    page.circle(0.85, 10.94, 0.065)
    page.line([(0.85, 10.87), (0.85, 10.80)])
    page.rect(1.20, 10.84, 3.10, 0.22, fill=None, line=None,
              text="предоставляемый интерфейс («леденец»)", size=FONT_SMALL, align="left")
    page.rect(4.55, 10.44, 5.05, 0.60, fill=None, line=None,
              text="«subsystem» — подсистема (уровень развёртывания логики);\n"
                   "«device»/«system» — внешние узлы, с которыми компоненты\n"
                   "взаимодействуют через локальные интерфейсы Windows.",
              size=FONT_SMALL, align="left")
    return page


# =========================================================== диаграмма развёртывания
def deployment_diagram() -> Page:
    page = Page(A3_W, A3_H, "Диаграмма развёртывания")
    page.sheet_frame()   # рамка листа, как в шаблоне Visio
    D = 0.20

    # ------------------------------------------------ рабочая станция
    ws_x, ws_y, ws_w, ws_h = 0.55, 0.62, 10.30, 7.30
    node3d(page, "ws", ws_x, ws_y, ws_w, ws_h, "Рабочая станция пользователя",
           stereotype="device", depth=D, subtitle="Windows 10 или новее, x64", title_h=0.62)

    # ------------------------------------------------ среда выполнения Java
    jre_x, jre_y, jre_w, jre_h = ws_x + 0.30, ws_y + 0.78, ws_w - 0.60, 4.62
    node3d(page, "jre", jre_x, jre_y, jre_w, jre_h, "JRE 21 (Temurin LTS)",
           stereotype="executionEnvironment", depth=0.0, subtitle="java -jar Guardian.jar",
           title_h=0.62)

    # ------------------------------------------------ артефакт Guardian.jar
    art_x, art_y, art_w, art_h = jre_x + 0.30, jre_y + 0.92, jre_w - 0.62, 3.32
    page.rect(art_x, art_y, art_w, art_h, fill="#FFFFFF")
    page.rect(art_x, art_y + 0.05, art_w, 0.30, fill=None, line=None,
              text="«artifact» Guardian.jar — модульный монолит (ADR-0001)", size=FONT_BODY)
    page.line([(art_x + 0.10, art_y + 0.38), (art_x + art_w - 0.10, art_y + 0.38)], weight=0.0065)

    # модули внутри артефакта
    mods = [
        ("«package» ui", ["GuardianUI (Swing)", "VaultViewModel"], art_x + 0.18, 2.50),
        ("«package» application", ["ApplicationServices", "VaultService", "RecordService",
                                   "BackupService, AutofillService", "TotpService, PasswordGenerator"],
         art_x + 2.88, 3.05),
        ("«package» security", ["JceCryptoProvider", "UsbFido2Authenticator",
                                "MasterPasswordVerifier"], art_x + 6.13, 2.85),
    ]
    mod_top = art_y + 0.46
    for title, body, x, w in mods:
        h = art_h - 0.62
        page.rect(x, mod_top, w, h, fill="#FFFFFF")
        page.rect(x, mod_top, w, 0.26, fill=None, line="#000000", weight=0.0087)
        page.rect(x, mod_top, w, 0.26, fill=None, line=None, text=title, size=0.096)
        page.rect(x + 0.07, mod_top + 0.32, w - 0.14, h - 0.42, fill=None, line=None,
                  text="\n".join(body), size=FONT_SMALL, align="left")
    # infrastructure — полосой под модулями
    page.rect(art_x + 0.18, mod_top + art_h - 0.90, art_w - 0.36, 0.58, fill="#FFFFFF")
    page.rect(art_x + 0.18, mod_top + art_h - 0.90, 2.02, 0.22, fill=None, line=None,
              text="«package» infrastructure", size=0.096, align="left")
    page.rect(art_x + 2.30, mod_top + art_h - 0.86, art_w - 2.55, 0.22, fill=None, line=None,
              text="FileVaultRepository · BackupCodec · ClipboardGuard · WindowsSessionListener · "
                   "BrowserAutofillAdapter", size=0.086, align="left")

    # ------------------------------------------------ локальный диск
    disk_y = ws_y + 5.62
    page.rect(ws_x + 0.42, disk_y, ws_w - 0.84, 1.42, fill="#FFFFFF")
    page.rect(ws_x + 0.42, disk_y, ws_w - 0.84, 0.26, fill=None, line=None,
              text="«device» Локальный диск (NTFS)", size=FONT_BODY, align="left")
    page.rect(ws_x + 0.60, disk_y + 0.36, 3.45, 0.92, fill="#FFFFFF", line="#000000",
              weight=0.0087)
    page.rect(ws_x + 0.60, disk_y + 0.36, 3.45, 0.24, fill=None, line=None,
              text="«artifact» vault.gvault", size=0.096)
    page.rect(ws_x + 0.60, disk_y + 0.62, 3.45, 0.60, fill=None, line=None,
              text="зашифрованное хранилище записей, категорий,\nзаметок и wallet-secrets",
              size=FONT_SMALL)
    page.rect(ws_x + 4.30, disk_y + 0.36, ws_w - 4.95, 0.92, fill="#FFFFFF", line="#000000",
              weight=0.0087)
    page.rect(ws_x + 4.30, disk_y + 0.36, ws_w - 4.95, 0.24, fill=None, line=None,
              text="«artifact» backup-*.gvb", size=0.096)
    page.rect(ws_x + 4.30, disk_y + 0.62, ws_w - 4.95, 0.60, fill=None, line=None,
              text="резервная копия Guardian; создаётся\nBackupCodec по команде пользователя",
              size=FONT_SMALL)

    # ------------------------------------------------ внешние узлы
    ex_x, ex_w = 11.55, 4.35
    node3d(page, "key", ex_x, 0.95, ex_w, 1.20, "USB-ключ FIDO2/WebAuthn",
           stereotype="device", depth=D, subtitle="второй фактор разблокировки")
    node3d(page, "browser", ex_x, 2.70, ex_w, 1.20, "Браузер Windows",
           stereotype="device", depth=D, subtitle="утверждённый владельцем продукта")
    node3d(page, "drive", ex_x, 4.45, ex_w, 1.20, "Внешний накопитель",
           stereotype="device", depth=D, subtitle="хранение резервной копии")
    node3d(page, "winsession", ex_x, 6.20, ex_w, 1.05, "Windows: сеанс и буфер",
           stereotype="system", depth=D, subtitle="блокировка, выход, очистка")

    # ------------------------------------------------ линии связи с протоколами
    def link(a, b, label, pos, *mid):
        """Ортогональная линия связи: горизонталь — вертикаль — горизонталь."""
        x1, y1 = a
        x2, y2 = b
        if mid:
            points = [a, *mid, b]
        elif abs(y1 - y2) < 1e-6:
            points = [a, b]
        else:
            xm = (x1 + x2) / 2
            points = [a, (xm, y1), (xm, y2), b]
        page.line(points)
        page.label(pos[0], pos[1], label, size=FONT_SMALL, w=2.5)

    link((ws_x + ws_w, ws_y + 1.45), (ex_x, 1.62), "«USB HID / CTAP2»", (11.10, 1.28))
    link((ws_x + ws_w, ws_y + 3.05), (ex_x, 3.35), "«native messaging»", (11.10, 3.02))
    link((ws_x + ws_w, ws_y + 4.95), (ex_x, 5.10), "«файловый ввод-вывод»", (11.05, 4.72))
    link((ws_x + ws_w, ws_y + 6.55), (ex_x, 6.72), "«Win32 API»", (11.15, 6.34))

    # ------------------------------------------------ пояснения и легенда
    note(page, 0.60, 8.30, 7.55,
         "Развёртывание локальное: серверная часть и сетевые сервисы отсутствуют.\n"
         "Единственный исполняемый артефакт Guardian.jar запускается в JRE 21;\n"
         "FIDO2-ключ, браузер, диск и Windows-сеанс — внешние узлы, с которыми\n"
         "приложение взаимодействует через локальные интерфейсы (DES-DEP-001).")
    note(page, 8.50, 8.30, 7.40,
         "Версия JDK и библиотек фиксируется сборкой (REQ-BUILD-001); перенос на другой\n"
         "компьютер выполняется копированием jar и восстановлением vault из копии\n"
         "(REQ-FUNC-008). Сетевые протоколы и blockchain/RPC не используются\n"
         "(CON-05, REQ-AVAIL-001).")
    page.rect(0.60, 9.95, 15.30, 1.28, fill=None, line="#000000", weight=0.0087)
    page.rect(0.60, 9.95, 2.05, 0.23, fill="#FFFFFF", line="#000000")
    page.rect(0.60, 9.95, 2.05, 0.23, fill=None, line=None, text="Условные обозначения",
              size=0.096)
    page.polygon([(0.85, 10.62), (0.97, 10.50), (1.75, 10.50), (1.63, 10.62)], fill="#FFFFFF",
                 weight=0.0087)
    page.polygon([(1.63, 10.62), (1.75, 10.50), (1.75, 10.98), (1.63, 11.10)], fill="#FFFFFF",
                 weight=0.0087)
    page.rect(0.85, 10.62, 0.78, 0.48, fill="#FFFFFF", weight=0.0087)
    page.rect(2.15, 10.52, 5.00, 0.44, fill=None, line=None,
              text="«device» / «executionEnvironment» — узел развёртывания;\n"
                   "«artifact» — размещаемый в узле файл.", size=FONT_SMALL, align="left")
    page.line([(2.15, 11.10), (2.75, 11.10)])
    page.rect(2.90, 10.98, 4.25, 0.24, fill=None, line=None,
              text="линия связи с указанием протокола", size=FONT_SMALL, align="left")
    page.rect(7.55, 10.48, 4.05, 0.62, fill=None, line=None,
              text="Вложенность отражает физическое\nразмещение: узел → среда выполнения →\n"
                   "артефакт → модули.", size=FONT_SMALL, align="left")
    page.rect(11.75, 10.48, 3.95, 0.62, fill=None, line=None,
              text="Внешние узлы показаны справа в том же\nпорядке, что и линии связи\n"
                   "(сверху вниз).", size=FONT_SMALL, align="left")
    return page


def col_or(box: Box) -> float:
    return box.cx

if __name__ == "__main__":
    main()
