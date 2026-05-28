
from __future__ import annotations

import argparse
import itertools
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Tuple, Set, Optional

from pydantic import BaseModel, ValidationError
from sympy import And, Or, Not, Implies, Equivalent, Symbol, true
from sympy.logic.inference import satisfiable


# ============================================================
# Pydantic schema validation
# ============================================================

class Proposition(BaseModel):
    subject: str
    predicate: str
    object: str
    polarity: bool


class PropositionList(BaseModel):
    propositions: List[Proposition]


VARIABLE_NAMES = {"x", "y", "z", "u", "v", "w", "p", "q", "r", "s", "t"}


def validate_llm_propositions(raw_props: Any) -> tuple[bool, List[Dict[str, Any]], str]:
    """
    Validate LLM propositions using Pydantic before formula construction.
    Returns:
        valid: bool
        props: cleaned proposition dictionaries
        error: validation error string, empty if valid
    """
    try:
        validated = PropositionList(propositions=raw_props)
        return True, [p.model_dump() for p in validated.propositions], ""
    except ValidationError as e:
        return False, [], str(e)


# ============================================================
# Atom and proposition helpers
# ============================================================

def norm_token(value: Any) -> str:
    """
    Normalize constants and atom tokens.
    This keeps formula construction consistent across LLM outputs.
    """
    s = str(value).strip()
    s = s.strip('"').strip("'")
    s = s.replace(" ", "_")
    s = s.replace("-", "_")
    s = s.replace("follow-up", "follow_up")
    return s.lower()


def atom_name(predicate: str, args: List[str]) -> str:
    pred = norm_token(predicate)
    cleaned_args = [norm_token(a) for a in args]
    return f"{pred}({','.join(cleaned_args)})"


def atom(predicate: str, args: List[str]) -> Symbol:
    return Symbol(atom_name(predicate, args))


def proposition_to_expr(prop: Dict[str, Any]):
    a = atom(prop["predicate"], [prop["subject"], prop["object"]])
    return a if bool(prop["polarity"]) else Not(a)


def proposition_to_string(prop: Dict[str, Any]) -> str:
    a = atom_name(prop["predicate"], [prop["subject"], prop["object"]])
    return a if bool(prop["polarity"]) else f"¬{a}"


def find_atoms_in_text(text: str) -> List[Tuple[str, List[str]]]:
    atoms = []
    for m in re.finditer(r"([A-Za-z_][A-Za-z0-9_#]*)\(([^()]*)\)", text):
        pred = m.group(1)
        args = split_args(m.group(2))
        atoms.append((pred, args))
    return atoms


def get_example_domain(props: List[Dict[str, Any]], rule_text: str) -> List[str]:
    """
    Domain used to instantiate ∀ variables.
    It includes subjects and relation objects from the LLM propositions.
    """
    domain: Set[str] = set()

    for p in props:
        subj = norm_token(p.get("subject", ""))
        obj = norm_token(p.get("object", ""))
        pred = norm_token(p.get("predicate", ""))

        if subj:
            domain.add(subj)

        # For be(x, property), the object is usually a property.
        # For relational predicates, the object is often an entity.
        if pred != "be" and obj:
            domain.add(obj)

    # Add constants from non-be atoms in the rules.
    for pred, args in find_atoms_in_text(rule_text):
        pred_n = norm_token(pred)
        args_n = [norm_token(a) for a in args]
        if pred_n != "be":
            for a in args_n:
                if a not in VARIABLE_NAMES and "[" not in a and "]" not in a:
                    domain.add(a)

    if not domain:
        for p in props:
            if p.get("subject"):
                domain.add(norm_token(p["subject"]))
            if p.get("object"):
                domain.add(norm_token(p["object"]))

    return sorted(domain)


# ============================================================
# Rule parser
# ============================================================

def split_args(s: str) -> List[str]:
    args = []
    depth_round = 0
    depth_square = 0
    start = 0

    for i, ch in enumerate(s):
        if ch == "(":
            depth_round += 1
        elif ch == ")":
            depth_round -= 1
        elif ch == "[":
            depth_square += 1
        elif ch == "]":
            depth_square -= 1
        elif ch == "," and depth_round == 0 and depth_square == 0:
            args.append(s[start:i].strip())
            start = i + 1

    args.append(s[start:].strip())
    return [a for a in args if a]


