"""Каркас отчёта по выбранному шаблону."""

import json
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

    sections = {}
    for section_id in template["model_sections"]:
        title = SECTION_TITLES.get(section_id, section_id)
        sections[section_id] = {
            "id": section_id,
            "title": title,
            "text": "",
            "review": "pending",
            "reason": "",
            "unknown_names": [],
        }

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
