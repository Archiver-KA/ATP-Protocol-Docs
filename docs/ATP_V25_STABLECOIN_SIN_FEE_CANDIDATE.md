# ATP 2.5.0 seller-paid SIN fee candidate

The Buyer escrows 100% of the sale value in an eligible USDT or USDC. For an
ordinary release, the Seller can elect to pay the discounted ordinary fee in
SIN and receive the full stablecoin escrow. The [protocol specification](ATP_PROTOCOL_SPECIFICATION.md)
defines the requirements. The [release and security gates](ATP_RELEASE_SECURITY_GATES.md)
own verification and promotion status.

## Settlement paths

| Terminal path | Escrow payout and fee |
| --- | --- |
| Ordinary release with successful Seller SIN collection | Deliver the entire stablecoin escrow to the Seller. Collect the 150 BPS equivalent in SIN from the Seller at release and create separate company and ecosystem claims in SIN. |
| Ordinary release without a usable Seller election, rate or funding | Deduct the 250 BPS fee from Seller gross and create the ordinary fee claims in the stablecoin. This applies to confirmation and automatic timeout. |
| Pending cancellation or expiry | Refund escrow under the existing rules with no fee. |
| Buyer + Seller dispute settlement | Charge 500 BPS in the escrow token. |
| Mixed Sinera dispute settlement or independent award | Charge 1,500 BPS in the escrow token. |

Only the Seller root may elect SIN for a specific Atom. The election limits the
SIN debit and expires. The Seller gives spending permission over the selected
funds without depositing SIN. A governance-appointed publisher supplies an
expiring positive ratio for each reviewed stablecoin and SIN pair. Use exact
deployment addresses or mints when configuring or displaying an eligible pair.

In smallest units, floor the 150 BPS stablecoin fee first, then round up after
multiplying it by the ratio of SIN units to stablecoin units. Divide the SIN
fee into equal integer halves, giving any remainder to the ecosystem. The
claims may be paid by anyone to the treasuries fixed by the Atom's fee snapshot.
An unusable quote or election, a cap breach, or insufficient SIN balance
or spending authority triggers the stablecoin fee with zero SIN debit.
A custody transfer or exact-delta failure rolls back the settlement. With a
usable election and rate, a `sellerGross` of 66 base units or less yields a
zero discounted fee and settles with no fee in either token, whereas the
stablecoin path would charge 1 base unit from 40 through 66. A zero cap is
sufficient for that case.

For example, a Buyer escrows 100 USDC. At a published price of 2 SIN per
USDC, the 1.50 USDC fee converts to 3 SIN. A successful ordinary release
pays 100 USDC to the Seller and funds claims of 1.5 SIN for each ordinary
treasury. If the Seller approved only 2 SIN, the same release pays
97.50 USDC to the Seller and funds two claims of 1.25 USDC, with zero SIN
debited. If the Buyer and Seller instead settle a dispute, the dispute
treasury has a 5 USDC claim and the 95 USDC remainder follows their agreed
split. USDT uses its own configured pair and the same arithmetic.

Publishers encode the price in **base units**. For example, given a
6-decimal stablecoin and an 18-decimal SIN, the 2 SIN/USDC price above
uses a numerator of `2_000_000_000_000` and a denominator of `1`.
Wallets should obtain each asset's decimals from the configured contract
or mint before displaying an allowance, cap, quote or payment.

## Deployment and integration

- **EVM.** Protocol modules report version 2.5.0 and the config ID domain is
  `ATP_CONFIG_ID_V2_5`. Existing EIP-712 payload formats retain the 2.4.0 wire
  version. Signatures bind the chain and exact new verifying contract, and
  intents bind the new config ID. The Seller elects on-chain and separately
  approves SIN for the Atom's snapshotted SettlementEngine.
- **Solana.** The candidate retains the deployment and program binding format
  and releases under a fresh program ID and deployment domain. The candidate
  adds instructions and accounts for election, rates and SIN
  custody. The Seller gives SPL approval to a canonical per-Seller debit
  delegate independently of each capped, source-bound Atom election. Clients
  must use the deployed program's matching IDL. An elected
  Atom uses the dedicated completion or timeout instruction with its bound
  accounts so the program can determine collection or fallback. Once an Active
  Atom reaches its challenge deadline, the Seller can disable the election but
  cannot create or replace it. A keeper can still settle with the Seller
  offline, the election disabled, or the source allowance revoked.
- **Both platforms.** Keep existing deployments and outstanding Atoms on their
  own settlement and signature rules. At release, identify the actual fee
  token and amount using the fee claims and SIN settlement evidence. The quote
  and the committed settlement serve different purposes.

The EVM metadata builder records the escrow amounts and the separate seller
debit in distinct fields. For a successful SIN election, schema 3 adds
`coreVerified.settlement.sellerPaidSin` and reconciles the engine event with
the vault's token-denominated claims. Existing single-token settlements keep
their schema 2 encoding.

The implementation and executable tests can be reviewed in
[ATP-Protocol #4](https://github.com/Archiver-KA/ATP-Protocol/pull/4) and
[ATP-Protocol-Solana #3](https://github.com/Archiver-KA/ATP-Protocol-Solana/pull/3).

## Evidence to renew

Verify default stablecoin settlement, successful SIN settlement with full
stablecoin payout, and zero SIN debit before release. Cover ordinary manual and
timeout release, expired quotes and elections, cap and funding failures,
rounding, double claims, asset and token rollback, cancellation and expiry,
and every dispute route. Test legacy signatures on their exact deployments and
verify deployment discovery, account and interface bindings, and SDK readback
on each platform. Dated ATP 2.4.0 audit, compiler, deployment and formal records
apply to their own recorded scope.
