"""Export reviewed domain predicates plus read-only source/evidence bindings."""
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EVIDENCE = ROOT / "deployments/bsc-testnet-20261008"


def ref(path, line):
    return {"file": path, "line": line}


def rule(identifier, predicate, path, line, level="runtime"):
    return {"id": identifier, "level": level, "predicate": predicate, "source": ref(path, line)}


verification_path = EVIDENCE / "active-deployment-verification-v3.json"
verification = json.loads(verification_path.read_bytes())
public_inputs = json.loads((EVIDENCE / "public-inputs.json").read_bytes())["inputs"]
manifest = json.loads((EVIDENCE / "deployment-manifest.json").read_bytes())
checked = []
for name, binding in verification["sourceBindings"].items():
    current = (ROOT / name).read_bytes()
    actual = hashlib.sha256(current).hexdigest()
    checked.append({"file": name, "currentSHA256": actual,
                    "v3SourceSHA256": binding["sourceSHA256"],
                    "matches": actual == binding["sourceSHA256"]})
rules = [
    rule("intent_nonzero", "profileId,rootBuyer,rootSeller,payer,settlementToken,objectRef != 0; grossValue > 0; rootBuyer != rootSeller", "src/core/IntentValidator.sol", 223),
    rule("payer_is_immediate_caller", "intent.payer == actor; Core supplies msg.sender as actor", "src/core/IntentValidator.sol", 229),
    rule("refund_to_buyer_root", "refundBeneficiary == rootBuyer", "src/core/IntentValidator.sol", 230),
    rule("intent_expiry", "creationTimestamp < intentDeadline", "src/core/IntentValidator.sol", 231),
    rule("buyer_consent_direct", "(actor == rootBuyer and buyerSignature.length == 0) or validSignature(rootBuyer,intentDigest,buyerSignature)", "src/core/IntentValidator.sol", 102),
    rule("seller_consent", "acceptanceMode != NONE or validSignature(rootSeller,intentDigest,sellerSignature)", "src/core/IntentValidator.sol", 383),
    rule("time_zero_cases", "challengeWindow > 0 and (acceptanceMode != SELLER or (acceptanceWindow > 0 and reacceptanceWindow > 0)); executionDuration >= 0", "src/core/IntentValidator.sol", 255),
    rule("lifecycle_horizon", "tCreate+a+r+e+c+negotiationWindow+(openingMode==EITHER_ROOT ? 1209600 : 0) <= 18446744073709551615", "src/core/IntentValidator.sol", 315),
    rule("disabled_resolution", "openingMode==DISABLED => authorityProfileHash==0 and arbitrationAgreementHash==0 and negotiationWindow==0", "src/core/IntentValidator.sol", 279),
    rule("enabled_resolution", "openingMode==EITHER_ROOT => authorityProfileHash!=0 and arbitrationAgreementHash!=0 and negotiationWindow>0 and profileMatchesConfigAndACM", "src/core/IntentValidator.sol", 288),
    rule("quantity_zero", "quantity==0 => assetId==0 and releaseDisposition==NONE", "src/core/IntentValidator.sol", 262),
    rule("quantity_positive", "quantity>0 => assetId!=0 and releaseDisposition in [ENTITLE_BUYER,CONSUME_BUYER,UNLOCK_SELLER,BURN]", "src/core/IntentValidator.sol", 267),
    rule("offchain_quantity_mapping", "If business object has no explicit ATP registered inventory binding, compile runtime quantity=0,assetId=0,releaseDisposition=NONE; preserve businessQuantity separately", "src/core/AtomCore.sol", 928, "CAEM_mapping"),
    rule("inventory_units", "minimumQuantity>0 and quantityStep>0 and minimumQuantity>=quantityStep; initial/increase/reserve quantity>=minimumQuantity and quantity%quantityStep==0", "src/asset/AssetRegistry.sol", 299),
    rule("asset_object_correspondence", "Ensure intended business object and chosen assetId correspond; Core does not recompute assetId from intent.objectRef", "src/core/AtomCore.sol", 928, "CAEM_additional_validation"),
    rule("revision_root", "state==PENDING_ACCEPTANCE and t<acceptanceDeadline and revision.challengeWindow>0 and t<proposalDeadline", "src/core/AtomCore.sol", 693),
    rule("revision_delegate", "proposalDeadline >= t + original.reacceptanceWindow; delegated bounds check revised mode/e/c", "src/core/AtomCore.sol", 285),
    rule("completion_early_allowed", "state==ACTIVE and t<challengeDeadline; no t>=executionDeadline condition", "src/core/AtomCore.sol", 349),
    rule("dispute_open_window", "openingMode==EITHER_ROOT and caller in [rootBuyer,rootSeller] and executionDeadline<=t<challengeDeadline", "src/core/AtomCore.sol", 391),
    rule("active_timeout_all_modes", "state==ACTIVE and t>=challengeDeadline => permissionless RELEASE", "src/core/AtomCore.sol", 480),
    rule("disputed_timeout_not_terminal", "state==DISPUTED => advanceCase only; returns finalized=false", "src/core/AtomCore.sol", 486),
    rule("sinera_consensus_submitter", "SINERA_BUYER/SINERA_SELLER require submitter==sineraExecutionAuthority and t<negotiationDeadline", "src/resolution/ArbitrationCaseManager.sol", 414),
    rule("approval_expiry", "t < validUntil; equality is expired", "src/resolution/ArbitrationCaseManager.sol", 423),
    rule("award_eligibility", "liveCase and t>=awardEligibleAt and t<validUntil and validERC1271AwardProof; filing/attestation/advance not prerequisites", "src/resolution/ArbitrationCaseManager.sol", 483),
    rule("session_exact_actor", "expectedRoot==terms.root and actor==terms.delegate and config/token exact; session active", "src/delegation/DelegationManager.sol", 225),
    rule("session_zero_time_bounds", "action a/r==0 skips respective min/max; e/c always checked; session min a/r/c >0", "src/delegation/DelegationManager.sol", 280),
    rule("session_spend", "BUY_CREATE_AND_ESCROW spend=gross; other actions spend=0; refunds do not replenish counters", "src/delegation/DelegationManager.sol", 314),
    rule("controller_separation", "Threshold distinct member addresses does not establish independent controllers", "src/resolution/ArbitrationAwardAuthority.sol", 93, "CAEM_evidence_property"),
]
admin = public_inputs["ATP_ADMIN"]
helpers = [public_inputs[k] for k in ["ATP_SINERA_APPROVAL_AUTHORITY", "ATP_SINERA_EXECUTION_AUTHORITY", "ATP_CASE_AUTHORITY"]]
data = {
    "schemaVersion": 1,
    "protocolVersion": "2.4.0",
    "reviewDate": "2026-10-08",
    "scope": "Current source predicates and recorded BSC deployment v3 evidence; no new RPC or transactions",
    "enums": {
        "AtomState": {"PENDING_ACCEPTANCE": 0, "PENDING_REACCEPTANCE": 1, "ACTIVE": 2, "DISPUTED": 3, "FINALIZED": 4},
        "AcceptanceMode": {"NONE": 0, "SELLER": 1},
        "CompletionMode": {"ROOT_ONLY": 0, "ROOT_OR_DELEGATE": 1, "TIMEOUT_ONLY": 2},
        "DisputeOpeningMode": {"UNSET_INVALID": 0, "DISABLED": 1, "EITHER_ROOT": 2},
        "AssetDisposition": {"NONE": 0, "ENTITLE_BUYER": 1, "CONSUME_BUYER": 2, "UNLOCK_SELLER": 3, "BURN": 4},
    },
    "timePolicy": {
        "durationUnit": "seconds", "storageType": "uint64", "uint64Max": "18446744073709551615",
        "filingWindowSeconds": 1209600,
        "anchors": {"acceptanceDeadline": "creationTimestamp+a if SELLER", "reacceptanceDeadline": "min(proposalTimestamp+r,proposalDeadline)",
                    "executionDeadline": "activationTimestamp+currentExecutionDuration", "challengeDeadline": "executionDeadline+currentChallengeWindow",
                    "negotiationDeadline": "disputeOpenedAt+negotiationWindow", "awardEligibleAt": "negotiationDeadline+1209600"},
        "activationEvents": ["create NONE", "acceptOriginal", "acceptRevision"],
        "revisionMutableFields": ["completionMode", "executionDuration", "challengeWindow"],
        "proposalDeadlineIsNotStoredAsTimePolicy": True,
        "revisionCountMaximum": 1,
        "acceptBound": "strictly before deadline", "timeoutBound": "at or after deadline", "disputeBound": "[executionDeadline,challengeDeadline)",
        "automaticClockTransitions": False, "disputedCaseHasAutomaticFinalization": False,
        "filingWindowIsHardSubmissionCutoff": False,
    },
    "consensus": {
        "BUYER_SELLER": {"signers": ["rootBuyer", "rootSeller"], "submitter": "any nonzero", "beforeNegotiationDeadline": False},
        "SINERA_BUYER": {"signers": ["sineraApprovalAuthority", "rootBuyer"], "submitter": "sineraExecutionAuthority", "beforeNegotiationDeadline": True},
        "SINERA_SELLER": {"signers": ["sineraApprovalAuthority", "rootSeller"], "submitter": "sineraExecutionAuthority", "beforeNegotiationDeadline": True},
    },
    "assets": {"runtimeAssetKindEnumExists": False, "runtimeQuantityIsRegisteredInventoryQuantity": True,
               "runtimeSupportsZeroGross": False, "runtimeSupportsNativeTokenEscrow": False,
               "runtimeCustodiesNFTOrRWAToken": False, "coreEnforcesObjectRefAssetIdCorrespondence": False,
               "assetSplitAndMoneySplitAreIndependent": True, "metadataBindingIsOwnershipProof": False},
    "rules": rules,
    "deployment": {"chainId": manifest["chainId"], "configId": manifest["configId"], "modules": manifest["modules"],
                   "verifiedBlock": int(verification["block"]["number"], 16), "verifiedBlockHash": verification["block"]["hash"],
                   "creationPausedExpected": verification["creationPauseExpected"],
                   "checkCount": len(verification["checks"]), "failedCheckCount": verification["failedChecks"],
                   "runtimeMatchCount": len([x for x in verification["runtimeChecks"] if x["completeRuntimeMatches"]]),
                   "authorityWallets": helpers, "awardMembers": [public_inputs["ATP_AWARD_MEMBER_"+str(i)] for i in range(1,4)],
                   "sharedController": admin, "controllerIndependenceEstablished": False,
                   "knownControllerGroups": [{"controllerAddress": admin, "controls": helpers,
                                              "alsoSellerTestRootAndAdmin": True,
                                              "basis": [ref("deployments/bsc-testnet-20261008/deployment-preflight.json",42),
                                                        ref("deployments/bsc-testnet-20261008/deploy_active.py",50),
                                                        ref("deployments/bsc-testnet-v24/support/BscTestnetAuthorityWallet.sol",22)]}],
                   "evidenceSHA256": hashlib.sha256(verification_path.read_bytes()).hexdigest()},
    "sourceVerification": {"checked": len(checked), "allMatchV3SourceBindings": all(x["matches"] for x in checked), "files": checked},
    "validateDirectEthCallLimitations": ["Not Core pause/activeConfigId/replay validation", "Not ERC20 allowance/balance/exact transfer validation",
                                        "Not AssetRegistry reserve validation", "Not activation or settlement execution", "Not controller independence proof"],
}
(HERE / "runtime-authority-timepolicy.json").write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print(json.dumps({"rules": len(rules), "sourceFiles": len(checked), "sourceBindingsMatch": data["sourceVerification"]["allMatchV3SourceBindings"],
                  "mismatches": [x["file"] for x in checked if not x["matches"]]}, indent=2))
