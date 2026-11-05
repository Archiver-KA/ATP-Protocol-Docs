; benchmark generated from python API
(set-info :status unknown)
(declare-fun principal_total () Int)
(declare-fun fee_claims_total () Int)
(declare-fun accounted_total () Int)
(declare-fun token_balance () Int)
(declare-fun settled_value () Int)
(declare-fun held_fee () Int)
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
 (let ((?x34 (- settled_value held_fee)))
(let ((?x94 (- accounted_total ?x34)))
(let ((?x25 (- token_balance ?x34)))
(let ((?x76 (+ fee_claims_total held_fee)))
(let ((?x36 (- principal_total settled_value)))
(or (and (distinct ?x94 (+ ?x36 ?x76)) true) (< ?x25 ?x94) (< ?x36 0) (< ?x76 0) (> ?x76 115792089237316195423570985008687907853269984665640564039457584007913129639935) (< ?x94 0))))))))
(check-sat)
