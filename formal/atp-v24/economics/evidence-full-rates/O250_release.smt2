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
 (let ((?x77 (div (* seller_gross 250) 10000)))
(let ((?x132 (- seller_gross ?x77)))
(or (and (distinct (- escrow_value seller_gross) 0) true) (and (distinct ?x132 (- escrow_value (div (* escrow_value 250) 10000))) true)))))
(check-sat)
