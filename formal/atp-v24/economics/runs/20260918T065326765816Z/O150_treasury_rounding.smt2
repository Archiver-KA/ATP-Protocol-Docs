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
 (let ((?x72 (div (* seller_gross 150) 10000)))
(let ((?x132 (div ?x72 2)))
(let ((?x51 (- ?x72 ?x132)))
(let ((?x77 (- ?x51 ?x132)))
(or (and (distinct (+ ?x132 ?x51) ?x72) true) (< ?x77 0) (> ?x77 1)))))))
(check-sat)
