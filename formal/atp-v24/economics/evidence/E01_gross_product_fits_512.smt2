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
 (let ((?x14 (* escrow_value seller_share_bps)))
(let (($x17 (>= ?x14 13407807929942597099574024998205846127479365820592393377723561443721764030073546976801874298166903427690031858186486050853753882811946569946433649006084096)))
(or (< ?x14 0) $x17))))
(check-sat)
