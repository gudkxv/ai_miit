"""Сборка .docx. Модель этот файл не пишет."""

from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from pglast import prettify


def build_docx(report, path):
    doc = Document()
    kind = report.get("doc_kind") or ""
    if kind:
        _center(doc, kind, bold=True)
    _center(doc, report["routine"]["name"], bold=True)
    _center(doc, _model_text(report, "purpose"), bold=True)

    meta = doc.add_table(rows=4, cols=2)
    meta.style = "Table Grid"
    rows = [
        ("Имя процедуры", report["routine"]["name"]),
        ("Ссылка на github системы", report["meta"].get("github") or ""),
        ("Имя разработчика", report["meta"]["developer"]),
        ("Имя технолога", report["meta"]["technologist"]),
    ]
    for index, (label, value) in enumerate(rows):
        meta.rows[index].cells[0].text = label
        meta.rows[index].cells[1].text = value

    for block in report["blocks"]:
        block_id = block["id"]
        if block_id == "purpose":
            continue
        doc.add_heading(block["title"], level=1)
        if block_id == "params":
            _params(doc, report)
        elif block_id == "logic":
            _write_model_section(doc, report, "logic")
        elif block_id == "log_control":
            _write_model_section(doc, report, "log_control")
        elif block_id == "errors":
            _errors(doc, report)
        elif block_id == "tables":
            _tables(doc, report)
        elif block_id == "output":
            _output(doc, report)
        elif block_id == "call_example":
            _call_example(doc, report)

    remarks = []
    remarks.extend(report.get("schema_remarks") or [])
    remarks.extend(report.get("model_remarks") or [])
    remarks.extend(report.get("close_remarks") or [])
    if remarks:
        doc.add_heading("Замечания", level=1)
        for remark in remarks:
            doc.add_paragraph(remark.get("text") or "")

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(path)
    return str(path)


def _center(doc, text, bold):
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run(text or "")
    run.bold = bold


def _write_model_section(doc, report, section_id):
    section = report["sections"].get(section_id)
    if section is None:
        doc.add_paragraph("текст не сдан")
        return
    if "items" in section:
        _write_items(doc, section)
        return
    doc.add_paragraph(_model_text(report, section_id))


def _write_items(doc, section):
    items = section.get("items") or []
    if section.get("fill") == "steps":
        _write_step_items(doc, section, items)
        return
    if section.get("review") == "closed":
        doc.add_paragraph("раздел закрыт проверкой")
        return
    if not items:
        doc.add_paragraph("в коде нет")
        return
    ready = section.get("review") == "ok"
    for item in items:
        doc.add_paragraph(item.get("label") or item.get("fact_id") or "")
        text = (item.get("text") or "").strip()
        if ready and text:
            doc.add_paragraph(text)
        else:
            doc.add_paragraph("текст не сдан")


def _write_step_items(doc, section, items):
    if not items:
        doc.add_paragraph("в коде нет")
        return
    ready = section.get("review") == "ok"
    closed = section.get("review") == "closed"
    for number, item in enumerate(items, start=1):
        title = (item.get("title") or "").strip()
        if ready and title:
            heading = str(number) + ". " + title
        else:
            heading = str(number) + "."
        doc.add_heading(heading, level=2)
        doc.add_paragraph("Строка " + _line(item.get("line")))
        text = (item.get("text") or "").strip()
        if closed:
            doc.add_paragraph("раздел закрыт проверкой")
        elif ready and text:
            doc.add_paragraph(text)
        else:
            doc.add_paragraph("текст не сдан")
        code = (item.get("code") or "").strip()
        if code:
            caption = item.get("code_caption") or "Реализовано с помощью запроса:"
            doc.add_paragraph(caption)
            if "запроса" in caption:
                shown = _pretty_sql(code)
            else:
                shown = code
            _code_block(doc, shown)


def _pretty_sql(sql):
    text = sql.strip().rstrip(";")
    try:
        return prettify(text).strip()
    except Exception:
        pass
    try:
        pretty = prettify("SELECT 1 WHERE " + text).strip()
    except Exception:
        return text
    prefix = "SELECT 1\nWHERE "
    if not pretty.startswith(prefix):
        return text
    return _align_open_paren(_dedent(pretty[len(prefix):]))


def _dedent(text):
    lines = text.splitlines()
    cuts = []
    for line in lines:
        if line.strip():
            cuts.append(len(line) - len(line.lstrip(" ")))
    if not cuts:
        return text
    cut = min(cuts)
    result = []
    for line in lines:
        if line.strip():
            result.append(line[cut:])
        else:
            result.append("")
    return "\n".join(result)


def _align_open_paren(text):
    lines = text.splitlines()
    if len(lines) < 2:
        return text
    open_at = lines[0].find("(")
    if open_at < 0:
        return text
    second_indent = len(lines[1]) - len(lines[1].lstrip(" "))
    shift = second_indent - (open_at + 1)
    if shift <= 0:
        return text
    result = [lines[0]]
    for line in lines[1:]:
        if line.startswith(" " * shift):
            result.append(line[shift:])
        else:
            result.append(line)
    return "\n".join(result)


