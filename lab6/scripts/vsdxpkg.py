"""Сборка .vsdx-пакета на основе предоставленных шаблонов Visio.

Visio строго проверяет пакет OPC: в нём должны быть мастера, темы, стили и
`windows.xml`, а внутри фигур все `Cell` обязаны идти до `Section`. Поэтому
файл не собирается «с нуля»: за основу берётся шаблон из корня репозитория
(«Диаграмма классов и диаграмма компонентов.vsdx» или
«Диаграмма развертывания.vsdx»), из него копируются все служебные части, а
заменяются только страницы с содержимым диаграммы.
"""

from __future__ import annotations

import datetime as _dt
import re
import zipfile
from pathlib import Path

from vsdxkit import REL_NS, VISIO_NS, Page

ROOT = Path(__file__).resolve().parents[2]
TEMPLATE_CLASSES = ROOT / "Диаграмма классов и диаграмма компонентов.vsdx"
TEMPLATE_DEPLOYMENT = ROOT / "Диаграмма развертывания.vsdx"

CORE_TEMPLATE = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
    '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
    'xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" '
    'xmlns:dcmitype="http://purl.org/dc/dcmitype/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
    "<dc:title>{title}</dc:title>"
    "<dc:subject>Лабораторная работа №6 — статическая структура системы на языке UML</dc:subject>"
    "<dc:creator>Исполнитель (учебная работа, БГУИР)</dc:creator>"
    "<cp:lastModifiedBy>Исполнитель (учебная работа, БГУИР)</cp:lastModifiedBy>"
    '<dcterms:created xsi:type="dcterms:W3CDTF">{now}</dcterms:created>'
    '<dcterms:modified xsi:type="dcterms:W3CDTF">{now}</dcterms:modified>'
    "</cp:coreProperties>"
)


def _now() -> str:
    return _dt.datetime(2026, 12, 6, 12, 0, 0).strftime("%Y-%m-%dT%H:%M:%SZ")


def _page_sheet(template_page: str, page: Page) -> str:
    """PageSheet из шаблона с размерами нашей страницы (A3, альбомная, 1:1)."""
    sheet = re.search(r"<PageSheet\b.*?</PageSheet>", template_page, re.S)
    if sheet is None:
        raise ValueError("в шаблоне нет PageSheet")
    xml = sheet.group(0)
    xml = re.sub(r"<Cell N='PageWidth' V='[^']*'(?: U='[^']*')?/>",
                 f"<Cell N='PageWidth' V='{page.width:.6f}' U='MM'/>", xml)
    xml = re.sub(r"<Cell N='PageHeight' V='[^']*'(?: U='[^']*')?/>",
                 f"<Cell N='PageHeight' V='{page.height:.6f}' U='MM'/>", xml)
    return xml


def _pages_xml(template_pages: str, pages: list[Page]) -> tuple[str, str, list[str]]:
    """Pages-часть: одна запись на диаграмму, PageSheet — из шаблона.

    Возвращает (xml, корневой rId первой страницы, список ID страниц).
    """
    template_page = re.search(r"<Page\b.*?</Page>", template_pages, re.S)
    if template_page is None:
        raise ValueError("в шаблоне нет страниц")
    first = template_page.group(0)
    pid_match = re.search(r"<Page ID='(\d+)'", first)
    page_id = int(pid_match.group(1)) if pid_match else 1
    root_id = "rId1"

    items = []
    for idx, page in enumerate(pages):
        cur_id = page_id + idx
        sheet = _page_sheet(first, page)
        # Trigger/RefBy ссылаются на ID страницы — обновляем на актуальный
        sheet = re.sub(r"<RefBy T='Page' ID='\d+'/>",
                       f"<RefBy T='Page' ID='{cur_id}'/>", sheet)
        items.append(
            f"<Page ID='{cur_id}' NameU='Page-{idx + 1}' Name='{page.name}' IsCustomName='1' "
            f"ViewScale='0.7' ViewCenterX='{page.width / 2:.6f}' "
            f"ViewCenterY='{page.height / 2:.6f}'>{sheet}<Rel r:id='rId{idx + 1}'/></Page>"
        )
    xml = (
        "<?xml version='1.0' encoding='utf-8' ?>\n"
        f"<Pages xmlns='{VISIO_NS}' xmlns:r='{REL_NS}' xml:space='preserve'>"
        + "".join(items)
        + "</Pages>"
    )
    return xml, root_id, [str(page_id + i) for i in range(len(pages))]


def _app_xml(template_app: str, pages: list[Page], masters: int) -> str:
    names = "".join(f"<vt:lpstr>{p.name}</vt:lpstr>" for p in pages)
    master_names = "".join(f"<vt:lpstr>Master.{i + 1}</vt:lpstr>" for i in range(masters))
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties" '
        'xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">'
        "<Template></Template><Application>Microsoft Visio</Application><ScaleCrop>false</ScaleCrop>"
        "<HeadingPairs><vt:vector size=\"4\" baseType=\"variant\">"
        "<vt:variant><vt:lpstr>Страницы</vt:lpstr></vt:variant>"
        f"<vt:variant><vt:i4>{len(pages)}</vt:i4></vt:variant>"
        "<vt:variant><vt:lpstr>Образцы</vt:lpstr></vt:variant>"
        f"<vt:variant><vt:i4>{masters}</vt:i4></vt:variant>"
        "</vt:vector></HeadingPairs>"
        f'<TitlesOfParts><vt:vector size="{len(pages) + masters}" baseType="lpstr">'
        f"{names}{master_names}</vt:vector></TitlesOfParts>"
        "<Manager></Manager><Company></Company><LinksUpToDate>false</LinksUpToDate>"
        "<SharedDoc>false</SharedDoc><HyperlinkBase></HyperlinkBase>"
        "<HyperlinksChanged>false</HyperlinksChanged><AppVersion>16.0000</AppVersion></Properties>"
    )


