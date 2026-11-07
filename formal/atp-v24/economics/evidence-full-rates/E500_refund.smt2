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
 (= seller_gross 0))
(assert
 (let ((?x19 (div (* seller_gross 500) 10000)))
(let ((?x17 (div (* escrow_value 500) 10000)))
(let ((?x36 (- ?x17 ?x19)))
(let ((?x20 (- escrow_value seller_gross)))
(let ((?x44 (- ?x20 ?x36)))
(or (and (distinct (- seller_gross ?x19) 0) true) (and (distinct ?x19 0) true) (and (distinct ?x36 ?x17) true) (and (distinct ?x44 (- escrow_value ?x17)) true))))))))
(check-sat)
