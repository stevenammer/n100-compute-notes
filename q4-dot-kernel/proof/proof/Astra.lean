/-
  Astra.lean : model and proofs for astra_best.c (row, row_late, tile4, late4/prefetch4, pack4).
  Builds on Q4Dot.lean (registers, intrinsics, block specification). Core Lean 4 only.
  expand4 is NOT modelled here; it is tested only.

  The inline-assembly `dot(a,w,x)` is modelled as `dpbusd a w x` (AT&T operand order
  `vpdpbusd %2=x, %1=w, %0=a`). That identification is an assumption, checked by tests.
-/
import Q4Dot
namespace Q4.Astra
open Q4

/-! ## 1. Extra intrinsics (Intel pseudocode) -/

/-- dst := (NOT a) AND b -/
def andnot (a b : Reg) : Reg := fun k => ~~~(a k) &&& b k
def srai_epi32 (a : Reg) (n : Nat) : Reg := mk32 fun i => (get32 a i).sshiftRight n
def set1_epi32 (b : BitVec 32) : Reg := mk32 fun _ => b
/-- 256-bit VPHADDD: works inside each 128-bit half. -/
def hadd256 (a b : Reg) : Reg := mk32 fun i =>
  if i % 4 < 2 then get32 a (4*(i/4) + 2*(i%4)) + get32 a (4*(i/4) + 2*(i%4) + 1)
  else get32 b (4*(i/4) + 2*(i%4-2)) + get32 b (4*(i/4) + 2*(i%4-2) + 1)

/-- a loop whose body cannot fail -/
def fold {α : Type} (f : Nat → α → α) : Nat → α → α
  | 0, s => s
  | n+1, s => f n (fold f n s)

/-! ## 2. The C functions -/

def mask : Reg := set1_epi8 15#8
def loNib (v : Reg) : Reg := and_si256 v mask
/-- late: keep the high nibble in place (times 16); otherwise shift then mask -/
def hiNib (late : Bool) (v : Reg) : Reg :=
  if late then andnot mask v else and_si256 (srli_epi16 v 4) mask
def unscale (late : Bool) (b : Reg) : Reg := if late then srai_epi32 b 4 else b

