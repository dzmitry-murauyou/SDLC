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
from vsdxpkg import write_svg, write_vsdx  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "lab6" / "diagrams"

A3_W, A3_H = 16.5354, 11.6929

# =============================================================== вёрстка классов
FRAME_X = 0.32
FRAME_W = 15.87
COL_W = 1.90
COL_GAP = 0.30
COL_X0 = 0.60
TAB_H = 0.23
BAND_PAD_TOP = 0.05
BAND_PAD_BOT = 0.05
BAND_GAP = 0.26

BIG = 1e6  # «до края»: перегрузка Box координат не требуется


def col_x(index: int) -> float:
    return COL_X0 + index * (COL_W + COL_GAP)


def col_c(index: int) -> float:
    return col_x(index) + COL_W / 2


def gap_x(index: int) -> float:
    """Осевая линия свободного коридора между колонками index и index+1."""
    return col_x(index) + COL_W + COL_GAP / 2


def band(page: Page, y: float, h: float, name: str, *, stereotype: str = "package") -> float:
    """Рамка пакета UML; ярлык — «ушком» над рамкой. Возвращает Y верха рамки."""
    tab_w = max(1.75, len(name) * 0.056 + 0.66)
    page.rect(FRAME_X, y, FRAME_W, h, fill=None, line="#000000", weight=0.0104)
    page.rect(FRAME_X, y - TAB_H, tab_w, TAB_H, fill="#FFFFFF", line="#000000")
    page.rect(FRAME_X, y - TAB_H, tab_w, TAB_H, fill=None, line=None,
              text=f"«{stereotype}» {name}", size=0.098)
    return y


def note(page: Page, x: float, y: float, w: float, text: str) -> Box:
    lines = text.split("\n")
    height = text_height(len(lines), FONT_SMALL) + 0.17
    fold = 0.18
    page.polygon([(x, y), (x + w - fold, y), (x + w, y + fold), (x + w, y + height), (x, y + height)],
                 fill="#FFFFFF")
    page.line([(x + w - fold, y), (x + w - fold, y + fold), (x + w, y + fold)])
    page.rect(x + 0.05, y + 0.05, w - 0.10, height - 0.10, fill=None, line=None,
              text=text, size=FONT_SMALL, align="left")
    return Box(x, y, w, height)


def cl(col: int, name: str, attrs=None, ops=None, values=None, stereotype=None) -> dict:
    return dict(col=col, name=name, attrs=attrs or [], ops=ops or [], values=values,
                stereotype=stereotype)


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
        y += band_h + BAND_GAP
    print(f"  нижняя граница диаграммы классов: {y - BAND_GAP:.2f} из {A3_H:.2f} дюйма")
    return result


