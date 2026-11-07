"""One bounded S2 funding batch. Explicit --execute required; never imports keys at import.

Run with .audit-tools/slither-venv/Scripts/python.exe. Existing transaction hashes
are reconciled before any new send. A missing receipt is NEVER permission to resend.
Completed actions are never replenished, even if the recipient later spends funds.
"""
import argparse
import hashlib
import json
import msvcrt
import re
from datetime import datetime, timezone

from live_common import Context, HERE, save

RPC = "https://bsc-testnet-dataseed.bnbchain.org"
OWNER = "0x282Be18838D7079C215F49749a9606d77e00888b"
SIN = "0x0cfc12f72acf42433949159700e08e20b8937712"
BUYER = "0x649cc292ccAc8Bb53d8323eEc5649fA6F3AA88F0"
SELLER = "0x7C8b0e505B41843c95b1614B03f8c806162B9c02"
EVIDENCE = HERE / "privy-s2-funding.json"
PLAN = {
    "S2 Privy buyer SIN": {"recipient": BUYER, "asset": SIN, "targetRaw": "20000000000000000"},
    "S2 Privy buyer BNB": {"recipient": BUYER, "asset": "BNB", "targetRaw": "1000000000000000"},
    "S2 Privy seller BNB": {"recipient": SELLER, "asset": "BNB", "targetRaw": "1000000000000000"},
}


class FundingRefused(Exception):
    """Only fixed, public messages may reach the exported failure field."""


def require(condition, message):
    if not condition:
        raise FundingRefused(message)


def stamp():
    return datetime.now(timezone.utc).isoformat()


def pin_context(ctx):
    require(int(ctx.rpc("eth_chainId", []), 16) == 97, "Chain must be BSC Testnet 97")
    require(ctx.accounts["seller"].address.lower() == OWNER.lower(), "Funding owner mismatch")
    require(ctx.inputs["ATP_ADMIN"].lower() == OWNER.lower(), "Manifest admin mismatch")
    require(ctx.modules.get("SIN", "").lower() == SIN, "SIN deployment mismatch")
    require(ctx.call(SIN, "decimals()", return_types=["uint8"])[0] == 18, "SIN decimals mismatch")
    for address in (OWNER, BUYER, SELLER):
        require(ctx.rpc("eth_getCode", [address, ctx.read_block()["number"]]) == "0x", "Funding accounts must remain EOAs")


def row_matches_plan(ctx, row):
    require(isinstance(row, dict) and row.get("label") in PLAN, "Unrecognized funding transaction")
    plan = PLAN[row["label"]]
    require(row.get("role") == "seller" and row.get("from", "").lower() == OWNER.lower(), "Transaction owner mismatch")
    require(isinstance(row.get("hash"), str) and re.fullmatch(r"0x[0-9a-fA-F]{64}", row["hash"]), "Invalid recorded transaction hash")
    require(type(row.get("nonce")) is int and row["nonce"] >= 0, "Invalid recorded nonce")
    if plan["asset"] == "BNB":
        amount = int(row["valueWei"])
        require(row.get("to", "").lower() == plan["recipient"].lower() and row.get("input") == "0x", "Native transfer mismatch")
    else:
        data = row.get("input", "")
        require(re.fullmatch(r"0xa9059cbb[0-9a-fA-F]{128}", data) is not None, "Invalid SIN transfer calldata")
        amount = int(data[-64:], 16)
        require(row.get("to", "").lower() == SIN and int(row["valueWei"]) == 0, "SIN transfer target/value mismatch")
        require(data.lower() == ctx.data("transfer(address,uint256)", ["address", "uint256"], [plan["recipient"], amount]).lower(), "SIN recipient mismatch")
    require(0 < amount <= int(plan["targetRaw"]), "Transfer exceeds batch cap")


