"""Каркас отчёта по выбранному шаблону."""

import json
import re
from pathlib import Path


SECTION_TITLES = {
    "purpose": "Назначение",
    "logic": "Описание логики",
    "log_control": "Описание логического контроля",
}


TEMPLATE_FILES = {
    "load": "template_load.json",
    "unload": "template_unload.json",
    "log_control": "template_log_control.json",
}

WORD_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
SQL_WORDS = {
    "select", "from", "where", "and", "or", "not", "is", "null", "in", "exists",
    "true", "false", "as", "on", "join", "left", "right", "inner", "outer",
    "between", "like", "ilike", "distinct", "case", "when", "then", "else", "end",
    "into", "values", "set", "update", "insert", "delete", "with", "by", "order",
    "group", "having", "limit", "offset", "asc", "desc", "nulls", "first", "last",
}


def load_template(folder, template_id):
    """Открыть JSON того типа, который выбран в форме."""
    filename = TEMPLATE_FILES.get(template_id)
    if filename is None:
        return None
    path = Path(folder) / filename
    if not path.is_file():
        return None
    template = json.loads(path.read_text(encoding="utf-8"))
    if template.get("id") != template_id:
        return None
    return template


def fill_template(facts, template, schema):
    if not template:
        return {"ok": False, "error": "unknown_template"}

    block_by_id = {}
    for block in template["blocks"]:
        block_by_id[block["id"]] = block

    sections = {}
    for section_id in template["model_sections"]:
        block = block_by_id.get(section_id) or {}
        sections[section_id] = _make_section(section_id, block, facts)

    which = "all"
    for block in template["blocks"]:
        if block["id"] == "tables":
            which = block.get("which", "all")

    tables = []
    for obj in facts["objects"]:
        if obj["defined_here"]:
            continue
        if which == "insert" and "insert" not in obj["actions"]:
            continue
        if which == "insert":
            columns = list(obj.get("insert_columns") or [])
        else:
            columns = [col["name"] for col in schema.get(obj["name"], [])]
        tables.append(
            {
                "name": obj["name"],
                "actions": list(obj["actions"]),
                "columns": columns,
            }
        )
    tables.sort(key=lambda item: item["name"])

    call_example = ""
    return_line = ""
    block_ids = [block["id"] for block in template["blocks"]]
    if "call_example" in block_ids:
        args = ", ".join(f"<{param['name']} {param['type']}>" for param in facts["params"])
        name = facts["routine"]["name"]
        if facts["routine"]["kind"] == "procedure":
            call_example = f"CALL {name}({args});"
        else:
            call_example = f"SELECT {name}({args});"
        returns = facts["returns"]
        if returns["kind"] == "scalar" and returns["type"]:
            return_line = f"Возвращает {returns['type']}"
        elif returns["kind"] == "table":
            return_line = "Возвращает таблицу"

    return {
        "ok": True,
        "template_id": template["id"],
        "template_title": template["title"],
        "doc_kind": template.get("doc_kind") or "",
        "routine": facts["routine"],
        "meta": {
            "github": template.get("github", ""),
            "developer": template["developer"],
            "technologist": template["technologist"],
        },
        "blocks": template["blocks"],
        "sections": sections,
        "params": facts["params"],
        "checks": facts["checks"],
        "handlers": facts["handlers"],
        "tables": tables,
        "returns": facts["returns"],
        "call_example": call_example,
        "return_line": return_line,
        "steps": facts["steps"],
        "comments": facts["comments"],
        "header_comments": facts["header_comments"],
        "schema_remarks": [],
        "model_remarks": [],
        "close_remarks": [],
        "submission": 0,
        "allowed_words": facts["allowed_words"],
        "fact_ids": facts["fact_ids"],
        "source": facts["source"],
    }


def _make_section(section_id, block, facts):
    title = block.get("title") or SECTION_TITLES.get(section_id, section_id)
    fill = block.get("fill") or "text"
    section = {
        "id": section_id,
        "title": title,
        "fill": fill,
        "text": "",
        "review": "pending",
        "reason": "",
        "unknown_names": [],
    }
    if fill == "steps":
        items = []
        for step in facts["steps"]:
            items.append(_step_item(step))
        section["items"] = items
    elif fill == "checks":
        items = []
        for check in facts["checks"]:
            items.append(_check_item(check))
        section["items"] = items
    if fill in ("steps", "checks") and len(section.get("items") or []) == 0:
        section["review"] = "ok"
    return section


def _step_item(step):
    code, caption = _step_code(step)
    return {
        "fact_id": step["id"],
        "label": _step_label(step),
        "names": _step_names(step),
        "line": step.get("line"),
        "code": code,
        "code_caption": caption,
        "title": "",
        "text": "",
    }


def _step_code(step):
    if step.get("kind") == "notice":
        message = step.get("message") or ""
        return "RAISE NOTICE '" + message + "'", "Реализовано с помощью оператора:"
    return (step.get("sql") or "").strip(), "Реализовано с помощью запроса:"


def _check_item(check):
    return {
        "fact_id": check["id"],
        "label": _check_label(check),
        "names": _check_names(check),
        "text": "",
    }


def _step_label(step):
    parts = [step["id"], "строка " + _line(step.get("line")), step.get("kind") or ""]
    tables = []
    for table in step.get("tables") or []:
        tables.append(table["action"] + " " + table["name"])
    if tables:
        parts.append("таблицы: " + ", ".join(tables))
    message = (step.get("message") or "").strip()
    if message:
        parts.append(message)
    return ", ".join(parts)


def _check_label(check):
    condition = " ".join((check.get("condition") or "").split())
    return check["id"] + ", строка " + _line(check.get("line")) + ", " + condition


def _step_names(step):
    names = []
    for table in step.get("tables") or []:
        if table.get("name"):
            names.append(table["name"])
    for call in step.get("calls") or []:
        if isinstance(call, str) and call:
            names.append(call)
        elif isinstance(call, dict) and call.get("name"):
            names.append(call["name"])
    for name in step.get("created") or []:
        if name:
            names.append(name)
    for name in step.get("order_by") or []:
        if name:
            names.append(name)
    return _unique(names)


def _check_names(check):
    names = []
    for word in WORD_RE.findall(check.get("condition") or ""):
        if word.lower() in SQL_WORDS:
            continue
        names.append(word)
    return _unique(names)


def _unique(names):
    result = []
    seen = set()
    for name in names:
        key = name.lower()
        if key in seen:
            continue
        seen.add(key)
        result.append(name)
    return result


def _line(value):
    if value is None:
        return "—"
    return str(value)
