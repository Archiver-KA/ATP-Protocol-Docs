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
 (= seller_gross escrow_value))
(assert
 (let ((?x96 (div (* seller_gross 1500) 10000)))
(let ((?x77 (- seller_gross ?x96)))
(let ((?x82 (div (* escrow_value 1500) 10000)))
(let ((?x63 (- ?x82 ?x96)))
(let ((?x20 (- escrow_value seller_gross)))
(let ((?x118 (- ?x20 ?x63)))
(or (and (distinct ?x118 0) true) (and (distinct ?x63 0) true) (and (distinct ?x96 ?x82) true) (and (distinct ?x77 (- escrow_value ?x82)) true)))))))))
(check-sat)
