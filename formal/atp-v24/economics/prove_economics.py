"""Local SMT checks for ATP v2.4 mathematical economics; not an EVM refinement proof."""
from __future__ import annotations

import hashlib
import json
import os
import platform
from datetime import datetime, timezone
from pathlib import Path
import time

import z3


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = HERE / "runs" / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
MAX = 2**256 - 1
BPS = 10_000
RESULTS = []


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(name, assumptions, violation, expected="unsat", description="", timeout=15000):
    solver = z3.Solver()
    solver.set(timeout=timeout, random_seed=0)
    solver.add(*assumptions, violation)
    (OUT / (name + ".smt2")).write_text(solver.to_smt2(), encoding="utf-8")
    started = time.monotonic()
    result = solver.check()
    record = {
        "id": name,
        "description": description,
        "expected": expected,
        "result": str(result),
        "seconds": round(time.monotonic() - started, 4),
        "timeoutMs": timeout,
        "querySha256": sha(OUT / (name + ".smt2")),
        "statistics": str(solver.statistics()),
    }
    if result == z3.sat:
        record["witness"] = {str(d): str(solver.model()[d]) for d in solver.model().decls()}
    if result == z3.unknown:
        record["reasonUnknown"] = solver.reason_unknown()
    record["expectationMet"] = str(result) == expected
    RESULTS.append(record)
    (OUT / (name + ".result.json")).write_text(json.dumps(record, indent=2) + "\n")
    print(name, str(result), "expected", expected, flush=True)


