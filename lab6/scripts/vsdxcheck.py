"""Проверка .vsdx-пакета на соответствие требованиям Visio.

Visio отказывается открывать файл, если в пакете отсутствует часть, на которую
ссылаются отношения, если у части нет типа содержимого или если внутри фигуры
`Cell` стоит после `Section`. Скрипт проверяет эти условия до сдачи работы.

Запуск: python3 lab6/scripts/vsdxcheck.py [файл ...]
"""

from __future__ import annotations

import posixpath
import re
import sys
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

CT = "{http://schemas.openxmlformats.org/package/2006/content-types}"
RNS = "{http://schemas.openxmlformats.org/package/2006/relationships}"
VISIO = "{http://schemas.microsoft.com/office/visio/2012/main}"

REQUIRED = (
    "[Content_Types].xml",
    "_rels/.rels",
    "visio/document.xml",
    "visio/_rels/document.xml.rels",
    "visio/pages/pages.xml",
    "visio/pages/_rels/pages.xml.rels",
    "docProps/core.xml",
    "docProps/app.xml",
)


def check(path: Path) -> list[str]:
    """Вернуть список замечаний; пустой список — пакет корректен."""
    errors: list[str] = []
    with zipfile.ZipFile(path) as zf:
        names = set(zf.namelist())
        blobs = {n: zf.read(n) for n in names}

    for part in REQUIRED:
        if part not in names:
            errors.append(f"отсутствует обязательная часть {part}")

    # 1. каждый файл пакета должен иметь тип содержимого
    try:
        ct = ET.fromstring(blobs["[Content_Types].xml"])
    except KeyError:
        return errors
    defaults = {d.get("Extension", "").lower() for d in ct.findall(CT + "Default")}
    overrides = {o.get("PartName", "").lstrip("/") for o in ct.findall(CT + "Override")}
    for name in names:
        if name == "[Content_Types].xml" or name.endswith("/"):
            continue
        ext = name.rsplit(".", 1)[-1].lower()
        if name not in overrides and ext not in defaults:
            errors.append(f"у части {name} нет типа содержимого")
    for part in overrides:
        if part not in names:
            errors.append(f"тип содержимого объявлен для отсутствующей части {part}")

    # 2. все цели отношений должны существовать
    for name in names:
        if not name.endswith(".rels"):
            continue
        rels = ET.fromstring(blobs[name])
        base = posixpath.dirname(posixpath.dirname(name))
        for rel in rels.findall(RNS + "Relationship"):
            if rel.get("TargetMode") == "External":
                continue
            target = posixpath.normpath(posixpath.join(base, rel.get("Target", "")))
            if target not in names:
                errors.append(f"{name}: отношение ведёт на отсутствующую часть {target}")

    # 3. у каждой страницы есть часть и файл отношений
    pages_xml = blobs.get("visio/pages/pages.xml", b"").decode("utf-8", "ignore")
    page_ids = re.findall(r"<Page ID='(\d+)'", pages_xml)
    if not page_ids:
        errors.append("в pages.xml нет ни одной страницы")
    for idx in range(1, len(page_ids) + 1):
        if f"visio/pages/page{idx}.xml" not in names:
            errors.append(f"нет части visio/pages/page{idx}.xml")
        if f"visio/pages/_rels/page{idx}.xml.rels" not in names:
            errors.append(f"нет отношений для страницы {idx}")

    # 4. ссылки на страницы согласованы: TopPage, Rel, RefBy, windows.xml
    doc = blobs.get("visio/document.xml", b"").decode("utf-8", "ignore")
    top = re.search(r"TopPage='(\d+)'", doc)
    if top and page_ids and top.group(1) not in page_ids:
        errors.append(f"TopPage={top.group(1)} не совпадает ни с одной страницей")
    for ref in re.findall(r"<RefBy T='Page' ID='(\d+)'/>", pages_xml):
        if ref not in page_ids:
            errors.append(f"RefBy ссылается на несуществующую страницу {ref}")
    rels_text = blobs.get("visio/pages/_rels/pages.xml.rels", b"").decode("utf-8", "ignore")
    rel_ids = re.findall(r'Id="(rId\d+)"', rels_text)
    used = re.findall(r"<Rel r:id='(rId\d+)'/>", pages_xml)
    for rid in used:
        if rid not in rel_ids:
            errors.append(f"pages.xml ссылается на отсутствующее отношение {rid}")
    windows = blobs.get("visio/windows.xml")
    if windows:
        for page_ref in re.findall(r"Page='(\d+)'", windows.decode("utf-8", "ignore")):
            if page_ref not in page_ids:
                errors.append(f"windows.xml открывает несуществующую страницу {page_ref}")

    # 5. внутри фигуры все Cell и Trigger должны идти до Section
    for idx in range(1, len(page_ids) + 1):
        part = f"visio/pages/page{idx}.xml"
        if part not in blobs:
            continue
        try:
            root = ET.fromstring(blobs[part])
        except ET.ParseError as exc:  # noqa: PERF203
            errors.append(f"{part}: не разбирается как XML ({exc})")
            continue
        for shape in root.iter(VISIO + "Shape"):
            seen_section = False
            for child in shape:
                tag = child.tag.replace(VISIO, "")
                if tag == "Section":
                    seen_section = True
                elif tag in ("Cell", "Trigger") and seen_section:
                    errors.append(
                        f"{part}: в фигуре ID={shape.get('ID')} элемент {tag} стоит после Section"
                    )
                    break

    return errors


def main(argv: list[str]) -> int:
    targets = [Path(a) for a in argv[1:]]
    if not targets:
        diag = Path(__file__).resolve().parents[1] / "diagrams"
        targets = sorted(diag.glob("*.vsdx"))
    status = 0
    for path in targets:
        problems = check(path)
        if problems:
            status = 1
            print(f"  ВНИМАНИЕ: {path.name} — {len(problems)} замечаний:")
            for problem in problems:
                print(f"    {problem}")
        else:
            print(f"  пакет {path.name}: корректен")
    return status


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
