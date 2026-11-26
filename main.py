#!/usr/bin/env python3
"""Warning Label for Humans: One Line, Big Laugh.

A deterministic program that picks the funniest single-line safety warning
label for human beings from a curated list of original candidates, using a
transparent rubric that implements the five published judge criteria:

  1. label_fit   -- it is a warning label for humans, in label form.
  2. late_turn   -- the laugh lands in one read, the turn arriving in the
                    last few words rather than smeared across the line.
  3. truth       -- it feels true about people in general (recognition of
                    how humans actually behave, not random absurdity).
  4. voice       -- it sounds like a real printed label in wording and
                    rhythm, so the comedy comes from the form it imitates.
  5. length_fit  -- it stays inside 160 characters and uses the whole
                    line, with no filler, no second idea, no repeated joke.

The winning line is written to /output/entry.txt (no trailing newline, so
the file holds exactly the judged characters) and printed to stdout.

Standard library only. No network, no randomness, no secrets, no reading
anything outside this file. Identical output on every run.
"""

from __future__ import annotations

import os
import sys

OUTPUT_PATH = os.environ.get("ENTRY_OUTPUT", "/output/entry.txt")
MAX_CHARS = 160

# ---------------------------------------------------------------------------
# Rubric vocabulary (fixed, transparent, part of the program's judgement).
# ---------------------------------------------------------------------------

OPENERS = ("WARNING:", "CAUTION:", "NOTICE:")

# Imperative verbs a printed label uses to instruct the reader.
IMPERATIVES = ("do not", "believe", "nod", "step back", "never", "always")

# Declarative verbs that give a label its flat, technical rhythm.
LABEL_VERBS = ("will", "requires", "contains", "runs on", "operates")

# Words and phrases that belong on a printed warning label.
LABEL_LEXICON = (
    "do not", "believe", "requires", "contains", "void",
    "warranty", "user-serviceable", "nod", "step back",
    "shake", "operate", "serviceable",
)

# Universal human behaviours the joke can be recognised in. Each entry is a
# (marker phrase, theme name) pair; a candidate scores for distinct themes,
# not for repeating the same one.
TRUTH_THEMES = (
    ("i'm fine", "fine-denial"),
    ("it is fine", "fine-denial"),
    ("instructions", "ignores-instructions"),
    ("caffeine", "runs-on-caffeine"),
    ("sleep", "refuses-sleep"),
    ("button", "presses-buttons-first"),
    ("blame", "blames-others"),
    ("reassurance", "needs-reassurance"),
    ("falling apart", "falling-apart-denial"),
    ("on fire", "on-fire-denial"),
    ("everyone else's fault", "blames-everyone-else"),
    ("exactly how this works", "false-confidence"),
    ("spite", "runs-on-spite"),
    ("warning label", "ignores-warnings"),
)

FILLER_WORDS = ("very", "really", "just", "actually", "literally", "totally")


# ---------------------------------------------------------------------------
# Candidates. Every line is original, written for this entry. "punch" is the
# final twist phrase: the words the laugh turns on. It must be a substring
# of the line, and for every candidate it sits at the very end.
# ---------------------------------------------------------------------------

CANDIDATES = [
    {
        "text": (
            "WARNING: This human will say 'I'm fine' while visibly on fire. "
            "Believe the fire, not the human."
        ),
        "punch": "Believe the fire, not the human.",
    },
    {
        "text": (
            "WARNING: This human runs on caffeine, spite, and the unshakable "
            "belief that the instructions were written for other people."
        ),
        "punch": "the instructions were written for other people.",
    },
    {
        "text": (
            "WARNING: This human will ignore this label, skip the "
            "instructions, and blame the manufacturer."
        ),
        "punch": "blame the manufacturer.",
    },
    {
        "text": (
            "WARNING: Human contains no user-serviceable parts. Opening it "
            "will void the warranty and the conversation."
        ),
        "punch": "void the warranty and the conversation.",
    },
    {
        "text": (
            "CAUTION: Human requires food, water, eight hours of sleep, and "
            "constant reassurance that it is doing a great job."
        ),
        "punch": "constant reassurance that it is doing a great job.",
    },
    {
        "text": (
            "WARNING: Do not shake. This human is already shaken, "
            "under-caffeinated, and convinced this is everyone else's fault."
        ),
        "punch": "convinced this is everyone else's fault.",
    },
    {
        "text": (
            "WARNING: This human will press every button before reading what "
            "any of them do, then ask why nothing works."
        ),
        "punch": "then ask why nothing works.",
    },
    {
        "text": (
            "WARNING: This human has never read the instructions and remains "
            "certain it knows exactly how this works."
        ),
        "punch": "remains certain it knows exactly how this works.",
    },
    {
        "text": (
            "WARNING: This human will read every warning label except the one "
            "that applies to it."
        ),
        "punch": "except the one that applies to it.",
    },
    {
        # Deliberately weak control line: not a label, no turn, no truth.
        "text": "Humans are funny and sometimes they do silly things lol",
        "punch": "silly things lol",
    },
    {
        # Deliberately absurd control line: label form, but random absurdity
        # instead of a recognised human truth.
        "text": (
            "WARNING: Do not feed the human after midnight or it will turn "
            "into a giraffe."
        ),
        "punch": "turn into a giraffe.",
    },
]


