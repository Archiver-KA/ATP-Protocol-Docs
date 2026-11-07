// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import { IATPMetadataRegistry } from "../interfaces/IATPMetadataRegistry.sol";
import { IAtomCore } from "../interfaces/IAtomCore.sol";
import { IProtocolModule } from "../interfaces/IProtocolModule.sol";
import { ATPConstants } from "../libraries/ATPConstants.sol";

/// @notice Append-only metadata publication, isolated from Atom settlement and optional receipts.
/// @dev URI, content, RWA identity, and lineage are publisher assertions. Only the Atom identity,
///      finalized status, publisher-root relationship, objectRef and assetId are checked with Core.
///      No RWA/token calls, custody methods, admin privileges, or Core mutation calls exist here.
///      Award details are resolved offchain from the configured ACM and the Core decision;
///      publishing an award's metadata does not call an authority or revalidate its signatures.
contract ATPMetadataRegistry is IATPMetadataRegistry, IProtocolModule {
    uint256 public constant MAX_PARENT_ATOMS = 16;
    uint256 public constant MAX_URI_BYTES = 2048;

    IAtomCore public immutable override atomCore;

    mapping(bytes32 key => mapping(address publisher => uint64 revision))
        public
        override latestRevision;
    mapping(
        bytes32 key => mapping(address publisher => mapping(uint64 revision => MetadataRecord))
    ) private _metadata;
    mapping(bytes32 objectRef => mapping(address publisher => RWABinding)) private _rwaBindings;

    error ZeroAddress();
    error InvalidModule(address module);
    error InvalidAtomId();
    error AtomNotFinalized(bytes32 atomId);
    error InvalidCoreProjection(bytes32 atomId);
    error UnauthorizedPublisher(address publisher);
    error UnexpectedRevision(uint64 expected, uint64 actual);
    error RevisionOverflow();
    error TimestampOverflow();
    error InvalidContentDigest();
    error InvalidSchemaVersion();
    error InvalidMetadataURI(uint256 length);
    error InvalidRWABinding();
    error ImmutableRWABinding(bytes32 objectRef, address publisher);
    error TooManyParents(uint256 count);
    error InvalidParentAtomKey(bytes32 key);
    error DuplicateParentAtomKey(bytes32 key);
    error MetadataNotFound(bytes32 key, address publisher, uint64 revision);

    event RWAIdentityBound(
        bytes32 indexed objectRef,
        address indexed publisher,
        uint256 rwaChainId,
        address tokenContract,
        uint256 tokenId,
        bytes32 lotRef
    );
    event MetadataPublished(
        bytes32 indexed atomKey,
        address indexed publisher,
        uint64 indexed revision,
        bytes32 atomId,
        bytes32 objectRef,
        bytes32 contentDigest,
        bytes32 previousContentDigest,
        uint32 schemaVersion,
        string metadataURI,
        bytes32[] parentAtomKeys
    );

    constructor(address atomCore_) {
        if (atomCore_ == address(0)) revert ZeroAddress();
        if (atomCore_.code.length == 0) revert InvalidModule(atomCore_);
        atomCore = IAtomCore(atomCore_);
    }

    function protocolVersion() external pure returns (string memory) {
        return ATPConstants.PROTOCOL_VERSION;
    }

    function atomKeyFor(uint256 chainId, address core, bytes32 atomId)
        public
        pure
        override
        returns (bytes32)
    {
        return keccak256(abi.encode(chainId, core, atomId));
    }

    function atomKey(bytes32 atomId) public view override returns (bytes32) {
        return atomKeyFor(block.chainid, address(atomCore), atomId);
    }

    function publish(bytes32 atomId, uint64 expectedPreviousRevision, MetadataInput calldata input)
        external
        override
        returns (uint64 revision)
    {
        if (atomId == bytes32(0)) revert InvalidAtomId();
        IAtomCore.ReceiptData memory data = atomCore.receiptData(atomId);
        if (!data.finalized) revert AtomNotFinalized(atomId);
        if (
            data.atomId != atomId || data.configId == bytes32(0) || data.objectRef == bytes32(0)
                || data.rootBuyer == address(0) || data.rootSeller == address(0)
                || data.rootBuyer == data.rootSeller || data.decisionHash == bytes32(0)
                || data.finalizedAt == 0
        ) revert InvalidCoreProjection(atomId);
        if (msg.sender != data.rootBuyer && msg.sender != data.rootSeller) {
            revert UnauthorizedPublisher(msg.sender);
        }

        bytes32 key = atomKey(atomId);
        uint64 previous = latestRevision[key][msg.sender];
        if (expectedPreviousRevision != previous) {
            revert UnexpectedRevision(expectedPreviousRevision, previous);
        }
        if (previous == type(uint64).max) revert RevisionOverflow();
        if (block.timestamp > type(uint64).max) revert TimestampOverflow();
        _validateInput(key, input);
        _bindRWA(data.objectRef, msg.sender, input.rwaBinding);

        revision = previous + 1;
        MetadataRecord storage record = _metadata[key][msg.sender][revision];
        record.atomKey = key;
        record.atomId = atomId;
        record.configId = data.configId;
        record.objectRef = data.objectRef;
        record.assetId = data.assetId;
        record.decisionHash = data.decisionHash;
        record.finalizedAt = data.finalizedAt;
        record.publisher = msg.sender;
        record.revision = revision;
        // The explicit timestamp bound above makes this narrowing conversion exact.
        record.publishedAt = uint64(block.timestamp);
        record.schemaVersion = input.schemaVersion;
        record.contentDigest = input.contentDigest;
        record.previousContentDigest = _metadata[key][msg.sender][previous].contentDigest;
        record.metadataURI = input.metadataURI;
        record.rwaBinding = input.rwaBinding;
        record.parentAtomKeys = input.parentAtomKeys;
        latestRevision[key][msg.sender] = revision;

        emit MetadataPublished(
            key,
            msg.sender,
            revision,
            atomId,
            data.objectRef,
            input.contentDigest,
            record.previousContentDigest,
            input.schemaVersion,
            input.metadataURI,
            input.parentAtomKeys
        );
    }

    function metadataAt(bytes32 key, address publisher, uint64 revision)
        external
        view
        override
        returns (MetadataRecord memory)
    {
        if (revision == 0 || revision > latestRevision[key][publisher]) {
            revert MetadataNotFound(key, publisher, revision);
        }
        return _metadata[key][publisher][revision];
    }

    function latestMetadata(bytes32 atomId, address publisher)
        external
        view
        override
        returns (MetadataRecord memory)
    {
        bytes32 key = atomKey(atomId);
        return _metadata[key][publisher][latestRevision[key][publisher]];
    }

    function rwaBindingOf(bytes32 objectRef, address publisher)
        external
        view
        override
        returns (RWABinding memory)
    {
        return _rwaBindings[objectRef][publisher];
    }

    function _validateInput(bytes32 key, MetadataInput calldata input) private pure {
        if (input.contentDigest == bytes32(0)) revert InvalidContentDigest();
        if (input.schemaVersion == 0) revert InvalidSchemaVersion();
        uint256 uriLength = bytes(input.metadataURI).length;
        if (uriLength == 0 || uriLength > MAX_URI_BYTES) revert InvalidMetadataURI(uriLength);
        uint256 count = input.parentAtomKeys.length;
        if (count > MAX_PARENT_ATOMS) revert TooManyParents(count);
        for (uint256 i; i < count; ++i) {
            bytes32 parent = input.parentAtomKeys[i];
            if (parent == bytes32(0) || parent == key) revert InvalidParentAtomKey(parent);
            for (uint256 j; j < i; ++j) {
                if (parent == input.parentAtomKeys[j]) revert DuplicateParentAtomKey(parent);
            }
        }
    }

    function _bindRWA(bytes32 objectRef, address publisher, RWABinding calldata binding) private {
        if (binding.tokenContract == address(0)) {
            if (binding.chainId != 0 || binding.tokenId != 0 || binding.lotRef != bytes32(0)) {
                revert InvalidRWABinding();
            }
        } else if (binding.chainId == 0) {
            revert InvalidRWABinding();
        }

        RWABinding storage existing = _rwaBindings[objectRef][publisher];
        if (existing.tokenContract != address(0)) {
            if (
                existing.chainId != binding.chainId
                    || existing.tokenContract != binding.tokenContract
                    || existing.tokenId != binding.tokenId || existing.lotRef != binding.lotRef
            ) revert ImmutableRWABinding(objectRef, publisher);
        } else if (binding.tokenContract != address(0)) {
            _rwaBindings[objectRef][publisher] = binding;
            emit RWAIdentityBound(
                objectRef,
                publisher,
                binding.chainId,
                binding.tokenContract,
                binding.tokenId,
                binding.lotRef
            );
        }
    }
}
