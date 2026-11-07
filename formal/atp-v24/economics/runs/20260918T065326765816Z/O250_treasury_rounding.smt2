; benchmark generated from python API
(set-info :status unknown)
(declare-fun escrow_value () Int)
(declare-fun seller_gross () Int)
(assert
 (>= escrow_value 0))
(assert
 (<= escrow_value 115792089237316195423570985008687907853269984665640564039457584007913129639935))
(assert
 (>= seller_gross 0))
(assert
 (<= seller_gross escrow_value))
(assert
 (let ((?x77 (div (* seller_gross 250) 10000)))
(let ((?x118 (div ?x77 2)))
(let ((?x48 (- ?x77 ?x118)))
(let ((?x33 (- ?x48 ?x118)))
(or (and (distinct (+ ?x118 ?x48) ?x77) true) (< ?x33 0) (> ?x33 1)))))))
(check-sat)