def balanced_outer_parentheses(s: str) -> bool:
    if not (s.startswith("(") and s.endswith(")")):
        return False

    depth = 0
    for i, ch in enumerate(s):
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0 and i != len(s) - 1:
                return False
    return depth == 0


def strip_outer(s: str) -> str:
    s = s.strip()
    while balanced_outer_parentheses(s):
        s = s[1:-1].strip()
    return s


def split_top_level(s: str, operator: str) -> List[str]:
    parts = []
    depth_round = 0
    depth_square = 0
    start = 0
    i = 0

    while i < len(s):
        ch = s[i]
        if ch == "(":
            depth_round += 1
        elif ch == ")":
            depth_round -= 1
        elif ch == "[":
            depth_square += 1
        elif ch == "]":
            depth_square -= 1

        if depth_round == 0 and depth_square == 0 and s.startswith(operator, i):
            parts.append(s[start:i].strip())
            start = i + len(operator)
            i += len(operator)
            continue

        i += 1

    if parts:
        parts.append(s[start:].strip())
    return parts


def split_first_top_level(s: str, operator: str) -> Optional[Tuple[str, str]]:
    depth_round = 0
    depth_square = 0
    i = 0

    while i < len(s):
        ch = s[i]
        if ch == "(":
            depth_round += 1
        elif ch == ")":
            depth_round -= 1
        elif ch == "[":
            depth_square += 1
        elif ch == "]":
            depth_square -= 1

        if depth_round == 0 and depth_square == 0 and s.startswith(operator, i):
            return s[:i].strip(), s[i + len(operator):].strip()

        i += 1

    return None


def clean_rule_line(line: str) -> str:
    s = line.strip()
    s = s.strip('"').strip()
    s = s.rstrip(",").strip()
    s = s.replace("->", "→")
    s = s.replace("<->", "↔")
    s = s.replace("iff", "↔")
    s = s.replace("¬ ", "¬")
    s = re.sub(r"\s+", " ", s)
    return s


def parse_rule_block(rule_text: str) -> List[str]:
    cleaned = rule_text.replace("\r\n", "\n").replace("\r", "\n").strip()
    cleaned = cleaned.strip('"').strip()

    lines = []
    for raw_line in cleaned.splitlines():
        line = clean_rule_line(raw_line)
        if line:
            lines.append(line)

    return lines


def extract_forall(line: str) -> Tuple[List[str], str]:
    m = re.match(r"^∀\s*([A-Za-z,\s]+)\s*:\s*(.*)$", line)
    if not m:
        vars_found = sorted({t for t in re.findall(r"\b[x-z]\b", line)})
        return vars_found, line

    vars_text = m.group(1)
    expr = m.group(2).strip()
    variables = [v.strip() for v in vars_text.split(",") if v.strip()]
    return variables, expr


def substitute_term(term: str, assignment: Dict[str, str]) -> str:
    t = term.strip()
    t = t.strip('"').strip("'")
    t_norm = norm_token(t)

    if t_norm in assignment:
        return assignment[t_norm]

    # Handles node[x], channel[x], signal[x]
    for var, val in assignment.items():
        t_norm = re.sub(rf"\[{re.escape(var)}\]", f"[{val}]", t_norm)

    return t_norm


def parse_expr(s: str, assignment: Dict[str, str]):
    s = strip_outer(s.strip())

    split = split_first_top_level(s, "↔")
    if split:
        left, right = split
        return Equivalent(parse_expr(left, assignment), parse_expr(right, assignment))

    split = split_first_top_level(s, "→")
    if split:
        left, right = split
        return Implies(parse_expr(left, assignment), parse_expr(right, assignment))

    parts = split_top_level(s, "∨")
    if parts:
        return Or(*[parse_expr(p, assignment) for p in parts])

    parts = split_top_level(s, "∧")
    if parts:
        return And(*[parse_expr(p, assignment) for p in parts])

    if s.startswith("¬"):
        return Not(parse_expr(s[1:].strip(), assignment))

    m = re.match(r"^([A-Za-z_][A-Za-z0-9_#]*)\((.*)\)$", s)
    if m:
        pred = m.group(1)
        args = [substitute_term(a, assignment) for a in split_args(m.group(2))]
        return atom(pred, args)

    raise ValueError(f"Could not parse expression: {s}")


