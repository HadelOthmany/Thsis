from __future__ import annotations

import json
import re
from typing import Any, Dict, List
from pydantic import BaseModel, ValidationError


class Proposition(BaseModel):
    subject: str
    predicate: str
    object: str
    polarity: bool


class PropositionList(BaseModel):
    propositions: List[Proposition]


VERB_MAP = {
    "like": "like", "likes": "like",
    "chase": "chase", "chases": "chase",
    "need": "need", "needs": "need",
    "see": "see", "sees": "see",
    "eat": "eat", "eats": "eat",
    "visit": "visit", "visits": "visit",
    "carry": "carry", "carries": "carry",
    "move": "move", "moves": "move",
    "spot": "spot", "spots": "spot",
    "know": "know", "knows": "know",
    "contact": "contact", "contacts": "contact",
    "inspect": "inspect", "inspects": "inspect",
    "fix": "fix", "fixes": "fix",
    "repair": "repair", "repairs": "repair",
    "drive": "drive", "drives": "drive",
    "test": "test", "tests": "test",
    "track": "track", "tracks": "track",
    "support": "support", "supports": "support",
    "own": "own", "owns": "own",
    "use": "use", "uses": "use",
    "validate": "validate", "validated": "validate",
    "hold": "hold", "holds": "hold",
    "enter": "enter", "enters": "enter",
    "prepare": "prepare", "prepares": "prepare",
    "serve": "serve", "served": "serve",
    "watch": "watch", "watches": "watch",
    "lock": "lock", "locks": "lock",
    "email": "email", "emails": "email",
    "receive": "receive", "receives": "receive",
    "treat": "treat", "treats": "treat",
    "register": "register", "registered": "register",
    "guide": "guide", "guides": "guide",
    "pass": "pass", "passes": "pass",
    "cancel": "cancel", "cancelled": "cancel",
    "help": "help", "helps": "help",
    "succeed": "succeed", "succeeds": "succeed",
    "cache": "cache", "caches": "cache",
    "catch": "catch", "catches": "catch",
    "protect": "protect", "protects": "protect",
}


def normalize_token(token: str) -> str:
    token = token.strip().rstrip(".")
    return "I" if token.lower() == "i" else token.lower()


def singularize_simple(word: str) -> str:
    word = normalize_token(word)
    if len(word) > 3 and word.endswith("s"):
        return word[:-1]
    return word


def split_sentences(text: str) -> List[str]:
    parts = re.split(r"\.\s*", text.strip())
    return [p.strip() for p in parts if p.strip()]


def add_prop(propositions, subject, predicate, obj, polarity):
    propositions.append({
        "subject": normalize_token(subject).replace(" ", "_"),
        "predicate": predicate,
        "object": normalize_token(obj).replace(" ", "_"),
        "polarity": polarity
    })


