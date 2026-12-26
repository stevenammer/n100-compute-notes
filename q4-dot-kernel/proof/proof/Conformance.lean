/- Replays real register dumps through the Lean definitions used in the proofs, and
   q4dot's own vectors through the five Lean kernels.
   lean --run Conformance.lean REGDUMP VECTORS -/
import Q4Dot
import Astra
open Q4
def hexv (c : Char) : Nat := if c.isDigit then c.toNat - 48 else c.toNat - 87
def parse (s : String) : Array (BitVec 8) := Id.run do
  let cs := s.toList.toArray
  let mut o := #[]
  for i in [0:cs.size/2] do o := o.push (BitVec.ofNat 8 (16 * hexv cs[2*i]! + hexv cs[2*i+1]!))
  return o
def reg (a : Array (BitVec 8)) : Reg := fun k => a.getD k 0#8
def apply (op : String) (s a b : Reg) : Option Reg := match op with
  | "maddubs" => some (maddubs a b) | "dpbusd" => some (dpbusd s a b)
  | "madd" => some (madd_epi16 a b) | "add16" => some (add_epi16 a b)
  | "sub16" => some (sub_epi16 a b) | "add32" => some (add_epi32 a b)
  | "sub32" => some (sub_epi32 a b) | "srli4" => some (srli_epi16 a 4)
  | "and" => some (and_si256 a b) | "hadd128" => some (hadd_epi32 a b)
  | "extract1" => some (extracti128_1 a)
  | "ones8" => some (set1_epi8 8#8) | "ones16" => some (set1_epi16 1#16)
  -- astra_best.c: the inline-asm dot and the extra intrinsics
  | "asmdot" => some (dpbusd s a b) | "andnot" => some (Astra.andnot a b)
  | "srai4" => some (Astra.srai_epi32 a 4) | "hadd256" => some (Astra.hadd256 a b)
  | "finish" => some (Astra.finish (fun r => if r = 0 then s else if r = 1 then a else if r = 2 then b
      else fun k => a k ^^^ b k) (-12345)) | _ => none
def ints (s : String) : Array Int := (s.splitOn ",").toArray.map (·.toInt!)
def main (args : List String) : IO UInt32 := do
  let mut n := 0
  for l in ← IO.FS.lines args[0]! do
    let f := (l.splitOn " ").toArray
    let some r := apply f[0]! (reg (parse f[1]!)) (reg (parse f[2]!)) (reg (parse f[3]!)) | throw (.userError "op")
    let out := parse f[4]!
    let bytes := if f[0]! == "hadd128" || f[0]! == "extract1" || f[0]! == "finish" then 16 else 32
    for k in [0:bytes] do
      if r k != out[k]! then IO.println s!"FAIL {f[0]!} byte {k}"; return 1
    n := n + 1
  IO.println s!"PASS {n} hardware register cases match the Lean intrinsic definitions"
  let mut m := 0
  for l in ← IO.FS.lines args[1]! do
    -- w ; x ; scalar,explicit_avx2,avx_vnni,avx2_precomputed,vnni_precomputed
    let f := (l.splitOn ";").toArray
    let w := (ints f[0]!).map (BitVec.ofInt 8); let x := (ints f[1]!).map (BitVec.ofInt 8)
    let y := ints f[2]!
    let vs : Array Variant := #[.scalar, .explicit_avx2, .avx_vnni, .avx2_precomputed, .vnni_precomputed]
    for i in [0:5] do
      if vs[i]!.run (reg w) (reg x) (corrOf (reg x)) != some y[i]! then
        IO.println s!"FAIL vector {m} variant {i}"; return 1
    m := m + 1
  IO.println s!"PASS {m} q4dot vectors x 5 Lean kernels match the compiled binary"
  return 0
