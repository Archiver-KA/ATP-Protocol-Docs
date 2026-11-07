(set-option :produce-models true)
; benchmark generated from python API
(set-info :status unknown)
(declare-fun balance_00 () (Array (_ BitVec 160) (_ BitVec 256)))
(declare-fun balance_8d5efe7_01 () (Array (_ BitVec 160) (_ BitVec 256)))
(declare-fun p_caller_address_6b9acfd_00 () (_ BitVec 256))
(assert
 (= balance_8d5efe7_01 (store balance_00 (_ bv728815563385977040452943777879061427756277306518 160) (_ bv79228162514264337593543950335 256))))
(assert
 (= p_caller_address_6b9acfd_00 (concat (_ bv0 96) ((_ extract 159 0) p_caller_address_6b9acfd_00))))


(check-sat)
(get-model)
