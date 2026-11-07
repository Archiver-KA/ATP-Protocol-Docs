# Supplier Allocation Mathematics

Research pattern: multi-supplier optimization may use candidate quantity variables x_i and optional supplier-use indicators y_i, with objectives such as disclosed purchase + freight + fixed-order costs.

Common candidate constraints include demand coverage, capacity, MOQ, pack multiples and supplier-share bounds.

All decision variables are analytical:
`x_i > 0 != SUPPLIER_AWARD`
`x_i > 0 != RESERVED_CAPACITY`
`allocation != PURCHASE_ORDER`

No cost term may enter the objective without source/basis or explicit assumption typing.
