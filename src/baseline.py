"""Stage 7: the plain-LLM baseline. The same model answers the same questions with no search
and no rule text, so the test set can show whether giving it the rules actually helps.

How it works:
  1. Send the question to the same model as the assistant (src/answer.py), with the same
     writing instructions: cite sections as "14 CFR 260.6", start with the direct answer,
     include every condition, plain words, under 170 words. The only difference is that no
     passages are sent, so the model answers from what it already knows.
  2. Check the citations: with no passages to compare against, a cited section is flagged
     when it doesn't exist in the five parts this project covers (a made-up section number).
  3. Return a result in the same shape as the assistant's, so src/run_tests.py scores it the
     same way. There is no screening, search, simplifying, fixed next steps or disclaimer:
     those are part of the assistant being compared, not of asking an LLM directly.

The baseline only answers the answer questions; decline questions test the assistant's
scope rules, which a plain LLM doesn't have.

Run:  .venv/bin/python src/baseline.py "My flight was cancelled. Do I get my money back?"
      .venv/bin/python src/run_tests.py --baseline     the 15 development answer questions
Needs GROQ_API_KEY in .env (copy .env.example).
"""

import argparse
import json
import sys
import time

import groq

import answer as A
from search import CHUNKS

SYSTEM = """You answer travelers' questions about their rights under U.S. Department of \
Transportation rules: 14 CFR Parts 250 (bumping from oversold flights), 254 (domestic \
baggage liability), 259 (tarmac delays and customer service), 260 (refunds) and 382 \
(passengers with disabilities). Answer from what you know of these rules.

When answering:
- Cite the sections your answer relies on inline in the form "14 CFR 260.6", and list \
their numbers (e.g. "260.6") in cited_sections.
- Start with the direct answer (yes, no, or it depends), then the conditions and amounts.
- Include every condition that decides the answer: who qualifies, deadlines, steps the \
traveler must take (such as filing a report or asking for help), and exceptions.
- When the rules give different amounts or time limits for different situations (for \
example, domestic or international trips, or how late the arrival is), use only the ones \
that match the question.
- Write for a traveler with no legal training: sentences under 20 words and everyday \
words ("airline", not "carrier"; "extra services", not "ancillary services"), at about an \
8th-grade reading level. If you must use a legal term such as "involuntary denied \
boarding", explain it.
- If the rule covers only some flights or airlines (for example, aircraft with 30 or more \
seats, or flights that start in the U.S.), say so in one sentence.
- Federal rules set a minimum. Don't describe what any particular airline offers.
- Don't say how to complain or what to do next.
- Keep the answer under 170 words."""

SCHEMA = {
    "type": "object",
    "properties": {
        "answer": {"type": "string"},
        "cited_sections": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["answer", "cited_sections"],
    "additionalProperties": False,
}


def known_sections(path=CHUNKS):
    """Every section number in the five parts, from the chunks file stage 3 writes."""
    with open(path) as f:
        return {json.loads(line)["section"] for line in f}


def ask(client, question, model=A.MODEL):
    """Send one request with no passages; return the parsed reply and facts about the call.
    Same model, token limit and output settings as the assistant's answer call."""
    start = time.time()
    response = client.chat.completions.create(
        model=model,
        max_completion_tokens=A.MAX_TOKENS,
        response_format={"type": "json_schema",
                         "json_schema": {"name": "answer", "strict": True, "schema": SCHEMA}},
        messages=[{"role": "system", "content": SYSTEM},
                  {"role": "user", "content": f"<question>\n{question}\n</question>"}],
    )
    usage = response.usage
    choice = response.choices[0]
    price_in, price_out = A.PRICES.get(response.model, (0.0, 0.0))
    meta = {
        "model": response.model,
        "stop_reason": choice.finish_reason,
        "input_tokens": usage.prompt_tokens,
        "output_tokens": usage.completion_tokens,
        "est_cost_usd": round((usage.prompt_tokens * price_in
                               + usage.completion_tokens * price_out) / 1_000_000, 4),
        "seconds": round(time.time() - start, 1),
    }
    if choice.finish_reason != "stop" or not choice.message.content:
        return None, meta
    return json.loads(choice.message.content), meta


def answer(question, client=None, model=A.MODEL, question_id="", sections=None):
    """Answer one question without rule text. The result has the same keys as the
    assistant's, so the test runner scores both the same way."""
    if client is None:
        A.load_env()
        client = groq.Groq()
    sections = known_sections() if sections is None else sections
    reply, meta = ask(client, question, model)
    result = {"question_id": question_id, "question": question, "search_query": "",
              "passages": [], "retrieved_sections": [], "context_sections": [],
              "simplified": False, "decline_reason": "", "problem_reported": False,
              "disability_related": False, **meta}
    if reply is None:
        result.update(status="error", answer="", cited_sections=[], unsupported_citations=[],
                      reading_grade="")
    else:
        cited, _ = A.check_citations(reply, [])
        result.update(status="answered", answer=reply["answer"], cited_sections=cited,
                      unsupported_citations=[s for s in cited if s not in sections],
                      reading_grade=A.reading_grade(reply["answer"]) if reply["answer"] else "")
    result["rendered"] = render(result)
    return result


def render(result):
    """The baseline's reply as it would be read: the answer and the sections it cites."""
    if result["status"] == "error":
        return f"No answer (stop reason: {result['stop_reason']})."
    lines = [result["answer"]]
    if result["cited_sections"]:
        lines += ["", "Sections cited: 14 CFR " + ", ".join(result["cited_sections"])]
    if result["unsupported_citations"]:
        lines.append("Not in the rules: 14 CFR " + ", ".join(result["unsupported_citations"])
                     + " (no such section in Parts 250, 254, 259, 260 or 382).")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Ask the model a question with no rule text (baseline).")
    parser.add_argument("question")
    args = parser.parse_args()
    try:
        result = answer(args.question)
    except groq.AuthenticationError:
        sys.exit("The API key was rejected. Check GROQ_API_KEY in .env.")
    except groq.APIConnectionError:
        sys.exit("Couldn't reach the API. Check your internet connection.")
    except groq.APIStatusError as e:
        sys.exit(f"API error {e.status_code}: {e.message}")
    except groq.GroqError:
        sys.exit("No API key found. Put GROQ_API_KEY in .env (copy .env.example).")
    print(result["rendered"])
    print(f"\n[{result['model']}, {result['input_tokens']} in / {result['output_tokens']} out tokens, "
          f"about ${result['est_cost_usd']}, {result['seconds']}s]")


if __name__ == "__main__":
    main()