def instantiate_rule(line: str, domain: List[str]):
    variables, expr_text = extract_forall(line)
    variables = [norm_token(v) for v in variables]

    if not variables:
        return [parse_expr(expr_text, {})]

    if not domain:
        raise ValueError(f"No domain available for variables {variables} in rule: {line}")

    instantiated = []
    for values in itertools.product(domain, repeat=len(variables)):
        assignment = dict(zip(variables, values))
        instantiated.append(parse_expr(expr_text, assignment))

    return instantiated


# ============================================================
# Formula formatting
# ============================================================

def expr_to_string(expr) -> str:
    if expr == true:
        return "True"

    func = expr.func.__name__

    if func == "Symbol":
        return str(expr)

    if func == "Not":
        return f"¬{expr_to_string(expr.args[0])}"

    if func == "And":
        return "(" + " ∧ ".join(expr_to_string(a) for a in expr.args) + ")"

    if func == "Or":
        return "(" + " ∨ ".join(expr_to_string(a) for a in expr.args) + ")"

    if func == "Implies":
        return f"({expr_to_string(expr.args[0])} → {expr_to_string(expr.args[1])})"

    if func == "Equivalent":
        return f"({expr_to_string(expr.args[0])} ↔ {expr_to_string(expr.args[1])})"

    return str(expr)


def make_formula_string(fact_strings: List[str], rule_exprs: List[Any]) -> str:
    parts = fact_strings + [expr_to_string(r) for r in rule_exprs]
    return " ∧ ".join(parts) if parts else "True"


# ============================================================
# Main LLM pipeline
# ============================================================

def load_json(path: str | Path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def run_llm_sat_pipeline(llm_path: str, rules_path: str, output_path: str) -> None:
    llm_examples = load_json(llm_path)
    rules = load_json(rules_path)

    rule_by_id = {int(r["id"]): r.get("rules", "") for r in rules}

    results = []

    for item in llm_examples:
        example_id = int(item["id"])
        raw_props = item.get("llm_propositions", [])
        rule_text = rule_by_id.get(example_id, "")

        parse_errors: List[str] = []

        # 1. Pydantic validation
        valid, props, validation_error = validate_llm_propositions(raw_props)

        if not valid:
            results.append({
                "id": example_id,
                "llm_propositions_raw": raw_props,
                "llm_propositions_valid": False,
                "validation_error": validation_error,
                "rules_raw": rule_text,
                "formula": "",
                "sat_result": "VALIDATION_ERROR",
                "parse_errors": []
            })
            continue

        # 2. Convert propositions to Boolean atoms
        fact_exprs = []
        fact_strings = []

        for prop in props:
            try:
                fact_exprs.append(proposition_to_expr(prop))
                fact_strings.append(proposition_to_string(prop))
            except Exception as e:
                parse_errors.append(f"Fact parse error: {prop} | {e}")

        # 3. Integrate rules
        rule_exprs = []
        domain = get_example_domain(props, rule_text)
        rule_lines = parse_rule_block(rule_text)

        for line in rule_lines:
            try:
                rule_exprs.extend(instantiate_rule(line, domain))
            except Exception as e:
                parse_errors.append(f"Rule parse error: {line} | {e}")

        # 4. Build formula and check SAT
        all_exprs = fact_exprs + rule_exprs
        formula_expr = And(*all_exprs) if all_exprs else true

        try:
            sat_model = satisfiable(formula_expr, all_models=False)
            sat_result = "UNSAT" if sat_model is False else "SAT"
        except Exception as e:
            sat_result = "SAT_ERROR"
            parse_errors.append(f"SymPy SAT error: {e}")

        results.append({
            "id": example_id,
            "llm_propositions_valid": True,
            "llm_propositions": props,
            "rules_raw": rule_text,
            "domain_used_for_instantiation": domain,
            "formula": make_formula_string(fact_strings, rule_exprs),
            "sat_result": sat_result,
            "parse_errors": parse_errors
        })

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)

    print(f"Processed {len(results)} LLM examples.")
    print(f"Saved LLM SAT results to: {output_path}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Validate LLM propositions with Pydantic, construct Boolean formulas with rules, and check SAT/UNSAT using SymPy."
    )
    parser.add_argument(
        "--llm",
        default="llm_propositions.json",
        help="JSON file with id and llm_propositions."
    )
    parser.add_argument(
        "--rules",
        default="rules.json",
        help="JSON file with id and rules."
    )
    parser.add_argument(
        "--output",
        default="llm_sat_results.json",
        help="Output JSON file."
    )

    args = parser.parse_args()
    run_llm_sat_pipeline(args.llm, args.rules, args.output)


if __name__ == "__main__":
    main()
