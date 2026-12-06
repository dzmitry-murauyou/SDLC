"""Сборка .vsdx-пакета из страниц, подготовленных в vsdxkit.Page.

Формат повторяет структуру файлов-шаблонов из корня репозитория
(«Диаграмма классов и диаграмма компонентов.vsdx», «Диаграмма развёртывания.vsdx»):
пакет OPC с частями visio/document.xml, visio/pages/pageN.xml и docProps.
"""

from __future__ import annotations

import datetime as _dt
import zipfile
from pathlib import Path

from vsdxkit import REL_NS, VISIO_NS, Page

CONTENT_TYPES = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/visio/document.xml" ContentType="application/vnd.ms-visio.drawing.main+xml"/>
<Override PartName="/visio/pages/pages.xml" ContentType="application/vnd.ms-visio.pages+xml"/>
{page_overrides}
<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>
<Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>
</Types>"""

ROOT_RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.microsoft.com/visio/2010/relationships/document" Target="visio/document.xml"/>
<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>
<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/>
</Relationships>"""

DOCUMENT_RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.microsoft.com/visio/2010/relationships/pages" Target="pages/pages.xml"/>
</Relationships>"""


def document_xml(title: str) -> str:
    return (
        "<?xml version='1.0' encoding='utf-8' ?>\n"
        f"<VisioDocument xmlns='{VISIO_NS}' xmlns:r='{REL_NS}' xml:space='preserve'>"
        "<DocumentSettings TopPage='1' DefaultTextStyle='3' DefaultLineStyle='3' "
        "DefaultFillStyle='3' DefaultGuideStyle='4'>"
        "<GlueSettings>9</GlueSettings><SnapSettings>65847</SnapSettings>"
        "<SnapExtensions>34</SnapExtensions><SnapAngles/><DynamicGridEnabled>1</DynamicGridEnabled>"
        "<ProtectStyles>0</ProtectStyles><ProtectShapes>0</ProtectShapes><ProtectMasters>0</ProtectMasters>"
        "<ProtectBkgnds>0</ProtectBkgnds>"
        f"<DocumentSheet NameU='TheDoc' Name='Документ' LineStyle='0' FillStyle='0' TextStyle='0'>"
        f"<Cell N='Title' V='{title}'/>"
        "<Cell N='Creator' V='Исполнитель (учебная работа, БГУИР)'/>"
        "</DocumentSheet>"
        "</DocumentSettings>"
        "<FaceNames>"
        "<FaceName NameU='GOST type B' UnicodeRanges='-2147483133 0 0 0' CharSets='5 33685504' "
        "Panose='2 1 4 4 2 4 4 6 3 3' Flags='260'/>"
        "<FaceName NameU='Arial' UnicodeRanges='-536858881 -1073711013 9 0' CharSets='1073742335 -65536' "
        "Panose='2 11 6 4 2 2 2 2 2 4' Flags='325'/>"
        "</FaceNames>"
        "<StyleSheets>"
        "<StyleSheet ID='0' NameU='No Style' IsCustomNameU='1' Name='Нет стиля' IsCustomName='1'>"
        "<Cell N='EnableLineProps' V='1'/><Cell N='EnableFillProps' V='1'/>"
        "<Cell N='EnableTextProps' V='1'/><Cell N='HideForApply' V='0'/>"
        "<Cell N='LineWeight' V='0.01041666666666667'/><Cell N='LineColor' V='0'/>"
        "<Cell N='LinePattern' V='1'/><Cell N='Rounding' V='0'/><Cell N='EndArrowSize' V='2'/>"
        "<Cell N='BeginArrow' V='0'/><Cell N='EndArrow' V='0'/><Cell N='LineCap' V='0'/>"
        "<Cell N='FillForegnd' V='1'/><Cell N='FillBkgnd' V='0'/><Cell N='FillPattern' V='1'/>"
        "<Cell N='LeftMargin' V='0'/><Cell N='RightMargin' V='0'/><Cell N='TopMargin' V='0'/>"
        "<Cell N='BottomMargin' V='0'/><Cell N='VerticalAlign' V='1'/>"
        "<Cell N='TextBkgnd' V='0'/><Cell N='TextDirection' V='0'/>"
        "<Cell N='LockDelete' V='0'/><Cell N='LockTextEdit' V='0'/>"
        "<Cell N='ObjType' V='0'/><Cell N='LangID' V='ru-RU'/>"
        "</StyleSheet>"
        "<StyleSheet ID='3' NameU='Normal' IsCustomNameU='1' Name='Обычный' IsCustomName='1' "
        "LineStyle='0' FillStyle='0' TextStyle='0'>"
        "<Cell N='VerticalAlign' V='1' F='Inh'/><Cell N='HorzAlign' V='1' F='Inh'/>"
        "</StyleSheet>"
        "</StyleSheets>"
        "</VisioDocument>"
    )


def pages_xml(pages: list[Page]) -> str:
    items = []
    for idx, page in enumerate(pages):
        pid = idx + 1
        items.append(
            f"<Page ID='{pid}' NameU='Page-{pid}' Name='{page.name}' IsCustomName='1' "
            f"ViewScale='0.7' ViewCenterX='{page.width / 2:.6f}' ViewCenterY='{page.height / 2:.6f}'>"
            "<PageSheet LineStyle='0' FillStyle='0' TextStyle='0'>"
            f"<Cell N='PageWidth' V='{page.width:.6f}' U='MM'/>"
            f"<Cell N='PageHeight' V='{page.height:.6f}' U='MM'/>"
            "<Cell N='ShdwOffsetX' V='0.125'/><Cell N='ShdwOffsetY' V='-0.125'/>"
            "<Cell N='PageScale' V='0.03937007874015748' U='MM'/>"
            "<Cell N='DrawingScale' V='0.03937007874015748' U='MM'/>"
            "<Cell N='DrawingSizeType' V='5'/><Cell N='DrawingScaleType' V='0'/>"
            "<Cell N='InhibitSnap' V='0'/><Cell N='PageLockReplace' V='0' U='BOOL'/>"
            "<Cell N='PageLockDuplicate' V='0' U='BOOL'/><Cell N='UIVisibility' V='0'/>"
            "<Cell N='ShdwType' V='0'/><Cell N='ShdwObliqueAngle' V='0'/><Cell N='ShdwScaleFactor' V='1'/>"
            "<Cell N='DrawingResizeType' V='2'/><Cell N='OnPage' V='1'/>"
            "<Cell N='PrintPageOrientation' V='2'/><Cell N='PaperKind' V='9'/>"
            "<Cell N='PageShapeSplit' V='1'/>"
            "<Cell N='XRulerOrigin' V='0'/><Cell N='YRulerOrigin' V='0'/>"
            "<Cell N='XGridOrigin' V='0'/><Cell N='YGridOrigin' V='0'/>"
            "</PageSheet>"
            f"<Rel r:id='rId{pid}'/>"
            "</Page>"
        )
    return (
        "<?xml version='1.0' encoding='utf-8' ?>\n"
        f"<Pages xmlns='{VISIO_NS}' xmlns:r='{REL_NS}' xml:space='preserve'>"
        + "".join(items)
        + "</Pages>"
    )


def pages_rels(pages: list[Page]) -> str:
    rels = "".join(
        f'<Relationship Id="rId{i + 1}" '
        'Type="http://schemas.microsoft.com/visio/2010/relationships/page" '
        f'Target="page{i + 1}.xml"/>'
        for i in range(len(pages))
    )
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        f"{rels}</Relationships>"
    )


def page_rels() -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        "</Relationships>"
    )


def core_xml(title: str, pages: list[Page]) -> str:
    now = _dt.datetime(2026, 12, 6, 12, 0, 0).strftime("%Y-%m-%dT%H:%M:%SZ")
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" '
        'xmlns:dcmitype="http://purl.org/dc/dcmitype/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
        f"<dc:title>{title}</dc:title>"
        "<dc:subject>Лабораторная работа №6 — статическая структура системы на языке UML</dc:subject>"
        "<dc:creator>Исполнитель (учебная работа, БГУИР)</dc:creator>"
        "<cp:lastModifiedBy>Исполнитель (учебная работа, БГУИР)</cp:lastModifiedBy>"
        f'<dcterms:created xsi:type="dcterms:W3CDTF">{now}</dcterms:created>'
        f'<dcterms:modified xsi:type="dcterms:W3CDTF">{now}</dcterms:modified>'
        "</cp:coreProperties>"
    )


def app_xml(pages: list[Page]) -> str:
    parts = "".join(f"<vt:lpstr>{p.name}</vt:lpstr>" for p in pages)
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties" '
        'xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">'
        "<Template></Template><Application>Microsoft Visio</Application><ScaleCrop>false</ScaleCrop>"
        "<HeadingPairs><vt:vector size=\"2\" baseType=\"variant\">"
        "<vt:variant><vt:lpstr>Страницы</vt:lpstr></vt:variant>"
        f"<vt:variant><vt:i4>{len(pages)}</vt:i4></vt:variant>"
        "</vt:vector></HeadingPairs>"
        f'<TitlesOfParts><vt:vector size="{len(pages)}" baseType="lpstr">{parts}</vt:vector></TitlesOfParts>'
        "<Manager></Manager><Company></Company><LinksUpToDate>false</LinksUpToDate>"
        "<SharedDoc>false</SharedDoc><HyperlinkBase></HyperlinkBase>"
        "<HyperlinksChanged>false</HyperlinksChanged><AppVersion>16.0000</AppVersion></Properties>"
    )


def write_vsdx(path: Path, title: str, pages: list[Page]) -> None:
    overrides = "".join(
        f'<Override PartName="/visio/pages/page{i + 1}.xml" '
        'ContentType="application/vnd.ms-visio.page+xml"/>'
        for i in range(len(pages))
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", CONTENT_TYPES.format(page_overrides=overrides))
        zf.writestr("_rels/.rels", ROOT_RELS)
        zf.writestr("visio/document.xml", document_xml(title))
        zf.writestr("visio/_rels/document.xml.rels", DOCUMENT_RELS)
        zf.writestr("visio/pages/pages.xml", pages_xml(pages))
        zf.writestr("visio/pages/_rels/pages.xml.rels", pages_rels(pages))
        for i, page in enumerate(pages):
            zf.writestr(f"visio/pages/page{i + 1}.xml", page.page_xml())
            zf.writestr(f"visio/pages/_rels/page{i + 1}.xml.rels", page_rels())
        zf.writestr("docProps/core.xml", core_xml(title, pages))
        zf.writestr("docProps/app.xml", app_xml(pages))


def write_svg(path: Path, page: Page) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(page.svg_document(), encoding="utf-8")
