import {
  bindExecutor,
  prepareExecutorCreation,
  simulate,
  waitAndReadback,
  write,
} from '@sinera/atp-sdk';
import type { CreationInput, Deployment } from '@sinera/atp-sdk';
import type { Address, PublicClient, WalletClient } from 'viem';

// The root-created session/clone and separate working-capital funding already exist.
export async function submitExecutorPurchase(
  publicClient: PublicClient,
  deployment: Deployment,
  executor: Address,
  input: CreationInput,
  operator: Address,
  operatorWallet: WalletClient,
) {
  const bound = await bindExecutor(publicClient, deployment, executor);
  const draft = await prepareExecutorCreation(publicClient, bound, input, operator);
  const simulated = await simulate(publicClient, bound.deployment, draft.call);
  const submitted = await write(simulated, operatorWallet);
  return waitAndReadback(publicClient, bound.deployment, submitted);
}
