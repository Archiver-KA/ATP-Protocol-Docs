# EOQ, Lot Sizing & Quantity Discounts

EOQ and discount models are candidate planning methods, not purchase instructions.

Classic EOQ depends on assumptions such as sufficiently stable demand plus known fixed ordering cost and holding-cost basis. If those assumptions are missing, output is UNDER_SPECIFIED or SCENARIO_ONLY.

Price-break eligibility, MOQ, pack multiples, freight, fixed costs and time horizon must remain attached to the modeled scenario.

`EOQ != AUTHORIZED_ORDER_QUANTITY`
`QUANTITY_DISCOUNT_OPTIMUM != REALIZED_SAVINGS`
