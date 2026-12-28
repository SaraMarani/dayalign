"""Display eval results using the same runner as the CLI."""

from collections import Counter
from html import escape
from pathlib import Path

import streamlit as st

from evals.run import run

EVALS = Path(__file__).resolve().parents[2] / "evals"
PRESETS = {
    "مدت کارها — بازپخش آفلاین": (
        "eval_duration_policy.jsonl",
        "duration_evaluator:make_replay",
    ),
    "مدت کارها — مدل زنده": (
        "eval_duration_live.jsonl",
        "duration_evaluator:make_live",
    ),
    "فراخوانی ابزار تداخل — مدل زنده": (
        "eval_validation_tool.jsonl",
        "validation_evaluator:make_live",
    ),
}


def main():
    st.markdown(
        '<h1 dir="rtl" style="text-align:right">ارزیابی DayAlign</h1>',
        unsafe_allow_html=True,
    )
    with st.form("eval_run"):
        suite = st.selectbox("مجموعهٔ ارزیابی", list(PRESETS))
        trials = st.number_input(
            "تعداد تکرار هر کیس", min_value=1, max_value=10, value=1, step=1
        )
        case_id = st.text_input("شناسهٔ کیس (اختیاری)").strip() or None
        submitted = st.form_submit_button("اجرای ارزیابی")
    if submitted:
        file, evaluator = PRESETS[suite]
        st.session_state.pop("eval_report", None)
        try:
            with st.spinner("در حال اجرای کیس‌ها…"):
                results = list(
                    run(
                        EVALS / file,
                        f"evals.{evaluator}",
                        trials=int(trials),
                        case_id=case_id,
                    )
                )
        except Exception as error:
            st.error(f"شروع ارزیابی ناموفق بود: {type(error).__name__}")
        else:
            st.session_state.eval_report = (suite, results)

    if "eval_report" not in st.session_state:
        return
    suite, results = st.session_state.eval_report
    st.subheader(suite)
    counts = Counter(row["status"] for row in results)
    for col, status in zip(st.columns(3), ("PASS", "FAIL", "ERROR")):
        col.metric(status, counts[status])
    st.dataframe(
        [{key: row[key] for key in ("case", "trial", "status")} for row in results],
        hide_index=True,
    )
    for row in results:
        with st.expander(f"{row['status']} · {row['case']} · #{row['trial']}"):
            for entry in row.get("transcript", []):
                label = "کاربر" if entry["role"] == "user" else "DayAlign"
                text = escape(entry["text"])
                st.markdown(
                    f'<div dir="rtl" style="text-align:right;margin-bottom:1rem">'
                    f'<b>{label}</b><div style="white-space:pre-wrap;overflow-wrap:anywhere">'
                    f"{text}</div></div>",
                    unsafe_allow_html=True,
                )

            st.markdown("**جزئیات ارزیابی**")
            if row["status"] == "PASS" and not row["details"]:
                st.caption("ارزیاب هیچ ایرادی ثبت نکرد.")
            else:
                st.json(row["details"])


main()
