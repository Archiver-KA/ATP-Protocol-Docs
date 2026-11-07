; benchmark generated from python API
(set-info :status unknown)
(declare-fun principal_total () Int)
(declare-fun fee_claims_total () Int)
(declare-fun accounted_total () Int)
(declare-fun token_balance () Int)
(declare-fun deposit () Int)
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
 (>= deposit 0))
(assert
 (let ((?x87 (+ token_balance deposit)))
 (<= ?x87 115792089237316195423570985008687907853269984665640564039457584007913129639935)))
(assert
 (let ((?x79 (+ accounted_total deposit)))
(or (and (distinct ?x79 (+ (+ principal_total deposit) fee_claims_total)) true) (< (+ token_balance deposit) ?x79) (> ?x79 115792089237316195423570985008687907853269984665640564039457584007913129639935))))
(check-sat)