def reconcile(ctx):
    """No broadcast or replacement: unresolved, reverted, or changed receipts stop."""
    labels, nonces = set(), set()
    for row in ctx.record["transactions"]:
        row_matches_plan(ctx, row)
        require(row["label"] not in labels and row["nonce"] not in nonces, "Duplicate funding action or nonce")
        labels.add(row["label"])
        nonces.add(row["nonce"])
        receipt = ctx.rpc("eth_getTransactionReceipt", [row["hash"]])
        require(receipt is not None, "Recorded transaction has no receipt; reconcile manually before retrying")
        tx = ctx.rpc("eth_getTransactionByHash", [row["hash"]])
        require(tx is not None and tx.get("blockHash") == receipt.get("blockHash"), "Transaction/receipt block mismatch")
        require(receipt.get("transactionHash", "").lower() == row["hash"].lower() and tx.get("hash", "").lower() == row["hash"].lower(), "Transaction hash mismatch")
        require(int(receipt["status"], 16) == 1, "Recorded transaction reverted; manual review required")
        require(tx["from"].lower() == OWNER.lower() and (tx.get("to") or "").lower() == row["to"].lower(), "Mined transfer account mismatch")
        require(int(tx["nonce"], 16) == row["nonce"] and int(tx["value"], 16) == int(row["valueWei"]) and tx["input"].lower() == row["input"].lower(), "Mined transfer body mismatch")
        block = ctx.rpc("eth_getBlockByNumber", [receipt["blockNumber"], False])
        require(block["hash"] == receipt["blockHash"], "Receipt is not canonical")
        old = row.get("receipt")
        require(not old or old["blockHash"] == receipt["blockHash"], "Previously recorded receipt changed; manual review required")
        row["receipt"], row["status"] = receipt, "MINED_SUCCESS"
        ctx._min_block = max(ctx._min_block, int(receipt["blockNumber"], 16))
        ctx.record["fundingActions"][row["label"]] = {"state": "MINED_SUCCESS", "hash": row["hash"]}
        save(ctx.evidence, ctx.record)
    for label, action in ctx.record["fundingActions"].items():
        require(label in PLAN and isinstance(action, dict), "Unrecognized action evidence")
        require(action.get("state") in ("ALREADY_SUFFICIENT", "MINED_SUCCESS"), "Unresolved action evidence")
        require(action["state"] != "MINED_SUCCESS" or label in labels, "Missing receipt for completed action")
        if action["state"] == "ALREADY_SUFFICIENT":
            require(label not in labels and int(action["balanceRaw"]) >= int(PLAN[label]["targetRaw"]), "Invalid sufficient-balance evidence")


def balance(ctx, plan):
    block = ctx.read_block()
    if plan["asset"] == "BNB":
        amount = int(ctx.rpc("eth_getBalance", [plan["recipient"], block["number"]]), 16)
    else:
        data = ctx.data("balanceOf(address)", ["address"], [plan["recipient"]])
        amount = int(ctx.rpc("eth_call", [{"to": SIN, "data": data}, block["number"]]), 16)
    return amount, {"number": block["number"], "hash": block["hash"]}


def no_pending(ctx):
    latest = int(ctx.rpc("eth_getTransactionCount", [OWNER, "latest"]), 16)
    pending = int(ctx.rpc("eth_getTransactionCount", [OWNER, "pending"]), 16)
    require(latest == pending, "Source has a pending transaction; reconcile before funding")


