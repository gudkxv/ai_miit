from docx import Document

from agent import dispatch
from conftest import PROCEDURES
from parse import parse_procedure
from pipeline import run
from template import _step_names


def _scripted(answers):
    state = {"n": 0}

    def chat(messages, tools):
        answer = answers[min(state["n"], len(answers) - 1)]
        state["n"] += 1
        return answer

    def count():
        return state["n"]

    chat.count = count
    return chat


def _submit(sections, remarks=None):
    return {
        "content": "",
        "tool_calls": [
            {
                "id": "call-1",
                "name": "submit_report",
                "arguments": {"sections": sections, "remarks": remarks or []},
            }
        ],
    }


def _logic_items(sql_name, first_text=None):
    facts = parse_procedure(PROCEDURES / sql_name)
    items = []
    for index, step in enumerate(facts["steps"]):
        names = _step_names(step)
        if index == 0 and first_text:
            text = first_text
            title = "Первый шаг"
        elif names:
            text = "Работает с " + names[0] + "."
            title = "Работа с " + names[0]
        else:
            text = "Пишет сообщение в журнал."
            title = "Сообщение в журнал"
        items.append({"fact_id": step["id"], "title": title, "text": text})
    return items


def _text(path):
    doc = Document(path)
    return "\n".join(paragraph.text for paragraph in doc.paragraphs)


def test_fake_model_submits_once_and_stops(tmp_path):
    chat = _scripted(
        [
            _submit(
                [
                    {"id": "purpose", "text": "Процедура принимает сообщение о вагонной операции."},
                    {
                        "id": "logic",
                        "items": _logic_items(
                            "01_accept_disloc_message.sql",
                            "Читает msg_inbox и обновляет wagon_disloc.",
                        ),
                    },
                ]
            ),
            _submit(
                [
                    {"id": "purpose", "text": "Этот второй вызов не должен случиться."},
                    {"id": "logic", "items": []},
                ]
            ),
        ]
    )
    result = run(
        PROCEDURES / "01_accept_disloc_message.sql",
        "load",
        run_dir=tmp_path,
        chat=chat,
    )
    assert result["ok"] is True
    assert chat.count() == 1
    text = _text(result["docx_path"])
    assert "принимает сообщение о вагонной операции" in text
    assert "Читает msg_inbox и обновляет wagon_disloc." in text
    assert "1. Первый шаг" in text
    assert "Реализовано с помощью запроса:" in text


def test_fake_model_fixes_unknown_name(tmp_path):
    chat = _scripted(
        [
            _submit(
                [
                    {"id": "purpose", "text": "Пишет в NotARealName."},
                    {
                        "id": "logic",
                        "items": _logic_items(
                            "01_accept_disloc_message.sql",
                            "Читает msg_inbox.",
                        ),
                    },
                ]
            ),
            _submit([{"id": "purpose", "text": "Принимает сообщение из очереди."}]),
        ]
    )
    result = run(
        PROCEDURES / "01_accept_disloc_message.sql",
        "load",
        run_dir=tmp_path,
        chat=chat,
    )
    assert result["ok"] is True
    assert chat.count() == 2
    text = _text(result["docx_path"])
    assert "NotARealName" not in text
    assert "Принимает сообщение из очереди." in text
    assert "Читает msg_inbox." in text


def test_two_replies_without_tools_stop(tmp_path):
    chat = _scripted(
        [
            {"content": "Сейчас опишу процедуру.", "tool_calls": []},
            {"content": "Всё ещё без инструмента.", "tool_calls": []},
        ]
    )
    result = run(
        PROCEDURES / "01_accept_disloc_message.sql",
        "load",
        run_dir=tmp_path,
        chat=chat,
    )
    assert result["ok"] is False
    assert result["message"] == "отчёт не собран"
    assert chat.count() == 2
    assert not (tmp_path / "report.docx").exists()
    log = (tmp_path / "log.jsonl").read_text(encoding="utf-8")
    assert "model" in log


def test_lookup_loop_hits_the_limit(tmp_path):
    chat = _scripted(
        [
            {
                "content": "",
                "tool_calls": [
                    {
                        "id": "g",
                        "name": "lookup_glossary",
                        "arguments": {"names": ["rsv_st_code"]},
                    }
                ],
            }
        ]
    )
    result = run(
        PROCEDURES / "03_build_daily_supply_plan.sql",
        "load",
        run_dir=tmp_path,
        chat=chat,
    )
    assert result["ok"] is False
    assert result["message"] == "отчёт не собран"
    assert chat.count() == 10


def test_dispatch_unknown_tool():
    result = dispatch(
        {"name": "build_docx", "arguments": {}},
        report={},
        schema={},
        glossary={},
    )
    assert result["error"] == "unknown_tool"
