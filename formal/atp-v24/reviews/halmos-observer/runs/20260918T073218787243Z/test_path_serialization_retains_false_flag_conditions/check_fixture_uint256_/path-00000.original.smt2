; benchmark generated from python API
(set-info :status unknown)
(declare-fun review_x () (_ BitVec 256))
(declare-fun review_y () (_ BitVec 256))
(assert
 (= review_x (_ bv7 256)))
(assert
 (= review_y (_ bv9 256)))


(check-sat)
