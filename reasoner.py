from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterator, List, Optional, Tuple
import itertools
import re


# A term is either a variable or a constant.
@dataclass(frozen=True)
class Term:
    name: str
    kind: str  # "var" or "const"

    def __str__(self) -> str:
        return self.name


# An atom is something like parent(alice, bob).
@dataclass(frozen=True)
class Atom:
    pred: str
    args: Tuple[Term, ...]

    def __str__(self) -> str:
        return f"{self.pred}({', '.join(str(arg) for arg in self.args)})"


# A rule is either:
#   fact: parent(alice, bob).
# or
#   rule: ancestor(X, Y) :- parent(X, Z), ancestor(Z, Y).
@dataclass(frozen=True)
class Rule:
    head: Atom
    body: Tuple[Atom, ...]

    def __str__(self) -> str:
        if not self.body:
            return f"{self.head}."
        return f"{self.head} :- {', '.join(str(atom) for atom in self.body)}."


# One proof step stores which goal was solved by which rule.
@dataclass(frozen=True)
class ProofStep:
    goal: str
    rule: str

    def __str__(self) -> str:
        return f"{self.goal}    <=    {self.rule}"


_counter = itertools.count()


def is_variable_name(token: str) -> bool:
    return bool(token) and token[0].isupper()


def parse_term(token: str) -> Term:
    token = token.strip()
    if not token:
        raise ValueError("Empty term.")
    if is_variable_name(token):
        return Term(token, "var")
    return Term(token, "const")


def split_top_level(text: str, separator: str = ",") -> List[str]:
    parts: List[str] = []
    level = 0
    start = 0

    for i, char in enumerate(text):
        if char == "(":
            level += 1
        elif char == ")":
            level -= 1
        elif char == separator and level == 0:
            parts.append(text[start:i].strip())
            start = i + 1

    last = text[start:].strip()
    if last:
        parts.append(last)

    return parts


def parse_atom(text: str) -> Atom:
    text = text.strip()
    match = re.fullmatch(r"([a-z][A-Za-z0-9_]*)\((.*)\)", text)
    if not match:
        raise ValueError(f"Bad atom syntax: {text}")

    pred = match.group(1)
    args_text = match.group(2).strip()

    if not args_text:
        args: Tuple[Term, ...] = tuple()
    else:
        args = tuple(parse_term(piece) for piece in split_top_level(args_text))

    return Atom(pred, args)


def parse_rule(line: str) -> Optional[Rule]:
    line = line.strip()

    # Ignore empty lines and comments.
    if not line or line.startswith("#"):
        return None

    if not line.endswith("."):
        raise ValueError(f"Rule must end with a full stop: {line}")

    line = line[:-1].strip()

    if ":-" in line:
        head_text, body_text = map(str.strip, line.split(":-", 1))
        body = tuple(parse_atom(piece) for piece in split_top_level(body_text))
    else:
        head_text = line
        body = tuple()

    head = parse_atom(head_text)
    return Rule(head, body)


def load_kb(path: str | Path) -> List[Rule]:
    rules: List[Rule] = []

    with open(path, "r", encoding="utf-8") as file:
        for line in file:
            parsed = parse_rule(line)
            if parsed is not None:
                rules.append(parsed)

    return rules


def substitute_term(term: Term, subst: Dict[str, Term]) -> Term:
    # Follow variable bindings until the value is stable.
    while term.kind == "var" and term.name in subst:
        next_term = subst[term.name]
        if next_term == term:
            break
        term = next_term
    return term


def substitute_atom(atom: Atom, subst: Dict[str, Term]) -> Atom:
    return Atom(
        atom.pred,
        tuple(substitute_term(arg, subst) for arg in atom.args),
    )


def unify_terms(left: Term, right: Term, subst: Dict[str, Term]) -> Optional[Dict[str, Term]]:
    left = substitute_term(left, subst)
    right = substitute_term(right, subst)

    if left == right:
        return subst

    if left.kind == "var":
        new_subst = dict(subst)
        new_subst[left.name] = right
        return new_subst

    if right.kind == "var":
        new_subst = dict(subst)
        new_subst[right.name] = left
        return new_subst

    return None


