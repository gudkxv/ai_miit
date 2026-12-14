"""Проверка текста модели: латинские слова только из исходника."""

import re

COMMON_WORDS = {"sql", "postgresql", "plpgsql", "json"}
WORD_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
REMARK_KINDS = {"comment_contradicts_code", "unclear"}
CLOSE_KIND = {
    "unknown_names": "unknown_name",
    "off_fact": "off_fact",
    "too_long": "too_long",
    "missing_point": "missing_point",
    "extra_point": "extra_point",
    "no_text": "no_text",
    "semicolon": "semicolon",
}


def submit_report(report, sections, remarks):
    """Записать тексты и проверить их. Вторая сдача закрывает то, что снова не прошло."""
    if not isinstance(sections, list):
        sections = []
    if not isinstance(remarks, list):
        remarks = []
    if len(sections) == 0 and len(remarks) == 0:
        return {
            "ok": False,
            "error": "empty_submission",
            "hint": "Передай тексты разделов или замечания. Пустая сдача не считается.",
        }

    report["submission"] = report.get("submission", 0) + 1
    submission = report["submission"]
    last = submission >= 2
    allowed = set(report["allowed_words"])
    known_ids = set(report["fact_ids"])

    incoming, skipped = _incoming(report, sections)

    accepted = []
    rejected = []
    for section_id, section in report["sections"].items():
        if section["review"] in ("ok", "closed"):
            if section_id in incoming:
                skipped.append(section_id)
            continue
        if section_id not in incoming:
            _reject(section, "no_text", [])
            rejected.append({"id": section_id, "reason": "no_text"})
            continue
        problem = _check_section(section, incoming[section_id], allowed)
        if problem is not None:
            _reject(section, problem["reason"], problem.get("unknown_names") or [])
            problem["id"] = section_id
            rejected.append(problem)
            continue
        _accept(section, incoming[section_id])
        accepted.append(section_id)

    bad_remarks = []
    for index, remark in enumerate(remarks):
        problem = _check_remark(remark, known_ids, allowed)
        if problem is None:
            item = {
                "kind": remark["kind"],
                "fact_ids": list(remark["fact_ids"]),
                "text": str(remark["text"]).strip(),
            }
            _save_remark(report, item)
            continue
        problem["index"] = index
        bad_remarks.append(problem)

    closed = []
    if last:
        for section_id, section in report["sections"].items():
            if section["review"] != "rejected":
                continue
            reason = section.get("reason") or "no_text"
            section["review"] = "closed"
            section["text"] = ""
            kind = CLOSE_KIND.get(reason, "no_text")
            report["close_remarks"].append(
                {
                    "kind": kind,
                    "section_id": section_id,
                    "text": _close_text(section, kind),
                }
            )
            closed.append(section_id)

    ok = last or (not rejected and not bad_remarks)
    result = {
        "ok": ok,
        "submission": submission,
        "accepted": accepted,
        "rejected": rejected,
        "bad_remarks": bad_remarks,
        "skipped": skipped,
        "closed": closed,
    }
    if ok:
        result["hint"] = "Проверка закончена."
    else:
        result["hint"] = (
            "Исправь разделы из rejected и замечания из bad_remarks и сдай ещё раз."
        )
    return result


def unknown_words(text, allowed):
    found = []
    seen = set()
    for word in WORD_RE.findall(str(text)):
        low = word.lower()
        if low in allowed or low in COMMON_WORDS:
            continue
        if low in seen:
            continue
        seen.add(low)
        found.append(word)
    return found


def _incoming(report, sections):
    incoming = {}
    skipped = []
    for item in sections:
        if not isinstance(item, dict) or "id" not in item:
            continue
        section_id = item["id"]
        if section_id not in report["sections"]:
            skipped.append(section_id)
            continue
        incoming[section_id] = item
    return incoming, skipped


def _check_section(section, payload, allowed):
    if "items" in section:
        return _check_items(section, payload, allowed)
    return _check_text(section, payload, allowed)


def _check_text(section, payload, allowed):
    text = payload.get("text") or ""
    if not str(text).strip():
        return {"reason": "no_text"}
    unknown = unknown_words(text, allowed)
    if unknown:
        return {"reason": "unknown_names", "unknown_names": unknown}
    if section.get("fill") == "text" and _sentence_marks(text) > 2:
        return {"reason": "too_long"}
    return None


