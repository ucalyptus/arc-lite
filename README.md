# arc-lite

Minimal neurosymbolic verifier. An LLM formalizes natural-language policies into SMT-LIB; Z3 decides whether an answer follows from them. Every check emits a structured `Verdict` plus the SMT-LIB it was decided on — so the reasoning is auditable, not vibes.

## Install

```bash
pip install -e .
```

Requires Python ≥ 3.10 and `z3-solver`.

## Quickstart

```python
from arc import formalize, verify

def llm(system: str, user: str) -> str:
    # call your model here; must return raw text
    ...

policy_text = open("park_policy.txt").read()
policy_smt = formalize(policy_text, llm)  # NL → SMT-LIB, z3-parse-checked

v = verify(
    policy_smt,
    question="Senior in low season with $35.40 — can visit?",
    answer="No",
    llm=llm,
    k=3,
)
print(v.kind, v.detail)
```

## How it works

Two phases. Both drive the LLM through fixed prompts (`arc/prompts.py`) and gate everything on Z3.

### 1. `formalize(policy_text, llm)` — Policy → SMT-LIB (offline, once per policy)

1. Split the policy on blank lines into chunks (one rule cluster at a time keeps the LLM focused).
2. For each chunk, call `llm(FORMALIZE, chunk)`. The prompt constrains output to `declare-const`, `declare-fun`, `declare-datatypes`, and `assert` inside a ` ```smt ` fence — no `check-sat`, no free prose. A park-admission few-shot pins the style.
3. Extract the fenced block, concatenate all chunks with blank lines between them.
4. Validate the whole thing with `z3.parse_smt2_string`. If it raises, feed the prior SMT + the Z3 error back into the LLM via the `REPAIR` prompt. Up to 3 rounds, then `RuntimeError`.
5. Return the validated SMT string — a stable vocabulary of declarations and axioms your later `verify` calls all reuse.

### 2. `verify(policy_smt, question, answer, llm, k=3)` — Q/A → Verdict (per query)

1. Extract the declaration lines from `policy_smt` as a vocabulary summary so the LLM knows which symbols exist.
2. Call `llm(TRANSLATE, ...)` **k times** with `(vocab, question, answer)`. Each response is a JSON `{"premise": "<smt bool>", "conclusion": "<smt bool>"}` where `premise` encodes the question's givens and `conclusion` encodes the answer's claim. Parse each; drop malformed ones. Zero survivors → `NoTranslations`.
3. For every surviving `(P, C)` pair, build a fresh `z3.Solver`, load the policy, and run three checks:

   | Check                       | Result | Local verdict |
   |-----------------------------|--------|---------------|
   | `policy ∧ P`                | unsat  | `Impossible`  |
   | `policy ∧ P ∧ ¬C`           | unsat  | `Valid`       |
   | `policy ∧ P ∧ C`            | unsat  | `Invalid`     |
   | (neither ¬C nor C rules out)| sat    | `Satisfiable` (returns Z3 model as counter-example) |

4. Aggregate the k local verdicts. Unanimous → return it. Otherwise → `TranslationAmbiguous` with the vote counter in `detail` — the LLM couldn't translate the same Q/A the same way twice, so the result is untrusted by construction.

**Why k>1?** One LLM translation is a guess. k independent guesses that all Z3-agree turn a linguistic judgment into a logical one. k=3 is the default; raise it for higher-stakes checks.

### Verdict kinds

| Kind                    | Meaning |
|-------------------------|---------|
| `Valid`                 | The answer's claim follows from the policy under the question's premises. |
| `Invalid`               | The answer's claim contradicts the policy under those premises. |
| `Satisfiable`           | Both the answer and its negation are consistent with the policy — the question is underspecified. `detail` carries a Z3 model as a witness. |
| `Impossible`            | The premises themselves contradict the policy — the question can't arise. |
| `TranslationAmbiguous`  | The k translations disagreed on the verdict; refuse to conclude. |
| `NoTranslations`        | Every LLM translation failed to parse; nothing to check. |

## Limitations

- **LLM-bound.** Bad formalization → bad verdict. Nothing here validates that the SMT-LIB actually captures the policy's intent; that's on the LLM (and on you, reading the emitted SMT).
- **No cross-policy merge.** `formalize` handles one document at a time. Merging vocabularies across policies is manual.
- **Sequential k calls.** The k translation calls are serial. For a real deployment wrap `verify` with `asyncio.gather` on your LLM client.
- **Real-arithmetic only in the demo.** Integer/bitvector/quantified fragments work but haven't been exercised; expect prompt tuning.

## Try it

```bash
python tests/test_arc.py
```

Runs the park-admission smoke test end to end with a stub LLM: `formalize` builds a small SMT policy, `verify` decides a senior/low-season/$35.40 → "No" query and prints the verdict.

---

*Design inspired by autoformalization-for-verification research; original implementation.*
