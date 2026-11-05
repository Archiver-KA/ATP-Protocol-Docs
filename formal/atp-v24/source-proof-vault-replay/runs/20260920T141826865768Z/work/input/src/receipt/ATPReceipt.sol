// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import { ERC721 } from "openzeppelin-contracts/token/ERC721/ERC721.sol";
import { Base64 } from "openzeppelin-contracts/utils/Base64.sol";
import { Strings } from "openzeppelin-contracts/utils/Strings.sol";

import { IATPMetadataRegistry } from "../interfaces/IATPMetadataRegistry.sol";
import { IAtomCore } from "../interfaces/IAtomCore.sol";
import { IProtocolModule } from "../interfaces/IProtocolModule.sol";
import { ATPConstants } from "../libraries/ATPConstants.sol";
import { ATPTypes } from "../types/ATPTypes.sol";

/// @dev EIP-5192 interface for a permanently locked ERC-721 projection.
interface IERC5192 {
    event Locked(uint256 tokenId);
    event Unlocked(uint256 tokenId);

    function locked(uint256 tokenId) external view returns (bool);
}

/// @notice Optional, permissionlessly claimable finality receipt for finalized ATP atoms.
/// @dev Receipt minting is deliberately disconnected from settlement and uses `_mint`, not
///      `_safeMint`, so ERC-721 receiver callbacks cannot affect protocol finality. ERC-721
///      approvals remain standards-compatible but cannot authorize a transfer of the permanently
///      locked receipt.
contract ATPReceipt is ERC721, IERC5192, IProtocolModule {
    using Strings for uint256;

    struct ReceiptRecord {
        bytes32 atomId;
        bytes32 configId;
        address rootBuyer;
        address rootSeller;
        bytes32 objectRef;
        bytes32 assetId;
        /// @dev Original atom quantity; this is finality evidence, not a transferable entitlement.
        uint256 quantity;
        ATPTypes.DisputeOpeningMode openingMode;
        bool disputeOpened;
        address openedBy;
        IAtomCore.FinalizationRoute route;
        address finalizedBy;
        ATPTypes.TerminalOutcome outcome;
        uint16 sellerShareBps;
        bytes32 decisionHash;
        bytes32 evidenceHash;
        bytes32 resolutionId;
        uint64 caseNonce;
        uint64 finalizedAt;
        uint64 caseTraceSequence;
        bytes32 caseTraceRoot;
    }

    error ZeroAddress();
    error InvalidAtomId();
    error ReceiptAlreadyClaimed(bytes32 atomId);
    error AtomNotFinalized(bytes32 atomId);
    error InvalidReceiptData(bytes32 atomId);
    error InvalidModule(address module);
    error ReceiptIsSoulbound(uint256 tokenId);

    event ReceiptClaimed(
        bytes32 indexed atomId,
        uint256 indexed tokenId,
        address indexed rootBuyer,
        address claimer,
        IAtomCore.FinalizationRoute route,
        ATPTypes.TerminalOutcome outcome,
        bytes32 decisionHash,
        bytes32 caseTraceRoot
    );

    IAtomCore public immutable atomCore;
    IATPMetadataRegistry public immutable metadataRegistry;
    bool public constant SOULBOUND = true;

    mapping(bytes32 atomId => bool claimed) public isClaimed;
    mapping(uint256 tokenId => ReceiptRecord record) private _receiptOf;

    constructor(address atomCore_, address metadataRegistry_)
        ERC721("ATP Finality Receipt", "ATPFR")
    {
        if (atomCore_ == address(0)) revert ZeroAddress();
        if (atomCore_.code.length == 0) revert InvalidModule(atomCore_);
        atomCore = IAtomCore(atomCore_);
        if (metadataRegistry_ != address(0)) {
            if (metadataRegistry_.code.length == 0) revert InvalidModule(metadataRegistry_);
            try IATPMetadataRegistry(metadataRegistry_).atomCore() returns (IAtomCore linkedCore) {
                if (address(linkedCore) != atomCore_) revert InvalidModule(metadataRegistry_);
            } catch {
                revert InvalidModule(metadataRegistry_);
            }
        }
        metadataRegistry = IATPMetadataRegistry(metadataRegistry_);
    }

    function protocolVersion() external pure returns (string memory) {
        return ATPConstants.PROTOCOL_VERSION;
    }

    /// @notice Project a finalized atom into a finality receipt owned by its immutable root buyer.
    /// @dev Any account may pay gas for the claim. No receiver callback is invoked.
    function claim(bytes32 atomId) external returns (uint256 tokenId) {
        if (atomId == bytes32(0)) revert InvalidAtomId();
        if (isClaimed[atomId]) revert ReceiptAlreadyClaimed(atomId);

        IAtomCore.ReceiptData memory data = atomCore.receiptData(atomId);
        if (!data.finalized) revert AtomNotFinalized(atomId);
        _validateProjection(atomId, data);

        tokenId = tokenIdFor(atomId);
        isClaimed[atomId] = true;
        _receiptOf[tokenId] = ReceiptRecord({
            atomId: atomId,
            configId: data.configId,
            rootBuyer: data.rootBuyer,
            rootSeller: data.rootSeller,
            objectRef: data.objectRef,
            assetId: data.assetId,
            quantity: data.quantity,
            openingMode: data.openingMode,
            disputeOpened: data.disputeOpened,
            openedBy: data.openedBy,
            route: data.route,
            finalizedBy: data.finalizedBy,
            outcome: data.outcome,
            sellerShareBps: data.sellerShareBps,
            decisionHash: data.decisionHash,
            evidenceHash: data.evidenceHash,
            resolutionId: data.resolutionId,
            caseNonce: data.caseNonce,
            finalizedAt: data.finalizedAt,
            caseTraceSequence: data.caseTraceSequence,
            caseTraceRoot: data.caseTraceRoot
        });

        // Intentionally non-safe: contract roots that do not implement IERC721Receiver still own
        // the optional receipt without receiving a callback that could revert this projection.
        _mint(data.rootBuyer, tokenId);

        emit Locked(tokenId);
        emit ReceiptClaimed(
            atomId,
            tokenId,
            data.rootBuyer,
            msg.sender,
            data.route,
            data.outcome,
            data.decisionHash,
            data.caseTraceRoot
        );
    }

    function _validateProjection(bytes32 atomId, IAtomCore.ReceiptData memory data) private pure {
        if (
            data.atomId != atomId || data.configId == bytes32(0) || data.rootBuyer == address(0)
                || data.rootSeller == address(0) || data.rootBuyer == data.rootSeller
                || data.route == IAtomCore.FinalizationRoute.NONE || data.finalizedBy == address(0)
                || data.outcome == ATPTypes.TerminalOutcome.NONE || data.decisionHash == bytes32(0)
                || data.resolutionId == bytes32(0) || data.finalizedAt == 0
        ) revert InvalidReceiptData(atomId);

        bool disputeRoute = data.route == IAtomCore.FinalizationRoute.DISPUTE_BUYER_SELLER
            || data.route == IAtomCore.FinalizationRoute.DISPUTE_SINERA_BUYER
            || data.route == IAtomCore.FinalizationRoute.DISPUTE_SINERA_SELLER
            || data.route == IAtomCore.FinalizationRoute.DISPUTE_ARBITRATION_AWARD;
        if (data.disputeOpened) {
            if (
                !disputeRoute || data.openedBy == address(0) || data.caseNonce == 0
                    || data.evidenceHash == bytes32(0) || data.caseTraceSequence == 0
                    || data.caseTraceRoot == bytes32(0)
            ) revert InvalidReceiptData(atomId);
        } else if (
            disputeRoute || data.openedBy != address(0) || data.caseNonce != 0
                || data.evidenceHash != bytes32(0) || data.caseTraceSequence != 0
                || data.caseTraceRoot != bytes32(0)
        ) {
            revert InvalidReceiptData(atomId);
        }
    }

    function tokenIdFor(bytes32 atomId) public pure returns (uint256) {
        return uint256(atomId);
    }

    function receiptOf(uint256 tokenId) external view returns (ReceiptRecord memory) {
        return _receiptOf[tokenId];
    }

    /// @notice Cross-chain/deployment identity; tokenId alone is local to this receipt contract.
    function atomKey(bytes32 atomId) public view returns (bytes32) {
        return keccak256(abi.encode(block.chainid, address(atomCore), atomId));
    }

    /// @notice Onchain finality facts and a separately labelled publication reference.
    /// @dev The publication URI, RWA binding and lineage are read from metadataAt using the
    ///      included registry/key/publisher/revision. No untrusted URI is interpolated into JSON,
    ///      fetched, or treated as ATP-verified content. Metadata failures cannot affect claim.
    ///      For route 9, finalizedBy is the award relayer, not a committee signer. The immutable
    ///      decision/evidence/trace commitments link the receipt to the configured ACM's award.
    function tokenURI(uint256 tokenId) public view override returns (string memory) {
        _requireOwned(tokenId);
        ReceiptRecord storage record = _receiptOf[tokenId];
        bytes memory facts = abi.encodePacked(
            '{"chainId":"',
            block.chainid.toString(),
            '","core":"',
            Strings.toHexString(address(atomCore)),
            '","atomId":"',
            _hex(record.atomId),
            '","atomKey":"',
            _hex(atomKey(record.atomId)),
            '","configId":"',
            _hex(record.configId),
            '","objectRef":"',
            _hex(record.objectRef),
            '","assetId":"',
            _hex(record.assetId),
            '","quantity":"',
            record.quantity.toString(),
            '"'
        );
        facts = abi.encodePacked(
            facts,
            ',"rootBuyer":"',
            Strings.toHexString(record.rootBuyer),
            '","rootSeller":"',
            Strings.toHexString(record.rootSeller),
            '","route":',
            uint256(record.route).toString(),
            ',"outcome":',
            uint256(record.outcome).toString(),
            ',"sellerShareBps":',
            uint256(record.sellerShareBps).toString(),
            ',"decisionHash":"',
            _hex(record.decisionHash),
            '"'
        );
        facts = abi.encodePacked(
            facts,
            ',"evidenceHash":"',
            _hex(record.evidenceHash),
            '","resolutionId":"',
            _hex(record.resolutionId),
            '","finalizedBy":"',
            Strings.toHexString(record.finalizedBy),
            '","finalizedAt":"',
            uint256(record.finalizedAt).toString(),
            '","caseNonce":"',
            uint256(record.caseNonce).toString(),
            '","caseTraceSequence":"',
            uint256(record.caseTraceSequence).toString(),
            '","caseTraceRoot":"',
            _hex(record.caseTraceRoot),
            '"}'
        );
        return string.concat(
            "data:application/json;base64,",
            Base64.encode(
                abi.encodePacked(
                    '{"name":"ATP Finality Receipt","description":"Non-transferable finality evidence; quantity is not an RWA entitlement.","coreVerified":',
                    facts,
                    ',"publisherAssertions":',
                    _publicationReference(record),
                    "}"
                )
            )
        );
    }

    function _publicationReference(ReceiptRecord storage record)
        private
        view
        returns (bytes memory)
    {
        if (address(metadataRegistry) != address(0)) {
            try metadataRegistry.latestMetadata{ gas: 250_000 }(
                record.atomId, record.rootBuyer
            ) returns (
                IATPMetadataRegistry.MetadataRecord memory metadata
            ) {
                if (
                    metadata.revision != 0 && metadata.publisher == record.rootBuyer
                        && metadata.atomKey == atomKey(record.atomId)
                ) {
                    return abi.encodePacked(
                        '{"registry":"',
                        Strings.toHexString(address(metadataRegistry)),
                        '","publisher":"',
                        Strings.toHexString(metadata.publisher),
                        '","revision":"',
                        uint256(metadata.revision).toString(),
                        '","schemaVersion":',
                        uint256(metadata.schemaVersion).toString(),
                        ',"metadataDigest":"',
                        _hex(metadata.contentDigest),
                        '"}'
                    );
                }
            } catch { }
        }
        return bytes("null");
    }

    function _hex(bytes32 value) private pure returns (string memory) {
        return uint256(value).toHexString(32);
    }

    function locked(uint256 tokenId) external view returns (bool) {
        ownerOf(tokenId);
        return true;
    }

    function supportsInterface(bytes4 interfaceId) public view override(ERC721) returns (bool) {
        return interfaceId == type(IERC5192).interfaceId || super.supportsInterface(interfaceId);
    }

    /// @dev Minting is the only permitted ownership update; transfers and burns are forbidden.
    function _update(address to, uint256 tokenId, address auth)
        internal
        override
        returns (address)
    {
        if (_ownerOf(tokenId) != address(0)) revert ReceiptIsSoulbound(tokenId);
        return super._update(to, tokenId, auth);
    }
}
