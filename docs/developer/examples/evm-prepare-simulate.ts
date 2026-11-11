import { createAtpClient } from '@sinera/atp-sdk';
import type { CreationInput, Deployment } from '@sinera/atp-sdk';
import type { Address, PublicClient } from 'viem';

// Prepare and simulate only. There is no WalletClient parameter, so this file
// cannot sign or submit. Signatures inside `input` come from the caller's own
// EOA or contract-wallet integration.

/**
 * Prepare a creation and simulate both the exact-amount approval and the
 * creation call, returning the calldata a reviewer can inspect. The approval
 * spender is the EscrowVault of the selected config, not AtomCore.
 */
export async function prepareAndSimulateCreation(
  publicClient: PublicClient,
  deployment: Deployment,
  input: CreationInput,
  payer: Address,
) {
  const atp = createAtpClient({ publicClient, deployment });
  const draft = await atp.prepare.creation(input, payer);
  const approvalSimulation = await atp.simulate(draft.approval);
  const callSimulation = await atp.simulate(draft.call);
  return {
    approval: {
      to: draft.approval.to,
      functionName: draft.approval.functionName,
      calldata: draft.approval.data,
      simulatedAt: approvalSimulation.observation,
    },
    creation: {
      to: draft.call.to,
      functionName: draft.call.functionName,
      calldata: draft.call.data,
      result: callSimulation.result,
      simulatedAt: callSimulation.observation,
    },
  };
}
