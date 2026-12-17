
"""ShopAssist - Streamlit application."""

import re
import streamlit as st

from db import init_db, query_one

# Initialize database before using any tools.
init_db()

import agent
import tools


st.title("ShopAssist")

st.caption(
    "Enter a ticket ID like T00042 to resolve it, or just chat. "
    "Every chat is logged as a ticket. Type 0 to start over."
)

st.session_state.setdefault("shown", [])
st.session_state.setdefault("session", agent.ChatSession())


def snapshot(ticket_id):
    ticket = tools.get_ticket(ticket_id)

    if "error" in ticket:
        return None, None

    order = query_one(
        "SELECT * FROM orders WHERE order_id = ?",
        (ticket["order_id"],)
    )

    return ticket["status"], order


def handle_ticket(ticket_id):
    before_ticket, before_order = snapshot(ticket_id)

    reply = agent.ticket_reply(ticket_id)

    after_ticket, after_order = snapshot(ticket_id)

    if before_ticket is None:
        return reply

    lines = [
        f"**Ticket {ticket_id}:** {before_ticket} → {after_ticket}"
    ]

    if before_order and after_order:
        lines.extend([
            f"**Order {after_order['order_id']}:** "
            f"{before_order['status']} → {after_order['status']}",
            f"**Payment:** {before_order['payment_status']} "
            f"→ {after_order['payment_status']}",
            f"**Warranty:** {before_order['warranty_status']} "
            f"→ {after_order['warranty_status']}",
        ])

    return "\n\n".join(lines) + "\n\n---\n\n" + reply


for message in st.session_state.shown:
    with st.chat_message(message["role"]):
        st.markdown(message["content"].replace("$", "\\$"))


if text := st.chat_input("Ticket ID or message"):

    text = text.strip()

    if text == "0":
        st.session_state.shown = []
        st.session_state.session = agent.ChatSession()
        st.rerun()

    st.session_state.shown.append({
        "role": "user",
        "content": text
    })

    with st.spinner("Working..."):

        try:
            if re.fullmatch(r"T\d+", text, re.I):
                reply = handle_ticket(text.upper())
            else:
                reply = st.session_state.session.send(text)

        except Exception as error:
            import traceback
            print(traceback.format_exc())

            reply = (
                f"Something went wrong: "
                f"{type(error).__name__}: {error}"
            )

    st.session_state.shown.append({
        "role": "assistant",
        "content": reply
    })

    st.rerun()
