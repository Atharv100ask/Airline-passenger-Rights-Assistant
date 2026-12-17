"""Demo page: ask a question, get the assistant's answer with its sources.

Run locally:   .venv/bin/streamlit run app.py
The API key is read from the environment, then .env, then Streamlit secrets (GROQ_API_KEY).
Questions aren't logged or stored. The assistant itself (src/answer.py, keyword search with
question rewriting) is the frozen version that was tested; this page only shows its replies.
"""

import os
import re
import sys
from pathlib import Path

import groq
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
import answer as A  # noqa: E402
from search import KeywordSearch  # noqa: E402

EXAMPLES = [
    "My domestic flight was cancelled and I don't want the rebooking. Do I get my money back?",
    "I was bumped from an overbooked flight within the U.S. and got there 3 hours late. What am I owed?",
    "We've been stuck on the plane on the tarmac for two hours. Do they have to give us water?",
    "Does the airline have to help me get to my connecting gate in a wheelchair?",
]
LIMIT_REACHED = ("The demo has reached its daily limit on the free AI service it uses. "
                 "Please try again tomorrow.")
NO_KEY = "The demo isn't set up yet: no API key was found."
SERVICE_ERROR = "The AI service couldn't be reached just now. Please try again in a minute."


def find_key():
    """Put GROQ_API_KEY in the environment from .env or Streamlit secrets, if it isn't there.
    Returns whether a key is available. The key itself is never shown."""
    A.load_env()
    if not os.environ.get("GROQ_API_KEY"):
        try:
            key = st.secrets.get("GROQ_API_KEY", "")
        except Exception:  # no secrets file at all
            key = ""
        if key:
            os.environ["GROQ_API_KEY"] = key
    return bool(os.environ.get("GROQ_API_KEY"))


# A section number in the five parts covered, such as 250.5 or 382.103. Not part of a larger
# number: "$1,250.50" and "2.250.5" don't match.
SECTION = re.compile(r"(?<![\d.,$])\b((?:250|254|259|260|382)\.\d+)\b")
ECFR_SECTION = "https://www.ecfr.gov/current/title-14/section-{}"


def link_sections(text):
    """Make each section number a link to that section on eCFR, the official online edition."""
    return SECTION.sub(lambda m: f"[{m[1]}]({ECFR_SECTION.format(m[1])})", text)


def to_markdown(text):
    """The assistant's reply is plain text. Keep its lines apart, stop dollar amounts being
    read as math formulas, and link section numbers to eCFR."""
    lines = [link_sections(line.replace("$", "\\$")) for line in text.splitlines() if line.strip()]
    return "\n\n".join(lines)


@st.cache_resource
def search_engine():
    return KeywordSearch()


def reply(question):
    """The text to show for one question: the assistant's reply, or a plain error message."""
    if not find_key():
        return NO_KEY
    try:
        result = A.answer(question, engine=search_engine(), client=groq.Groq(max_retries=1))
    except groq.RateLimitError:
        return LIMIT_REACHED
    except (groq.AuthenticationError, groq.PermissionDeniedError):
        return NO_KEY.replace("no API key was found", "the API key was rejected")
    except groq.APIError:
        return SERVICE_ERROR
    return to_markdown(A.render(result))


def use_example(text):
    st.session_state.question = text
    st.session_state.ask = True


st.set_page_config(page_title="Airline Passenger Rights Assistant")
st.title("Airline Passenger Rights Assistant")
st.write("Ask about U.S. federal rules on flight refunds, bumping, tarmac delays, lost or "
         "delayed bags, and disability access. Each answer names the rule sections it uses, "
         "linked to the official text on eCFR.")
st.info(A.DISCLAIMER + " Don't enter names, booking references or other personal details.")
st.warning("This is a test project. In testing, only 9 of 32 answers were fully correct; most "
           "others left out a condition that matters. Check the cited rules before relying on "
           "an answer.")

st.write("Try an example:")
for text in EXAMPLES:
    st.button(text, on_click=use_example, args=(text,))

question = st.text_area("Your question", key="question", max_chars=500)
asked = st.button("Ask", type="primary") or st.session_state.pop("ask", False)

if asked:
    if not question.strip():
        st.warning("Type a question first.")
    else:
        with st.spinner("Looking up the rules..."):
            st.markdown(reply(question.strip()))

st.caption("Covers 14 CFR Parts 250, 254, 259, 260 and 382 only. Each question is answered "
           "by an open AI model on Groq's free tier, shared by everyone using this demo.")
