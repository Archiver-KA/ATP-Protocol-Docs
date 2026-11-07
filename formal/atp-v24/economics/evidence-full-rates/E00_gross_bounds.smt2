; benchmark generated from python API
(set-info :status unknown)
(declare-fun escrow_value () Int)
(declare-fun seller_share_bps () Int)
(assert
 (>= escrow_value 0))
(assert
 (<= escrow_value 115792089237316195423570985008687907853269984665640564039457584007913129639935))
(assert
 (>= seller_share_bps 0))
(assert
 (<= seller_share_bps 10000))
(assert
 (or (< (div (* escrow_value seller_share_bps) 10000) 0) (> (div (* escrow_value seller_share_bps) 10000) escrow_value)))
(check-sat)
