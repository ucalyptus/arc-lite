"""Policy formalization and validation using LLM + z3."""
import importlib.util
import os
import re

import z3

# Load prompts directly to bypass arc/__init__.py (missing deps)
_pdir = os.path.dirname(__file__)
_spec = importlib.util.spec_from_file_location("prompts", os.path.join(_pdir, "prompts.py"))
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
FORMALIZE, REPAIR = _mod.FORMALIZE, _mod.REPAIR
del _mod, _spec, _pdir


def _extract_smt(reply: str) -> str:
    m = re.search(r"```smt\n?(.*?)```", reply, re.DOTALL)
    return m.group(1).strip() if m else reply.strip()


def formalize(policy_text: str, llm) -> str:
    """Formalize a multi-paragraph policy into validated SMT-LIB 2.

    `llm` is a callable: llm(prompt: str, user: str) -> str
    """
    chunks = [c.strip() for c in re.split(r"\n\s*\n", policy_text) if c.strip()]
    parts = [llm(FORMALIZE, c) for c in chunks]
    smt = "\n\n".join(_extract_smt(r) for r in parts)

    for attempt in range(3):
        try:
            z3.parse_smt2_string(smt)
            return smt
        except z3.Z3Exception as exc:
            if attempt == 2:
                raise RuntimeError(
                    f"Failed to validate SMT after 3 repair attempts; last error: {exc}"
                ) from exc
            smt = _extract_smt(llm(REPAIR, f"PRIOR:\n{smt}\nERROR:\n{exc}"))

    return smt  # unreachable


def demo():
    """Self-check: formalize a two-chunk park policy with a stub LLM."""
    def stub_llm(prompt: str, user: str) -> str:
        if "Base admission fee" in user:
            return "```smt\n(declare-const baseFee Real)\n(declare-const isLowSeason Bool)\n(declare-const admissionFee Real)\n(assert (= baseFee 50.0))\n(assert (=> isLowSeason (= admissionFee (* 0.75 baseFee))))\n```"
        return "```smt\n(declare-const isSenior Bool)\n(declare-const seniorDiscount Real)\n(assert (= seniorDiscount 0.3))\n(assert (=> isSenior (= admissionFee (* admissionFee (- 1.0 seniorDiscount)))))\n```"

    policy = "Base admission fee is $50. In low season the fee is 75% of base.\n\nSeniors get a 30% discount on the admission fee."
    result = formalize(policy, stub_llm)
    expr = z3.parse_smt2_string(result)
    print("demo: OK — parsed", len(expr), "assertions")
    print(result)


if __name__ == "__main__":
    demo()