def extract_baseline(text: str) -> Dict[str, Any]:
    propositions: List[Dict[str, Any]] = []
    sentences = split_sentences(text)

    for sentence in sentences:
        s = sentence.strip()

        # Extract before ignoring rule sentence:
        # "here the guidance is not cancelled"
        m = re.search(
            r"here\s+the\s+([a-zA-Z]+)\s+is\s+not\s+([a-zA-Z]+)",
            s,
            re.IGNORECASE
        )
        if m:
            add_prop(propositions, m.group(1), "be", singularize_simple(m.group(2)), False)
            continue

        ignore_patterns = [
            r"^If\s+.*$",
            r"^For\s+every\s+.*$",
            r"^For\s+all\s+.*$",
            r"^For\s+each\s+object,.*$",
            r"^All\s+.*things\s+are\s+.*$",
            r"^No\s+.*thing\s+is\s+.*$",
            r"^A\s+.*that\s+.*must\s+.*$",
            r"^Old\s+houses\s+inspected\s+by\s+the\s+[a-zA-Z]+\s+must\s+be\s+fixed\s+by\s+the\s+[a-zA-Z]+$",
            r"^Pursuant\s+to\s+applicable\s+rules,.*$",
            r"^Some\s+unrelated.*$",
            r"^Therefore\s+the\s+rule\s+applies\s+to\s+.*$",
            r"^It\s+is\s+not\s+necessarily\s+true\s+that\s+.*$",
            r"^[A-Z][a-zA-Z]*\s+is\s+not\s+necessarily\s+.*$",
            r"^[A-Z]\(x\)\s+holds\s+only\s+if\s+.*$",
            r"^.*\s+if\s+and\s+only\s+if\s+.*$",
            r"^.*\s+only\s+if\s+.*$",
            r"^Support\s+is\s+transitive\s+in\s+this\s+example:.*$",
            r"^Whatever\s+the\s+[a-zA-Z]+\s+[a-zA-Z]+,\s+the\s+[a-zA-Z]+\s+[a-zA-Z]+$",
            r"^Every\s+person\s+whom\s+[A-Z][a-zA-Z]*\s+emails\s+receives\s+a\s+reply$",
            r"^The\s+[a-zA-Z]+\s+[a-zA-Z]+\s+the\s+[a-zA-Z]+\s+only\s+if\s+the\s+[a-zA-Z]+\s+is\s+[a-zA-Z]+$",
            r"^Anyone\s+guided\s+by\s+the\s+[a-zA-Z]+\s+passes\s+the\s+[a-zA-Z]+,.*$",
            r"^If\s+[A-Z][a-zA-Z]*\s+helps\s+a\s+[a-zA-Z]+\s+person,\s+then\s+that\s+person\s+succeeds$",
        ]

        if any(re.match(p, s, re.IGNORECASE) for p in ignore_patterns):
            continue

        if re.search(r"some\s+[a-zA-Z]+\s+things\s+are\s+[a-zA-Z]+", s, re.IGNORECASE):
            continue

        # Combined: "The owner inspects the house, and the house is old"
        # Also works for: "Fiona sees the ball, and the ball is red"
        m1 = re.search(
             r"^(?:The\s+)?([A-Z][a-zA-Z]*|[a-zA-Z]+)\s+([a-zA-Z]+)\s+the\s+([a-zA-Z]+)",
             s,
             re.IGNORECASE
      )
        m2 = re.search(
            r"and\s+the\s+([a-zA-Z]+)\s+is\s+(not\s+)?([a-zA-Z]+)",
            s,
            re.IGNORECASE
        )
        if m1 and m1.group(2).lower() in VERB_MAP:
            add_prop(propositions, m1.group(1), VERB_MAP[m1.group(2).lower()], m1.group(3), True)

            if m2:
                add_prop(propositions, m2.group(1), "be", singularize_simple(m2.group(3)), m2.group(2) is None)

            continue

        # Combined:
        # "Dave helps Erin, and Erin is hardworking"
        m1 = re.search(
            r"([A-Z][a-zA-Z]*)\s+([a-zA-Z]+)\s+([A-Z][a-zA-Z]*)",
            s,
            re.IGNORECASE
        )
        m2 = re.search(
            r"and\s+([A-Z][a-zA-Z]*)\s+is\s+(?:a\s+|an\s+)?([a-zA-Z]+)",
            s,
            re.IGNORECASE
        )
        if (m1 and m1.group(2).lower() in VERB_MAP) or m2:
            if m1 and m1.group(2).lower() in VERB_MAP:
                add_prop(propositions, m1.group(1), VERB_MAP[m1.group(2).lower()], m1.group(3), True)
            if m2:
                add_prop(propositions, m2.group(1), "be", singularize_simple(m2.group(2)), True)
            continue

        # Symbolic
        m = re.match(r"^([A-Z])\(([a-z])\)\s+and\s+([A-Z])\(\2\)\s+are\s+both\s+true$", s, re.IGNORECASE)
        if m:
            add_prop(propositions, m.group(2), "be", m.group(1), True)
            add_prop(propositions, m.group(2), "be", m.group(3), True)
            continue

        m = re.match(r"^([A-Z])\(([a-z])\)\s+is\s+explicitly\s+(true|false)$", s, re.IGNORECASE)
        if m:
            add_prop(propositions, m.group(2), "be", m.group(1), m.group(3).lower() == "true")
            continue

        m = re.match(r"^([A-Z])\(([a-z])\)\s+is\s+true$", s, re.IGNORECASE)
        if m:
            add_prop(propositions, m.group(2), "be", m.group(1), True)
            continue

        m = re.match(r"^The\s+final\s+atom\s+says\s+not\s+([A-Z])\(([a-z])\)$", s, re.IGNORECASE)
        if m:
            add_prop(propositions, m.group(2), "be", m.group(1), False)
            continue

        m = re.match(r"^The\s+dataset\s+denies\s+([A-Z])\(([a-z])\)\s+while\s+leaving\s+[A-Z]\(\2\)\s+unspecified$", s, re.IGNORECASE)
        if m:
            add_prop(propositions, m.group(2), "be", m.group(1), False)
            continue

        m = re.match(r"^([A-Z])\(([a-z]),\s*([a-z])\)\s+holds$", s, re.IGNORECASE)
        if m:
            add_prop(propositions, m.group(2), normalize_token(m.group(1)), m.group(3), True)
            continue

        m = re.match(r"^The\s+same\s+example\s+states\s+that\s+([A-Z])\(([a-z]),\s*([a-z])\)\s+does\s+not\s+hold$", s, re.IGNORECASE)
        if m:
            add_prop(propositions, m.group(2), normalize_token(m.group(1)), m.group(3), False)
            continue

        # Object examples
        m = re.match(r"^The\s+object\s+is\s+type\s+([A-Z])\s+and\s+type\s+([A-Z])$", s, re.IGNORECASE)
        if m:
            add_prop(propositions, "object", "be", "type_" + m.group(1), True)
            add_prop(propositions, "object", "be", "type_" + m.group(2), True)
            continue

        m = re.match(r"^The\s+object\s+is\s+neither\s+([a-zA-Z]+)\s+of\s+nor\s+([a-zA-Z]+)$", s, re.IGNORECASE)
        if m:
            add_prop(propositions, "object", "be", m.group(1) + "_of", False)
            add_prop(propositions, "object", "be", m.group(2), False)
            continue

        # Combined: "The mouse is small and fast, but the cat does not chase the mouse"
        m1 = re.search(r"The\s+([a-zA-Z]+)\s+is\s+([a-zA-Z]+)\s+and\s+([a-zA-Z]+)", s, re.IGNORECASE)
        m2 = re.search(r"but\s+the\s+([a-zA-Z]+)\s+does\s+not\s+([a-zA-Z]+)\s+the\s+([a-zA-Z]+)", s, re.IGNORECASE)
        if m1 or m2:
            if m1:
                add_prop(propositions, m1.group(1), "be", singularize_simple(m1.group(2)), True)
                add_prop(propositions, m1.group(1), "be", singularize_simple(m1.group(3)), True)
            if m2 and m2.group(2).lower() in VERB_MAP:
                add_prop(propositions, m2.group(1), VERB_MAP[m2.group(2).lower()], m2.group(3), False)
            continue

        # Multiple facts
        m1 = re.search(r"([A-Z][a-zA-Z]*)\s+and\s+([A-Z][a-zA-Z]*)\s+are\s+both\s+([a-zA-Z]+)", s, re.IGNORECASE)
        m2 = re.search(r"only\s+([A-Z][a-zA-Z]*)\s+is\s+explicitly\s+([a-zA-Z]+)", s, re.IGNORECASE)
        if m1 or m2:
            if m1:
                add_prop(propositions, m1.group(1), "be", singularize_simple(m1.group(3)), True)
                add_prop(propositions, m1.group(2), "be", singularize_simple(m1.group(3)), True)
            if m2:
                add_prop(propositions, m2.group(1), "be", singularize_simple(m2.group(2)), True)
            continue

        m = re.search(r"neither\s+([A-Z][a-zA-Z]*)\s+nor\s+([A-Z][a-zA-Z]*)\s+is\s+(?:a\s+|an\s+)?([a-zA-Z]+)", s, re.IGNORECASE)
        if m:
            add_prop(propositions, m.group(1), "be", singularize_simple(m.group(3)), False)
            add_prop(propositions, m.group(2), "be", singularize_simple(m.group(3)), False)
            continue

        # Negative phrasing
        m = re.search(r"says\s+that\s+([A-Z][a-zA-Z]*)\s+lacks\s+([a-zA-Z]+)", s, re.IGNORECASE)
        if m:
            add_prop(propositions, m.group(1), "be", singularize_simple(m.group(2)), False)
            continue

        m = re.search(r"says\s+that\s+([A-Z][a-zA-Z]*)\s+does\s+not\s+([a-zA-Z]+)\s+the\s+([a-zA-Z]+)", s, re.IGNORECASE)
        if m and m.group(2).lower() in VERB_MAP:
            add_prop(propositions, m.group(1), VERB_MAP[m.group(2).lower()], m.group(3), False)
            continue

        m = re.search(r"says\s+that\s+([A-Z][a-zA-Z]*)\s+does\s+not\s+([a-zA-Z]+)", s, re.IGNORECASE)
        if m and m.group(2).lower() in VERB_MAP:
            add_prop(propositions, m.group(1), VERB_MAP[m.group(2).lower()], "true", False)
            continue

        m = re.search(r"it\s+is\s+not\s+true\s+that\s+([A-Z][a-zA-Z]*)\s+is\s+(?:a\s+|an\s+)?([a-zA-Z]+)", s, re.IGNORECASE)
        if m:
            add_prop(propositions, m.group(1), "be", singularize_simple(m.group(2)), False)
            continue

        m = re.search(r"it\s+is\s+not\s+the\s+case\s+that\s+([A-Z][a-zA-Z]*)\s+is\s+(?:a\s+|an\s+)?([a-zA-Z]+)", s, re.IGNORECASE)
        if m:
            add_prop(propositions, m.group(1), "be", singularize_simple(m.group(2)), False)
            continue

        # Special negative forms
        m = re.match(r"^([A-Z][a-zA-Z]*)\s+does\s+not\s+receive\s+a\s+reply.*$", s, re.IGNORECASE)
        if m:
            add_prop(propositions, m.group(1), "receive", "reply", False)
            continue

        m = re.match(r"^The\s+([a-zA-Z]+)\s+is\s+not\s+([a-zA-Z]+)\s+by\s+the\s+([a-zA-Z]+)$", s, re.IGNORECASE)
        if m and m.group(2).lower() in VERB_MAP:
            add_prop(propositions, m.group(3), VERB_MAP[m.group(2).lower()], m.group(1), False)
            continue

        m = re.match(r"^It\s+is\s+not\s+true\s+that\s+the\s+([a-zA-Z]+)\s+is\s+([a-zA-Z]+)$", s, re.IGNORECASE)
        if m:
            add_prop(propositions, m.group(1), "be", singularize_simple(m.group(2)), False)
            continue

        # Generic verb patterns
        m = re.match(r"^The\s+([a-zA-Z]+(?:\s+[a-zA-Z]+)*)\s+cannot\s+([a-zA-Z]+)\s+the\s+([a-zA-Z]+(?:\s+[a-zA-Z]+)*)$", s, re.IGNORECASE)
        if m and m.group(2).lower() in VERB_MAP:
            add_prop(propositions, m.group(1), VERB_MAP[m.group(2).lower()], m.group(3), False)
            continue

        m = re.match(r"^The\s+([a-zA-Z]+(?:\s+[a-zA-Z]+)*)\s+does\s+not\s+([a-zA-Z]+)\s+the\s+([a-zA-Z]+(?:\s+[a-zA-Z]+)*)$", s, re.IGNORECASE)
        if m and m.group(2).lower() in VERB_MAP:
            add_prop(propositions, m.group(1), VERB_MAP[m.group(2).lower()], m.group(3), False)
            continue

        m = re.match(r"^The\s+([a-zA-Z]+(?:\s+[a-zA-Z]+)*)\s+([a-zA-Z]+)\s+the\s+([a-zA-Z]+(?:\s+[a-zA-Z]+)*)$", s, re.IGNORECASE)
        if m and m.group(2).lower() in VERB_MAP:
            add_prop(propositions, m.group(1), VERB_MAP[m.group(2).lower()], m.group(3), True)
            continue

        # Named verbs
        m = re.match(r"^([A-Z][a-zA-Z]*)\s+cannot\s+([a-zA-Z]+)\s+([A-Z][a-zA-Z]*)$", s)
        if m and m.group(2).lower() in VERB_MAP:
            add_prop(propositions, m.group(1), VERB_MAP[m.group(2).lower()], m.group(3), False)
            continue

        m = re.match(r"^([A-Z][a-zA-Z]*)\s+does\s+not\s+([a-zA-Z]+)\s+([A-Z][a-zA-Z]*)$", s)
        if m and m.group(2).lower() in VERB_MAP:
            add_prop(propositions, m.group(1), VERB_MAP[m.group(2).lower()], m.group(3), False)
            continue

        m = re.match(r"^([A-Z][a-zA-Z]*)\s+([a-zA-Z]+)\s+the\s+([a-zA-Z]+)$", s, re.IGNORECASE)
        if m and m.group(2).lower() in VERB_MAP:
            add_prop(propositions, m.group(1), VERB_MAP[m.group(2).lower()], m.group(3), True)
            continue

        m = re.match(r"^([A-Z][a-zA-Z]*)\s+([a-zA-Z]+)\s+([A-Z][a-zA-Z]*)$", s)
        if m and m.group(2).lower() in VERB_MAP:
            add_prop(propositions, m.group(1), VERB_MAP[m.group(2).lower()], m.group(3), True)
            continue

        # Descriptions and simple facts
        m = re.search(r"([A-Z][a-zA-Z]*)\s+is\s+described\s+as\s+(?:a\s+|an\s+)?([a-zA-Z]+)", s, re.IGNORECASE)
        if m:
            add_prop(propositions, m.group(1), "be", singularize_simple(m.group(2)), True)
            continue

        m = re.search(r"(?:confirms?|asserts?)\s+that\s+([A-Z][a-zA-Z]*)\s+is\s+(?:a\s+|an\s+)?([a-zA-Z]+)", s, re.IGNORECASE)
        if m:
            add_prop(propositions, m.group(1), "be", singularize_simple(m.group(2)), True)
            continue

        m = re.search(r"says\s+that\s+([A-Z][a-zA-Z]*)\s+is\s+(?:a\s+|an\s+)?([a-zA-Z]+)", s, re.IGNORECASE)
        if m:
            add_prop(propositions, m.group(1), "be", singularize_simple(m.group(2)), True)
            continue

        m = re.match(r"^.*?that\s+([A-Z][a-zA-Z]*)\s+is\s+(?:a\s+|an\s+)?([a-zA-Z]+).*$", s, re.IGNORECASE)
        if m:
            add_prop(propositions, m.group(1), "be", singularize_simple(m.group(2)), True)
            continue

        m = re.match(r"^([A-Z][a-zA-Z]*)\s+is\s+not\s+(?:a\s+|an\s+)?([a-zA-Z]+)$", s)
        if m:
            add_prop(propositions, m.group(1), "be", singularize_simple(m.group(2)), False)
            continue

        m = re.match(r"^([A-Z][a-zA-Z]*)\s+is\s+(?:a\s+|an\s+)?([a-zA-Z]+)$", s)
        if m:
            add_prop(propositions, m.group(1), "be", singularize_simple(m.group(2)), True)
            continue

        m = re.match(r"^The\s+([a-zA-Z]+(?:\s+[a-zA-Z]+)*)\s+is\s+(not\s+)?([a-zA-Z]+)$", s, re.IGNORECASE)
        if m:
            add_prop(propositions, m.group(1), "be", singularize_simple(m.group(3)), m.group(2) is None)
            continue

    return {"propositions": propositions}