def _content_types(template_ct: str, n_pages: int) -> str:
    """Content_Types шаблона с перечнем только наших страниц."""
    xml = template_ct
    xml = re.sub(r'<Override PartName="/visio/pages/page\d+\.xml" '
                 r'ContentType="application/vnd\.ms-visio\.page\+xml"/>', "", xml)
    extra = "".join(
        f'<Override PartName="/visio/pages/page{i + 1}.xml" '
        'ContentType="application/vnd.ms-visio.page+xml"/>'
        for i in range(n_pages)
    )
    marker = '<Override PartName="/visio/pages/pages.xml"'
    idx = xml.index(marker)
    return xml[:idx] + extra + xml[idx:]


def _windows_xml(template_windows: str | None, page_name: str, page: Page, page_id: str) -> str:
    if template_windows is None:
        return (
            "<?xml version='1.0' encoding='utf-8' ?>\n"
            f"<Windows xmlns='{VISIO_NS}' xmlns:r='{REL_NS}' xml:space='preserve'/>"
        )
    xml = template_windows
    xml = re.sub(r"Page='\d+'", f"Page='{page_id}'", xml, count=1)
    xml = re.sub(r"ViewCenterX='[-\d.]+'", f"ViewCenterX='{page.width / 2:.6f}'", xml, count=1)
    xml = re.sub(r"ViewCenterY='[-\d.]+'", f"ViewCenterY='{page.height / 2:.6f}'", xml, count=1)
    return xml


def write_vsdx(path: Path, title: str, pages: list[Page], *,
               template: Path | None = None) -> None:
    """Собрать .vsdx: служебные части из шаблона, страницы — наши."""
    template = template or TEMPLATE_CLASSES
    path.parent.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(template) as src:
        names = src.namelist()
        blobs = {name: src.read(name) for name in names}

    pages_xml, root_rel, page_ids = _pages_xml(blobs["visio/pages/pages.xml"].decode("utf-8"), pages)
    masters = len(re.findall(r'<Override PartName="/visio/masters/master\d+\.xml"',
                             blobs["[Content_Types].xml"].decode("utf-8")))

    keep = {
        "[Content_Types].xml",
        "_rels/.rels",
        "visio/document.xml",
        "visio/_rels/document.xml.rels",
        "visio/pages/pages.xml",
        "visio/pages/_rels/pages.xml.rels",
        "docProps/core.xml",
        "docProps/app.xml",
        "docProps/custom.xml",
        "docProps/thumbnail.emf",
        "visio/windows.xml",
    }
    keep |= {n for n in names if n.startswith("visio/masters/")}
    keep |= {n for n in names if n.startswith("visio/theme")}

    out: dict[str, bytes] = {}
    for name in names:
        if name not in keep:
            continue
        if re.fullmatch(r"visio/pages/_rels/page\d+\.xml\.rels", name):
            continue
        out[name] = blobs[name]

    out["[Content_Types].xml"] = _content_types(
        blobs["[Content_Types].xml"].decode("utf-8"), len(pages)
    ).encode("utf-8")
    out["visio/pages/pages.xml"] = pages_xml.encode("utf-8")

    # document.xml: TopPage должен указывать на существующую страницу,
    # иначе Visio считает пакет недопустимым
    doc = out["visio/document.xml"].decode("utf-8")
    doc = re.sub(r"TopPage='\d+'", f"TopPage='{page_ids[0]}'", doc)
    out["visio/document.xml"] = doc.encode("utf-8")
    out["visio/pages/_rels/pages.xml.rels"] = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        + "".join(
            f'<Relationship Id="rId{i + 1}" '
            'Type="http://schemas.microsoft.com/visio/2010/relationships/page" '
            f'Target="page{i + 1}.xml"/>'
            for i in range(len(pages))
        )
        + "</Relationships>"
    ).encode("utf-8")
    out["docProps/core.xml"] = CORE_TEMPLATE.format(title=title, now=_now()).encode("utf-8")
    out["docProps/app.xml"] = _app_xml(
        blobs.get("docProps/app.xml", b"").decode("utf-8"), pages, masters
    ).encode("utf-8")
    if "visio/windows.xml" in blobs:
        out["visio/windows.xml"] = _windows_xml(
            blobs["visio/windows.xml"].decode("utf-8"), pages[0].name, pages[0], page_ids[0]
        ).encode("utf-8")

    for i, page in enumerate(pages):
        out[f"visio/pages/page{i + 1}.xml"] = page.page_xml().encode("utf-8")
        out[f"visio/pages/_rels/page{i + 1}.xml.rels"] = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            "</Relationships>"
        ).encode("utf-8")

    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as dst:
        for name, data in out.items():
            dst.writestr(name, data)


def write_svg(path: Path, page: Page) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(page.svg_document(), encoding="utf-8")
