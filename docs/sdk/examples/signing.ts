import { rootEligibilityTypedData, typedData } from '@sinera/atp-sdk';
import type { AtomIntent, Deployment } from '@sinera/atp-sdk';

export function intentPayload(deployment: Deployment, intent: AtomIntent) {
  return typedData('AtomIntent', intent, {
    chainId: deployment.chainId,
    verifyingContract: deployment.modules.AtomCore.address,
  });
}

// Use when the actual policy/root combination requires ACM-context admission.
export function rootAdmissionPayload(deployment: Deployment, intent: AtomIntent) {
  return rootEligibilityTypedData(deployment, intent);
}
