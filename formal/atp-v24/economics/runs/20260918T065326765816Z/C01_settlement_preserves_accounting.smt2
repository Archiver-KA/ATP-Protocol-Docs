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
 (let ((?x76 (- settled_value held_fee)))
(let ((?x68 (- accounted_total ?x76)))
(let ((?x84 (- token_balance ?x76)))
(let ((?x107 (+ fee_claims_total held_fee)))
(let ((?x128 (- principal_total settled_value)))
(or (and (distinct ?x68 (+ ?x128 ?x107)) true) (< ?x84 ?x68) (< ?x128 0) (< ?x107 0) (> ?x107 115792089237316195423570985008687907853269984665640564039457584007913129639935) (< ?x68 0))))))))
(check-sat)
