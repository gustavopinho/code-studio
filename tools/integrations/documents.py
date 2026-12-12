"""Requirement documents -> text in projects/<p>/input/documents/<name>.md (the original is copied next to it).

PDF: PyMuPDF (pip install pymupdf) or pdftotext; DOCX: read straight from the XML (no dependency), with tables;
XLSX: spreadsheet cells (no dependency); MD/TXT: copied; images: copied (the agent opens them with Read).
"""
import os
import re
import shutil
import sys
import zipfile
from xml.etree import ElementTree as ET

import core

W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
S = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
IMAGES = {'.png', '.jpg', '.jpeg', '.gif', '.webp', '.bmp'}


def pdf_text(path):
    try:
        import fitz
        doc = fitz.open(path)
        return '\n\n'.join('<!-- page %d -->\n%s' % (i + 1, pg.get_text()) for i, pg in enumerate(doc))
    except ImportError:
        pass
    if shutil.which('pdftotext'):
        code, lines = core.run(['pdftotext', '-layout', path, '-'], timeout=120)
        if code == 0:
            return '\n'.join(lines)
    sys.exit('to read PDFs install PyMuPDF:  py -m pip install pymupdf')


def docx_text(path):
    with zipfile.ZipFile(path) as z:
        root = ET.fromstring(z.read('word/document.xml'))
    body = root.find(W + 'body')
    out = []
    for el in body:
        if el.tag == W + 'p':
            style = el.find('%spPr/%spStyle' % (W, W))
            txt = ''.join(t.text or '' for t in el.iter(W + 't'))
            if not txt.strip():
                continue
            name = (style.get(W + 'val') if style is not None else '') or ''
            m = re.search(r'(?:Heading|Ttulo|Titulo|Título)(\d)', name, re.I)
            if m:
                out.append('#' * min(6, int(m.group(1)) + 1) + ' ' + txt)
            elif el.find('%spPr/%snumPr' % (W, W)) is not None or 'List' in name:
                out.append('- ' + txt)
            else:
                out.append(txt)
        elif el.tag == W + 'tbl':
            rows = []
            for tr in el.iter(W + 'tr'):
                cells = [' '.join(''.join(t.text or '' for t in p.iter(W + 't')) for p in tc.iter(W + 'p')).strip().replace('|', '/')
                         for tc in tr.iter(W + 'tc')]
                rows.append('| ' + ' | '.join(cells) + ' |')
            if rows:
                ncol = rows[0].count('|') - 1
                out.append('\n'.join([rows[0], '|' + '---|' * ncol] + rows[1:]))
    return '\n\n'.join(out)


def xlsx_text(path):
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        shared = []
        if 'xl/sharedStrings.xml' in names:
            for si in ET.fromstring(z.read('xl/sharedStrings.xml')).iter(S + 'si'):
                shared.append(''.join(t.text or '' for t in si.iter(S + 't')))
        out = []
        for name in sorted(n for n in names if re.match(r'xl/worksheets/sheet\d+\.xml$', n)):
            out.append('## %s' % os.path.basename(name)[:-4])
            for row in ET.fromstring(z.read(name)).iter(S + 'row'):
                vals = []
                for c in row.iter(S + 'c'):
                    v = c.find(S + 'v')
                    t = c.get('t')
                    if t == 's' and v is not None:
                        vals.append(shared[int(v.text)])
                    elif t == 'inlineStr':
                        vals.append(''.join(x.text or '' for x in c.iter(S + 't')))
                    else:
                        vals.append(v.text if v is not None else '')
                if any(x.strip() for x in vals):
                    out.append('| ' + ' | '.join(x.replace('|', '/') for x in vals) + ' |')
    return '\n'.join(out)


def import_files(cfg, paths):
    folder = core.p(cfg['dir'], 'input', 'documents')
    os.makedirs(folder, exist_ok=True)
    out = []
    for c in paths:
        if not os.path.isfile(c):
            sys.exit('file not found: %s' % c)
        name, ext = os.path.splitext(os.path.basename(c))
        ext = ext.lower()
        orig_target = core.p(folder, os.path.basename(c))
        if os.path.abspath(c) != os.path.abspath(orig_target):
            shutil.copy2(c, orig_target)
        if ext in IMAGES:
            out.append(orig_target)
            continue
        if ext == '.pdf':
            txt = pdf_text(c)
        elif ext == '.docx':
            txt = docx_text(c)
        elif ext == '.xlsx':
            txt = xlsx_text(c)
        elif ext in ('.md', '.txt', '.csv', '.json', '.yaml', '.yml', '.feature'):
            out.append(orig_target)
            continue
        else:
            sys.exit('unsupported format: %s (use pdf, docx, xlsx, md, txt or an image)' % ext)
        md = core.p(folder, name + '.md')
        with open(md, 'w', encoding='utf-8') as f:
            f.write('<!-- extracted from %s by studio.py import -->\n\n%s\n' % (os.path.basename(c), txt.strip()))
        out.append(md)
    return out