def unify_atoms(left: Atom, right: Atom, subst: Dict[str, Term]) -> Optional[Dict[str, Term]]:
    if left.pred != right.pred:
        return None

    if len(left.args) != len(right.args):
        return None

    current = dict(subst)

    for left_arg, right_arg in zip(left.args, right.args):
        current = unify_terms(left_arg, right_arg, current)
        if current is None:
            return None

    return current


def standardize_apart(rule: Rule) -> Rule:
    # Rename variables inside a rule each time the rule is used.
    # This prevents variable name clashes between different proof branches.
    index = next(_counter)
    mapping: Dict[str, Term] = {}

    def std_term(term: Term) -> Term:
        if term.kind == "const":
            return term

        if term.name not in mapping:
            mapping[term.name] = Term(f"{term.name}_{index}", "var")

        return mapping[term.name]

    def std_atom(atom: Atom) -> Atom:
        return Atom(atom.pred, tuple(std_term(arg) for arg in atom.args))

    return Rule(
        head=std_atom(rule.head),
        body=tuple(std_atom(atom) for atom in rule.body),
    )


def try_builtin(goal: Atom, subst: Dict[str, Term]) -> Optional[Dict[str, Term]]:
    # Small builtin for inequality.
    if goal.pred != "neq" or len(goal.args) != 2:
        return None

    left = substitute_term(goal.args[0], subst)
    right = substitute_term(goal.args[1], subst)

    if left.kind == "const" and right.kind == "const":
        if left.name != right.name:
            return dict(subst)
        return None

    # If variables are still unbound, we do not guess values here.
    # We simply postpone success until both sides become concrete.
    return None


def solve(
    goals: List[Atom],
    rules: List[Rule],
    subst: Optional[Dict[str, Term]] = None,
    trace: Optional[List[ProofStep]] = None,
    depth: int = 0,
    max_depth: int = 30,
) -> Iterator[Tuple[Dict[str, Term], List[ProofStep]]]:
    if subst is None:
        subst = {}

    if trace is None:
        trace = []

    if depth > max_depth:
        return

    if not goals:
        yield subst, trace
        return

    current_goal = substitute_atom(goals[0], subst)
    rest_goals = goals[1:]

    # First try builtins.
    builtin_result = try_builtin(current_goal, subst)
    if builtin_result is not None:
        yield from solve(
            rest_goals,
            rules,
            builtin_result,
            trace + [ProofStep(str(current_goal), "builtin: neq")],
            depth + 1,
            max_depth,
        )

    # Then try all rules from the knowledge base.
    for rule in rules:
        fresh_rule = standardize_apart(rule)
        new_subst = unify_atoms(current_goal, fresh_rule.head, subst)

        if new_subst is None:
            continue

        new_trace = trace + [ProofStep(str(current_goal), str(rule))]
        new_goals = list(fresh_rule.body) + list(rest_goals)

        yield from solve(
            new_goals,
            rules,
            new_subst,
            new_trace,
            depth + 1,
            max_depth,
        )


def extract_query_variables(query: Atom) -> List[str]:
    seen = []
    for arg in query.args:
        if arg.kind == "var" and arg.name not in seen:
            seen.append(arg.name)
    return seen


def resolve_final_term(name: str, subst: Dict[str, Term]) -> Term:
    return substitute_term(Term(name, "var"), subst)


def run_query(query_text: str, rules: List[Rule], max_depth: int = 30) -> List[Tuple[Dict[str, str], List[ProofStep]]]:
    query = parse_atom(query_text)
    query_variables = extract_query_variables(query)

    results: List[Tuple[Dict[str, str], List[ProofStep]]] = []
    seen = set()

    for subst, trace in solve([query], rules, max_depth=max_depth):
        answer: Dict[str, str] = {}

        for variable in query_variables:
            value = resolve_final_term(variable, subst)
            answer[variable] = value.name

        result_key = tuple(sorted(answer.items()))
        if result_key in seen:
            continue

        seen.add(result_key)
        results.append((answer, trace))

    return results