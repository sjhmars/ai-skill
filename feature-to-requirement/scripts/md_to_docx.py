# 把需求 Markdown 转成同名 Word。只处理本技能模板用到的标题、段落、规则链、列表、表格和已有图片。
import re
import struct
import sys
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

RULE_TITLE = re.compile(r"^\d+-")
IMAGE_LINE = re.compile(r"^!\[([^\]]*)\]\(([^)]+)\)$")
LINK_LINE = re.compile(r"^\[([^\]]+)\]\(([^)]+)\)$")
MAX_IMAGE_WIDTH = 5486400


def paragraphs_from_cell(text):
    parts = [part.strip() for part in text.replace("<br>", "\n").split("\n")]
    return [part for part in parts if part]


def split_row(line):
    text = line.strip()
    if text.startswith("|"):
        text = text[1:]
    if text.endswith("|"):
        text = text[:-1]
    cells = []
    current = []
    index = 0
    while index < len(text):
        char = text[index]
        if char == "\\" and index + 1 < len(text) and text[index + 1] == "|":
            current.append("|")
            index += 2
            continue
        if char == "|":
            cells.append("".join(current).strip())
            current = []
            index += 1
            continue
        current.append(char)
        index += 1
    cells.append("".join(current).strip())
    return cells


def parse_blocks(markdown):
    lines = markdown.replace("\r\n", "\n").split("\n")
    blocks = []
    index = 0
    while index < len(lines):
        line = lines[index]
        if not line.strip():
            index += 1
            continue
        if line.startswith("|"):
            table = []
            while index < len(lines) and lines[index].startswith("|"):
                cells = split_row(lines[index])
                if not all(set(cell) <= set("-: ") for cell in cells):
                    table.append(cells)
                index += 1
            blocks.append(("table", table))
            continue
        if line.startswith("### "):
            blocks.append(("h3", line[4:].strip()))
        elif line.startswith("## "):
            blocks.append(("h2", line[3:].strip()))
        elif line.startswith("# "):
            blocks.append(("h1", line[2:].strip()))
        else:
            expanded = line.replace("\t", "  ")
            stripped = expanded.lstrip(" ")
            if stripped.startswith("- "):
                indent = len(expanded) - len(stripped)
                level = 1 + indent // 2
                blocks.append(("li", (level, stripped[2:].strip())))
            elif RULE_TITLE.match(stripped):
                blocks.append(("rule", stripped))
            elif IMAGE_LINE.match(stripped):
                blocks.append(("image", IMAGE_LINE.match(stripped).group(2).strip()))
            elif LINK_LINE.match(stripped):
                link = LINK_LINE.match(stripped)
                blocks.append(("link", (link.group(1), link.group(2).strip())))
            else:
                blocks.append(("p", stripped))
        index += 1
    return blocks


def run_xml(text, bold=False):
    body = escape(text)
    if bold:
        return f'<w:r><w:rPr><w:b/></w:rPr><w:t xml:space="preserve">{body}</w:t></w:r>'
    return f'<w:r><w:t xml:space="preserve">{body}</w:t></w:r>'


def paragraph_xml(text, style=None):
    style_xml = f"<w:pPr><w:pStyle w:val=\"{style}\"/></w:pPr>" if style else ""
    return f"<w:p>{style_xml}{run_xml(text)}</w:p>"


def rule_xml(text):
    return (
        "<w:p><w:pPr><w:spacing w:before=\"160\"/>"
        "<w:rPr><w:b/></w:rPr></w:pPr>"
        f"{run_xml(text, True)}</w:p>"
    )


def list_xml(level, text):
    mark = "●" if level <= 1 else "○"
    left = 420 * max(level, 1)
    return (
        f"<w:p><w:pPr><w:ind w:left=\"{left}\" w:hanging=\"280\"/></w:pPr>"
        f"{run_xml(mark + ' ' + text)}</w:p>"
    )


def cell_xml(text, width, header=False):
    pieces = []
    for part in paragraphs_from_cell(text):
        pieces.append(paragraph_xml(part, "TableHeader" if header else None))
    if not pieces:
        pieces.append(paragraph_xml(""))
    return (
        f'<w:tc><w:tcPr><w:tcW w:w="{width}" w:type="dxa"/></w:tcPr>'
        + "".join(pieces)
        + "</w:tc>"
    )


