; benchmark generated from python API
(set-info :status unknown)
(declare-fun principal_total () Int)
(declare-fun fee_claims_total () Int)
(declare-fun accounted_total () Int)
(declare-fun token_balance () Int)
(declare-fun excess_withdrawal () Int)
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
 (>= excess_withdrawal 0))
(assert
 (<= excess_withdrawal (- token_balance accounted_total)))
(assert
 (< (- token_balance excess_withdrawal) accounted_total))
(check-sat)
