"""Форма: файл .sql, тип шаблона, скачивание отчёта."""

import os
import tempfile
from pathlib import Path

import streamlit as st

from agent import make_deepseek_chat
from pipeline import run

TEMPLATES = [
    ("load", "Процедура загрузки"),
    ("unload", "Процедура выгрузки"),
    ("log_control", "Функция лог.контроля"),
]

st.set_page_config(page_title="Отчёт по процедуре", layout="centered")

st.markdown(
    """
    <style>
    .block-container {
        max-width: 680px;
        padding-top: 5rem;
    }
    h1 {
        text-align: center;
        letter-spacing: -0.03em;
    }
    h1::after {
        content: "";
        display: block;
        width: 56px;
        height: 3px;
        margin: 0.85rem auto 0;
        border-radius: 999px;
        background: color-mix(in srgb, currentColor 55%, transparent);
    }
    .intro {
        text-align: center;
        line-height: 1.65;
        font-size: 1.05rem;
        margin: 1.35rem auto 2rem auto;
        max-width: 36rem;
        opacity: 0.84;
    }
    header[data-testid="stHeader"] {
        background: transparent;
    }
    .stAppDeployButton {
        display: none;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("Отчёт по процедуре")
st.markdown(
    '<p class="intro">'
    "Данный агент предназначен для формирования текстового описания в формате DOCX. "
    "Для начала работы прикрепите файл, выберите тип разработанного решения "
    'и нажмите кнопку "Построить отчет".'
    "</p>",
    unsafe_allow_html=True,
)

labels = [item[1] for item in TEMPLATES]
picked = st.selectbox("Выберите тип шаблона", labels)
upload = st.file_uploader("Прикрепите файл ПО в формате .sql", type=["sql"])

if st.button("Построить отчёт", type="primary"):
    if upload is None:
        st.error("Нужен файл .sql.")
    elif not os.environ.get("DEEPSEEK_API_KEY"):
        st.error(
            "Нет переменной DEEPSEEK_API_KEY. "
            "Без неё отчёт не собрать: текст процедуры уходит во внешний API."
        )
    else:
        template_id = TEMPLATES[labels.index(picked)][0]
        folder = Path(tempfile.mkdtemp())
        sql_path = folder / upload.name
        sql_path.write_bytes(upload.getvalue())
        with st.spinner("Собираю отчёт"):
            result = run(sql_path, template_id, chat=make_deepseek_chat())
        if not result["ok"]:
            st.error(result["message"])
        else:
            st.success("Отчёт собран.")
            data = Path(result["docx_path"]).read_bytes()
            st.download_button(
                "Скачать report.docx",
                data=data,
                file_name="report.docx",
                mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
            report = result["report"]
            remarks = []
            remarks.extend(report.get("schema_remarks") or [])
            remarks.extend(report.get("model_remarks") or [])
            remarks.extend(report.get("close_remarks") or [])
            if remarks:
                st.subheader("Замечания")
                for remark in remarks:
                    st.write(remark.get("text") or "")
