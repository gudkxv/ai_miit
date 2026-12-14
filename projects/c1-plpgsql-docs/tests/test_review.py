from review import submit_report


def _report():
    return {
        "submission": 0,
        "allowed_words": ["msg_inbox", "wagon_disloc", "proc_accept_disloc_message"],
        "fact_ids": ["c13", "step_1", "chk_1"],
        "sections": {
            "purpose": {
                "id": "purpose",
                "title": "Назначение",
                "fill": "text",
                "text": "",
                "review": "pending",
                "reason": "",
                "unknown_names": [],
            },
            "logic": {
                "id": "logic",
                "title": "Описание логики",
                "fill": "steps",
                "text": "",
                "review": "pending",
                "reason": "",
                "unknown_names": [],
                "items": [
                    {
                        "fact_id": "step_1",
                        "label": "step_1, строка 21, sql, таблицы: select msg_inbox",
                        "names": ["msg_inbox"],
                        "title": "",
                        "text": "",
                    }
                ],
            },
        },
        "model_remarks": [],
        "close_remarks": [],
    }


def test_invented_name_is_rejected_and_second_submit_closes_it():
    report = _report()
    first = submit_report(
        report,
        [
            {"id": "purpose", "text": "Пишет в NotARealName."},
            {
                "id": "logic",
                "items": [
                    {
                        "fact_id": "step_1",
                        "title": "Чтение сообщения",
                        "text": "Читает msg_inbox и пишет wagon_disloc.",
                    }
                ],
            },
        ],
        [],
    )
    assert first["ok"] is False
    assert first["rejected"][0]["id"] == "purpose"
    assert "NotARealName" in first["rejected"][0]["unknown_names"]
    assert report["sections"]["logic"]["review"] == "ok"

    second = submit_report(
        report,
        [{"id": "purpose", "text": "Снова NotARealName."}],
        [],
    )
    assert second["ok"] is True
    assert second["closed"] == ["purpose"]
    assert report["sections"]["purpose"]["review"] == "closed"
    assert report["sections"]["purpose"]["text"] == ""
    assert report["close_remarks"][0]["kind"] == "unknown_name"
    assert report["sections"]["logic"]["review"] == "ok"
    assert report["sections"]["logic"]["items"][0]["text"].startswith("Читает msg_inbox")
    assert report["sections"]["logic"]["items"][0]["title"] == "Чтение сообщения"


def _ok_sections():
    return [
        {"id": "purpose", "text": "Принимает сообщение."},
        {
            "id": "logic",
            "items": [
                {
                    "fact_id": "step_1",
                    "title": "Чтение сообщения",
                    "text": "Читает msg_inbox.",
                }
            ],
        },
    ]


def test_remark_may_name_fact_ids():
    report = _report()
    result = submit_report(
        report,
        _ok_sections(),
        [
            {
                "kind": "comment_contradicts_code",
                "fact_ids": ["c13", "step_1"],
                "text": "Комментарий c13 спорит с step_1: код пишет в wagon_disloc.",
            }
        ],
    )
    assert result["ok"] is True
    assert result["bad_remarks"] == []
    assert len(report["model_remarks"]) == 1
    assert "c13" in report["model_remarks"][0]["text"]


def test_invented_name_in_remark_is_still_rejected():
    report = _report()
    result = submit_report(
        report,
        _ok_sections(),
        [
            {
                "kind": "comment_contradicts_code",
                "fact_ids": ["c13", "step_1"],
                "text": "Комментарий c13 ссылается на GhostTable.",
            }
        ],
    )
    assert result["ok"] is False
    assert result["bad_remarks"][0]["reason"] == "unknown_names"
    assert result["bad_remarks"][0]["unknown_names"] == ["GhostTable"]
    assert report["model_remarks"] == []


