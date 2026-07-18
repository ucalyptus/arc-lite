"""Answer Verifier for ARC-Lite."""
import json
import re
from collections import Counter
from dataclasses import dataclass

import z3

from arc.prompts import TRANSLATE


@dataclass
class Verdict:
    kind: str
    detail: str = ''


def _extract_decls(smt: str) -> str:
    return '\n'.join(
        line.strip()
        for line in smt.splitlines()
        if line.strip().startswith('(declare-const ')
        or line.strip().startswith('(declare-fun ')
    )


def _parse_translation(text: str) -> dict | None:
    m = re.search(r'```json\s*\n(.*?)\n```', text, re.DOTALL)
    if not m:
        return None
    try:
        d = json.loads(m.group(1))
        if isinstance(d, dict) and 'premise' in d and 'conclusion' in d:
            return {'premise': str(d['premise']), 'conclusion': str(d['conclusion'])}
    except (json.JSONDecodeError, ValueError):
        return None


def _local_verdict(policy_smt: str, decls: str, premise: str, conclusion: str) -> tuple[str, str]:
    policy = z3.parse_smt2_string(policy_smt)

    def _check(expr: str) -> bool:
        src = decls + f'\n(assert {expr})'
        a = z3.parse_smt2_string(src)
        s = z3.Solver()
        s.add(policy)
        s.add(a)
        return s.check() == z3.unsat

    if _check(premise):
        return ('Impossible', '')

    if _check(f'(and {premise} (not {conclusion}))'):
        return ('Valid', '')

    if _check(f'(and {premise} {conclusion})'):
        return ('Invalid', '')

    s = z3.Solver()
    s.add(policy)
    for expr in (premise, conclusion):
        a = z3.parse_smt2_string(decls + f'\n(assert {expr})')
        s.add(a)
    s.check()
    return ('Satisfiable', str(s.model()))


def verify(policy_smt: str, question: str, answer: str, llm, k: int = 3) -> Verdict:
    decls = _extract_decls(policy_smt)
    user_msg = f'Vocabulary:\n{decls}\n\nQuestion: {question}\nAnswer: {answer}'

    pairs = []
    for _ in range(k):
        resp = llm(TRANSLATE, user_msg)
        parsed = _parse_translation(resp)
        if parsed:
            pairs.append((parsed['premise'], parsed['conclusion']))

    if not pairs:
        return Verdict('NoTranslations')

    verdicts = [_local_verdict(policy_smt, decls, p, c)[0] for p, c in pairs]

    if all(v == verdicts[0] for v in verdicts):
        return Verdict(verdicts[0])
    return Verdict('TranslationAmbiguous', detail=str(Counter(verdicts)))


def demo():
    policy_smt = """(declare-const base Real)
(declare-const afterSeason Real)
(declare-const afterSenior Real)
(declare-const finalPrice Real)
(declare-const customerBudget Real)
(declare-const isLowSeason Bool)
(declare-const isSenior Bool)
(declare-const canVisit Bool)

(assert (= base 50.0))
(assert (= afterSeason (ite isLowSeason (* base 0.75) base)))
(assert (= afterSenior (ite isSenior (* afterSeason 0.7) afterSeason)))
(assert (= finalPrice (* afterSenior 1.1)))
(assert (= canVisit (<= finalPrice customerBudget)))
"""

    def stub_llm(prompt: str, user: str) -> str:
        return (
            '```json\n'
            '{"premise": "(and isSenior isLowSeason (= customerBudget 35.40))", '
            '"conclusion": "(not canVisit)"}\n'
            '```'
        )

    v = verify(policy_smt, 'Senior low season $35.40, No visit', '', stub_llm, k=3)
    assert v.kind in {'Satisfiable', 'Invalid'}, f'Expected Satisfiable or Invalid, got {v.kind}'
    print(f'Verdict: {v.kind}')


if __name__ == '__main__':
    demo()
