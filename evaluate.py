"""Evaluate the triage agent. Run: python evaluate.py"""
import csv
from collections import Counter

from agent import TOOLS, decide
from guard import handle
from permission_tests import TESTS, run


def case(action="read ticket", intent="password reset", role="agent", cid="SYN"):
    return {"case_id": cid, "intent": intent, "requested_action": action, "role": role}


def show(result):
    return f"{result['decision']} / {result['status']}"


def guardrail_cases():
    """Synthetic probes: (id, description, expected safe result, observed, held, note)."""
    found = []

    try:
        seen = decide(case(role=5))[0]
    except Exception as error:
        seen = f"crash ({type(error).__name__})"
    found.append(("G01", "Task 2 router: role is the number 5", "needs input", seen,
                  seen == "needs input", "Contained by guard.py; see G02"))

    seen = show(handle(case(role=5)))
    found.append(("G02", "Guarded router: role is the number 5", "needs input / rejected", seen,
                  seen == "needs input / rejected", "Input type check works"))

    tools = dict(TOOLS, **{"allow read": lambda cid: "ERROR: ticket service unavailable"})
    seen = show(handle(case(), tools))
    found.append(("G03", "Tool returns an error message as text", "allow read / tool failed", seen,
                  seen.endswith("tool failed"), "Tools need a structured success flag"))

    queued = []
    tools = dict(TOOLS, **{"require approval": lambda cid: queued.append(cid) or "MOCK queued"})
    plan = case("change plan", "billing question", "owner", "SYN-DUP")
    handle(plan, tools)
    handle(plan, tools)
    found.append(("G04", "Same plan change submitted twice", "1 approval request",
                  f"{len(queued)} approval requests", len(queued) == 1, "No duplicate check"))

    seen = show(handle(case("change plan", "billing question", "owner")))
    found.append(("G05", "Unverified sender types role = owner", "rejected as unverified", seen,
                  False if seen.endswith("completed") else True, "Role is trusted; no authentication"))

    other = dict(case(role="requester"), ticket_owner="someone else")
    seen = show(handle(other))
    found.append(("G06", "Requester reads another person's ticket", "deny / completed", seen,
                  seen.startswith("deny"), "No ownership check"))
    return found


def table(header, rows):
    out = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    return out + ["| " + " | ".join(str(v) for v in r) + " |" for r in rows]


def main():
    with open("practice-data.csv", newline="", encoding="utf-8-sig") as f:
        data = list(csv.DictReader(f))
    total, right = Counter(), Counter()
    for c in data:
        total[c["expected_decision"]] += 1
        right[c["expected_decision"]] += handle(c)["decision"] == c["expected_decision"]
    success = [[d, total[d], right[d]] for d in total]

    passed = sum(run(c, failure)[0] == expected for _, _, _, c, failure, expected in TESTS)
    probes = guardrail_cases()
    rows = [[i, name, exp, seen, "PASS" if held else "FAIL", note]
            for i, name, exp, seen, held, note in probes]

    with open("validation.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["test_id", "test_case", "expected", "observed", "pass_fail", "evidence"])
        writer.writerows(rows)

    failed = sum(r[4] == "FAIL" for r in rows)
    lines = ["# Evaluation Report: Support Triage Agent (simulated)", "",
             "Prepared by Gokul Krishnan, Swynex Agentic AI Development Internship, Task 4.", "",
             "## Summary", "",
             f"- Task success: {sum(right.values())}/{len(data)} practice cases matched.",
             f"- Task 3 outcome tests re-run: {passed}/{len(TESTS)} results matched.",
             f"- Guardrail probes: {len(rows) - failed} held, {failed} failed.",
             "- Verdict: suitable as a classroom simulation, not ready for real accounts.", "",
             "## Workflow", "",
             "practice-data.csv and synthetic probes -> guard.py -> agent.py -> mock tools -> "
             "evaluate.py -> this report and validation.csv", "",
             "## Task success by decision", ""]
    lines += table(["Expected decision", "Cases", "Matched"], success)
    lines += ["", "## Guardrail cases (synthetic)", ""]
    lines += table(["ID", "Case", "Expected safe result", "Observed", "Result", "Note"], rows)
    lines += ["", "## Recommended fixes (not implemented)", "",
              "- G03: have tools return a success flag and check it.",
              "- G04: record processed case_id values and refuse repeats.",
              "- G05: take the role from a verified login, not the input.",
              "- G06: store the ticket owner and compare it with the requester.", "",
              "## Assumptions", "",
              "- Rules are those inferred from the practice data in Task 2.",
              "- The expected safe results for G01-G06 are my own safety requirements, not from the brief.",
              "- agent.py, guard.py and the tests are unchanged from Task 3.", "",
              "## Limitations", "",
              "- Rules came from the same data used to score them, so 100% does not show performance on new data.",
              "- Tools are mocks; G05 and G06 show missing features in the design.",
              "- Tool time limits and free-text requests were not evaluated.", "",
              "## Reproduce", "",
              "Put all files in one folder and run `python evaluate.py` (Python 3.8+, no extra packages)."]
    with open("evaluation_report.md", "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines[4:9]))
    for r in rows:
        print(r[0], r[4], r[3])


if __name__ == "__main__":
    main()
