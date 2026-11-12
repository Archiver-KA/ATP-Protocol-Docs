import { createAtpSolanaClient } from '@sinera/atp-solana-sdk';
import type {
  CreationRequest,
  Deployment,
  PreparedTransaction,
  SettlementTokens,
} from '@sinera/atp-solana-sdk';
import type { Connection, PublicKey } from '@solana/web3.js';

// Prepare and simulate only. Nothing here takes a signer for the fee payer or
// sends a transaction: `write` is a separate, explicit call that is not made here.
// Native Ed25519 signatures over the returned 32-byte message are produced
// outside the SDK (wallet or custody system) and passed back in `request`.

/**
 * Step 1: ask what must be signed. With no `buyerAuthorization` the result has
 * `message` (the 32-byte package) and `missingAuthorization`, but no transaction.
 */
export async function requestCreationMessage(
  connection: Connection,
  deployment: Deployment,
  request: CreationRequest,
) {
  const atp = createAtpSolanaClient({ connection, deployment });
  const intent = await atp.prepare.creation(request);
  return {
    message: intent.message,
    missing: intent.missingAuthorization,
    predicted: intent.predicted,
    sizeBytes: intent.transaction?.size.bytes,
  };
}

/**
 * Step 2: with every authorization present, prepare and simulate. The
 * simulation compiles the exact message with a fresh blockhash and decodes
 * logs, compute units and trusted ATP events. A failing program path throws
 * AtpError('PROTOCOL_REVERT').
 */
export async function simulateCreation(
  connection: Connection,
  deployment: Deployment,
  request: CreationRequest,
) {
  const atp = createAtpSolanaClient({ connection, deployment });
  const draft = await atp.prepare.creation(request);
  if (!draft.transaction) return { missing: draft.missingAuthorization };
  const simulation = await atp.simulate(draft.transaction);
  return {
    requiredSigners: draft.transaction.requiredSigners.map((k) => k.toBase58()),
    sizeBytes: draft.transaction.size.bytes,
    unitsConsumed: simulation.unitsConsumed,
    events: simulation.events.map((e) => e.name),
    logsTruncated: simulation.logsTruncated,
  };
}

/**
 * Buyer confirms completion of an active Atom with the zero-exposure rent
 * policy: a top-level init_entitlement paid by `funder`, then an empty
 * single-use rent payer. The returned `ephemeralRentPayer` must be passed to
 * `write` together with the other required signers by the caller.
 */
export async function prepareConfirmCompletionPrefund(
  connection: Connection,
  deployment: Deployment,
  atomAddress: PublicKey,
  buyer: PublicKey,
  tokens: SettlementTokens,
  funder: PublicKey,
): Promise<{
  transaction: PreparedTransaction;
  rentPayer: PublicKey;
  includesInitEntitlement: boolean;
  quote: unknown;
}> {
  const atp = createAtpSolanaClient({ connection, deployment });
  const settled = await atp.prepare.confirmCompletion(atp.locator(atomAddress), buyer, tokens, {
    feePayer: funder,
    rent: { mode: 'prefund', funder },
  });
  await atp.simulate(settled.transaction);
  return {
    transaction: settled.transaction,
    rentPayer: settled.rent.rentPayer,
    includesInitEntitlement: settled.rent.initEntitlement,
    quote: settled.quote,
  };
}