def main():
    runner_bytes = Path(__file__).read_bytes()
    OUT.mkdir(parents=True, exist_ok=False)
    sources = [
        "src/settlement/SettlementEngine.sol",
        "src/settlement/EscrowVault.sol",
        "src/settlement/SettlementFeePolicy.sol",
        "src/types/ATPTypes.sol",
        "lib/openzeppelin-contracts/contracts/utils/math/Math.sol",
    ]
    baseline_path = HERE / "source-baseline.json"
    baseline_bytes = baseline_path.read_bytes()
    baseline = json.loads(baseline_bytes.decode("utf-8"))["sourceHashes"]
    if set(baseline) != set(sources) or any(sha(ROOT / source) != baseline[source] for source in sources):
        raise RuntimeError("Production source differs from reviewed baseline: renewed translation review required")
    if "uint16 internal constant BPS_DENOMINATOR = 10_000;" not in (ROOT / sources[3]).read_text(encoding="utf-8"):
        raise RuntimeError("BPS denominator does not match mathematical translation")
    # Fail rather than quietly reasoning about a changed arithmetic translation.
    engine = (ROOT / sources[0]).read_text()
    required = [
        "Math.mulDiv(escrow.amount, decision.sellerShareBps, ATPTypes.BPS_DENOMINATOR)",
        "result.buyerOut = escrow.amount - sellerGross;",
        "Math.mulDiv(escrow.amount, heldFeeBps, ATPTypes.BPS_DENOMINATOR)",
        "Math.mulDiv(sellerGross, heldFeeBps, ATPTypes.BPS_DENOMINATOR)",
        "result.sellerOut = sellerGross - sellerFee;",
        "result.buyerOut -= result.heldDisputeFee - sellerFee;",
    ]
    if not all(fragment in engine for fragment in required):
        raise RuntimeError("Production arithmetic changed: manual translation review required")
    for fragment in (
        "Math.mulDiv(sellerGross, fee.totalFeeBps, ATPTypes.BPS_DENOMINATOR)",
        "result.companyFee = totalFee / 2;",
        "result.ecosystemFee = totalFee - result.companyFee;",
        "result.sellerOut = sellerGross - totalFee;",
    ):
        assert fragment in engine, "Ordinary fee translation changed"
    policy = (ROOT / sources[2]).read_text(encoding="utf-8")
    for fragment in ("SIN_TOTAL_FEE_BPS = 150;", "STABLECOIN_TOTAL_FEE_BPS = 250;",
                     "DISPUTE_FEE_BPS = 1500;", "SELF_SETTLEMENT_FEE_BPS = 500;"):
        assert fragment in policy, "Snapshotted fee rates changed"

    v, g, share = z3.Ints("escrow_value seller_gross seller_share_bps")
    full = [v >= 0, v <= MAX, g >= 0, g <= v]
    # These use mathematical (unbounded) integers; the full uint256 domain is included.
    q = (v * share) / BPS
    check("E00_gross_bounds", [v >= 0, v <= MAX, share >= 0, share <= BPS],
          z3.Or(q < 0, q > v), description="floor(value*share/BPS) is within escrow")
    check("E01_gross_product_fits_512", [v >= 0, v <= MAX, share >= 0, share <= BPS],
          z3.Or(v * share < 0, v * share >= 2**512),
          description="The conceptual full product fits 512 bits; not proof of Math.mulDiv code")

    for rate in (500, 1500):
        prefix = "E" + str(rate)
        bg = v - g
        total = (v * rate) / BPS
        sf = (g * rate) / BPS
        bf = total - sf
        sn, bn = g - sf, bg - bf
        check(prefix + "_bounds", full,
              z3.Or(total < 0, total > v, sf < 0, sf > g, bf < 0, bf > bg,
                    sn < 0, sn > MAX, bn < 0, bn > MAX),
              description="Every fee/subtraction/net payout is nonnegative and uint256-bounded")
        check(prefix + "_conservation", full, sn + bn + total != v,
              description="SellerNet + BuyerNet + held fee equals complete escrow")
        check(prefix + "_buyer_rounding", full,
              z3.Or(bf - (bg * rate) / BPS < 0, bf - (bg * rate) / BPS > 1),
              description="Buyer remainder is its separate floor fee plus at most one base unit")
        check(prefix + "_refund", full + [g == 0],
              z3.Or(sn != 0, sf != 0, bf != total, bn != v - total),
              description="Full disputed refund still pays the selected whole-value fee")
        check(prefix + "_release", full + [g == v],
              z3.Or(bn != 0, bf != 0, sf != total, sn != v - total),
              description="Full release pays selected fee entirely from Seller gross")
        check(prefix + "_domain_witness", full + [v == MAX, g == MAX // 2],
              z3.BoolVal(True), expected="sat", description="Upper uint256 domain is reachable")
        check(prefix + "_rounding_witness", full,
              bf == (bg * rate) / BPS + 1, expected="sat",
              description="The one-base-unit rounding branch is not vacuous")

        # Model mutations test whether the properties distinguish common wrong translations.
        check(prefix + "_M_seller_only_total", full,
              (g * rate) / BPS != total, expected="sat",
              description="Counterexample if dispute fee is calculated only on Seller gross")
        check(prefix + "_M_independent_buyer_floor", full,
              (g - sf) + (bg - (bg * rate) / BPS) + total != v, expected="sat",
              description="Counterexample if Buyer pays separate floor, losing the fee remainder")
        check(prefix + "_M_double_ordinary_fee", full,
              sn + (bn - (g * 100) / BPS) + total != v, expected="sat",
              description="Counterexample if an extra ordinary fee is subtracted in dispute")

    for rate in (150, 250):
        prefix = "O" + str(rate)
        total = (g * rate) / BPS
        company = total / 2
        ecosystem = total - company
        sn, bn = g - total, v - g
        check(prefix + "_bounds", full,
              z3.Or(total < 0, total > g, company < 0, ecosystem < 0,
                    sn < 0, sn > MAX, bn < 0, bn > MAX),
              description="Ordinary fees and principal payouts are bounded")
        check(prefix + "_conservation", full, sn + bn + company + ecosystem != v,
              description="Ordinary principal plus both treasury claims equals escrow")
        check(prefix + "_treasury_rounding", full,
              z3.Or(company + ecosystem != total, ecosystem - company < 0, ecosystem - company > 1),
              description="Ordinary fee split conserves fees with at most one extra ecosystem base unit")
        check(prefix + "_refund", full + [g == 0],
              z3.Or(total != 0, sn != 0, bn != v),
              description="Ordinary full refund charges zero Seller-gross fees")
        check(prefix + "_release", full + [g == v],
              z3.Or(bn != 0, sn != v - (v * rate) / BPS),
              description="Ordinary full release applies the selected normal rate")

    p, f, a, balance, value, held, claim = z3.Ints(
        "principal_total fee_claims_total accounted_total token_balance settled_value held_fee paid_claim"
    )
    custody = [p >= 0, f >= 0, a == p + f, balance >= a, balance <= MAX,
               value >= 0, value <= p, held >= 0, held <= value]
    principal_paid = value - held
    p1, f1, a1, b1 = p - value, f + held, a - principal_paid, balance - principal_paid
    check("C01_settlement_preserves_accounting", custody,
          z3.Or(a1 != p1 + f1, b1 < a1, p1 < 0, f1 < 0, f1 > MAX, a1 < 0),
          description="Arbitrary aggregate exact-token settlement preserves principal/fee liabilities")
    custody_claim = [p >= 0, f >= 0, a == p + f, balance >= a, balance <= MAX,
                     claim >= 0, claim <= f]
    check("C02_claim_preserves_accounting", custody_claim,
          z3.Or(a - claim != p + f - claim, balance - claim < a - claim,
                f - claim < 0, a - claim < 0),
          description="Paying a recorded claim preserves aggregate solvency and liabilities")
    check("C03_existing_claim_settlement_commute", custody + [claim >= 0, claim <= f],
          z3.Or((a - claim) - principal_paid != a1 - claim,
                (f - claim) + held != f1 - claim,
                (balance - claim) - principal_paid != b1 - claim),
          description="Existing independent claim and settlement commute in this exact-token model")
    check("C04_M_forget_held_liability", custody,
          a - value != p1 + f1, expected="sat",
          description="Counterexample if settlement removes fees from accounted custody before payment")
    check("C05_M_claim_not_consumed", custody_claim,
          a - claim != p + f, expected="sat",
          description="Counterexample if paid claim remains outstanding")
    deposit = z3.Int("deposit")
    check("C06_deposit_preserves_accounting", [p >= 0, f >= 0, a == p + f,
          balance >= a, balance <= MAX, deposit >= 0, balance + deposit <= MAX],
          z3.Or(a + deposit != p + deposit + f, balance + deposit < a + deposit,
                a + deposit > MAX), description="Exact-token admitted deposit preserves aggregate liabilities")
    withdrawal = z3.Int("excess_withdrawal")
    check("C07_excess_withdrawal_preserves_liabilities", [p >= 0, f >= 0, a == p + f,
          balance >= a, balance <= MAX, withdrawal >= 0, withdrawal <= balance - a],
          balance - withdrawal < a, description="Withdrawal bounded by excess cannot spend principal or fee liabilities")
    check("C08_M_withdraw_accounted", [p >= 0, f >= 0, a == p + f,
          balance >= a, balance <= MAX, withdrawal >= 0, withdrawal <= balance],
          balance - withdrawal < a, expected="sat",
          description="Counterexample if withdrawal is bounded by balance instead of unaccounted excess")

    z3_root = Path(z3.__file__).parent
    if any(sha(ROOT / source) != baseline[source] for source in sources):
        raise RuntimeError("Production sources changed during proof run; no PASS or canonical update")
    if baseline_path.read_bytes() != baseline_bytes or Path(__file__).read_bytes() != runner_bytes:
        raise RuntimeError("Runner or baseline changed during proof run; no PASS or canonical update")
    report = {
        "schemaVersion": 1,
        "createdAtUtc": datetime.now(timezone.utc).isoformat(),
        "status": "SCOPED_MODEL_CHECKS_PASS" if all(x["expectationMet"] for x in RESULTS) else "INCOMPLETE_OR_FAILED",
        "scope": "Integer economics and aggregate exact-token transition model; no production EVM/refinement proof",
        "domain": "All uint256 escrow values; all sellerGross in [0,value]; dispute rates 500/1500, ordinary rates 150/250 BPS",
        "python": platform.python_version(),
        "platform": platform.platform(),
        "z3Version": z3.get_version_string(),
        "runnerSha256": sha(Path(__file__)),
        "sourceBaselineSha256": sha(baseline_path),
        "sourceHashes": {s: sha(ROOT / s) for s in sources},
        "z3NativeHashes": {str(p.relative_to(z3_root)): sha(p) for p in z3_root.rglob("*.dll")},
        "executionPrivacy": {
            "hostedProver": False,
            "networkCallsInRunner": False,
            "osNetworkNamespaceIsolation": False,
            "note": "Native local solver. Bootstrap downloads package only; runner sends no source or RPC requests.",
            "presentSensitiveEnvironmentNames": [k for k in os.environ if k.startswith(("ATP_", "BSC_", "DEPLOYER_"))],
        },
        "assumptions": [
            "Math.mulDiv returns the exact floor of a 512-bit mathematical product divided by BPS; its assembly is not proved here.",
            "Production route selection supplies the snapshotted rate; this lane checks all four current rates but not authorization/signatures.",
            "Successful token transfers debit exactly the specified amount; callbacks/reverts and EVM atomicity need source-linked proofs.",
            "Aggregate initial liabilities equal principal plus recorded unpaid fees, and actual balance covers them.",
            "In aggregate custody checks held_fee is the sum of newly created COMPANY, ECOSYSTEM and DISPUTE fee claims, not only heldDisputeFee.",
            "Gross bounds are checked separately; the fee model overapproximates every sellerGross between zero and value.",
            "Production source hashes/snippet anchors document manual translation only, not a machine-checked refinement relation.",
        ],
        "results": RESULTS,
    }
    (OUT / "result.json").write_text(json.dumps(report, indent=2) + "\n")
    (OUT / "runner.py.snapshot").write_bytes(runner_bytes)
    (OUT / "source-baseline.json").write_bytes(baseline_bytes)
    if all(x["expectationMet"] for x in RESULTS):
        pointer = {"result": (OUT / "result.json").relative_to(HERE).as_posix(),
                   "resultSha256": sha(OUT / "result.json"), "status": report["status"]}
        (HERE / "canonical.json").write_text(json.dumps(pointer, indent=2) + "\n")
    print(report["status"], "checks", len(RESULTS))
    print("Evidence:", OUT.relative_to(ROOT))
    return 0 if all(x["expectationMet"] for x in RESULTS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
