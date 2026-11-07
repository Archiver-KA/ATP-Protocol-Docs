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
 (let ((?x96 (div (* seller_gross 1500) 10000)))
(let ((?x82 (div (* escrow_value 1500) 10000)))
(let ((?x63 (- ?x82 ?x96)))
(let ((?x20 (- escrow_value seller_gross)))
(let ((?x118 (- ?x20 ?x63)))
(or (< ?x82 0) (> ?x82 escrow_value) (< ?x96 0) (> ?x96 seller_gross) (< ?x63 0) (> ?x63 ?x20) (< (- seller_gross ?x96) 0) (> (- seller_gross ?x96) 115792089237316195423570985008687907853269984665640564039457584007913129639935) (< ?x118 0) (> ?x118 115792089237316195423570985008687907853269984665640564039457584007913129639935))))))))
(check-sat)
