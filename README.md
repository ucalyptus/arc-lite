# arc-lite

**arc-lite** is a minimal verifier that autoformalizes natural-language policies into SMT-LIB, uses Z3 to check answers against them, and produces auditable logic artifacts.

An LLM translates a policy statement into a Z3 formula; arc-lite checks each candidate answer for satisfiability against that formula. Every verification call emits a structured `Verdict` — proven correct, proven incorrect, or inconclusive — plus the SMT-LIB encoding for audit.

## Install

```bash
pip install -e .
```

## Quickstart

```python
from arc_lite import Verdict, verify

def llm(prompt: str) -> str:
    # stub: replace with your LLM call
    return "(assert (= x 3))"

policy = "The answer must be exactly 3."
question = "What is 1 + 2?"
answer = 3

v: Verdict = verify(policy, question, answer, llm)
print(v.status)  # CORRECT
print(v.smt_lib)  # SMT-LIB string for audit
```

## Verdict kinds

| Status          | Meaning                                         |
|-----------------|-------------------------------------------------|
| `CORRECT`       | Answer satisfies all constraints in the formula. |
| `INCORRECT`     | Answer violates at least one constraint.        |
| `AMBIGUOUS`     | Formula is satisfiable but answer is not uniquely determined. |
| `INVALID`       | Policy could not be formalized (LLM output invalid SMT-LIB). |
| `UNSATISFIABLE` | No answer can satisfy the policy constraints.   |
| `ERROR`         | Unexpected failure (Z3 crash, timeout, etc.).   |

## Limitations

- **LLM-quality bound.** If the LLM's SMT-LIB encoding is wrong, the verdict is wrong — arc-lite cannot validate the formalization itself.
- **No cross-policy merge.** Each `verify` call works on one policy fragment; combining multiple policies requires merging the SMT-LIB formulas manually.
- **Sequential k calls.** Verifying k answers requires k sequential Z3 queries; no batching.

---

*Design inspired by autoformalization-for-verification research; original implementation.*
