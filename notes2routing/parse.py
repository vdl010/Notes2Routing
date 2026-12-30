import re
from typing import Dict, List, NamedTuple, Optional, Pattern, Tuple

NUMBER = r"(\d+(?:[.,]\d+)?)"
UNIT = r"(hours?|hrs?|h|minutes?|mins?|seconds?|secs?|s)"
PIECE = r"(?:pieces?|pcs?|stk|stück|st)"
SETUP = r"(?:setup|set-up|set up|rüsten)"

RUN = re.compile(rf"{NUMBER}\s*{UNIT}\.?\s*(?:/|per|pro|je)\s*{PIECE}\b", re.I)
SETUPS = (
    re.compile(rf"\b{SETUP}\s*:?\s*~?\s*{NUMBER}\s*{UNIT}\b", re.I),
    re.compile(rf"{NUMBER}\s*{UNIT}\.?\s*{SETUP}\b", re.I),
)


class Step(NamedTuple):
    line_no: int
    text: str
    work_center: str
    setup_min: Optional[float]
    run_min: Optional[float]


def alias_pattern(aliases: List[str]) -> Pattern:
    return re.compile(r"\b(?:%s)\b" % "|".join(map(re.escape, aliases)), re.I)


def minutes(match) -> Optional[float]:
    if match is None:
        return None
    value = float(match.group(1).replace(",", "."))
    unit = match.group(2).lower()
    if unit.startswith("h"):
        return value * 60
    if unit.startswith("s"):
        return value / 60
    return value


def parse_note(text: str, aliases: Dict[str, Pattern]) -> Tuple[List[Step], List[str]]:
    steps, problems = [], []
    for line_no, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        found = [wc for wc, pattern in aliases.items() if pattern.search(line)]
        run = RUN.search(line)
        # Cut the run time out first, or "10 min setup 30 s/pc" reads 30 s as setup.
        rest = line[: run.start()] + ";" + line[run.end() :] if run else line
        setup = next(filter(None, (p.search(rest) for p in SETUPS)), None)
        if not found:
            if run or setup:
                problems.append(f"line {line_no}: unknown machine: {line}")
        elif len(found) > 1:
            problems.append(f"line {line_no}: two machines in one line: {line}")
        else:
            steps.append(Step(line_no, line, found[0], minutes(setup), minutes(run)))
    return steps, problems