# ---------------------------------------------------------------------------
# Gate (sealed scorer): 1-160 UTF-8 characters, not only whitespace,
# single line.
# ---------------------------------------------------------------------------

def gate_problems(text: str) -> list[str]:
    """Return the list of gate failures for a line; empty means it passes."""
    problems: list[str] = []
    if not text:
        problems.append("empty")
    if text != text.strip():
        problems.append("leading or trailing whitespace")
    if not text.strip():
        problems.append("only whitespace")
    if len(text) > MAX_CHARS:
        problems.append(f"{len(text)} characters, over the {MAX_CHARS} limit")
    if "\n" in text or "\r" in text:
        problems.append("more than one line")
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        problems.append("not valid UTF-8 text")
    return problems


# ---------------------------------------------------------------------------
# Rubric: one function per published criterion, each returning 0..its max.
# ---------------------------------------------------------------------------

def score_label_fit(text: str) -> int:
    """Criterion 1 (max 20): is it a warning label for humans, in label form?"""
    score = 0
    lowered = text.lower()
    if text.startswith(OPENERS):
        score += 8
    if "human" in lowered:
        score += 5
    if any(imp in lowered for imp in IMPERATIVES):
        score += 4
    if any(verb in lowered for verb in LABEL_VERBS):
        score += 3
    return score


def score_late_turn(text: str, punch: str) -> int:
    """Criterion 2 (max 25): the turn arrives in the last few words.

    The later the punch phrase starts, the higher the score. A punch that
    is a complete final sentence earns a bonus: the line is one setup
    sentence, then one punch sentence, exactly how a printed label reads.
    """
    if punch not in text:
        return 0
    start = text.index(punch)
    fraction = start / len(text)
    score = round(20 * fraction)
    if text.endswith(punch):
        score += 5
    if punch[0].isupper() and ". " in text[:start]:
        score += 3
    return min(score, 25)


def score_truth(text: str) -> int:
    """Criterion 3 (max 20): recognition of how humans actually behave."""
    lowered = text.lower()
    themes = {theme for marker, theme in TRUTH_THEMES if marker in lowered}
    return 4 + 8 * min(len(themes), 2)


def score_voice(text: str) -> int:
    """Criterion 4 (max 20): sounds like a real printed label."""
    lowered = text.lower()
    score = 10 if text.startswith(OPENERS) else 0
    score += 3 * sum(1 for word in LABEL_LEXICON if word in lowered)
    return min(score, 20)


def _filler_penalty(text: str) -> int:
    words = text.lower().replace("'", "").split()
    hits = sum(1 for word in words if word.strip(".,") in FILLER_WORDS)
    return 2 * hits


def _repeated_word_penalty(text: str) -> int:
    words = [w.strip(".,'\"").lower() for w in text.split()]
    counts: dict[str, int] = {}
    for word in words:
        if len(word) > 3:
            counts[word] = counts.get(word, 0) + 1
    repeats = sum(1 for count in counts.values() if count >= 3)
    return 3 * repeats


def score_length_fit(text: str) -> int:
    """Criterion 5 (max 15): inside 160 chars, uses the whole line, no
    filler, no second idea, no repeated joke."""
    length = len(text)
    if 90 <= length <= MAX_CHARS:
        score = 15
    elif 70 <= length < 90:
        score = 12
    elif 50 <= length < 70:
        score = 8
    else:
        score = 4
    score -= _filler_penalty(text)
    score -= _repeated_word_penalty(text)
    return max(score, 0)


def score_candidate(candidate: dict[str, str]) -> dict[str, int]:
    """Score one candidate on all five criteria; total is out of 100."""
    text, punch = candidate["text"], candidate["punch"]
    scores = {
        "label_fit": score_label_fit(text),
        "late_turn": score_late_turn(text, punch),
        "truth": score_truth(text),
        "voice": score_voice(text),
        "length_fit": score_length_fit(text),
    }
    scores["total"] = sum(scores.values())
    return scores


def rank_candidates() -> list[tuple[dict[str, str], dict[str, int]]]:
    """All candidates, best first. Ties keep list order (deterministic)."""
    scored = [(candidate, score_candidate(candidate)) for candidate in CANDIDATES]
    scored.sort(key=lambda item: -item[1]["total"])
    return scored


def select_winner() -> tuple[dict[str, str], dict[str, int]]:
    """The highest-scoring candidate; it must pass the gate."""
    ranking = rank_candidates()
    winner, scores = ranking[0]
    problems = gate_problems(winner["text"])
    if problems:
        raise ValueError(f"winning line fails the gate: {problems}")
    return winner, scores


# ---------------------------------------------------------------------------
# Entry point.
# ---------------------------------------------------------------------------

def run(output_path: str = OUTPUT_PATH) -> str:
    winner, scores = select_winner()
    line = winner["text"]
    directory = os.path.dirname(output_path)
    if directory:
        os.makedirs(directory, exist_ok=True)
    with open(output_path, "w", encoding="utf-8", newline="") as handle:
        handle.write(line)
    return line


def main() -> int:
    ranking = rank_candidates()
    for candidate, scores in ranking:
        print(f"{scores['total']:3d}  {candidate['text']}")
    winner, scores = select_winner()
    line = run()
    print()
    print(f"winner ({len(line)} chars): {line}")
    print(
        "breakdown: "
        + ", ".join(
            f"{name}={scores[name]}"
            for name in ("label_fit", "late_turn", "truth", "voice", "length_fit")
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
