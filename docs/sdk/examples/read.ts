import { createAtpClient } from '@sinera/atp-sdk';
import type { AtomLocator, Deployment } from '@sinera/atp-sdk';
import type { PublicClient } from 'viem';

export async function readPinnedAtom(
  publicClient: PublicClient,
  deployment: Deployment,
  locator: AtomLocator,
) {
  const atp = createAtpClient({ publicClient, deployment });
  return atp.read.atom(locator, {
    blockTag: 'finalized',
    maxAgeSeconds: 120n,
  });
}