def test_same_remark_is_replaced_on_second_submit():
    report = _report()
    remark = {
        "kind": "comment_contradicts_code",
        "fact_ids": ["step_1", "c13"],
        "text": "Комментарий c13 спорит с step_1.",
    }
    submit_report(report, _ok_sections(), [remark])
    remark["text"] = "Комментарий c13 не совпадает с кодом step_1."
    submit_report(report, [], [remark])
    assert len(report["model_remarks"]) == 1
    assert "не совпадает" in report["model_remarks"][0]["text"]


def test_unknown_fact_id_is_rejected():
    report = _report()
    result = submit_report(
        report,
        [
            {"id": "purpose", "text": "Принимает сообщение."},
            {
                "id": "logic",
                "items": [
                    {
                        "fact_id": "step_1",
                        "title": "Чтение сообщения",
                        "text": "Читает msg_inbox.",
                    }
                ],
            },
        ],
        [
            {
                "kind": "comment_contradicts_code",
                "fact_ids": ["c13", "no_such_fact"],
                "text": "Комментарий спорит с шагом.",
            }
        ],
    )
    assert result["ok"] is False
    assert result["bad_remarks"][0]["reason"] == "unknown_fact_ids"
    assert "no_such_fact" in result["bad_remarks"][0]["unknown_fact_ids"]


def test_empty_submission_does_not_count():
    report = _report()
    result = submit_report(report, [], [])
    assert result["error"] == "empty_submission"
    assert report["submission"] == 0


def test_missing_step_is_rejected():
    report = _report()
    result = submit_report(
        report,
        [
            {"id": "purpose", "text": "Принимает сообщение."},
            {"id": "logic", "items": []},
        ],
        [],
    )
    assert result["ok"] is False
    assert result["rejected"][0]["id"] == "logic"
    assert result["rejected"][0]["reason"] == "missing_point"
    assert result["rejected"][0]["missing"] == ["step_1"]


def test_step_text_about_another_table_is_rejected():
    report = _report()
    result = submit_report(
        report,
        [
            {"id": "purpose", "text": "Принимает сообщение."},
            {
                "id": "logic",
                "items": [
                    {
                        "fact_id": "step_1",
                        "title": "Запись дислокации",
                        "text": "Пишет в wagon_disloc.",
                    }
                ],
            },
        ],
        [],
    )
    assert result["ok"] is False
    assert result["rejected"][0]["reason"] == "off_fact"
    assert result["rejected"][0]["fact_id"] == "step_1"
    assert report["sections"]["logic"]["items"][0]["text"] == ""


def test_purpose_longer_than_two_sentences_is_rejected():
    report = _report()
    result = submit_report(
        report,
        [
            {"id": "purpose", "text": "Раз. Два. Три."},
            {
                "id": "logic",
                "items": [
                    {
                        "fact_id": "step_1",
                        "title": "Чтение сообщения",
                        "text": "Читает msg_inbox.",
                    }
                ],
            },
        ],
        [],
    )
    assert result["ok"] is False
    assert result["rejected"][0]["id"] == "purpose"
    assert result["rejected"][0]["reason"] == "too_long"


def test_semicolon_in_logic_text_is_rejected():
    report = _report()
    result = submit_report(
        report,
        [
            {"id": "purpose", "text": "Принимает сообщение."},
            {
                "id": "logic",
                "items": [
                    {
                        "fact_id": "step_1",
                        "title": "Чтение сообщения",
                        "text": "Читает msg_inbox; пишет wagon_disloc.",
                    }
                ],
            },
        ],
        [],
    )
    assert result["ok"] is False
    assert result["rejected"][0]["reason"] == "semicolon"
    assert result["rejected"][0]["fact_id"] == "step_1"


def test_step_without_title_is_rejected():
    report = _report()
    result = submit_report(
        report,
        [
            {"id": "purpose", "text": "Принимает сообщение."},
            {
                "id": "logic",
                "items": [{"fact_id": "step_1", "title": "", "text": "Читает msg_inbox."}],
            },
        ],
        [],
    )
    assert result["ok"] is False
    assert result["rejected"][0]["reason"] == "no_text"
    assert result["rejected"][0]["fact_id"] == "step_1"