def fund(ctx):
    pin_context(ctx)
    reconcile(ctx)
    no_pending(ctx)
    for label, plan in PLAN.items():
        # This is one bounded allocation, not a recurring balance replenisher.
        if label in ctx.record["fundingActions"]:
            continue
        amount, block = balance(ctx, plan)
        required = int(plan["targetRaw"])
        ctx.record.setdefault("observations", []).append({"label": label, "balanceRaw": str(amount), "block": block, "atUTC": stamp()})
        save(ctx.evidence, ctx.record)
        if amount >= required:
            ctx.record["fundingActions"][label] = {"state": "ALREADY_SUFFICIENT", "balanceRaw": str(amount), "block": block}
            save(ctx.evidence, ctx.record)
            continue
        no_pending(ctx)
        shortfall = required - amount
        if plan["asset"] == "BNB":
            ctx.send_data(label, "seller", plan["recipient"], "0x", value=shortfall)
        else:
            available = ctx.call(SIN, "balanceOf(address)", ["address"], [OWNER], ["uint256"])[0]
            require(available >= shortfall, "Source SIN balance insufficient")
            ctx.send(label, "seller", SIN, "transfer(address,uint256)", ["address", "uint256"], [plan["recipient"], shortfall])
        reconcile(ctx)
    require(set(ctx.record["fundingActions"]) == set(PLAN), "Funding batch incomplete")
    ctx.record["postBalances"] = {label: {"balanceRaw": str(value), "block": block} for label, plan in PLAN.items() for value, block in [balance(ctx, plan)]}
    ctx.finalize()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true", help="Sign/send only this fixed, bounded BSC Testnet funding batch")
    args = parser.parse_args()
    if not args.execute:
        print(json.dumps({"status": "NOT_EXECUTED", "chainId": 97, "owner": OWNER, "plan": PLAN, "evidence": str(EVIDENCE)}, indent=2))
        return 0
    # OS lock releases on process exit. Keep the lock file; never delete it to bypass a live process.
    with (HERE / "privy-s2-funding.lock").open("a+b") as lock:
        lock.seek(0, 2)
        if lock.tell() == 0:
            lock.write(b"0")
            lock.flush()
        lock.seek(0)
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            print(json.dumps({"status": "STOPPED", "reason": "Another funding runner holds the lock"}))
            return 1
        ctx = None
        try:
            prior = json.loads(EVIDENCE.read_text(encoding="utf-8")) if EVIDENCE.exists() else None
            revision = hashlib.sha256(__import__("pathlib").Path(__file__).read_bytes()).hexdigest()
            if prior is not None:
                require(prior.get("schemaVersion") == 1 and prior.get("fundingPlan") == PLAN and prior.get("chainId") == 97, "Existing evidence identity mismatch")
                require(prior.get("runnerSHA256") == revision, "Runner changed since this batch started; manual review required")
                require(isinstance(prior.get("transactions"), list) and isinstance(prior.get("fundingActions"), dict), "Invalid existing evidence")
            # Context refuses existing paths. Each invocation gets a public preflight
            # file before switching to the durable batch journal, without overwriting it.
            invocation = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
            ctx = Context("privy-s2-funding-context-" + invocation + ".json", rpc_url=RPC)
            if prior is not None:
                require(prior.get("accounts") == ctx.record["accounts"] and prior.get("manifestSHA256") == ctx.record["manifestSHA256"], "Funding source or manifest changed")
                old_checks = prior.pop("checks", [])
                prior.setdefault("priorRuns", []).append({"status": prior.get("status"), "failure": prior.pop("failure", None), "checks": old_checks})
                prior["checks"] = ctx.record["checks"]
                ctx.record = prior
            else:
                ctx.record.update({"schemaVersion": 1, "fundingPlan": PLAN, "runnerSHA256": revision, "fundingActions": {}})
            ctx.evidence = EVIDENCE
            ctx.record["status"], ctx.record["lastStartedAtUTC"] = "RUNNING", stamp()
            save(ctx.evidence, ctx.record)
            fund(ctx)
            print(json.dumps({"status": ctx.record["status"], "transactions": len(ctx.record["transactions"]), "evidence": str(EVIDENCE)}))
            return 0
        except Exception as error:
            reason = str(error) if isinstance(error, FundingRefused) else "Runner stopped; inspect public transaction journal and reconcile before retrying"
            if ctx is not None:
                ctx.record["status"] = "STOPPED"
                ctx.record["failure"] = {"atUTC": stamp(), "errorType": type(error).__name__, "reason": reason}
                save(ctx.evidence, ctx.record)
            print(json.dumps({"status": "STOPPED", "reason": reason}))
            return 1
        finally:
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)


if __name__ == "__main__":
    raise SystemExit(main())