/-- `correction(x,d)`: one shared value for every row -/
def correction (x : Nat → BitVec 8) (d : Nat) : Int :=
  hsum (fold (fun h a => dpbusd a (set1_epi8 8#8) (loadu x (32*h))) ((d+31)/32) setzero)

/-- `row(late,w+base,x,d,corr)`: accumulate the whole row, reduce once -/
def row (late : Bool) (w x : Nat → BitVec 8) (base d : Nat) (corr : Int) : Option Int :=
  let a := fold (fun b a => let j := 64*b
    dpbusd a (loNib (loadu w (base + j/2))) (loadu x j)) (iters d) setzero
  let b := fold (fun b a => let j := 64*b
    dpbusd a (hiNib late (loadu w (base + j/2))) (loadu x (j+32))) (iters d) setzero
  chk (hsum (add_epi32 a (unscale late b)) - corr)

/-- `finish(a,corr,y)`; dword r of the result is y[r] -/
def finish (a : Nat → Reg) (corr : Int) : Reg :=
  let p := hadd256 (a 0) (a 1); let q := hadd256 (a 2) (a 3)
  let t := hadd256 p q
  sub_epi32 (add_epi32 (castLow128 t) (extracti128_1 t)) (set1_epi32 (BitVec.ofInt 32 corr))

/-- offset of block j=64b of row r inside a tile -/
def tileOff (packed : Bool) (d b r : Nat) : Nat :=
  let j := 64*b
  if packed then 2*j + r*32 else r*(d/2) + j/2

/-- `tile(k,w+base,x,y,d,corr)`; result r is the value stored in y[r], r<4 -/
def tile (late packed : Bool) (w x : Nat → BitVec 8) (base d : Nat) (corr : Int) (r : Nat) :
    Option Int :=
  let a := fold (fun b (a : Nat → Reg) => fun r =>
    dpbusd (a r) (loNib (loadu w (base + tileOff packed d b r))) (loadu x (64*b))) (iters d) (fun _ => setzero)
  let b := fold (fun b (a : Nat → Reg) => fun r =>
    dpbusd (a r) (hiNib late (loadu w (base + tileOff packed d b r))) (loadu x (64*b+32))) (iters d) (fun _ => setzero)
  some (get32 (finish (fun r => add_epi32 (a r) (unscale late (b r))) corr) r).toInt

/-- output array; `none` = not written -/
abbrev Out := Nat → Option Int
def put (m : Out) (p : Nat) (v : Option Int) : Out := fun k => if k = p then v else m k
def put4 (m : Out) (p : Nat) (v : Nat → Option Int) : Out :=
  fun k => if p ≤ k ∧ k < p+4 then v (k-p) else m k

/-- `slice`'s loops with their pointer bumps: `while (rows>=4) {tile; w+=4*stride; rows-=4; y+=4;}`
    then `for (i<rows) y[i] = row(w+i*(d/2))`. T and R are the tile and row kernels. -/
def tiles (T : Nat → Nat → Option Int) (R : Nat → Option Int) (h : Nat) :
    (rows : Nat) → (w y : Nat) → Out → Out
  | n+4, w, y, m => tiles T R h n (w + 4*h) (y+4) (put4 m y (T w))
  | n, w, y, m => fold (fun i m => put m (y+i) (R (w + i*h))) n m

inductive Kind | row | row_late | tile4 | late4 | pack4
def Kind.packed : Kind → Bool | .pack4 => true | _ => false

/-- `slice(k,w+base,x,y+y0,rows,d,corr)`. stride(k,d)=d/2 for all these kinds. -/
def slice (k : Kind) (w x : Nat → BitVec 8) (d : Nat) (corr : Int) (rows base y0 : Nat) (m : Out) : Out :=
  let h := d/2
  match k with
  | .row => fold (fun i m => put m (y0+i) (row false w x (base + i*h) d corr)) rows m
  | .row_late => fold (fun i m => put m (y0+i) (row true w x (base + i*h) d corr)) rows m
  | .tile4 => tiles (fun b => tile false false w x b d corr) (fun b => row false w x b d corr) h rows base y0 m
  | .late4 => tiles (fun b => tile true false w x b d corr) (fun b => row false w x b d corr) h rows base y0 m
  | .pack4 => tiles (fun b => tile true true w x b d corr) (fun b => row false w x b d corr) h rows base y0 m

def tBegin (rows n t : Nat) : Nat := (rows/4*t/n)*4
def tEnd (rows n t : Nat) : Nat := if t+1 = n then rows else (rows/4*(t+1)/n)*4

/-- One OpenMP thread's part of `run`. -/
def thread (k : Kind) (w x : Nat → BitVec 8) (d rows n t : Nat) (m : Out) : Out :=
  if tEnd rows n t > tBegin rows n t then
    slice k w x d (correction x d) (tEnd rows n t - tBegin rows n t)
      (tBegin rows n t * (d/2)) (tBegin rows n t) m
  else m

/-- `run` with the threads finishing in any order -/
def run (k : Kind) (w x : Nat → BitVec 8) (d rows n : Nat) (order : List Nat) (m : Out) : Out :=
  order.foldl (fun m t => thread k w x d rows n t m) m

/-- `_mm256_storeu_si256(dst+off, r)` -/
def storeu (m : Nat → BitVec 8) (off : Nat) (r : Reg) : Nat → BitVec 8 :=
  fun k => if off ≤ k ∧ k < off+32 then r (k-off) else m k

/-- body of pack's outer loop for tile t (i = 4t), PACK4 case; state is (memory, p) -/
def packTile (src : Nat → BitVec 8) (d t : Nat) (m : Nat → BitVec 8) : Nat → BitVec 8 :=
  (fold (fun b s => fold (fun r (s : (Nat → BitVec 8) × Nat) =>
      (storeu s.1 s.2 (loadu src ((4*t+r)*(d/2) + 32*b)), s.2+32)) 4 s)
    ((d/2+31)/32) (m, 4*t*(d/2))).1

/-- `pack(PACK4,dst,src,rows,d)` with tiles done in any order, then the memcpy of the tail -/
def pack (src : Nat → BitVec 8) (d rows : Nat) (order : List Nat) (m : Nat → BitVec 8) :
    Nat → BitVec 8 :=
  let full := rows/4*4
  let m := order.foldl (fun m t => packTile src d t m) m
  if rows ≠ full then
    fun k => if full*(d/2) ≤ k ∧ k < full*(d/2) + (rows-full)*(d/2)
             then src (full*(d/2) + (k - full*(d/2))) else m k
  else m

/-! ## 3. Accumulation across the row -/

/-- the four products VPDPBUSD adds to dword i -/
def q (a b : Reg) (i : Nat) : Int :=
  ((a (4*i)).toNat : Int) * (b (4*i)).toInt + ((a (4*i+1)).toNat : Int) * (b (4*i+1)).toInt +
  ((a (4*i+2)).toNat : Int) * (b (4*i+2)).toInt + ((a (4*i+3)).toNat : Int) * (b (4*i+3)).toInt

theorem zero32 (i : Nat) : get32 setzero i = BitVec.ofInt 32 0 := by simp [get32, get16, setzero]

/-- PROPERTY: a running accumulator holds the exact sum modulo 2^32, for any number of blocks. -/
theorem acc_lane (u v : Nat → Reg) (n i : Nat) :
    get32 (fold (fun b a => dpbusd a (u b) (v b)) n setzero) i =
      BitVec.ofInt 32 (sum n fun b => q (u b) (v b) i) := by
  induction n with
  | zero => exact zero32 i
  | succ n ih => simp only [fold, sum]; rw [dpbusd, get32_mk32, ih, ← BitVec.ofInt_add]; rfl

/-- the four accumulators of a tile are independent -/
theorem fold_row (f : Nat → Nat → Reg → Reg) (n r : Nat) (z : Reg) :
    fold (fun b (a : Nat → Reg) => fun r => f b r (a r)) n (fun _ => z) r = fold (fun b a => f b r a) n z := by
  induction n with
  | zero => rfl
  | succ n ih => simp only [fold]; rw [ih]

theorem sum_add (n) (f g : Nat → Int) : (sum n fun i => f i + g i) = sum n f + sum n g := by
  induction n with
  | zero => rfl
  | succ n ih => simp only [sum]; rw [ih]; omega
theorem sum_mul (n) (c : Int) (f : Nat → Int) : (sum n fun i => c * f i) = c * sum n f := by
  induction n with
  | zero => simp [sum]
  | succ n ih => simp only [sum]; rw [ih, Int.mul_add]
theorem sum_swap (m n) (f : Nat → Nat → Int) :
    (sum m fun i => sum n fun b => f b i) = sum n fun b => sum m (f b) := by
  induction n with
  | zero => induction m with
    | zero => rfl
    | succ m ih => simp only [sum] at ih ⊢; rw [ih]; rfl
  | succ n ih => simp only [sum]; rw [sum_add, ih]

theorem loNib_val (v : Reg) (k : Nat) : (loNib v k).toNat = (v k).toNat % 16 := and15 _
theorem hiNib_shift (v : Reg) (k : Nat) : (hiNib false v k).toNat = (v k).toNat / 16 := by
  have e : loadu v 0 = v := by funext k; simp [loadu]
  have := hi_nib v k
  rw [hi, e] at this; exact this
theorem andnot15 : ∀ b : BitVec 8, (~~~15#8 &&& b).toNat = 16 * (b.toNat / 16) := by decide
/-- PROPERTY: without the shift the byte is exactly 16 times the high nibble (at most 240). -/
theorem hiNib_late (v : Reg) (k : Nat) : (hiNib true v k).toNat = 16 * ((v k).toNat / 16) := andnot15 _

/-- bytes and activations of block b, given the row's bytes W -/
def bw (W : Nat → BitVec 8) (b : Nat) : Nat → BitVec 8 := fun k => W (32*b+k)
def bx (x : Nat → BitVec 8) (b : Nat) : Nat → BitVec 8 := fun k => x (64*b+k)
def Lq (W x : Nat → BitVec 8) (b i : Nat) : Int :=
  L (bw W b) (bx x b) (4*i) + L (bw W b) (bx x b) (4*i+1) + L (bw W b) (bx x b) (4*i+2) + L (bw W b) (bx x b) (4*i+3)
def Hq (W x : Nat → BitVec 8) (b i : Nat) : Int :=
  H (bw W b) (bx x b) (4*i) + H (bw W b) (bx x b) (4*i+1) + H (bw W b) (bx x b) (4*i+2) + H (bw W b) (bx x b) (4*i+3)

theorem q_lo (W x : Nat → BitVec 8) (v : Reg) (b i : Nat) (hi : i < 8)
    (hv : ∀ k, k < 32 → v k = W (32*b+k)) : q (loNib v) (loadu x (64*b)) i = Lq W x b i := by
  simp only [q, loNib_val, loadu, Lq, L, bw, bx]
  rw [hv _ (by omega), hv _ (by omega), hv _ (by omega), hv _ (by omega)]
theorem q_hi (W x : Nat → BitVec 8) (v : Reg) (b i : Nat) (hi : i < 8)
    (hv : ∀ k, k < 32 → v k = W (32*b+k)) : q (hiNib false v) (loadu x (64*b+32)) i = Hq W x b i := by
  simp only [q, hiNib_shift, loadu, Hq, H, bw, bx, Nat.add_assoc]
  rw [hv _ (by omega), hv _ (by omega), hv _ (by omega), hv _ (by omega)]
theorem q_late (W x : Nat → BitVec 8) (v : Reg) (b i : Nat) (hi : i < 8)
    (hv : ∀ k, k < 32 → v k = W (32*b+k)) : q (hiNib true v) (loadu x (64*b+32)) i = 16 * Hq W x b i := by
  simp only [q, hiNib_late, loadu, Hq, H, bw, bx, Nat.add_assoc, Int.natCast_mul, Int.mul_assoc]
  rw [hv _ (by omega), hv _ (by omega), hv _ (by omega), hv _ (by omega)]
  omega

theorem Lq_bound (W x b i) : -7680 ≤ Lq W x b i ∧ Lq W x b i ≤ 7620 := by
  have := L_bound (bw W b) (bx x b) (4*i); have := L_bound (bw W b) (bx x b) (4*i+1)
  have := L_bound (bw W b) (bx x b) (4*i+2); have := L_bound (bw W b) (bx x b) (4*i+3)
  unfold Lq; omega
theorem Hq_bound (W x b i) : -7680 ≤ Hq W x b i ∧ Hq W x b i ≤ 7620 := by
  have := H_bound (bw W b) (bx x b) (4*i); have := H_bound (bw W b) (bx x b) (4*i+1)
  have := H_bound (bw W b) (bx x b) (4*i+2); have := H_bound (bw W b) (bx x b) (4*i+3)
  unfold Hq; omega

/-- PROPERTY: arithmetic shift undoes the factor 16 exactly while 16z fits in int32. -/
theorem srai_exact (z : Int) (h : -2147483648 ≤ 16*z ∧ 16*z ≤ 2147483647) :
    (BitVec.ofInt 32 (16*z)).sshiftRight 4 = BitVec.ofInt 32 z := by
  apply BitVec.eq_of_toInt_eq
  rw [BitVec.toInt_sshiftRight, toInt32 _ h, toInt32 z (by omega), Int.shiftRight_eq_div_pow]
  omega
/-- ... and really needs that bound: at 2^31 the late kernels would be wrong. -/
theorem srai_needs_bound :
    (BitVec.ofInt 32 (16*134217728)).sshiftRight 4 ≠ BitVec.ofInt 32 134217728 := by decide

/-- dword i of (a + b) after the whole row -/
def tot (W x : Nat → BitVec 8) (B i : Nat) : Int := sum B (Lq W x · i) + sum B (Hq W x · i)

theorem lanes (late : Bool) (W x : Nat → BitVec 8) (v : Nat → Reg) (B : Nat) (hB : B ≤ 128)
    (hv : ∀ b, b < B → ∀ k, k < 32 → v b k = W (32*b+k)) (i : Nat) (hi : i < 8) :
    get32 (add_epi32 (fold (fun b a => dpbusd a (loNib (v b)) (loadu x (64*b))) B setzero)
      (unscale late (fold (fun b a => dpbusd a (hiNib late (v b)) (loadu x (64*b+32))) B setzero))) i
    = BitVec.ofInt 32 (tot W x B i) := by
  have hl := sum_congr B _ _ fun b hb => q_lo W x (v b) b i hi (hv b hb)
  rw [add_epi32, get32_mk32, acc_lane, hl, tot, BitVec.ofInt_add]
  congr 1
  cases late with
  | false =>
    have hh := sum_congr B _ _ fun b hb => q_hi W x (v b) b i hi (hv b hb)
    simp only [unscale, Bool.false_eq_true, ite_false]; rw [acc_lane, hh]
  | true =>
    have hh := sum_congr B _ _ fun b hb => q_late W x (v b) b i hi (hv b hb)
    have bd := sum_bound B (Hq W x · i) (-7680) 7620 (fun b _ => Hq_bound W x b i)
    simp only [unscale, ite_true]; rw [srai_epi32, get32_mk32, acc_lane, hh, sum_mul, srai_exact _ (by omega)]

/-! ## 4. Reductions -/

theorem ext32 (r : Reg) (i : Nat) : get32 (extracti128_1 r) i = get32 r (4+i) := by
  simp only [get32, get16, extracti128_1]; congr 2 <;> congr 1 <;> omega

/-- PROPERTY: finish() puts the total of accumulator r, minus corr, into y[r]. -/
theorem finish_ok (a : Nat → Reg) (z : Nat → Nat → Int) (corr : Int)
    (h : ∀ r, r < 4 → ∀ i, i < 8 → get32 (a r) i = BitVec.ofInt 32 (z r i)) (r : Nat) (hr : r < 4)
    (hb : -2147483648 ≤ sum 8 (z r) - corr ∧ sum 8 (z r) - corr ≤ 2147483647) :
    (get32 (finish a corr) r).toInt = sum 8 (z r) - corr := by
  have e : get32 (finish a corr) r = BitVec.ofInt 32 (sum 8 (z r) - corr) := by
    simp only [finish, sub_epi32, add_epi32, hadd256, set1_epi32, castLow128, ext32, get32_mk32]
    have : r = 0 ∨ r = 1 ∨ r = 2 ∨ r = 3 := by omega
    rcases this with rfl | rfl | rfl | rfl <;>
    · simp (config := {decide := true}) only [ite_true, ite_false, Nat.reduceMul, Nat.reduceAdd,
        Nat.reduceDiv, Nat.reduceMod, Nat.reduceSub, h, ← BitVec.ofInt_add, ← ofInt_sub']
      congr 1; simp only [sum]; omega
  rw [e, toInt32 _ hb]

/-! ## 5. Row totals and the shared correction -/

def rowRaw (W x : Nat → BitVec 8) (B : Nat) : Int := sum B fun b => rawSum (bw W b) (bx x b)
def rowCorr (x : Nat → BitVec 8) (B : Nat) : Int := sum B fun b => corrOf (bx x b)
def rowDot (W x : Nat → BitVec 8) (B : Nat) : Int := sum B fun b => blockSpec (bw W b) (bx x b)

theorem tot_sum (W x B) : sum 8 (tot W x B) = rowRaw W x B := by
  show (sum 8 fun i => sum B (Lq W x · i) + sum B (Hq W x · i)) = _
  rw [sum_add, sum_swap 8 B (Lq W x), sum_swap 8 B (Hq W x), ← sum_add]
  apply sum_congr; intro b _
  rw [← sum_add, ← rawLane_sum]; rfl

/-- PROPERTY: one correction for the whole row replaces the per-block ones. -/
theorem row_offset (W x B) : rowDot W x B = rowRaw W x B - rowCorr x B := by
  induction B with
  | zero => rfl
  | succ B ih =>
    simp only [rowDot, rowRaw, rowCorr, sum] at ih ⊢; rw [ih, offset_correction]; omega

theorem rowRaw_bound (W x) (B : Nat) : (B:Int) * (-122880) ≤ rowRaw W x B ∧ rowRaw W x B ≤ B * 121920 :=
  sum_bound B _ _ _ fun _ _ => rawSum_bound _ _
theorem rowCorr_bound (x) (B : Nat) : (B:Int) * (-65536) ≤ rowCorr x B ∧ rowCorr x B ≤ B * 65024 :=
  sum_bound B _ _ _ fun _ _ => corr_bound _
theorem rowDot_bound (W x) (B : Nat) : (B:Int) * (-65024) ≤ rowDot W x B ∧ rowDot W x B ≤ B * 65536 :=
  sum_bound B _ _ _ fun _ _ => blockSpec_bound _ _

/-- PROPERTY: `correction(x,d)` is 8 times the sum of all activations. -/
theorem correction_ok (x : Nat → BitVec 8) (B : Nat) (hB : B ≤ 128) :
    correction x (64*B) = rowCorr x B := by
  have it : (64*B+31)/32 = 2*B := by omega
  have e8 : (((8#8 : BitVec 8).toNat : Nat) : Int) = 8 := by decide
  have s8 : (sum 8 fun i => sum (2*B) fun h => q (set1_epi8 8#8) (loadu x (32*h)) i) = rowCorr x B := by
    rw [sum_swap, rowCorr]
    have two : ∀ (g : Nat → Int) n, sum (2*n) g = sum n fun b => g (2*b) + g (2*b+1) := by
      intro g n
      induction n with
      | zero => rfl
      | succ n ih => rw [Nat.mul_succ]; simp only [sum]; rw [ih]; omega
    rw [two]; apply sum_congr; intro b _
    have o : ∀ k, 32*(2*b)+k = 64*b+k := by omega
    have o' : ∀ k, 32*(2*b+1)+k = 64*b+(32+k) := by omega
    simp only [sum]
    simp only [q, set1_epi8, e8, loadu, o, o', corrOf, bx]
    simp only [sum, Nat.reduceMul, Nat.reduceAdd, Nat.add_zero]; omega
  have bd := rowCorr_bound x B
  rw [correction, it, ← s8]
  apply hsum_ofInt
  · intro i _; exact acc_lane _ _ _ _
  · rw [s8]; omega

theorem iters64 (B : Nat) : iters (64*B) = B := by unfold iters; omega

/-- PROPERTY: row / row_late return the exact row dot product, with no int overflow. -/
theorem row_ok (late : Bool) (w x : Nat → BitVec 8) (base B : Nat) (hB : B ≤ 128) :
    row late w x base (64*B) (rowCorr x B) = some (rowDot (fun k => w (base+k)) x B) := by
  have b1 := rowRaw_bound (fun k => w (base+k)) x B
  have b2 := rowDot_bound (fun k => w (base+k)) x B
  have key := hsum_ofInt _ _ (lanes late (fun k => w (base+k)) x
    (fun b => loadu w (base + 64*b/2)) B hB
    (fun b _ k _ => by show w _ = w _; congr 1; omega)) (by rw [tot_sum]; omega)
  simp only [row, iters64]
  rw [key, tot_sum, ← row_offset, chk_ok _ (by omega)]

/-- PROPERTY: tile kernels, for any placement of blocks that `v` loads correctly. -/
theorem tile_ok (late packed : Bool) (w x : Nat → BitVec 8) (base B : Nat) (hB : B ≤ 128)
    (W : Nat → Nat → BitVec 8)
    (hw : ∀ r, r < 4 → ∀ b, b < B → ∀ k, k < 32 → w (base + tileOff packed (64*B) b r + k) = W r (32*b+k))
    (r : Nat) (hr : r < 4) :
    tile late packed w x base (64*B) (rowCorr x B) r = some (rowDot (W r) x B) := by
  have b2 := rowDot_bound (W r) x B
  simp only [tile, iters64]
  congr 1
  rw [finish_ok _ (fun r => tot (W r) x B) _ _ r hr]
  · rw [tot_sum, ← row_offset]
  · rw [tot_sum, ← row_offset]; omega
  · intro r hr i hi
    rw [fold_row (fun b r a => dpbusd a (loNib (loadu w (base + tileOff packed (64*B) b r))) (loadu x (64*b))),
      fold_row (fun b r a => dpbusd a (hiNib late (loadu w (base + tileOff packed (64*B) b r))) (loadu x (64*b+32)))]
    exact lanes late (W r) x (fun b => loadu w (base + tileOff packed (64*B) b r)) B hB
      (fun b hb k hk => hw r hr b hb k hk) i hi

/-- native row i of the weight buffer -/
def nat (w : Nat → BitVec 8) (B i : Nat) : Nat → BitVec 8 := fun k => w (i*(32*B)+k)

theorem dot_rowDot (w x : Nat → BitVec 8) (B i : Nat) :
    dot w x (64*B) i = rowDot (nat w B i) x B := by
  unfold dot; rw [sum_block]
  apply sum_congr; intro b _
  apply sum_congr; intro k hk
  have e1 : (64*b+k)/64 = b := by omega
  have e2 : (64*b+k)%64 = k := by omega
  have e3 : 64*B/2 = 32*B := by omega
  simp only [weight, e1, e2, e3, bx, Nat.add_assoc]
  rfl

/-! ## 6. slice: tiling, remainder rows, pointer bumps, and no stray writes -/

theorem fold_put (y : Nat) (f : Nat → Option Int) (n : Nat) (m : Out) (p : Nat) :
    fold (fun i m => put m (y+i) (f i)) n m p = if y ≤ p ∧ p < y+n then f (p-y) else m p := by
  induction n with
  | zero => simp only [fold]; rw [ite_eq_right (by omega)]
  | succ n ih =>
    simp only [fold, put]
    by_cases e : p = y+n
    · rw [ite_eq_left e, ite_eq_left (by omega)]; congr 1; omega
    · rw [ite_eq_right e, ih]
      by_cases c : y ≤ p ∧ p < y+n
      · rw [ite_eq_left c, ite_eq_left (by omega)]
      · rw [ite_eq_right c, ite_eq_right (by omega)]

/-- Row j of the slice is written once with the right source; nothing else is touched. -/
theorem tiles_ok (T R) (h : Nat) (rows w y : Nat) (m : Out) (p : Nat) :
    tiles T R h rows w y m p =
      if y ≤ p ∧ p < y+rows then
        (if p-y < rows/4*4 then T (w + (p-y)/4*(4*h)) ((p-y)%4)
         else R (w + rows/4*(4*h) + (p-y-rows/4*4)*h))
      else m p := by
  induction rows using Nat.strongRecOn generalizing w y m with
  | _ rows ih =>
  by_cases c : rows < 4
  · have t : tiles T R h rows w y m = fold (fun i m => put m (y+i) (R (w + i*h))) rows m := by
      match rows, c with
      | 0, _ => rfl
      | 1, _ => rfl
      | 2, _ => rfl
      | 3, _ => rfl
    have z : rows/4 = 0 := by omega
    rw [t, fold_put y (fun i => R (w + i*h)), z]
    simp
  · obtain ⟨n, rfl⟩ : ∃ n, rows = n+4 := ⟨rows-4, by omega⟩
    rw [show tiles T R h (n+4) w y m = tiles T R h n (w+4*h) (y+4) (put4 m y (T w)) by rw [tiles]]
    rw [ih n (by omega)]
    have z : (n+4)/4 = n/4+1 := by omega
    by_cases c1 : y+4 ≤ p ∧ p < y+4+n
    · have z2 : (p-y)/4 = (p-(y+4))/4+1 := by omega
      have z3 : (p-y)%4 = (p-(y+4))%4 := by omega
      rw [ite_eq_left c1, ite_eq_left (show y ≤ p ∧ p < y+(n+4) by omega), z, z2, z3,
        Nat.add_mul ((p-(y+4))/4) 1 (4*h), Nat.add_mul (n/4) 1 (4*h), Nat.one_mul]
      by_cases c2 : p-(y+4) < n/4*4
      · rw [ite_eq_left c2, ite_eq_left (by omega)]; congr 1; omega
      · rw [ite_eq_right c2, ite_eq_right (by omega)]
        have z4 : p-(y+4)-n/4*4 = p-y-(n/4+1)*4 := by omega
        rw [z4]; congr 1; omega
    · rw [ite_eq_right c1]; unfold put4
      by_cases c2 : y ≤ p ∧ p < y+4
      · have z2 : (p-y)/4 = 0 := by omega
        have z3 : (p-y)%4 = p-y := by omega
        rw [ite_eq_left c2, ite_eq_left (by omega), ite_eq_left (by omega), z2, z3]; simp
      · rw [ite_eq_right c2, ite_eq_right (by omega)]

/-- How the buffer handed to `run` holds native row i: directly, or in pack4 order. -/
def Holds (k : Kind) (buf w : Nat → BitVec 8) (B rows : Nat) : Prop :=
  if k.packed then
    (∀ t r b c, 4*t+4 ≤ rows → r < 4 → b < B → c < 32 →
      buf (t*(128*B) + 128*b + 32*r + c) = w ((4*t+r)*(32*B) + 32*b + c)) ∧
    (∀ i c, rows/4*4 ≤ i → i < rows → c < 32*B → buf (i*(32*B)+c) = w (i*(32*B)+c))
  else buf = w

theorem rowDot_congr (U V x : Nat → BitVec 8) (B : Nat) (h : ∀ c, c < 32*B → U c = V c) :
    rowDot U x B = rowDot V x B := by
  apply sum_congr; intro b hb
  apply sum_congr; intro j hj
  simp only [nib, bw]
  by_cases c : j < 32
  · rw [ite_eq_left c, ite_eq_left c, h _ (by omega)]
  · rw [ite_eq_right c, ite_eq_right c, h _ (by omega)]

/-- A slice starting on a tile boundary and ending on one (or at the last row) is right. -/
theorem slice_ok (k : Kind) (buf w x : Nat → BitVec 8) (B rows s e : Nat) (hB : B ≤ 128)
    (hh : Holds k buf w B rows) (hs : s % 4 = 0) (he : e % 4 = 0 ∨ e = rows) (hse : s ≤ e) (her : e ≤ rows)
    (m : Out) (p : Nat) :
    slice k buf x (64*B) (rowCorr x B) (e-s) (s*(64*B/2)) s m p =
      if s ≤ p ∧ p < e then some (dot w x (64*B) p) else m p := by
  have h2 : 64*B/2 = 32*B := by omega
  have cond : (s ≤ p ∧ p < s+(e-s)) ↔ (s ≤ p ∧ p < e) := by omega
  -- native addressing
  have adr : ∀ i, s*(32*B) + i*(32*B) = (s+i)*(32*B) := fun i => (Nat.add_mul ..).symm
  have adr4 : ∀ i, i*(4*(32*B)) = (i*4)*(32*B) := fun i => by rw [Nat.mul_assoc]
  rw [dot_rowDot]
  have rowcase : ∀ late, buf = w → s ≤ p →
      row late buf x (s*(32*B) + (p-s)*(32*B)) (64*B) (rowCorr x B) = some (rowDot (nat w B p) x B) := by
    intro late hw h1; subst hw
    rw [row_ok late buf x _ B hB, adr, show s+(p-s) = p by omega]; rfl
  have tilecase : ∀ late, buf = w → s ≤ p →
      tile late false buf x (s*(32*B) + (p-s)/4*(4*(32*B))) (64*B) (rowCorr x B) ((p-s)%4) =
        some (rowDot (nat w B p) x B) := by
    intro late hw h1; subst hw
    rw [tile_ok late false buf x _ B hB (fun r => nat buf B (s+(p-s)/4*4+r)) _ _ (by omega),
      show s+(p-s)/4*4+(p-s)%4 = p by omega]
    intro r _ b _ c _
    simp only [nat, tileOff, h2, Bool.false_eq_true, ite_false, adr4, adr]
    rw [Nat.add_mul (s+(p-s)/4*4) r]; congr 1; omega
  have tailcase : buf = w → s ≤ p → ¬ (p-s < (e-s)/4*4) →
      row false buf x (s*(32*B) + (e-s)/4*(4*(32*B)) + (p-s-(e-s)/4*4)*(32*B)) (64*B) (rowCorr x B) =
        some (rowDot (nat w B p) x B) := by
    intro hw h1 h3; subst hw
    rw [row_ok false buf x _ B hB, adr4, adr, ← Nat.add_mul,
      show s+(e-s)/4*4+(p-s-(e-s)/4*4) = p by omega]; rfl
  cases k with
  | row | row_late =>
    have hw : buf = w := hh
    simp only [slice, h2]
    rw [fold_put s (fun i => row _ buf x (s*(32*B) + i*(32*B)) (64*B) (rowCorr x B))]
    simp only [cond]
    split
    · rename_i c; exact rowcase _ hw c.1
    · rfl
  | tile4 | late4 =>
    have hw : buf = w := hh
    simp only [slice, h2]
    rw [tiles_ok]
    simp only [cond]
    split
    · rename_i c
      split
      · exact tilecase _ hw c.1
      · rename_i c2; exact tailcase hw c.1 c2
    · rfl
  | pack4 =>
    obtain ⟨hp, ht⟩ := (hh : (_ ∧ _))
    simp only [slice, h2]
    rw [tiles_ok]
    simp only [cond]
    split
    · rename_i c
      split
      · rename_i c2
        have g : s/4*4 = s := by omega
        rw [tile_ok true true buf x _ B hB (fun r => nat w B (4*(s/4+(p-s)/4)+r)) _ _ (by omega),
          show 4*(s/4+(p-s)/4)+(p-s)%4 = p by omega]
        intro r hr b hb c hc
        have a : s*(32*B) + (p-s)/4*(4*(32*B)) = (s/4+(p-s)/4)*(128*B) := by
          rw [adr4, adr, show s+(p-s)/4*4 = (s/4+(p-s)/4)*4 by omega, Nat.mul_assoc]; congr 1; omega
        have := hp (s/4+(p-s)/4) r b c (by omega) hr hb hc
        simp only [tileOff, ite_true, nat, a]
        rw [show 2*(64*b)+r*32 = 128*b+32*r by omega, ← Nat.add_assoc, this, Nat.add_assoc]
      · rename_i c2
        rw [row_ok false buf x _ B hB, adr4, adr, ← Nat.add_mul,
          show s+(e-s)/4*4+(p-s-(e-s)/4*4) = p by omega]
        congr 1
        apply rowDot_congr; intro c' hc'
        exact ht p c' (by omega) (by omega) hc'
    · rfl

/-! ## 7. Thread slicing -/

theorem tBegin_mod (rows n t) : tBegin rows n t % 4 = 0 := by unfold tBegin; omega
theorem tEnd_mod (rows n t) : tEnd rows n t % 4 = 0 ∨ tEnd rows n t = rows := by
  unfold tEnd; split
  · exact .inr rfl
  · left; omega
theorem quota_le (T n t : Nat) (h : t ≤ n) : T*t/n ≤ T := by
  apply Nat.div_le_of_le_mul; rw [Nat.mul_comm n]; exact Nat.mul_le_mul_left _ h
theorem tEnd_le (rows n t) (h : t < n) : tEnd rows n t ≤ rows := by
  unfold tEnd; split
  · omega
  · have := quota_le (rows/4) n (t+1) (by omega); omega
theorem quota_mono (T n s t : Nat) (h : s ≤ t) : T*s/n ≤ T*t/n :=
  Nat.div_le_div_right (Nat.mul_le_mul_left _ h)
theorem tBegin_le_tEnd (rows n t) (h : t < n) : tBegin rows n t ≤ tEnd rows n t := by
  unfold tEnd tBegin
  have := quota_le (rows/4) n t (by omega)
  have := quota_mono (rows/4) n t (t+1) (by omega)
  split <;> omega

/-- PROPERTY: every row belongs to some thread ... -/
theorem slices_cover (rows n i : Nat) (hn : 0 < n) (hi : i < rows) :
    ∃ t, t < n ∧ tBegin rows n t ≤ i ∧ i < tEnd rows n t := by
  have H : ∀ m, m < n → tBegin rows n m ≤ i ∨ ∃ t, t < m ∧ tBegin rows n t ≤ i ∧ i < tEnd rows n t := by
    intro m
    induction m with
    | zero => intro _; left; simp [tBegin]
    | succ m ih =>
      intro hm
      rcases ih (by omega) with h | ⟨t, h1, h2⟩
      · by_cases c : i < tEnd rows n m
        · exact .inr ⟨m, by omega, h, c⟩
        · left
          have : tEnd rows n m = tBegin rows n (m+1) := by
            unfold tEnd tBegin; rw [ite_eq_right (by omega)]
          omega
      · exact .inr ⟨t, by omega, h2⟩
  rcases H (n-1) (by omega) with h | ⟨t, h1, h2⟩
  · refine ⟨n-1, by omega, h, ?_⟩
    unfold tEnd; rw [ite_eq_left (by omega)]; exact hi
  · exact ⟨t, by omega, h2⟩

/-- ... and to only one, so no two threads write the same y[i]. -/
theorem slices_disjoint (rows n s t i : Nat) (hst : s < t) (ht : t < n)
    (h1 : i < tEnd rows n s) (h2 : tBegin rows n t ≤ i) : False := by
  have := quota_mono (rows/4) n (s+1) t hst
  unfold tEnd at h1; rw [ite_eq_right (by omega)] at h1; unfold tBegin at h2; omega

/-- the unsigned products in `run` cannot wrap (n < 2^19 threads) -/
theorem slicing_no_wrap (rows n t : Nat) (hr : rows ≤ 32768) (hn : n < 524288) (ht : t < n) :
    rows/4*(t+1) < 4294967296 := by
  have : rows/4*(t+1) ≤ 8192*524287 := Nat.mul_le_mul (by omega) (by omega)
  omega

/-- MAIN THEOREM. `run` on a buffer that holds w, for any thread count n and any completion order. -/
theorem run_ok (k : Kind) (buf w x : Nat → BitVec 8) (d rows n : Nat) (order : List Nat) (m : Out)
    (h64 : d % 64 = 0) (hd : d ≤ 8192) (hn : 0 < n) (hh : Holds k buf w (d/64) rows)
    (hall : ∀ t, t ∈ order ↔ t < n) (i : Nat) :
    run k buf x d rows n order m i = if i < rows then some (dot w x d i) else m i := by
  obtain ⟨B, rfl⟩ : ∃ B, d = 64*B := ⟨d/64, by omega⟩
  rw [show 64*B/64 = B by omega] at hh
  have hB : B ≤ 128 := by omega
  have one : ∀ t, t < n → ∀ m, thread k buf x (64*B) rows n t m i =
      if tBegin rows n t ≤ i ∧ i < tEnd rows n t then some (dot w x (64*B) i) else m i := by
    intro t ht m
    unfold thread; rw [correction_ok x B hB]
    split
    · exact slice_ok k buf w x B rows _ _ hB hh (tBegin_mod ..) (tEnd_mod ..)
        (tBegin_le_tEnd _ _ _ ht) (tEnd_le _ _ _ ht) m i
    · rw [ite_eq_right (by omega)]
  by_cases c : i < rows
  · rw [ite_eq_left c]
    obtain ⟨t, ht, hr⟩ := slices_cover rows n i hn c
    have keep : ∀ (l : List Nat) (m : Out), (∀ t ∈ l, t < n) →
        (m i = some (dot w x (64*B) i) ∨ t ∈ l) →
        l.foldl (fun m t => thread k buf x (64*B) rows n t m) m i = some (dot w x (64*B) i) := by
      intro l
      induction l with
      | nil => intro m _ h; simpa using h
      | cons a l ih =>
        intro m hl h
        rw [List.foldl_cons]
        apply ih _ (fun t h => hl t (by simp [h]))
        rw [one a (hl a (by simp))]
        by_cases ca : tBegin rows n a ≤ i ∧ i < tEnd rows n a
        · left; rw [ite_eq_left ca]
        · rw [ite_eq_right ca]
          rcases h with h | h
          · exact .inl h
          · rcases List.mem_cons.mp h with h | h
            · subst h; exact absurd hr ca
            · exact .inr h
    exact keep order m (fun t h => (hall t).1 h) (.inr ((hall t).2 ht))
  · rw [ite_eq_right c]
    have keep : ∀ (l : List Nat) (m : Out), (∀ t ∈ l, t < n) →
        l.foldl (fun m t => thread k buf x (64*B) rows n t m) m i = m i := by
      intro l
      induction l with
      | nil => intro m _; rfl
      | cons a l ih =>
        intro m hl
        have := tEnd_le rows n a (hl a (by simp))
        rw [List.foldl_cons, ih _ (fun t h => hl t (by simp [h])), one a (hl a (by simp)), ite_eq_right (by omega)]
    exact keep order m (fun t h => (hall t).1 h)

/-! ## 8. pack -/

/-- what byte k of the packed area must contain -/
def G (src : Nat → BitVec 8) (B k : Nat) : BitVec 8 :=
  src ((4*(k/(128*B)) + k%(128*B)%128/32)*(32*B) + 32*(k%(128*B)/128) + k%32)

theorem G_at (src : Nat → BitVec 8) (B t b r c : Nat) (hb : b < B) (hr : r < 4) (hc : c < 32) :
    G src B (t*(128*B) + 128*b + 32*r + c) = src ((4*t+r)*(32*B) + 32*b + c) := by
  have lt : 128*b+32*r+c < 128*B := by omega
  have e : t*(128*B) + 128*b + 32*r + c = 128*b+32*r+c + (128*B)*t := by rw [Nat.mul_comm t]; omega
  have m : (t*(128*B) + 128*b + 32*r + c) % (128*B) = 128*b+32*r+c := by
    rw [e, Nat.add_mul_mod_self_left, Nat.mod_eq_of_lt lt]
  have d : (t*(128*B) + 128*b + 32*r + c) / (128*B) = t := by
    rw [e, Nat.add_mul_div_left _ _ (by omega), Nat.div_eq_of_lt lt]; omega
  have m32 : (t*(128*B) + 128*b + 32*r + c) % 32 = c := by
    have q : t*(128*B) = 32*(t*(4*B)) := by
      rw [show 128*B = 32*(4*B) by omega, Nat.mul_left_comm]
    clear e m d; omega
  unfold G; rw [m, d, m32]
  rw [show (128*b+32*r+c)%128/32 = r by omega, show (128*b+32*r+c)/128 = b by omega]

/-- One tile writes exactly its own range, with the right bytes. -/
theorem packTile_ok (src : Nat → BitVec 8) (B t : Nat) (m : Nat → BitVec 8) (k : Nat) :
    packTile src (64*B) t m k =
      if t*(128*B) ≤ k ∧ k < t*(128*B) + 128*B then G src B k else m k := by
  let P := t*(128*B)
  have h2 : 64*B/2 = 32*B := by omega
  have st : 4*t*(32*B) = P := by
    show _ = t*(128*B); rw [Nat.mul_comm 4 t, Nat.mul_assoc]; congr 1; omega
  -- one store
  have store : ∀ (b r : Nat), b < B → r < 4 → ∀ (s : (Nat → BitVec 8) × Nat),
      s.2 = P+128*b+32*r → (∀ k, s.1 k = if P ≤ k ∧ k < s.2 then G src B k else m k) →
      ∀ k, storeu s.1 s.2 (loadu src ((4*t+r)*(32*B)+32*b)) k =
        if P ≤ k ∧ k < s.2+32 then G src B k else m k := by
    intro b r hb hr s h1 h3 k
    unfold storeu
    by_cases c : s.2 ≤ k ∧ k < s.2+32
    · rw [ite_eq_left c, ite_eq_left (by omega)]
      have := G_at src B t b r (k-s.2) hb hr (by omega)
      rw [show t*(128*B)+128*b+32*r+(k-s.2) = k by show P+_+_+_ = _; omega] at this
      rw [this]; rfl
    · rw [ite_eq_right c, h3 k]
      by_cases c2 : P ≤ k ∧ k < s.2
      · rw [ite_eq_left c2, ite_eq_left (by omega)]
      · rw [ite_eq_right c2, ite_eq_right (by omega)]
  have inner : ∀ b, b < B → ∀ (s : (Nat → BitVec 8) × Nat), s.2 = P+128*b →
      (∀ k, s.1 k = if P ≤ k ∧ k < s.2 then G src B k else m k) → ∀ r, r ≤ 4 →
      let s' := fold (fun r (s : (Nat → BitVec 8) × Nat) =>
        (storeu s.1 s.2 (loadu src ((4*t+r)*(32*B) + 32*b)), s.2+32)) r s
      s'.2 = P+128*b+32*r ∧ ∀ k, s'.1 k = if P ≤ k ∧ k < s'.2 then G src B k else m k := by
    intro b hb s h1 h3 r
    induction r with
    | zero => intro _; exact ⟨by simpa [fold] using h1, h3⟩
    | succ r ih =>
      intro hr
      obtain ⟨i1, i2⟩ := ih (by omega)
      simp only [fold]
      exact ⟨by rw [i1]; omega, store b r hb (by omega) _ i1 i2⟩
  have outer : ∀ n, n ≤ B →
      let s' := fold (fun b s => fold (fun r (s : (Nat → BitVec 8) × Nat) =>
        (storeu s.1 s.2 (loadu src ((4*t+r)*(32*B) + 32*b)), s.2+32)) 4 s) n (m, P)
      s'.2 = P+128*n ∧ ∀ k, s'.1 k = if P ≤ k ∧ k < s'.2 then G src B k else m k := by
    intro n
    induction n with
    | zero => intro _; exact ⟨rfl, fun k => by show m k = if P ≤ k ∧ k < P then _ else _; exact (ite_eq_right (by omega)).symm⟩
    | succ n ih =>
      intro hn
      obtain ⟨i1, i2⟩ := ih (by omega)
      obtain ⟨j1, j2⟩ := inner n (by omega) _ i1 i2 4 (by omega)
      simp only [fold] at j1 j2 ⊢
      exact ⟨by rw [j1]; omega, j2⟩
  obtain ⟨o1, o2⟩ := outer B (by omega)
  unfold packTile
  rw [h2, show (32*B+31)/32 = B by omega, st, o2 k, o1]

/-- PROPERTY: pack4 output holds w, for any tile completion order. -/
theorem pack_holds (src m : Nat → BitVec 8) (B rows : Nat) (order : List Nat)
    (hall : ∀ t, t ∈ order ↔ t < rows/4) :
    Holds .pack4 (pack src (64*B) rows order m) src B rows := by
  have h2 : 64*B/2 = 32*B := by omega
  have full : rows/4*4*(32*B) = rows/4*(128*B) := by rw [Nat.mul_assoc]; congr 1; omega
  have body : ∀ k t, t < rows/4 → t*(128*B) ≤ k → k < t*(128*B)+128*B →
      order.foldl (fun m t => packTile src (64*B) t m) m k = G src B k := by
    intro k t ht k1 k2
    have keep : ∀ (l : List Nat) (m : Nat → BitVec 8), (m k = G src B k ∨ t ∈ l) →
        l.foldl (fun m t => packTile src (64*B) t m) m k = G src B k := by
      intro l
      induction l with
      | nil => intro m h; simpa using h
      | cons a l ih =>
        intro m h
        rw [List.foldl_cons]; apply ih; rw [packTile_ok]
        by_cases c : a*(128*B) ≤ k ∧ k < a*(128*B)+128*B
        · left; rw [ite_eq_left c]
        · rw [ite_eq_right c]
          rcases h with h | h
          · exact .inl h
          · rcases List.mem_cons.mp h with h | h
            · subst h; exact absurd ⟨k1, k2⟩ c
            · exact .inr h
    exact keep order m (.inr ((hall t).2 ht))
  show (_ ∧ _)
  constructor
  · intro t r b c ht hr hb hc
    have le : (t+1)*(128*B) ≤ rows/4*(128*B) := Nat.mul_le_mul_right _ (by omega)
    rw [Nat.add_mul, Nat.one_mul] at le
    have g := body (t*(128*B)+128*b+32*r+c) t (by omega) (by omega) (by omega)
    rw [G_at src B t b r c hb hr hc] at g
    unfold pack; simp only [h2, full]
    split
    · show (if _ then _ else _) = _; rw [ite_eq_right (by omega)]; exact g
    · exact g
  · intro i c h1 h3 hc
    have a : rows/4*4*(32*B) ≤ i*(32*B) := Nat.mul_le_mul_right _ h1
    have b : (i+1)*(32*B) ≤ rows*(32*B) := Nat.mul_le_mul_right _ h3
    have e : rows*(32*B) = rows/4*4*(32*B) + (rows-rows/4*4)*(32*B) := by
      rw [← Nat.add_mul]; congr 1; omega
    rw [Nat.add_mul, Nat.one_mul] at b
    unfold pack; simp only [h2]
    rw [ite_eq_left (by omega), ite_eq_left (by omega)]; congr 1; omega

/-- pack writes only inside dst[0 .. rows*d/2). -/
theorem pack_frame (src m : Nat → BitVec 8) (B rows : Nat) (order : List Nat)
    (hall : ∀ t ∈ order, t < rows/4) (k : Nat) (hk : rows*(32*B) ≤ k) :
    pack src (64*B) rows order m k = m k := by
  have h2 : 64*B/2 = 32*B := by omega
  have full : rows/4*4*(32*B) = rows/4*(128*B) := by rw [Nat.mul_assoc]; congr 1; omega
  have e : rows*(32*B) = rows/4*4*(32*B) + (rows-rows/4*4)*(32*B) := by
    rw [← Nat.add_mul]; congr 1; omega
  have keep : ∀ (l : List Nat) (m : Nat → BitVec 8), (∀ t ∈ l, t < rows/4) →
      l.foldl (fun m t => packTile src (64*B) t m) m k = m k := by
    intro l
    induction l with
    | nil => intro m _; rfl
    | cons a l ih =>
      intro m hl
      have : (a+1)*(128*B) ≤ rows/4*(128*B) := Nat.mul_le_mul_right _ (hl a (by simp))
      rw [Nat.add_mul, Nat.one_mul] at this
      rw [List.foldl_cons, ih _ (fun t h => hl t (by simp [h])), packTile_ok, ite_eq_right (by omega)]
  unfold pack; simp only [h2]
  split
  · show (if _ then _ else _) = _; rw [ite_eq_right (by omega)]; exact keep order m hall
  · exact keep order m hall

/-! ## 9. Final statements against q4dot.c's scalar matvec -/

/-- row, row_late, tile4, late4 equal scalar matvec on the native buffer. -/
theorem native_equals_scalar (k : Kind) (hk : k.packed = false) (w x : Nat → BitVec 8)
    (d rows n : Nat) (order : List Nat) (m : Out) (h64 : d % 64 = 0) (hd : d ≤ 8192) (hn : 0 < n)
    (hall : ∀ t, t ∈ order ↔ t < n) (i : Nat) (hi : i < rows) :
    run k w x d rows n order m i = matvec Variant.scalar.run w x d i := by
  rw [run_ok k w w x d rows n order m h64 hd hn (by simp [Holds, hk]) hall, ite_eq_left hi,
    matvec_correct .scalar w x d i h64 hd]

/-- pack4 on pack()'s output equals scalar matvec on the original weights. -/
theorem pack4_equals_scalar (w x junk : Nat → BitVec 8) (d rows n : Nat) (order porder : List Nat)
    (m : Out) (h64 : d % 64 = 0) (hd : d ≤ 8192) (hn : 0 < n)
    (hall : ∀ t, t ∈ order ↔ t < n) (hp : ∀ t, t ∈ porder ↔ t < rows/4) (i : Nat) (hi : i < rows) :
    run .pack4 (pack w d rows porder junk) x d rows n order m i = matvec Variant.scalar.run w x d i := by
  have hh := pack_holds w junk (d/64) rows porder hp
  rw [show 64*(d/64) = d by omega] at hh
  rw [run_ok .pack4 _ w x d rows n order m h64 hd hn hh hall, ite_eq_left hi,
    matvec_correct .scalar w x d i h64 hd]

/-- weight loads of a tile stay inside that tile's 4 rows -/
theorem tile_loads_in_bounds (packed : Bool) (B b r k : Nat) (hb : b < B) (hr : r < 4) (hk : k < 32) :
    tileOff packed (64*B) b r + k < 4*(32*B) := by
  have h2 : 64*B/2 = 32*B := by omega
  have : (r+1)*(32*B) ≤ 4*(32*B) := Nat.mul_le_mul_right _ hr
  rw [Nat.add_mul, Nat.one_mul] at this
  unfold tileOff; simp only [h2]; split <;> omega

end Q4.Astra

#print axioms Q4.Astra.acc_lane
#print axioms Q4.Astra.srai_exact
#print axioms Q4.Astra.finish_ok
#print axioms Q4.Astra.correction_ok
#print axioms Q4.Astra.row_offset
#print axioms Q4.Astra.row_ok
#print axioms Q4.Astra.tile_ok
#print axioms Q4.Astra.tiles_ok
#print axioms Q4.Astra.slice_ok
#print axioms Q4.Astra.slices_cover
#print axioms Q4.Astra.slices_disjoint
#print axioms Q4.Astra.slicing_no_wrap
#print axioms Q4.Astra.run_ok
#print axioms Q4.Astra.pack_holds
#print axioms Q4.Astra.pack_frame
#print axioms Q4.Astra.native_equals_scalar
#print axioms Q4.Astra.pack4_equals_scalar
#print axioms Q4.Astra.tile_loads_in_bounds
