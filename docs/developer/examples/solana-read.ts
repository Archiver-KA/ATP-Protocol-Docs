import { createAtpSolanaClient } from '@sinera/atp-solana-sdk';
import type { AtomLocator, Deployment } from '@sinera/atp-solana-sdk';
import type { Connection, PublicKey } from '@solana/web3.js';

// Read-only. The caller supplies the Connection and an independently accepted
// Deployment (genesis hash, program, ProgramData SHA-256 and upgrade authority,
// registry domain, config id). Nothing is selected, signed or sent on import.
// Every read below uses one pinned slot; the default commitment is finalized.

/** Verify the deployment identity at a finalized slot. Throws AtpError on any mismatch. */
export async function verifySolanaDeployment(connection: Connection, deployment: Deployment) {
  const atp = createAtpSolanaClient({ connection, deployment });
  const verified = await atp.read.verify({ commitment: 'finalized' });
  return {
    observation: verified.observation,
    programData: verified.programData,
    configAddress: verified.configAddress,
    creationPaused: verified.registry.paused,
  };
}

/** Read one Atom by its address. The locator carries genesis hash and program id. */
export async function readSolanaAtom(
  connection: Connection,
  deployment: Deployment,
  atomAddress: PublicKey,
) {
  const atp = createAtpSolanaClient({ connection, deployment });
  const locator: AtomLocator = atp.locator(atomAddress);
  const atom = await atp.read.atom(locator, { commitment: 'finalized' });
  return {
    state: atom.state.state,
    // Deadline-dependent facts come from the Clock sysvar of the same snapshot.
    chainTime: atom.timing.now,
    timeoutExecutable: atom.timing.timeoutExecutable,
    atomKey: atom.atomKey,
    provenance: atom.observation,
  };
}

/** Unpaid fee-claim legs of an Atom with their fixed treasury owners. */
export async function readSolanaFeeClaims(
  connection: Connection,
  deployment: Deployment,
  atomAddress: PublicKey,
) {
  const atp = createAtpSolanaClient({ connection, deployment });
  const { legs, observation } = await atp.read.feeClaims(atp.locator(atomAddress));
  return { legs, observation };
}

/** Predict the Atom PDA, its vault and the cross-deployment atomKey before creation. */
export function predictSolanaAtom(
  connection: Connection,
  deployment: Deployment,
  buyer: PublicKey,
  salt: Uint8Array,
) {
  const atp = createAtpSolanaClient({ connection, deployment });
  const predicted = atp.predictAtom(buyer, salt);
  return {
    atom: predicted.atom.address,
    vault: predicted.vault.address,
    atomKey: predicted.atomKey,
  };
}