def _code_block(doc, text):
    paragraph = doc.add_paragraph()
    paragraph.paragraph_format.left_indent = Cm(0.4)
    paragraph.paragraph_format.space_before = Pt(2)
    paragraph.paragraph_format.space_after = Pt(8)
    _shade(paragraph, "F3F4F6")
    lines = text.splitlines()
    if not lines:
        lines = [""]
    for index, line in enumerate(lines):
        run = paragraph.add_run(line)
        run.font.name = "Courier New"
        run.font.size = Pt(10)
        run.font.color.rgb = RGBColor(0x1F, 0x29, 0x37)
        if index < len(lines) - 1:
            run.add_break()
    return paragraph


def _shade(paragraph, color):
    props = paragraph._p.get_or_add_pPr()
    shade = OxmlElement("w:shd")
    shade.set(qn("w:val"), "clear")
    shade.set(qn("w:color"), "auto")
    shade.set(qn("w:fill"), color)
    props.append(shade)


def _model_text(report, section_id):
    section = report["sections"].get(section_id)
    if section is None:
        return "текст не сдан"
    if section["review"] == "ok" and section["text"].strip():
        return section["text"].strip()
    if section["review"] == "closed":
        return "раздел закрыт проверкой"
    return "текст не сдан"


def _params(doc, report):
    params = report["params"]
    if not params:
        doc.add_paragraph("в коде нет")
        return
    table = doc.add_table(rows=1 + len(params), cols=3)
    table.style = "Table Grid"
    headers = ["Имя", "Тип", "Комментарий"]
    for index, header in enumerate(headers):
        table.rows[0].cells[index].text = header
    for row_index, param in enumerate(params, start=1):
        table.rows[row_index].cells[0].text = param["name"]
        table.rows[row_index].cells[1].text = param["type"]
        table.rows[row_index].cells[2].text = param.get("comment") or ""


def _errors(doc, report):
    checks = report["checks"]
    handlers = report["handlers"]
    if not checks and not handlers:
        doc.add_paragraph("в коде нет")
        return
    total = len(checks) + len(handlers)
    table = doc.add_table(rows=1 + total, cols=4)
    table.style = "Table Grid"
    for index, header in enumerate(["Строка", "Условие или обработчик", "Текст", "Код"]):
        table.rows[0].cells[index].text = header
    row_index = 1
    for check in checks:
        table.rows[row_index].cells[0].text = _line(check.get("line"))
        table.rows[row_index].cells[1].text = check.get("condition") or ""
        table.rows[row_index].cells[2].text = check.get("message") or ""
        table.rows[row_index].cells[3].text = check.get("errcode") or ""
        row_index += 1
    for handler in handlers:
        table.rows[row_index].cells[0].text = _line(handler.get("line"))
        names = ", ".join(handler.get("conditions") or [])
        table.rows[row_index].cells[1].text = f"WHEN {names}"
        table.rows[row_index].cells[2].text = " | ".join(handler.get("actions") or [])
        table.rows[row_index].cells[3].text = ""
        row_index += 1


def _tables(doc, report):
    tables = report["tables"]
    if not tables:
        doc.add_paragraph("в коде нет")
        return
    table = doc.add_table(rows=1 + len(tables), cols=3)
    table.style = "Table Grid"
    for index, header in enumerate(["Имя", "Действие", "Колонки"]):
        table.rows[0].cells[index].text = header
    for row_index, item in enumerate(tables, start=1):
        table.rows[row_index].cells[0].text = item["name"]
        table.rows[row_index].cells[1].text = ", ".join(item["actions"])
        table.rows[row_index].cells[2].text = ", ".join(item["columns"])


def _output(doc, report):
    returns = report["returns"]
    if returns["kind"] == "table" and returns["columns"]:
        columns = returns["columns"]
        table = doc.add_table(rows=1 + len(columns), cols=2)
        table.style = "Table Grid"
        table.rows[0].cells[0].text = "Имя"
        table.rows[0].cells[1].text = "Тип"
        for row_index, column in enumerate(columns, start=1):
            table.rows[row_index].cells[0].text = column["name"]
            table.rows[row_index].cells[1].text = column["type"]
        return
    if returns["kind"] == "scalar" and returns["type"]:
        table = doc.add_table(rows=2, cols=2)
        table.style = "Table Grid"
        table.rows[0].cells[0].text = "Имя"
        table.rows[0].cells[1].text = "Тип"
        table.rows[1].cells[0].text = "значение"
        table.rows[1].cells[1].text = returns["type"]
        return
    doc.add_paragraph("в коде нет")


def _call_example(doc, report):
    if not report.get("call_example"):
        doc.add_paragraph("в коде нет")
        return
    doc.add_paragraph(report["call_example"])
    if report.get("return_line"):
        doc.add_paragraph(report["return_line"])


def _line(value):
    if value is None:
        return ""
    return str(value)
