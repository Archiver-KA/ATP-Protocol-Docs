(set-option :produce-models true)
; benchmark generated from python API
(set-info :status unknown)
(declare-fun balance_00 () (Array (_ BitVec 160) (_ BitVec 256)))
(declare-fun balance_8d5efe7_01 () (Array (_ BitVec 160) (_ BitVec 256)))
(declare-fun p_differentDigest_bytes32_59d683e_00 () (_ BitVec 256))
(declare-fun p_agreedDigest_bytes32_929cbf4_00 () (_ BitVec 256))
(assert
 (= balance_8d5efe7_01 (store balance_00 (_ bv728815563385977040452943777879061427756277306518 160) (_ bv79228162514264337593543950335 256))))
(assert
 (let (($x31 (= p_agreedDigest_bytes32_929cbf4_00 p_differentDigest_bytes32_59d683e_00)))
 (not $x31)))


(check-sat)
(get-model)
