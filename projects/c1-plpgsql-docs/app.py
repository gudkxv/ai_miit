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

st.set_page_config(page_title="Агент для построения отчета по ПО", layout="centered")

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
    .intro p {
        margin: 0 0 0.35rem 0;
    }
    .intro ol {
        display: inline-block;
        text-align: left;
        margin: 0.35rem auto 0;
        padding-left: 1.4rem;
    }
    .intro li {
        margin: 0.15rem 0;
    }
    [data-testid="stElementContainer"]:has([data-testid="stButton"]) {
        width: 100%;
        display: flex;
        justify-content: center;
        margin-top: 0.4rem;
    }
    [data-testid="stButton"] {
        width: auto;
    }
    [data-testid="stButton"] button {
        font-size: 1.35rem;
        line-height: 1.3;
        padding: 0.9rem 2.8rem;
        min-height: 3.6rem;
    }
    [data-testid="stElementContainer"]:has([data-testid="stDownloadButton"]) {
        width: 100%;
        display: flex;
        justify-content: center;
        margin-top: 0.4rem;
    }
    [data-testid="stDownloadButton"] button {
        font-size: 1.35rem;
        line-height: 1.3;
        padding: 0.9rem 2.8rem;
        min-height: 3.6rem;
        background-color: #2f9e44 !important;
        border: none !important;
        color: #ffffff !important;
    }
    [data-testid="stDownloadButton"] button:hover,
    [data-testid="stDownloadButton"] button:focus,
    [data-testid="stDownloadButton"] button:active {
        background-color: #26863a !important;
        color: #ffffff !important;
        border: none !important;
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

st.title("Агент для построения отчета по ПО")
st.markdown(
    """
    <div class="intro">
    <p>Данный агент предназначен для формирования текстового описания в формате DOCX.</p>
    <p>Для начала работы:</p>
    <ol>
    <li>Выберите тип шаблона разработанного решения из выпадающего списка</li>
    <li>Прикрепите файл с программой</li>
    <li>Нажмите кнопку "Построить отчет".</li>
    <li>Дождитесь окончания работы агента</li>
    <li>Скачайте полученный отчет по кнопке "Скачать отчет"</li>
    </ol>
    </div>
    """,
    unsafe_allow_html=True,
)

labels = [item[1] for item in TEMPLATES]
picked = st.selectbox("Выберите тип шаблона", labels)
upload = st.file_uploader("Прикрепите файл ПО в формате .sql", type=["sql"])

if st.button("Построить отчет", type="primary"):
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
                "Скачать отчет",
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
