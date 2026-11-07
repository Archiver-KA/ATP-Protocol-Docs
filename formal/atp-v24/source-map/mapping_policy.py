"""Reviewed navigation policy, not a statement that requirements are proved.

Names are allow-listed to make a new public mutator an explicit mapping change.
Precise ABI signatures, selectors and implementation spans come from compiler data.
"""

SPEC = "docs/ATP_PROTOCOL_SPECIFICATION.md"
STAGE = "docs/ATP_PROTOCOL_STAGE_MACHINE.md"
MODULES = {
    "AtomCore": ("src/core/AtomCore.sol", ["6.", "7.", "8.", "9.", "14.", "20."], ["F24-1", "F24-3", "F24-4", "F24-5"], "acceptOriginal acceptOriginalWithSession acceptRevision acceptRevisionWithSession cancelPending confirmCompletion confirmCompletionWithSession createAndEscrow createAndEscrowWithSession executeTimeout finalizeDisputeByAward finalizeDisputeByConsensus openDispute pauseCreation proposeRevision proposeRevisionWithSession unpauseCreation"),
    "IntentValidator": ("src/core/IntentValidator.sol", ["5.", "6.", "9.4", "13.", "20."], ["F24-3", "F24-5", "F24-6"], ""),
    "ProtocolConfigRegistry": ("src/config/ProtocolConfigRegistry.sol", ["12.1", "12.2", "20."], ["F24-5", "F24-8"], "activateConfig bindAtomCore grantRole registerConfig renounceRole retireConfig revokeRole"),
    "ArbitrationCaseManager": ("src/resolution/ArbitrationCaseManager.sol", ["8.", "9.", "14.", "20."], ["F24-1", "F24-3", "F24-4", "F24-6", "F24-7"], "advanceCase attestFiling consumeAwardDecision consumeConsensusDecision openCase submitFilingNotice"),
    "ArbitrationAwardAuthority": ("src/resolution/ArbitrationAwardAuthority.sol", ["2.", "9.5"], ["F24-3"], ""),
    "EscrowVault": ("src/settlement/EscrowVault.sol", ["10.2", "10.4", "19.", "20."], ["F24-2", "F24-4", "F24-5"], "claimFee deposit emergencyWithdrawExcess grantRole renounceRole revokeRole settle"),
    "SettlementEngine": ("src/settlement/SettlementEngine.sol", ["10.", "19.", "20."], ["F24-2", "F24-4"], "grantRole renounceRole revokeRole settle"),
    "SettlementFeePolicy": ("src/settlement/SettlementFeePolicy.sol", ["10.2", "12.2", "19."], ["F24-2", "F24-5"], "disableStablecoin enableStablecoin grantRole renounceRole revokeRole"),
    "AssetRegistry": ("src/asset/AssetRegistry.sol", ["10.3", "10.4", "20."], ["F24-4", "F24-5"], "createAsset createAssetFor grantRole increaseInventory increaseInventoryFor renounceRole reserve revokeRole settle"),
    "DelegationManager": ("src/delegation/DelegationManager.sol", ["5.3", "11."], ["F24-5"], "createSession grantRole renounceRole revokeAll revokeRole revokeSession validateAndConsume"),
    "SessionExecutor": ("src/delegation/SessionExecutor.sol", ["11."], ["F24-5"], "executeCreate initialize sweepToRoot"),
    "SessionExecutorFactory": ("src/delegation/SessionExecutorFactory.sol", ["11."], ["F24-5", "F24-8"], "createExecutor"),
    "ATPReceipt": ("src/receipt/ATPReceipt.sol", ["13.", "21."], ["F24-6"], "approve claim safeTransferFrom safeTransferFrom setApprovalForAll transferFrom"),
    "ATPMetadataRegistry": ("src/metadata/ATPMetadataRegistry.sol", ["1.", "21."], ["F24-6"], "publish"),
    "TimeExecutor": ("src/automation/TimeExecutor.sol", ["12.3", "14."], ["F24-1", "F24-5", "F24-7"], "execute executeBatch"),
    "SIN": ("src/token/SIN.sol", ["1.", "10.2", "17."], ["F24-2", "F24-8"], "approve permit transfer transferFrom"),
}

# Function-level navigation is more precise than the enclosing module's topics.
FUNCTION_SECTIONS = {
    "acceptOriginal": ["7.1"], "acceptOriginalWithSession": ["7.1", "11."],
    "acceptRevision": ["7.1"], "acceptRevisionWithSession": ["7.1", "11."],
    "proposeRevision": ["7.1"], "proposeRevisionWithSession": ["7.1", "11."],
    "cancelPending": ["7.1", "10.2"], "confirmCompletion": ["7.2", "10."],
    "confirmCompletionWithSession": ["7.2", "10.", "11."],
    "createAndEscrow": ["6.", "20."], "createAndEscrowWithSession": ["6.", "11.", "20."],
    "openDispute": ["7.2", "8."], "finalizeDisputeByAward": ["9.5", "10.4", "14."],
    "finalizeDisputeByConsensus": ["9.1", "9.2", "10.4", "14."],
    "executeTimeout": ["7.", "8.", "12.3"], "pauseCreation": ["12.2"], "unpauseCreation": ["12.2"],
    "openCase": ["8.", "9.3", "20."], "advanceCase": ["8.", "9.3"],
    "submitFilingNotice": ["8.", "9.3"], "attestFiling": ["8.", "9.3"],
    "consumeAwardDecision": ["9.3", "9.5", "10.4"], "consumeConsensusDecision": ["9.1", "9.2", "9.3", "10.4"],
    "claimFee": ["10.2", "19.2"], "deposit": ["6.", "10.2"], "emergencyWithdrawExcess": ["10.2", "12."],
    "activateConfig": ["12.1"], "registerConfig": ["12.1"], "bindAtomCore": ["12.1"], "retireConfig": ["12.1", "19.2"],
    "enableStablecoin": ["12.2"], "disableStablecoin": ["12.2"],
    "createAsset": ["10.3"], "createAssetFor": ["10.3"], "increaseInventory": ["10.3"], "increaseInventoryFor": ["10.3"], "reserve": ["10.3", "20."],
    "createSession": ["11."], "revokeSession": ["11."], "revokeAll": ["11."], "validateAndConsume": ["11."],
    "initialize": ["11."], "executeCreate": ["11."], "sweepToRoot": ["11."], "createExecutor": ["11."],
    "claim": ["13.", "21."], "publish": ["21."], "execute": ["12.3"], "executeBatch": ["12.3"],
}

# These were substantive old claims, not merely old names. Do not transfer them.
REPLACED_HISTORICAL_CLAIMS = {
    "CAEM-PAY-05": "Reformulate zero fees only for applicable non-dispute exits; disputed full refunds charge the approved route fee.",
    "CAEM-PAY-06": "Reformulate dispute fees over gross escrow with Seller floor and Buyer remainder; retain ordinary Seller-gross rule separately.",
    "CAEM-PAY-07": "Extend ordinary SIN/stablecoin rates with signed 500/1500 BPS dispute rates and held fee claims.",
}

FORMAL_STATUS = {
    "implementationRefinement": "NOT_PROVED_BY_THIS_MAP",
    "sourceSymbolicExecution": "NO_CURRENT_PROOF_IMPORTED",
    "bytecodeProof": "NOT_PERFORMED",
    "testEvidence": "Existing v2.4 manifest is hash-bound context, not a per-entrypoint formal proof.",
}