def table_xml(rows):
    body = [
        "<w:tbl>",
        "<w:tblPr><w:tblW w:w=\"9000\" w:type=\"dxa\"/>"
        "<w:tblBorders>"
        "<w:top w:val=\"single\" w:sz=\"4\" w:space=\"0\" w:color=\"666666\"/>"
        "<w:left w:val=\"single\" w:sz=\"4\" w:space=\"0\" w:color=\"666666\"/>"
        "<w:bottom w:val=\"single\" w:sz=\"4\" w:space=\"0\" w:color=\"666666\"/>"
        "<w:right w:val=\"single\" w:sz=\"4\" w:space=\"0\" w:color=\"666666\"/>"
        "<w:insideH w:val=\"single\" w:sz=\"4\" w:space=\"0\" w:color=\"666666\"/>"
        "<w:insideV w:val=\"single\" w:sz=\"4\" w:space=\"0\" w:color=\"666666\"/>"
        "</w:tblBorders></w:tblPr>",
    ]
    for row_index, row in enumerate(rows):
        widths = ["1600", "7400"] if len(row) == 2 else ["2250"] * len(row)
        cells = "".join(
            cell_xml(cell, widths[min(cell_index, len(widths) - 1)], row_index == 0)
            for cell_index, cell in enumerate(row)
        )
        body.append(f"<w:tr>{cells}</w:tr>")
    body.append("</w:tbl>")
    return "".join(body)


def image_pixels(data):
    if data.startswith(b"\x89PNG\r\n\x1a\n") and len(data) >= 24:
        return struct.unpack(">II", data[16:24])
    if data.startswith(b"GIF87a") or data.startswith(b"GIF89a"):
        return struct.unpack("<HH", data[6:10])
    if data.startswith(b"\xff\xd8"):
        index = 2
        while index + 9 < len(data) and data[index] == 0xFF:
            marker = data[index + 1]
            if marker in (0xC0, 0xC1, 0xC2):
                height, width = struct.unpack(">HH", data[index + 5:index + 9])
                return width, height
            if marker in (0xD8, 0xD9):
                index += 2
                continue
            index += 2 + struct.unpack(">H", data[index + 2:index + 4])[0]
    return 0, 0


def image_extent(width, height):
    if width <= 0 or height <= 0:
        return MAX_IMAGE_WIDTH, 3086100
    cx = width * 9525
    cy = height * 9525
    if cx > MAX_IMAGE_WIDTH:
        cy = cy * MAX_IMAGE_WIDTH // cx
        cx = MAX_IMAGE_WIDTH
    return cx, cy


def image_xml(rel_id, picture_id, cx, cy):
    return (
        "<w:p><w:r><w:drawing><wp:inline distT=\"0\" distB=\"0\" distL=\"0\" distR=\"0\">"
        f"<wp:extent cx=\"{cx}\" cy=\"{cy}\"/>"
        "<wp:effectExtent l=\"0\" t=\"0\" r=\"0\" b=\"0\"/>"
        f"<wp:docPr id=\"{picture_id}\" name=\"Picture {picture_id}\"/>"
        "<wp:cNvGraphicFramePr><a:graphicFrameLocks noChangeAspect=\"1\"/></wp:cNvGraphicFramePr>"
        "<a:graphic><a:graphicData uri=\"http://schemas.openxmlformats.org/drawingml/2006/picture\">"
        "<pic:pic><pic:nvPicPr>"
        f"<pic:cNvPr id=\"{picture_id}\" name=\"Picture {picture_id}\"/><pic:cNvPicPr/>"
        "</pic:nvPicPr><pic:blipFill>"
        f"<a:blip r:embed=\"{rel_id}\"/><a:stretch><a:fillRect/></a:stretch>"
        "</pic:blipFill><pic:spPr><a:xfrm>"
        f"<a:off x=\"0\" y=\"0\"/><a:ext cx=\"{cx}\" cy=\"{cy}\"/>"
        "</a:xfrm><a:prstGeom prst=\"rect\"><a:avLst/></a:prstGeom></pic:spPr></pic:pic>"
        "</a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>"
    )


def link_xml(rel_id, label):
    return (
        "<w:p><w:hyperlink r:id=\"" + rel_id + "\">"
        "<w:r><w:rPr><w:color w:val=\"0563C1\"/><w:u w:val=\"single\"/></w:rPr>"
        f"{run_xml(label)}</w:r></w:hyperlink></w:p>"
    )


def document_xml(blocks, images, links):
    body = []
    picture_id = 1
    for kind, value in blocks:
        if kind == "h1":
            body.append(paragraph_xml(value, "Heading1"))
        elif kind == "h2":
            body.append(paragraph_xml(value, "Heading2"))
        elif kind == "h3":
            body.append(paragraph_xml(value, "Heading3"))
        elif kind == "rule":
            body.append(rule_xml(value))
        elif kind == "li":
            level, text = value
            body.append(list_xml(level, text))
        elif kind == "table":
            body.append(table_xml(value))
        elif kind == "image":
            image = images.get(value)
            if image is not None:
                rel_id, cx, cy = image[0], image[1], image[2]
                body.append(image_xml(rel_id, picture_id, cx, cy))
                picture_id += 1
        elif kind == "link":
            label, target = value
            rel_id = links.get(target)
            if rel_id is not None:
                body.append(link_xml(rel_id, label))
        else:
            body.append(paragraph_xml(value))
    body.append(
        "<w:sectPr><w:pgSz w:w=\"11906\" w:h=\"16838\"/>"
        "<w:pgMar w:top=\"1134\" w:right=\"1134\" w:bottom=\"1134\" w:left=\"1134\"/></w:sectPr>"
    )
    return (
        "<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?>"
        "<w:document xmlns:w=\"http://schemas.openxmlformats.org/wordprocessingml/2006/main\" "
        "xmlns:r=\"http://schemas.openxmlformats.org/officeDocument/2006/relationships\" "
        "xmlns:wp=\"http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing\" "
        "xmlns:a=\"http://schemas.openxmlformats.org/drawingml/2006/main\" "
        "xmlns:pic=\"http://schemas.openxmlformats.org/drawingml/2006/picture\">"
        f"<w:body>{''.join(body)}</w:body></w:document>"
    )


