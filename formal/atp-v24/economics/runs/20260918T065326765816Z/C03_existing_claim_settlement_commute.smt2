; benchmark generated from python API
(set-info :status unknown)
(declare-fun principal_total () Int)
(declare-fun fee_claims_total () Int)
(declare-fun accounted_total () Int)
(declare-fun token_balance () Int)
(declare-fun settled_value () Int)
(declare-fun held_fee () Int)
(declare-fun paid_claim () Int)
(assert
 (>= principal_total 0))
(assert
 (>= fee_claims_total 0))
(assert
 (= accounted_total (+ principal_total fee_claims_total)))
(assert
 (>= token_balance accounted_total))
(assert
 (<= token_balance 115792089237316195423570985008687907853269984665640564039457584007913129639935))
(assert
 (>= settled_value 0))
(assert
 (<= settled_value principal_total))
(assert
 (>= held_fee 0))
(assert
 (<= held_fee settled_value))
(assert
 (>= paid_claim 0))
(assert
 (<= paid_claim fee_claims_total))
(assert
 (let (($x65 (and (distinct (- (- token_balance paid_claim) (- settled_value held_fee)) (- (- token_balance (- settled_value held_fee)) paid_claim)) true)))
(let (($x138 (and (distinct (+ (- fee_claims_total paid_claim) held_fee) (- (+ fee_claims_total held_fee) paid_claim)) true)))
(let (($x81 (and (distinct (- (- accounted_total paid_claim) (- settled_value held_fee)) (- (- accounted_total (- settled_value held_fee)) paid_claim)) true)))
(or $x81 $x138 $x65)))))
(check-sat)
