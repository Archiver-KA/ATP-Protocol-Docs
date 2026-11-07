(set-option :produce-models true)
; benchmark generated from python API
(set-info :status unknown)
(declare-fun balance_00 () (Array (_ BitVec 160) (_ BitVec 256)))
(declare-fun balance_8d5efe7_01 () (Array (_ BitVec 160) (_ BitVec 256)))
(declare-fun p_memberIndex_uint8_8f54ff9_00 () (_ BitVec 256))
(assert
 (= balance_8d5efe7_01 (store balance_00 (_ bv728815563385977040452943777879061427756277306518 160) (_ bv79228162514264337593543950335 256))))
(assert
 (= p_memberIndex_uint8_8f54ff9_00 (concat (_ bv0 248) ((_ extract 7 0) p_memberIndex_uint8_8f54ff9_00))))
(assert
 (not (bvule (_ bv3 8) ((_ extract 7 0) p_memberIndex_uint8_8f54ff9_00))))
(assert
 (not (= ((_ extract 7 0) p_memberIndex_uint8_8f54ff9_00) (_ bv0 8))))
(assert
 (not (= ((_ extract 7 0) p_memberIndex_uint8_8f54ff9_00) (_ bv1 8))))


(check-sat)
(get-model)
