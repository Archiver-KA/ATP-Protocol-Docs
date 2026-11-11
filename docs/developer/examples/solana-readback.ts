import { asAtpError, createAtpSolanaClient } from '@sinera/atp-solana-sdk';
import type { Deployment, Submitted } from '@sinera/atp-solana-sdk';
import type { Connection } from '@solana/web3.js';

// Reconcile a transaction that was already submitted through `atp.write`.
// This function never signs and never sends. It checks that the included
// message equals the prepared one, decodes only ATP-attributed events and reads
// the Atom back at or after the inclusion slot.

export async function reconcileSubmitted(
  connection: Connection,
  deployment: Deployment,
  submitted: Submitted,
) {
  const atp = createAtpSolanaClient({ connection, deployment });
  try {
    const result = await atp.waitAndReadback(submitted, { commitment: 'finalized' });
    return {
      status: 'included' as const,
      slot: result.slot,
      events: result.events.map((e) => e.name),
      logsTruncated: result.logsTruncated,
      atomState: result.atom?.state.state,
    };
  } catch (error) {
    const typed = asAtpError(error);
    // OUTCOME_UNKNOWN carries the signature: reconcile it before any retry.
    // The SDK never creates a new salt or resubmits on its own.
    if (typed.code === 'OUTCOME_UNKNOWN') return { status: 'unknown' as const, code: typed.code };
    return { status: 'failed' as const, code: typed.code };
  }
}
