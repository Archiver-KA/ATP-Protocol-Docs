# Data Freshness & Feasibility Boundaries

Material optimization inputs include demand, price, currency/unit basis, capacity, MOQ, lead time, fixed cost, freight, risk/quality inputs and discrete ordering rules.

Stale or contradicted inputs require refresh or scenario bounds. Missing values are not zero or infinity.

An infeasible model stays INFEASIBLE. Hard-constraint relaxation requires an explicit changed scenario. Solver timeout/non-optimal status and optimality gap must remain visible when available.