def class_diagram() -> Page:
    bands = [
        ("ui — представление", [
            cl(0, "MainWindow",
               ["- owner: VaultViewModel", "- state: WindowState"],
               ["+ onUnlockRequested(): void", "+ onLockRequested()",
                "+ render(v: VaultView): void"]),
            cl(1, "VaultViewModel",
               ["- records: List<RecordView>", "- selected: RecordView", "- state: VaultState"],
               ["+ unlock(pwd: char[]): void", "+ lock(): void", "+ reveal(id): Secret"]),
        ]),
        ("application — сервисы приложения", [
            cl(0, "VaultService",
               ["- vault: Vault", "- state: VaultState", "- repo: VaultRepository"],
               ["+ create(pwd: char[]): void", "+ unlock(pwd, a): void", "+ lock(): void"]),
            cl(1, "RecordService",
               ["- vault: Vault", "- audit: AuditLog"],
               ["+ create(d): RecordId", "+ update(id, d): void", "+ find(q): List<VaultRecord>"]),
            cl(2, "BackupService",
               ["- codec: BackupCodec", "- vault: Vault"],
               ["+ export(p: Path): void", "+ restore(p): Report"]),
            cl(3, "AutofillService",
               ["- adapter: AutofillPort", "- vault: Vault"],
               ["+ fill(id, o): void", "+ checkOrigin(a, b): bool"]),
            cl(4, "TotpService",
               ["- clock: Clock", "- vault: Vault"],
               ["+ currentCode(s): String", "+ remaining(): int"]),
            cl(5, "PasswordGenerator",
               ["- random: SecureRandom"],
               ["+ generate(cfg): String"]),
        ]),
        ("domain — модель предметной области", [
            cl(0, "Vault",
               ["- id: UUID", "- createdAt: Instant", "- state: VaultState"],
               ["+ add(r: VaultRecord): void", "+ remove(id): void", "+ search(q): List<…>"]),
            cl(1, "VaultRecord",
               ["# id: RecordId", "# title: String", "# login: String", "# source: Origin"],
               ["+ masked(): RecordView", "+ reveal(): Secret"]),
            cl(2, "WalletRecord",
               ["- network: String", "- meta: Map", "- secret: Secret"],
               ["+ revealSecret(): Secret", "+ clearSecret(): void"]),
            cl(3, "Note",
               ["- text: Secret"],
               ["+ masked(): RecordView"]),
            cl(4, "Category",
               ["- name: String", "- color: Color"],
               ["+ rename(n: String): void"]),
            cl(5, "TotpSecret",
               ["- secret: Secret", "- digits: int", "- period: int"],
               ["+ code(at: Instant): String"]),
            cl(6, "VaultState", stereotype="enumeration",
               values=["NotCreated", "SetupPending", "Locked", "Authenticating", "Unlocked",
                       "Locking"]),
        ]),
        ("security — криптография и аутентификация", [
            cl(0, "CryptoProvider", stereotype="interface",
               ops=["+ encrypt(p, k): byte[]", "+ decrypt(c, k): byte[]",
                    "+ deriveKey(p, s): SecretKey"]),
            cl(1, "JceCryptoProvider",
               ["- transformation: String", "- kdf: String"],
               ["+ encrypt(...): byte[]", "+ decrypt(...): byte[]"]),
            cl(2, "Fido2Authenticator", stereotype="interface",
               ops=["+ requestAssertion(ch): …", "+ isRegistered(k): boolean"]),
            cl(3, "UsbFido2Authenticator",
               ["- device: HidDevice", "- timeout: Duration"],
               ["+ requestAssertion(ch): …"]),
            cl(4, "MasterPasswordVerifier",
               ["- crypto: CryptoProvider"],
               ["+ verify(pwd: char[]): bool", "+ enroll(pwd): Verifier"]),
        ]),
        ("infrastructure — хранение и интеграция", [
            cl(0, "WindowsSessionListener",
               ["- handler: LockHandler"],
               ["+ start(): void", "+ onSessionLock(e): void"]),
            cl(1, "VaultRepository", stereotype="interface",
               ops=["+ load(): VaultSnapshot", "+ save(s): void"]),
            cl(2, "FileVaultRepository",
               ["- path: Path", "- crypto: CryptoProvider"],
               ["+ load(): VaultSnapshot", "+ save(s): void"]),
            cl(3, "BackupCodec",
               ["- crypto: CryptoProvider"],
               ["+ encode(v, pwd): byte[]", "+ validate(b): boolean"]),
            cl(4, "BrowserAutofillAdapter",
               ["- browser: String"],
               ["+ send(f): void"]),
            cl(5, "ClipboardGuard",
               ["- ttl: Duration"],
               ["+ copy(s: Secret): void", "+ clear(): void"]),
        ]),
    ]

    page = Page(A3_W, A3_H, "Диаграмма классов")
    tops = lay_out_bands(page, bands, y_start=0.52,
                         pad_top={2: 0.74, 3: 0.28})
    (f_ui, y_ui), (f_app, y_app), (f_dom, y_dom), (f_sec, y_sec), (f_inf, y_inf) = tops
    n = page.nodes

    def B(tag: str) -> Box:
        return n[tag]

    LANE1, LANE2, LANE3 = 0.20, 0.32, 0.44

    # ------------------------------------------------------------- ui
    page.connect(B("MainWindow"), B("VaultViewModel"), kind="assoc",
                 start=(B("MainWindow").x + B("MainWindow").w, B("MainWindow").y + 0.26),
                 end=(B("VaultViewModel").x, B("VaultViewModel").y + 0.26),
                 mult_a="1", mult_b="1")
    page.connect(B("VaultViewModel"), B("VaultService"), kind="dep",
                 start=(col_c(1) - 0.58, B("VaultViewModel").y + B("VaultViewModel").h),
                 end=(col_c(0) + 0.58, B("VaultService").y))

    # ------------------------------------------------- app → domain
    page.connect(B("VaultService"), B("Vault"), kind="assoc", side_a="bottom", side_b="top",
                 mult_a="1", mult_b="1")
    page.connect(B("RecordService"), B("VaultRecord"), kind="dep", side_a="bottom", side_b="top")

    # ------------------------------------------------------------- domain
    page.connect(B("Vault"), B("VaultRecord"), kind="compose",
                 start=(B("Vault").x + B("Vault").w, B("VaultRecord").cy),
                 end=(B("VaultRecord").x, B("VaultRecord").cy),
                 mult_a="1", mult_b="0..*")
    # обобщение: VaultRecord → WalletRecord / Note (общий ствол над полосой)
    trunk = y_dom - 0.11
    page.connect(B("VaultRecord"), B("WalletRecord"), kind="gen",
                 start=(col_c(1) - 0.45, B("VaultRecord").y),
                 end=(col_c(2) - 0.45, B("WalletRecord").y),
                 ps=[(col_c(1) - 0.45, trunk), (col_c(2) - 0.45, trunk)])
    page.connect(B("VaultRecord"), B("Note"), kind="gen",
                 start=(col_c(1) - 0.45, B("VaultRecord").y),
                 end=(col_c(3) - 0.45, B("Note").y),
                 ps=[(col_c(1) - 0.45, trunk), (col_c(3) - 0.45, trunk)])
    # ассоциации внутри предметной области — по «дорожкам» над блоками
    page.connect(B("Vault"), B("VaultState"), kind="assoc",
                 start=(col_c(0) - 0.62, B("Vault").y),
                 end=(col_c(6) - 0.62, B("VaultState").y),
                 ps=[(col_c(0) - 0.62, y_dom - 0.70), (col_c(6) - 0.62, y_dom - 0.70)],
                 mult_a="1", mult_b="1")
    page.connect(B("VaultRecord"), B("Category"), kind="assoc",
                 start=(col_c(1) + 0.60, B("VaultRecord").y),
                 end=(col_c(4) + 0.60, B("Category").y),
                 ps=[(col_c(1) + 0.62, y_dom - 0.55), (col_c(4) + 0.62, y_dom - 0.55)],
                 mult_a="0..*", mult_b="1")
    page.connect(B("VaultRecord"), B("TotpSecret"), kind="assoc",
                 start=(col_c(1) - 0.60, B("VaultRecord").y),
                 end=(col_c(5) - 0.60, B("TotpSecret").y),
                 ps=[(col_c(1) - 0.60, y_dom - 0.42), (col_c(5) - 0.60, y_dom - 0.42)],
                 mult_a="0..*", mult_b="0..1")

    # ------------------------------------------------- application → security
    page.connect(B("VaultService"), B("CryptoProvider"), kind="dep",
                 start=(B("VaultService").x, B("VaultService").cy + 0.30),
                 end=(B("CryptoProvider").x, B("CryptoProvider").cy),
                 ps=[(LANE1, B("VaultService").cy + 0.30), (LANE1, B("CryptoProvider").cy)])
    page.connect(B("VaultService"), B("Fido2Authenticator"), kind="dep",
                 start=(B("VaultService").x + B("VaultService").w, B("VaultService").cy - 0.25),
                 end=(col_c(2) - 0.45, B("Fido2Authenticator").y),
                 ps=[(gap_x(0), B("VaultService").cy - 0.25),
                     (gap_x(0), y_sec - 0.14), (col_c(2) - 0.45, y_sec - 0.14)],
                 label="assertion", label_pos=(col_c(1) + 0.35, y_sec - 0.26))

    # ------------------------------------------------------- реализации
    page.connect(B("CryptoProvider"), B("JceCryptoProvider"), kind="real")
    page.connect(B("Fido2Authenticator"), B("UsbFido2Authenticator"), kind="real")
    page.connect(B("VaultRepository"), B("FileVaultRepository"), kind="real")

    # ---------------------------------------------- application ↔ infrastructure
    page.connect(B("VaultService"), B("VaultRepository"), kind="dep",
                 start=(B("VaultService").x, B("VaultService").cy + 0.10),
                 end=(B("VaultRepository").x, B("VaultRepository").cy),
                 ps=[(LANE2, B("VaultService").cy + 0.10), (LANE2, B("VaultRepository").cy)])
    page.connect(B("WindowsSessionListener"), B("VaultService"), kind="assoc",
                 start=(B("WindowsSessionListener").x, B("WindowsSessionListener").cy),
                 end=(B("VaultService").x, B("VaultService").cy - 0.05),
                 ps=[(LANE3, B("WindowsSessionListener").cy), (LANE3, B("VaultService").cy - 0.05)])

    # ------------------------------------------------- прямые зависимости
    page.connect(B("BackupService"), B("BackupCodec"), kind="dep",
                 start=(col_c(2) + 0.52, B("BackupService").y + B("BackupService").h),
                 end=(col_c(3) + 0.42, B("BackupCodec").y),
                 ps=[(col_c(2) + 0.52, y_dom - 0.22), (gap_x(2), y_dom - 0.22),
                     (gap_x(2), y_inf - 0.16), (col_c(3) + 0.42, y_inf - 0.16)])
    page.connect(B("AutofillService"), B("BrowserAutofillAdapter"), kind="dep",
                 start=(col_c(3) + 0.52, B("AutofillService").y + B("AutofillService").h),
                 end=(col_c(4) - 0.45, B("BrowserAutofillAdapter").y),
                 ps=[(col_c(3) + 0.52, y_dom - 0.22), (gap_x(3), y_dom - 0.22),
                     (gap_x(3), y_inf - 0.16), (col_c(4) - 0.45, y_inf - 0.16)])
    page.connect(B("TotpService"), B("TotpSecret"), kind="dep",
                 start=(col_c(4) + 0.52, B("TotpService").y + B("TotpService").h),
                 end=(col_c(5) + 0.58, B("TotpSecret").y),
                 ps=[(col_c(4) + 0.52, y_dom - 0.40), (gap_x(4), y_dom - 0.40),
                     (col_c(5) + 0.58, y_dom - 0.40)],
                 label="code()", label_pos=(col_c(4) + 0.95, y_dom - 0.52))
    page.connect(B("JceCryptoProvider"), B("FileVaultRepository"), kind="dep",
                 start=(col_c(1) + 0.62, B("JceCryptoProvider").y + B("JceCryptoProvider").h),
                 end=(col_c(2) + 0.62, B("FileVaultRepository").y),
                 ps=[(col_c(1) + 0.62, y_inf - 0.16), (col_c(2) + 0.62, y_inf - 0.16)])

    # ------------------------------------------------------------- заметки
    note(page, col_x(2) + 0.10, y_ui, 5.95,
         "Пакеты соответствуют модульной архитектуре ADR-0001: слой ui не обращается к domain\n"
         "напрямую — только через сервисы application (DES-CMP-001). Все секретные поля\n"
         "хранятся внутри домена как Secret и не индексируются (REQ-SEC-006).")
    note(page, col_x(6) + 0.04, y_app, 2.01,
         "Криптоалгоритмы\nи KDF — предмет\nADR-0002 (PoC).\nSecureRandom —\nисточник\nслучайности.")
    note(page, col_x(5) + 0.10, y_sec + 0.02, 3.45,
         "Адаптеры скрывают детали Windows,\nFIDO2 и браузера (REQ-PORT-001).\n"
         "VaultService проверяет мастер-пароль\nчерез MasterPasswordVerifier и требует\n"
         "assertion от Fido2Authenticator.")
    return page


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    page = class_diagram()
    write_vsdx(OUT / "Диаграмма классов.vsdx", "Guardian 1.0 — диаграмма классов", [page])
    write_svg(OUT / "Диаграмма классов.svg", page)
    print("class diagram written")

    page = components_diagram()
    write_vsdx(OUT / "Диаграмма компонентов.vsdx", "Guardian 1.0 — диаграмма компонентов", [page])
    write_svg(OUT / "Диаграмма компонентов.svg", page)
    print("components diagram written")

    page = deployment_diagram()
    write_vsdx(OUT / "Диаграмма развертывания.vsdx", "Guardian 1.0 — диаграмма развёртывания", [page])
    write_svg(OUT / "Диаграмма развертывания.svg", page)
    print("deployment diagram written")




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
    page = Page(A3_W, A3_H, "Диаграмма компонентов")
    n_cols = len(GROUPS)
    cw = 2.72
    gap = (15.42 - n_cols * cw) / (n_cols - 1)
    col_xs = [0.56 + i * (cw + gap) for i in range(n_cols)]
    ch = 0.70
    row_step = 1.12

    rows: dict[str, Box] = {}

    # ---------- уровень клиента
    page.rect(0.36, 0.30, 15.78, 1.02, fill=None, line="#000000", weight=0.0087)
    page.rect(0.36, 0.30, 2.30, 0.23, fill="#FFFFFF", line="#000000")
    page.rect(0.36, 0.30, 2.30, 0.23, fill=None, line=None, text="«subsystem» Guardian.Client",
              size=0.096)
    component(page, "ui", 1.35, 0.66, 2.45, ch, "GuardianUI (Swing)", fill="#FFFFFF")
    component(page, "viewmodel", 6.95, 0.66, 2.45, ch, "VaultViewModel", fill="#FFFFFF")
    note(page, 10.15, 0.50, 5.80,
         "Компоненты соответствуют DES-CMP-001: ui зависит только от VaultViewModel,\n"
         "сервисы — от интерфейсов инфраструктуры; конкретные адаптеры подставляются\n"
         "при сборке (инъекция зависимостей).")

    # ---------- слой приложения (фасад)
    y_facade = 1.72
    page.rect(0.36, y_facade, 15.78, 1.30, fill=None, line="#000000", weight=0.0087)
    page.rect(0.36, y_facade, 3.05, 0.23, fill="#FFFFFF", line="#000000")
    page.rect(0.36, y_facade, 3.05, 0.23, fill=None, line=None,
              text="«subsystem» Guardian.Desktop", size=0.096)
    component(page, "app", 0.96, y_facade + 0.40, 4.55, ch, "ApplicationServices")
    note(page, 6.05, y_facade + 0.36, 4.55,
         "Фасад проверяет состояние хранилища\nи маршрутизирует команды. Событие\n"
         "блокировки сеанса (WindowsSessionListener)\nи очистка буфера (ClipboardGuard)\n"
         "вызывают VaultService.lock().")

    # ---------- колонки «сервис + его зависимости»
    y_services = 3.80
    groups_box: dict[str, list[Box]] = {}
    for gi, (title, members) in enumerate(GROUPS):
        cx = col_xs[gi] + cw / 2
        page.rect(col_xs[gi] - 0.06, y_services - 0.36, cw + 0.10, 0.22, fill=None, line=None,
                  text=title, size=0.096, bold=True, align="left")
        boxes = []
        for ri, name in enumerate(members):
            y = y_services + ri * row_step
            boxes.append(component(page, name, col_xs[gi], y, cw, ch, name))
            page.nodes[name] = boxes[-1]
        groups_box[title] = boxes

    # ---------- внешние системы: по одной на колонку
    y_ext = 9.15
    ext = {}
    for tag, col, w, text in [
        ("key", 1, 2.86, "«device»\nUSB-ключ FIDO2/WebAuthn"),
        ("fs", 2, 2.86, "«device»\nФайловая система /\nвнешний накопитель"),
        ("browser", 3, 2.86, "«system»\nБраузер Windows\n(утверждённый)"),
        ("win", 4, 2.86, "«system»\nWindows 10+\n(сеанс, буфер обмена)"),
    ]:
        x = col_xs[col] + cw / 2 - w / 2
        page.rect(x, y_ext, w, 1.00, fill="#FFFFFF")
        page.rect(x, y_ext, w, 1.00, fill=None, line=None, text=text, size=FONT_BODY)
        ext[tag] = Box(x, y_ext, w, 1.00)

    n = page.nodes

    # ---------- связи: клиент → фасад
    page.connect(n["ui"], n["viewmodel"], kind="assoc", mult_a="1", mult_b="1")
    page.connect(n["viewmodel"], n["app"], kind="dep", side_a="bottom", side_b="top")

    # ---------- фасад → сервисы (общая шина, без пересечения с подписями колонок)
    bus_y = y_facade + 1.44
    start_x = n["app"].cx
    page.line([(start_x, n["app"].y + n["app"].h), (start_x, bus_y)], dash=True)
    first = n[GROUPS[0][1][0]].cx
    last = n[GROUPS[-1][1][0]].cx
    page.line([(first, bus_y), (last, bus_y)], dash=True)
    for gi, (title, members) in enumerate(GROUPS):
        svc = n[members[0]]
        if abs(svc.cx - start_x) > 0.01:
            page.line([(svc.cx, bus_y), (svc.cx, svc.y)], dash=True)
            page.arrow_head((svc.cx, svc.y), (svc.cx, bus_y), kind="open")
        else:
            page.arrow_head((svc.cx, svc.y), (svc.cx, bus_y), kind="open")

    # ---------- сервис → его адаптеры
    page.connect(n["VaultService"], n["JceCryptoProvider"], kind="dep", side_a="bottom",
                 side_b="top")
    page.connect(n["VaultService"], n["UsbFido2Authenticator"], kind="dep",
                 start=(n["VaultService"].x + n["VaultService"].w,
                        n["VaultService"].y + n["VaultService"].h - 0.22),
                 end=(n["UsbFido2Authenticator"].x + n["UsbFido2Authenticator"].w,
                      n["UsbFido2Authenticator"].cy),
                 ps=[(col_xs[0] + cw + gap / 2, n["VaultService"].y + n["VaultService"].h - 0.22),
                     (col_xs[0] + cw + gap / 2, n["UsbFido2Authenticator"].cy)])
    for title, members in GROUPS[1:]:
        for upper, lower in zip(members, members[1:]):
            page.connect(n[upper], n[lower], kind="dep", side_a="bottom", side_b="top")

    # ---------- предоставляемые интерфейсы («леденцы») на верхней кромке адаптеров
    for tag, iface, dx in [
        ("JceCryptoProvider", "«ICryptoProvider»", -0.62),
        ("UsbFido2Authenticator", "«IFido2Authenticator»", -0.30),
        ("FileVaultRepository", "«IVaultRepository»", -0.20),
        ("BrowserAutofillAdapter", "«IAutofillTransport»", -0.35),
    ]:
        b = n[tag]
        bx = b.cx + dx
        lollipop(page, bx, b.y + 0.02, bx, b.y - 0.14, None, r=0.075)
        page.label(bx + 1.02, b.y - 0.25, iface, size=FONT_SMALL, w=1.80)

    # ---------- связи с внешними системами
    page.connect(n["UsbFido2Authenticator"], ext["key"], kind="assoc", side_a="bottom",
                 side_b="top", label="CTAP2/HID", label_pos=(4.30, 8.98))
    page.connect(n["FileVaultRepository"], ext["fs"], kind="assoc", side_a="bottom", side_b="top",
                 label="файл vault", label_pos=(7.55, 8.86))
    page.connect(n["BackupCodec"], ext["fs"], kind="assoc", side_a="bottom", side_b="top",
                 ps=[(n["BackupCodec"].cx, 8.62), (ext["fs"].x + ext["fs"].w - 0.55, 8.62)],
                 label="файл Guardian", label_pos=(10.30, 8.48))
    page.connect(n["BrowserAutofillAdapter"], ext["browser"], kind="assoc", side_a="bottom",
                 side_b="top", label="локальный протокол", label_pos=(12.10, 8.86))
    page.connect(n["ClipboardGuard"], ext["win"], kind="assoc", side_a="bottom", side_b="top",
                 label="Clipboard API", label_pos=(14.90, 8.86))
    # ---------- условные обозначения
    page.rect(0.40, 10.30, 9.40, 1.02, fill=None, line="#000000", weight=0.0087)
    page.rect(0.40, 10.30, 1.75, 0.23, fill="#FFFFFF", line="#000000")
    page.rect(0.40, 10.30, 1.75, 0.23, fill=None, line=None, text="Условные обозначения",
              size=0.096)
    page.rect(0.65, 10.65, 0.45, 0.30, fill="#FFFFFF", line="#000000", weight=0.0087)
    page.rect(0.42, 10.72, 0.12, 0.07, fill="#FFFFFF", line="#000000", weight=0.0087)
    page.rect(0.42, 10.86, 0.12, 0.07, fill="#FFFFFF", line="#000000", weight=0.0087)
    page.rect(1.20, 10.63, 3.10, 0.36, fill=None, line=None,
              text="«component» — компонент; зависимости показаны\nпунктирной стрелкой", size=FONT_SMALL,
              align="left")
    page.circle(0.85, 11.12, 0.065)
    page.line([(0.85, 11.05), (0.85, 10.98)])
    page.rect(1.20, 11.02, 3.10, 0.22, fill=None, line=None,
              text="предоставляемый интерфейс («леденец»)", size=FONT_SMALL, align="left")
    page.rect(4.55, 10.62, 5.05, 0.60, fill=None, line=None,
              text="«subsystem» — подсистема (уровень развёртывания логики);\n"
                   "«device»/«system» — внешние узлы, с которыми компоненты\n"
                   "взаимодействуют через локальные интерфейсы Windows.",
              size=FONT_SMALL, align="left")
    return page


# =========================================================== диаграмма развёртывания
def deployment_diagram() -> Page:
    page = Page(A3_W, A3_H, "Диаграмма развёртывания")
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
        page.line([a, *mid, b])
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
