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
 (= escrow_value 115792089237316195423570985008687907853269984665640564039457584007913129639935))
(assert
 (= seller_gross 57896044618658097711785492504343953926634992332820282019728792003956564819967))
(check-sat)
