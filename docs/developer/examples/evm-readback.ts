import { AtpError, asAtpError, createAtpClient } from '@sinera/atp-sdk';
import type { Deployment, PreparedCall } from '@sinera/atp-sdk';
import type { Hex, PublicClient } from 'viem';

// Readback of a transaction that was already submitted elsewhere. This file
// takes a hash and the PreparedCall that produced it; it does not hold a wallet.

/**
 * Reconcile a known transaction hash against the prepared call: receipt,
 * sender/destination/calldata, canonical block, trusted events and Core readback.
 */
export async function readbackSubmitted(
  publicClient: PublicClient,
  deployment: Deployment,
  hash: Hex,
  call: PreparedCall,
) {
  const atp = createAtpClient({ publicClient, deployment });
  try {
    const result = await atp.waitAndReadback(
      { status: 'submitted', hash, call },
      { confirmations: 1, timeout: 60_000 },
    );
    // `included` is not ATP FINALIZED; inspect result.atom.state for the Core view.
    return { ok: true as const, status: result.status, atom: result.atom, events: result.events };
  } catch (error) {
    const failure: AtpError = asAtpError(error);
    // OUTCOME_UNKNOWN: reconcile the hash (and consumedIntent) before any retry.
    // Never create a new salt or repeat a purchase because of this code.
    return { ok: false as const, code: failure.code, message: failure.message };
  }
}