STYLES = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>
  <w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:pPr><w:outlineLvl w:val="0"/></w:pPr><w:rPr><w:b/><w:sz w:val="36"/></w:rPr></w:style>
  <w:style w:type="paragraph" w:styleId="Heading2"><w:name w:val="heading 2"/><w:pPr><w:outlineLvl w:val="1"/></w:pPr><w:rPr><w:b/><w:sz w:val="28"/></w:rPr></w:style>
  <w:style w:type="paragraph" w:styleId="Heading3"><w:name w:val="heading 3"/><w:pPr><w:outlineLvl w:val="2"/></w:pPr><w:rPr><w:b/><w:sz w:val="24"/></w:rPr></w:style>
  <w:style w:type="paragraph" w:styleId="TableHeader"><w:name w:val="Table Header"/><w:rPr><w:b/></w:rPr></w:style>
</w:styles>
"""

CONTENT_TYPES = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Default Extension="png" ContentType="image/png"/>
  <Default Extension="jpg" ContentType="image/jpeg"/>
  <Default Extension="jpeg" ContentType="image/jpeg"/>
  <Default Extension="gif" ContentType="image/gif"/>
  <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
  <Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>
</Types>
"""

RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>
"""

def collect_images(source, blocks):
    images = {}
    next_id = 2
    for kind, value in blocks:
        if kind != "image" or value in images:
            continue
        path = Path(value)
        if not path.is_absolute():
            path = source.parent / path
        if not path.is_file():
            continue
        data = path.read_bytes()
        width, height = image_pixels(data)
        cx, cy = image_extent(width, height)
        images[value] = (f"rId{next_id}", cx, cy, path.suffix.lower(), data)
        next_id += 1
    return images


def image_extension(suffix):
    if suffix in (".jpg", ".jpeg"):
        return "jpeg"
    if suffix == ".gif":
        return "gif"
    return "png"


def document_rels(images, links):
    lines = [
        "<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?>",
        "<Relationships xmlns=\"http://schemas.openxmlformats.org/package/2006/relationships\">",
        "<Relationship Id=\"rId1\" Type=\"http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles\" Target=\"styles.xml\"/>",
    ]
    for rel_id, _cx, _cy, suffix, _data in images.values():
        extension = image_extension(suffix)
        lines.append(
            f"<Relationship Id=\"{rel_id}\" "
            "Type=\"http://schemas.openxmlformats.org/officeDocument/2006/relationships/image\" "
            f"Target=\"media/{rel_id}.{extension}\"/>"
        )
    append_link_rels(lines, links)
    lines.append("</Relationships>")
    return "".join(lines)


def collect_links(blocks, next_id):
    links = {}
    for kind, value in blocks:
        if kind != "link":
            continue
        target = value[1]
        if target in links:
            continue
        links[target] = f"rId{next_id}"
        next_id += 1
    return links


def append_link_rels(lines, links):
    for target, rel_id in links.items():
        lines.append(
            f"<Relationship Id=\"{rel_id}\" "
            "Type=\"http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink\" "
            f"Target=\"{escape(target)}\" TargetMode=\"External\"/>"
        )


def write_docx(markdown_path):
    source = Path(markdown_path)
    target = source.with_suffix(".docx")
    blocks = parse_blocks(source.read_text(encoding="utf-8"))
    images = collect_images(source, blocks)
    links = collect_links(blocks, 2 + len(images))
    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED) as package:
        package.writestr("[Content_Types].xml", CONTENT_TYPES)
        package.writestr("_rels/.rels", RELS)
        package.writestr("word/_rels/document.xml.rels", document_rels(images, links))
        package.writestr("word/styles.xml", STYLES)
        package.writestr("word/document.xml", document_xml(blocks, images, links))
        for rel_id, _cx, _cy, suffix, data in images.values():
            extension = image_extension(suffix)
            package.writestr(f"word/media/{rel_id}.{extension}", data)
    return target


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("用法: python md_to_docx.py <需求.md>")
        sys.exit(1)
    print(write_docx(sys.argv[1]))