def _check_items(section, payload, allowed):
    raw_items = payload.get("items")
    if not isinstance(raw_items, list):
        raw_items = []
    expected = []
    for item in section["items"]:
        expected.append(item["fact_id"])
    texts = {}
    titles = {}
    got = []
    for raw in raw_items:
        if not isinstance(raw, dict) or "fact_id" not in raw:
            continue
        fact_id = raw["fact_id"]
        got.append(fact_id)
        texts[fact_id] = raw.get("text") or ""
        titles[fact_id] = raw.get("title") or ""

    expected_set = set(expected)
    got_set = set(got)
    missing = []
    for fact_id in expected:
        if fact_id not in got_set:
            missing.append(fact_id)
    extra = []
    seen_extra = set()
    for fact_id in got:
        if fact_id in seen_extra:
            continue
        seen_extra.add(fact_id)
        if fact_id not in expected_set:
            extra.append(fact_id)
    if missing or extra:
        reason = "missing_point" if missing else "extra_point"
        return {"reason": reason, "missing": missing, "extra": extra}

    need_title = section.get("fill") == "steps"
    for item in section["items"]:
        text = texts[item["fact_id"]]
        title = titles[item["fact_id"]]
        if need_title:
            if not str(title).strip():
                return {"reason": "no_text", "fact_id": item["fact_id"]}
            unknown_title = unknown_words(title, allowed)
            if unknown_title:
                return {
                    "reason": "unknown_names",
                    "unknown_names": unknown_title,
                    "fact_id": item["fact_id"],
                }
            if ";" in str(title):
                return {"reason": "semicolon", "fact_id": item["fact_id"]}
        if not str(text).strip():
            return {"reason": "no_text", "fact_id": item["fact_id"]}
        unknown = unknown_words(text, allowed)
        if unknown:
            return {
                "reason": "unknown_names",
                "unknown_names": unknown,
                "fact_id": item["fact_id"],
            }
        if need_title and ";" in str(text):
            return {"reason": "semicolon", "fact_id": item["fact_id"]}
        if not _mentions(text, item.get("names") or []):
            return {"reason": "off_fact", "fact_id": item["fact_id"]}
    return None


def _mentions(text, names):
    if not names:
        return True
    words = set()
    for word in WORD_RE.findall(str(text)):
        words.add(word.lower())
    for name in names:
        if name.lower() in words:
            return True
    return False


def _sentence_marks(text):
    count = 0
    for mark in ".!?":
        count = count + text.count(mark)
    return count


def _accept(section, payload):
    if "items" in section:
        texts = {}
        titles = {}
        for raw in payload.get("items") or []:
            if isinstance(raw, dict) and "fact_id" in raw:
                texts[raw["fact_id"]] = str(raw.get("text") or "").strip()
                titles[raw["fact_id"]] = str(raw.get("title") or "").strip()
        for item in section["items"]:
            item["text"] = texts[item["fact_id"]]
            if section.get("fill") == "steps":
                item["title"] = titles[item["fact_id"]]
        section["text"] = ""
    else:
        section["text"] = str(payload.get("text") or "").strip()
    section["review"] = "ok"
    section["reason"] = ""
    section["unknown_names"] = []


def _reject(section, reason, unknown):
    section["review"] = "rejected"
    section["reason"] = reason
    section["unknown_names"] = unknown
    section["text"] = ""
    for item in section.get("items") or []:
        item["text"] = ""
        if "title" in item:
            item["title"] = ""


def _save_remark(report, item):
    new_ids = sorted(item["fact_ids"])
    for index, old in enumerate(report["model_remarks"]):
        old_ids = sorted(old["fact_ids"])
        if old["kind"] == item["kind"] and old_ids == new_ids:
            report["model_remarks"][index] = item
            return
    report["model_remarks"].append(item)


def _check_remark(remark, known_ids, allowed):
    if not isinstance(remark, dict):
        return {"reason": "unknown_kind"}
    if remark.get("kind") not in REMARK_KINDS:
        return {"reason": "unknown_kind"}
    fact_ids = remark.get("fact_ids") or []
    if not isinstance(fact_ids, list):
        fact_ids = []
    missing = [fact_id for fact_id in fact_ids if fact_id not in known_ids]
    if not fact_ids or missing:
        return {"reason": "unknown_fact_ids", "unknown_fact_ids": missing}
    text = remark.get("text") or ""
    # step_10 и c83 — номера из разбора, их нет в исходнике процедуры.
    allowed_in_remark = set(allowed)
    for fact_id in known_ids:
        allowed_in_remark.add(str(fact_id).lower())
    unknown = unknown_words(text, allowed_in_remark)
    if not str(text).strip() or unknown:
        return {"reason": "unknown_names", "unknown_names": unknown}
    return None


def _close_text(section, kind):
    title = section.get("title") or section.get("id")
    if kind == "unknown_name":
        return f"Раздел «{title}» закрыт: в тексте есть имена, которых нет в коде."
    if kind == "off_fact":
        return f"Раздел «{title}» закрыт: текст ячейки не про этот шаг."
    if kind == "too_long":
        return f"Раздел «{title}» закрыт: больше двух предложений."
    if kind == "missing_point":
        return f"Раздел «{title}» закрыт: не хватает ячеек."
    if kind == "extra_point":
        return f"Раздел «{title}» закрыт: в сдаче есть лишние ячейки."
    if kind == "semicolon":
        return (
            f"Раздел «{title}» закрыт: в тексте есть точка с запятой. "
            "Каждую мысль пиши отдельным предложением."
        )
    return f"Раздел «{title}» закрыт: текст не сдан."
