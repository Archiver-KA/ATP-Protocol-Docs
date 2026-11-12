import { createAtpClient } from '@sinera/atp-sdk';
import type { AtomLocator, Deployment } from '@sinera/atp-sdk';
import type { Address, Hex, PublicClient } from 'viem';

// Read-only. The caller supplies the PublicClient and an independently accepted
// Deployment; nothing is selected, signed or sent on import.

/** Verify the runtime/config bindings of a deployment at a finalized block. */
export async function verifyDeployment(publicClient: PublicClient, deployment: Deployment) {
  const atp = createAtpClient({ publicClient, deployment });
  const { config, observation } = await atp.read.verify({ blockTag: 'finalized' });
  return { config, observation };
}

/** Read one Atom by locator (chainId, atomCore, atomId) with provenance. */
export async function readAtomByLocator(
  publicClient: PublicClient,
  deployment: Deployment,
  locator: AtomLocator,
) {
  const atp = createAtpClient({ publicClient, deployment });
  const result = await atp.read.atom(locator, { blockTag: 'finalized', maxAgeSeconds: 120n });
  return {
    state: result.state,
    outcome: result.outcome,
    provenance: result.observation,
  };
}

/** Inspect the Sinera authority endpoints (must be deployed contracts, not EIP-7702 EOAs). */
export async function inspectAuthorityEndpoints(
  publicClient: PublicClient,
  deployment: Deployment,
) {
  const atp = createAtpClient({ publicClient, deployment });
  const { profile, observation } = await atp.read.authorityEndpoints({ blockTag: 'finalized' });
  return { profile, observation };
}

/** Resolve the canonical inventory id a nonzero-quantity Atom must carry. */
export async function canonicalAssetId(
  publicClient: PublicClient,
  deployment: Deployment,
  rootSeller: Address,
  objectRef: Hex,
) {
  const atp = createAtpClient({ publicClient, deployment });
  const { assetId, assetRegistry } = await atp.read.canonicalAssetId(rootSeller, objectRef, {
    blockTag: 'finalized',
  });
  return { assetId, assetRegistry };
}