def validate_input(data: Dict[str, Any]) -> PropositionList | None:
    try:
        return PropositionList(**data)
    except ValidationError as e:
        print("Validation Error:")
        print(e)
        return None



def run_batch(input_path: str, output_path: str) -> None:
    """
    Reads examples from a JSON file, extracts propositions with the baseline,
    validates the result with Pydantic, and saves all results to a JSON file.

    Expected input JSON format:
    [
      {"id": 1, "text": "Bob is cold. Bob is not young."},
      {"id": 2, "text": "..."}
    ]

    Output JSON format:
    [
      {
        "id": 1,
        "text": "...",
        "baseline_propositions": [...],
        "valid": true,
        "status": "ok"
      }
    ]
    """
    with open(input_path, "r", encoding="utf-8") as f:
        examples = json.load(f)

    if not isinstance(examples, list):
        raise ValueError("Input JSON must be a list of examples.")

    results = []

    for index, example in enumerate(examples, start=1):
        if not isinstance(example, dict):
            results.append({
                "id": index,
                "text": "",
                "baseline_propositions": [],
                "valid": False,
                "status": "invalid_example_format"
            })
            continue

        example_id = example.get("id", index)
        text = str(example.get("text", "")).strip()

        if not text:
            results.append({
                "id": example_id,
                "text": text,
                "baseline_propositions": [],
                "valid": False,
                "status": "empty_text"
            })
            continue

        extracted_data = extract_baseline(text)
        validated = validate_input(extracted_data)

        if validated is None:
            valid = False
            status = "validation_error"
            propositions = []
        else:
            valid = True
            propositions = extracted_data["propositions"]
            status = "ok" if propositions else "no_propositions_found"

        results.append({
            "id": example_id,
            "text": text,
            "baseline_propositions": propositions,
            "valid": valid,
            "status": status
        })

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)

    print(f"Processed {len(results)} examples.")
    print(f"Saved result to: {output_path}")


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(
        description="Run baseline proposition extraction on a JSON file."
    )
    parser.add_argument(
        "--input",
        default="examples.json",
        help="Path to input JSON file. Default: examples.json"
    )
    parser.add_argument(
        "--output",
        default="baseline_output.json",
        help="Path to output JSON file. Default: baseline_output.json"
    )

    args = parser.parse_args()
    run_batch(args.input, args.output)


if __name__ == "__main__":
    main()
