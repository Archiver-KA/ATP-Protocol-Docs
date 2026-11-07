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
(or (< ?x72 0) (> ?x72 seller_gross) (< ?x132 0) (< ?x51 0) (< (- seller_gross ?x72) 0) (> (- seller_gross ?x72) 115792089237316195423570985008687907853269984665640564039457584007913129639935) (< (- escrow_value seller_gross) 0) (> (- escrow_value seller_gross) 115792089237316195423570985008687907853269984665640564039457584007913129639935))))))
(check-sat)
