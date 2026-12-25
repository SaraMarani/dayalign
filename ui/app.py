"""A minimal Persian-first chat UI for DayAlign."""
import sys
from html import escape
from pathlib import Path

import streamlit as st

# Streamlit can run this file directly from the ui/ directory.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from agent.conversation import Conversation, chat


STYLE = """
<style>
.dayalign-header { text-align: right; margin-bottom: 1.4rem; }
.dayalign-header h1 { padding-bottom: .35rem; }
.dayalign-message {
    text-align: right;
    font-family: Tahoma, Arial, sans-serif;
    line-height: 1.85;
    padding: .7rem 1rem;
    margin: .55rem 0;
    border-radius: .8rem;
    border-inline-start: 4px solid;
}
.dayalign-user { background: #eaf2ff; color: #142d52; border-color: #2867be; }
.dayalign-assistant { background: #e8f7ef; color: #173e30; border-color: #21805e; }
.dayalign-text { white-space: pre-wrap; overflow-wrap: anywhere; }
[data-testid="stChatInput"] textarea { direction: rtl; text-align: right; }
</style>
"""


def show_message(role: str, text: str) -> None:
    label = "شما" if role == "user" else "DayAlign"
    st.markdown(
        f'<div class="dayalign-message dayalign-{role}" dir="rtl" lang="fa">'
        f'<strong><bdi>{label}</bdi></strong>'
        f'<div class="dayalign-text">{escape(text)}</div></div>',
        unsafe_allow_html=True,
    )


def main() -> None:
    st.set_page_config(page_title="DayAlign", page_icon="📅")
    st.markdown(STYLE, unsafe_allow_html=True)
    st.markdown(
        '<div class="dayalign-header" dir="rtl" lang="fa">'
        '<h1><bdi>DayAlign</bdi></h1><p>دستیار برنامه‌ریزی روزانه</p></div>',
        unsafe_allow_html=True,
    )

    if "conversation" not in st.session_state:
        try:
            st.session_state.conversation = Conversation()
        except (ValueError, ImportError):
            show_message("assistant", "ایجنت راه‌اندازی نشد. نصب وابستگی‌ها و تنظیمات فایل ‎.env‎ را بررسی کن.")
            return
        st.session_state.visible_messages = []

    history = st.session_state.visible_messages
    for role, text in history:
        show_message(role, text)

    prompt = st.chat_input("برنامهٔ امروزت را بنویس…")
    if not prompt or not prompt.strip():
        return

    prompt = prompt.strip()
    history.append(("user", prompt))
    show_message("user", prompt)
    with st.spinner("در حال آماده‌کردن پاسخ…"):
        try:
            answer = chat(st.session_state.conversation, prompt)
        except Exception:
            answer = "پاسخ کامل دریافت نشد. لطفاً دوباره تلاش کن."
    history.append(("assistant", answer))
    show_message("assistant", answer)


if __name__ == "__main__":
    main()
