import { createAtpClient } from '@sinera/atp-sdk';
import type { CreationInput, Deployment } from '@sinera/atp-sdk';
import type { Address, PublicClient, WalletClient } from 'viem';

// Invoke deliberately after reviewing input, target deployment and wallet action.
export async function submitDirectPurchase(
  publicClient: PublicClient,
  deployment: Deployment,
  input: CreationInput,
  payer: Address,
  walletClient: WalletClient,
) {
  const atp = createAtpClient({ publicClient, deployment });
  const draft = await atp.prepare.creation(input, payer);
  const approved = await atp.write(await atp.simulate(draft.approval), walletClient);
  await atp.waitAndReadback(approved);
  const submitted = await atp.write(await atp.simulate(draft.call), walletClient);
  return atp.waitAndReadback(submitted);
}
