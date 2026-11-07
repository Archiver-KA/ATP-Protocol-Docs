// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

import { IAtomCore } from "./IAtomCore.sol";

/// @notice Optional, root-published metadata commitments for finalized Atoms.
/// @dev Publication authenticates its publisher, not an RWA's ownership, legal status, or
///      existence. Core facts must be read from the immutable trusted Core separately.
interface IATPMetadataRegistry {
    /// @dev An all-zero binding means no RWA assertion. A nonzero tokenContract requires a
    ///      nonzero chainId; tokenId zero is valid and lotRef zero means no separate lot assertion.
    struct RWABinding {
        uint256 chainId;
        address tokenContract;
        uint256 tokenId;
        bytes32 lotRef;
    }

    struct MetadataInput {
        string metadataURI;
        /// @dev keccak256 of the exact content bytes, before any parsing or reserialization.
        bytes32 contentDigest;
        uint32 schemaVersion;
        RWABinding rwaBinding;
        /// @dev Publisher-asserted lineage, not Core-verified ownership or transaction ancestry.
        bytes32[] parentAtomKeys;
    }

    struct MetadataRecord {
        bytes32 atomKey;
        bytes32 atomId;
        bytes32 configId;
        /// @dev These two references are copied from Core, not accepted from the publisher.
        bytes32 objectRef;
        bytes32 assetId;
        bytes32 decisionHash;
        uint64 finalizedAt;
        address publisher;
        uint64 revision;
        uint64 publishedAt;
        uint32 schemaVersion;
        bytes32 contentDigest;
        bytes32 previousContentDigest;
        string metadataURI;
        RWABinding rwaBinding;
        bytes32[] parentAtomKeys;
    }

    function atomCore() external view returns (IAtomCore);

    /// @notice Standard fixed-width ABI encoding of uint256, address, and bytes32.
    function atomKeyFor(uint256 chainId, address core, bytes32 atomId)
        external
        pure
        returns (bytes32);

    function atomKey(bytes32 atomId) external view returns (bytes32);

    /// @notice Appends to msg.sender's namespace; only that Atom's exact Buyer/Seller may publish.
    /// @dev No publisher can write the other root's namespace. No admin or delegated publisher
    ///      exists. Publication is separate from receipt claiming and every settlement path.
    function publish(bytes32 atomId, uint64 expectedPreviousRevision, MetadataInput calldata input)
        external
        returns (uint64 revision);

    function latestRevision(bytes32 key, address publisher) external view returns (uint64);

    function metadataAt(bytes32 key, address publisher, uint64 revision)
        external
        view
        returns (MetadataRecord memory);

    /// @notice Returns an empty record, with revision zero, when the namespace is unpublished.
    function latestMetadata(bytes32 atomId, address publisher)
        external
        view
        returns (MetadataRecord memory);

    /// @notice First nonzero RWA assertion for a Core objectRef in this publisher's namespace.
    /// @dev Once bound, it cannot be cleared or replaced, including by publishing another Atom.
    function rwaBindingOf(bytes32 objectRef, address publisher)
        external
        view
        returns (RWABinding memory);
}
