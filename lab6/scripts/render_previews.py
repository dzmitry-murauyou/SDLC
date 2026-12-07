"""Рендеринг SVG-представлений статических диаграмм ЛР №6 в PNG и PDF.

SVG-файлы формируются build_static.py из той же геометрической модели, что и
.vsdx, поэтому превью совпадает с диаграммой Visio. Для рендеринга используется
@resvg/resvg-js (устанавливается локально, не входит в репозиторий).

Подготовка (один раз):
    python3 -m venv lab6/scripts/.venv && . lab6/scripts/.venv/bin/activate
    npm --prefix lab6/scripts install          # ставит @resvg/resvg-js и DejaVu
    python3 lab6/scripts/build_static.py
    python3 lab6/scripts/render_previews.py
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DIAG = ROOT / "lab6" / "diagrams"
SCRIPTS = ROOT / "lab6" / "scripts"
NODE_MODULES = SCRIPTS / "node_modules"

FILES = [
    "Диаграмма классов",
    "Диаграмма компонентов",
    "Диаграмма развертывания",
]

RENDER_JS = r"""
const path = require('path');
const fs = require('fs');
const { Resvg } = require(path.join(process.argv[2], '@resvg/resvg-js'));

const [svgPath, pngPath, pdfPath, fontsDir] = process.argv.slice(3);
const svg = fs.readFileSync(svgPath, 'utf8');
const opts = {
  background: 'white',
  font: {
    fontFiles: [
      path.join(fontsDir, 'DejaVuSans.ttf'),
      path.join(fontsDir, 'DejaVuSans-Bold.ttf'),
      path.join(fontsDir, 'DejaVuSans-Oblique.ttf'),
    ],
    loadSystemFonts: false,
    defaultFontFamily: 'DejaVu Sans',
  },
};
const zlib = require('zlib');
const raster = new Resvg(svg, { ...opts, fitTo: { mode: 'width', value: 3000 } }).render();
fs.writeFileSync(pngPath, raster.asPng());

// PDF со страницей A3: изображение встраивается как Flate-сжатый RGB-поток.
const { width, height } = raster;
const rgba = raster.pixels;
const rgb = Buffer.alloc(width * height * 3);
for (let i = 0, j = 0; i < rgba.length; i += 4, j += 3) {
  rgb[j] = rgba[i]; rgb[j + 1] = rgba[i + 1]; rgb[j + 2] = rgba[i + 2];
}
const img = zlib.deflateSync(rgb, { level: 9 });
const mmW = 420;
const mmH = mmW * height / width;
const pageW = (mmW * 72 / 25.4).toFixed(2);
const pageH = (mmH * 72 / 25.4).toFixed(2);
const content = `q ${pageW} 0 0 ${pageH} 0 0 cm /Im0 Do Q`;

const objects = [];
objects[0] = '<< /Type /Catalog /Pages 2 0 R >>';
objects[1] = '<< /Type /Pages /Kids [3 0 R] /Count 1 >>';
objects[2] = `<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${pageW} ${pageH}] `
  + '/Resources << /XObject << /Im0 4 0 R >> >> /Contents 5 0 R >>';
objects[3] = `<< /Type /XObject /Subtype /Image /Width ${width} /Height ${height} `
  + '/ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /FlateDecode '
  + `/Length ${img.length} >>\nstream\n`;
objects[4] = content;

const chunks = [Buffer.from('%PDF-1.4\n', 'latin1')];
const offsets = [];
let pos = chunks[0].length;
const push = (buf) => { chunks.push(buf); pos += buf.length; };
const addObj = (num, body) => {
  offsets.push(pos);
  if (Buffer.isBuffer(body)) {
    push(Buffer.from(`${num} 0 obj\n`, 'latin1'));
    push(body);
    push(Buffer.from('\nendobj\n', 'latin1'));
  } else {
    push(Buffer.from(`${num} 0 obj\n${body}\nendobj\n`, 'latin1'));
  }
};
addObj(1, objects[0]);
addObj(2, objects[1]);
addObj(3, objects[2]);
addObj(4, Buffer.concat([Buffer.from(objects[3], 'latin1'), img,
  Buffer.from('\nendstream', 'latin1')]));
addObj(5, `<< /Length ${content.length} >>\nstream\n${content}\nendstream`);
const xrefPos = pos;
let xref = `xref\n0 ${objects.length + 1}\n0000000000 65535 f \n`;
offsets.forEach((o) => { xref += `${String(o).padStart(10, '0')} 00000 n \n`; });
push(Buffer.from(xref, 'latin1'));
push(Buffer.from(`trailer\n<< /Size ${objects.length + 1} /Root 1 0 R >>\n`
  + `startxref\n${xrefPos}\n%%EOF\n`, 'latin1'));
fs.writeFileSync(pdfPath, Buffer.concat(chunks));
"""


def find_fonts() -> Path:
    for candidate in (
        NODE_MODULES / "dejavu-fonts-ttf" / "ttf",
        Path("/tmp/fonts/node_modules/dejavu-fonts-ttf/ttf"),
    ):
        if (candidate / "DejaVuSans.ttf").exists():
            return candidate
    raise SystemExit("Не найден DejaVuSans.ttf — установите dejavu-fonts-ttf (npm i -D dejavu-fonts-ttf)")


def main() -> None:
    if not (NODE_MODULES / "@resvg" / "resvg-js").exists():
        raise SystemExit("Не найден @resvg/resvg-js — выполните: npm --prefix lab6/scripts install")
    fonts = find_fonts()
    script = SCRIPTS / ".render.js"
    script.write_text(RENDER_JS, encoding="utf-8")
    for name in FILES:
        svg = DIAG / f"{name}.svg"
        if not svg.exists():
            print(f"пропуск: {svg.name} отсутствует (сначала build_static.py)")
            continue
        subprocess.run(
            ["node", str(script), str(NODE_MODULES), str(svg), str(DIAG / f"{name}.png"),
             str(DIAG / f"{name}.pdf"), str(fonts)],
            check=True,
        )
        print(f"готово: {name}.png, {name}.pdf")
    script.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
