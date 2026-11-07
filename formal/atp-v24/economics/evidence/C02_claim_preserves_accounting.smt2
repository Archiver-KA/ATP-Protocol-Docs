; benchmark generated from python API
(set-info :status unknown)
(declare-fun principal_total () Int)
(declare-fun fee_claims_total () Int)
(declare-fun accounted_total () Int)
(declare-fun token_balance () Int)
(declare-fun paid_claim () Int)
(assert
 (>= principal_total 0))
(assert
 (>= fee_claims_total 0))
(assert
 (let ((?x117 (+ principal_total fee_claims_total)))
 (= accounted_total ?x117)))
(assert
 (>= token_balance accounted_total))
(assert
 (<= token_balance 115792089237316195423570985008687907853269984665640564039457584007913129639935))
(assert
 (>= paid_claim 0))
(assert
 (<= paid_claim fee_claims_total))
(assert
 (let ((?x115 (- accounted_total paid_claim)))
(or (and (distinct ?x115 (- (+ principal_total fee_claims_total) paid_claim)) true) (< (- token_balance paid_claim) ?x115) (< (- fee_claims_total paid_claim) 0) (< ?x115 0))))
(check-sat)
