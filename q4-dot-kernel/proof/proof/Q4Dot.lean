/-
  Q4Dot.lean : machine-checked model of q4dot.c (core Lean 4 only).
  Run:  lean Q4Dot.lean      (prints the axioms of every headline theorem)

  Modelling choices
  * A 256-bit (or 128-bit) register is its little-endian byte sequence, `Nat → BitVec 8`.
    16/32-bit lane views are little-endian concatenations of those bytes.
  * Every intrinsic is written from Intel's Operation pseudocode, with
    saturation and wraparound explicit.
  * A C `int` operation is `chk`: it yields `none` when the exact result leaves int32
    (undefined behaviour in C). A theorem ending in `= some v` therefore also says that no
    int overflow, no out-of-range corr[] access and no uninitialised corr[] read happened.
-/
namespace Q4

/-! ## 1. Registers and intrinsics -/

abbrev Reg := Nat → BitVec 8

def get16 (r : Reg) (i : Nat) : BitVec 16 := r (2*i+1) ++ r (2*i)
def mk16 (f : Nat → BitVec 16) : Reg := fun k => (f (k/2)).extractLsb' (8*(k%2)) 8
def get32 (r : Reg) (i : Nat) : BitVec 32 := get16 r (2*i+1) ++ get16 r (2*i)
def mk32 (f : Nat → BitVec 32) : Reg :=
  mk16 fun k => (f (k/2)).extractLsb' (16*(k%2)) 16

/-- SaturateSigned16 -/
def satS16 (z : Int) : Int := max (-32768) (min 32767 z)

def loadu (m : Nat → BitVec 8) (off : Nat) : Reg := fun k => m (off + k)
def set1_epi8 (b : BitVec 8) : Reg := fun _ => b
def set1_epi16 (b : BitVec 16) : Reg := mk16 fun _ => b
def setzero : Reg := fun _ => 0#8
def and_si256 (a b : Reg) : Reg := fun k => a k &&& b k
def srli_epi16 (a : Reg) (n : Nat) : Reg := mk16 fun i => get16 a i >>> n
def add_epi16 (a b : Reg) : Reg := mk16 fun i => get16 a i + get16 b i
def sub_epi16 (a b : Reg) : Reg := mk16 fun i => get16 a i - get16 b i
def add_epi32 (a b : Reg) : Reg := mk32 fun i => get32 a i + get32 b i
def sub_epi32 (a b : Reg) : Reg := mk32 fun i => get32 a i - get32 b i
/-- VPMADDUBSW: first operand unsigned bytes, second signed; pair sum saturates. -/
def maddubs (a b : Reg) : Reg := mk16 fun i => BitVec.ofInt 16 (satS16
  (((a (2*i)).toNat : Int) * (b (2*i)).toInt + ((a (2*i+1)).toNat : Int) * (b (2*i+1)).toInt))
/-- VPMADDWD -/
def madd_epi16 (a b : Reg) : Reg := mk32 fun i =>
  (get16 a (2*i)).signExtend 32 * (get16 b (2*i)).signExtend 32 +
  (get16 a (2*i+1)).signExtend 32 * (get16 b (2*i+1)).signExtend 32
/-- VPDPBUSD (non-saturating): four u8*s8 products added to the dword, wrapping. -/
def dpbusd (s a b : Reg) : Reg := mk32 fun i => get32 s i + BitVec.ofInt 32
  (((a (4*i)).toNat : Int) * (b (4*i)).toInt + ((a (4*i+1)).toNat : Int) * (b (4*i+1)).toInt +
   ((a (4*i+2)).toNat : Int) * (b (4*i+2)).toInt + ((a (4*i+3)).toNat : Int) * (b (4*i+3)).toInt)
def castLow128 (a : Reg) : Reg := a
def extracti128_1 (a : Reg) : Reg := fun k => a (16 + k)
/-- 128-bit PHADDD -/
def hadd_epi32 (a b : Reg) : Reg := mk32 fun i =>
  if i < 2 then get32 a (2*i) + get32 a (2*i+1) else get32 b (2*(i-2)) + get32 b (2*(i-2)+1)
def cvtsi128_si32 (a : Reg) : Int := (get32 a 0).toInt

/-! ## 2. C integers, loops, sums -/

def chk (z : Int) : Option Int := if -2147483648 ≤ z ∧ z ≤ 2147483647 then some z else none

/-- `for (i = 0; i < n; i++) body` -/
def loop {α : Type} (body : Nat → α → Option α) : Nat → α → Option α
  | 0, s => some s
  | n+1, s => (loop body n s).bind (body n)

def sum : Nat → (Nat → Int) → Int
  | 0, _ => 0
  | n+1, f => sum n f + f n

/-! ## 3. The kernels, transcribed line by line -/

def lo (w : Nat → BitVec 8) : Reg := and_si256 (loadu w 0) (set1_epi8 15#8)
def hi (w : Nat → BitVec 8) : Reg := and_si256 (srli_epi16 (loadu w 0) 4) (set1_epi8 15#8)

def hsum (a : Reg) : Int :=
  let r := add_epi32 (castLow128 a) (extracti128_1 a)
  let r := hadd_epi32 r r
  let r := hadd_epi32 r r
  cvtsi128_si32 r

abbrev Kernel := (Nat → BitVec 8) → (Nat → BitVec 8) → Int → Option Int

/-- `s += ((int)u - 8) * (int)x` with every int operation checked -/
def step (u : BitVec 8) (x : BitVec 8) (s : Int) : Option Int :=
  (chk ((u.toNat : Int) - 8)).bind fun c => (chk (c * x.toInt)).bind fun p => chk (s + p)

/-- ref_block (and the source text of autovec, which is identical) -/
def scalar : Kernel := fun w x _ =>
  loop (fun i s => (step (w i &&& 15#8) (x i) s).bind (step (w i >>> 4) (x (i+32)))) 32 0

def explicit_avx2 : Kernel := fun w x _ =>
  let x0 := loadu x 0; let x1 := loadu x 32
  let c := set1_epi8 8#8; let one := set1_epi16 1#16
  let p0 := maddubs (lo w) x0; let p1 := maddubs (hi w) x1
  let q0 := maddubs c x0; let q1 := maddubs c x1
  let r := add_epi16 (sub_epi16 p0 q0) (sub_epi16 p1 q1)
  some (hsum (madd_epi16 r one))

def avx_vnni : Kernel := fun w x _ =>
  let x0 := loadu x 0; let x1 := loadu x 32
  let c := set1_epi8 8#8
  let p := dpbusd (dpbusd setzero (lo w) x0) (hi w) x1
  let q := dpbusd (dpbusd setzero c x0) c x1
  some (hsum (sub_epi32 p q))

def avx2_precomputed : Kernel := fun w x corr =>
  let x0 := loadu x 0; let x1 := loadu x 32; let one := set1_epi16 1#16
  chk (hsum (madd_epi16 (add_epi16 (maddubs (lo w) x0) (maddubs (hi w) x1)) one) - corr)

def vnni_precomputed : Kernel := fun w x corr =>
  let x0 := loadu x 0; let x1 := loadu x 32
  chk (hsum (dpbusd (dpbusd setzero (lo w) x0) (hi w) x1) - corr)

/-! ## 4. Specification -/

/-- Unsigned nibble paired with x index j inside a block: byte j low, then byte j-32 high. -/
def nib (w : Nat → BitVec 8) (j : Nat) : Int :=
  if j < 32 then ((w j).toNat % 16 : Nat) else ((w (j-32)).toNat / 16 : Nat)

def blockSpec (w x : Nat → BitVec 8) : Int := sum 64 fun j => (nib w j - 8) * (x j).toInt
def rawSum (w x : Nat → BitVec 8) : Int := sum 64 fun j => nib w j * (x j).toInt
def corrOf (x : Nat → BitVec 8) : Int := 8 * sum 64 fun j => (x j).toInt

/-! ## 5. Lane-view lemmas -/

theorem get16_mk16 (f : Nat → BitVec 16) (i : Nat) : get16 (mk16 f) i = f i := by
  have h1 : (2*i+1)/2 = i := by omega
  have h2 : (2*i+1)%2 = 1 := by omega
  have h3 : (2*i)/2 = i := by omega
  have h4 : (2*i)%2 = 0 := by omega
  simp only [get16, mk16, h1, h2, h3, h4]
  apply BitVec.eq_of_toNat_eq
  have := (f i).isLt
  simp [BitVec.toNat_append, BitVec.extractLsb'_toNat, Nat.shiftRight_eq_div_pow]
  rw [← Nat.shiftLeft_add_eq_or_of_lt (by omega), Nat.shiftLeft_eq]
  omega

theorem get32_mk32 (f : Nat → BitVec 32) (i : Nat) : get32 (mk32 f) i = f i := by
  have h1 : (2*i+1)/2 = i := by omega
  have h2 : (2*i+1)%2 = 1 := by omega
  have h3 : (2*i)/2 = i := by omega
  have h4 : (2*i)%2 = 0 := by omega
  simp only [get32, mk32, get16_mk16, h1, h2, h3, h4]
  apply BitVec.eq_of_toNat_eq
  have := (f i).isLt
  simp [BitVec.toNat_append, BitVec.extractLsb'_toNat, Nat.shiftRight_eq_div_pow]
  rw [← Nat.shiftLeft_add_eq_or_of_lt (by omega), Nat.shiftLeft_eq]
  omega

theorem and15 (b : BitVec 8) : (b &&& 15#8).toNat = b.toNat % 16 := by
  rw [BitVec.toNat_and]; exact Nat.and_two_pow_sub_one_eq_mod b.toNat 4

theorem lo_nib (w) (k : Nat) : (lo w k).toNat = (w k).toNat % 16 := by
  simp only [lo, and_si256, loadu, set1_epi8, and15, Nat.zero_add]

/-- The 16-bit shift drags bits across the byte boundary; the mask removes them. -/
theorem hi_nib (w) (k : Nat) : (hi w k).toNat = (w k).toNat / 16 := by
  simp only [hi, and_si256, set1_epi8, and15, srli_epi16, mk16, get16, loadu, Nat.zero_add]
  have a := (w (2*(k/2))).isLt
  have b := (w (2*(k/2)+1)).isLt
  simp only [BitVec.extractLsb'_toNat, BitVec.toNat_ushiftRight, BitVec.toNat_append,
    Nat.shiftRight_eq_div_pow]
  rw [← Nat.shiftLeft_add_eq_or_of_lt (by omega), Nat.shiftLeft_eq]
  rcases Nat.mod_two_eq_zero_or_one k with h | h
  · have hk : 2*(k/2) = k := by omega
    rw [h]; rw [hk] at a b ⊢; simp; omega
  · have hk : 2*(k/2)+1 = k := by omega
    rw [h]; rw [hk] at b ⊢; simp; omega

theorem shr4 (b : BitVec 8) : (b >>> 4).toNat = b.toNat / 16 := by
  simp [BitVec.toNat_ushiftRight, Nat.shiftRight_eq_div_pow]

/-! ## 6. Numeric bounds -/

theorem x_bound (b : BitVec 8) : -128 ≤ b.toInt ∧ b.toInt ≤ 127 := by
  have := BitVec.le_toInt b; have := BitVec.toInt_lt (x := b); simp at *; omega

/-- one uncentred product -/
theorem prod_bound (u x : Int) (h0 : 0 ≤ u) (h1 : u ≤ 15) (hx : -128 ≤ x ∧ x ≤ 127) :
    -1920 ≤ u*x ∧ u*x ≤ 1905 := by
  have : u=0∨u=1∨u=2∨u=3∨u=4∨u=5∨u=6∨u=7∨u=8∨u=9∨u=10∨u=11∨u=12∨u=13∨u=14∨u=15 := by omega
  rcases this with h|h|h|h|h|h|h|h|h|h|h|h|h|h|h|h <;> subst h <;> omega

/-- one centred product -/
theorem cprod_bound (u x : Int) (h0 : 0 ≤ u) (h1 : u ≤ 15) (hx : -128 ≤ x ∧ x ≤ 127) :
    -1016 ≤ (u-8)*x ∧ (u-8)*x ≤ 1024 := by
  have : u=0∨u=1∨u=2∨u=3∨u=4∨u=5∨u=6∨u=7∨u=8∨u=9∨u=10∨u=11∨u=12∨u=13∨u=14∨u=15 := by omega
  rcases this with h|h|h|h|h|h|h|h|h|h|h|h|h|h|h|h <;> subst h <;> omega

theorem nib_bound (w) (j : Nat) : 0 ≤ nib w j ∧ nib w j ≤ 15 := by
  unfold nib; split
  · omega
  · have := (w (j-32)).isLt; omega

/-- PROPERTY: maddubs never saturates on nibble inputs; the exact pair is in [-3840, 3810]. -/
theorem maddubs_no_sat (u0 u1 x0 x1 : Int) (h0 : 0 ≤ u0 ∧ u0 ≤ 15) (h1 : 0 ≤ u1 ∧ u1 ≤ 15)
    (hx0 : -128 ≤ x0 ∧ x0 ≤ 127) (hx1 : -128 ≤ x1 ∧ x1 ≤ 127) :
    -3840 ≤ u0*x0+u1*x1 ∧ u0*x0+u1*x1 ≤ 3810 ∧ satS16 (u0*x0+u1*x1) = u0*x0+u1*x1 := by
  have := prod_bound u0 x0 h0.1 h0.2 hx0
  have := prod_bound u1 x1 h1.1 h1.2 hx1
  refine ⟨by omega, by omega, ?_⟩
  unfold satS16; omega

/-- PROPERTY: the int16 add of two maddubs results is in [-7680, 7620], so cannot wrap. -/
theorem add16_no_wrap (a b : Int) (ha : -3840 ≤ a ∧ a ≤ 3810) (hb : -3840 ≤ b ∧ b ≤ 3810) :
    -7680 ≤ a+b ∧ a+b ≤ 7620 ∧ (BitVec.ofInt 16 a + BitVec.ofInt 16 b).toInt = a+b := by
  refine ⟨by omega, by omega, ?_⟩
  rw [← BitVec.ofInt_add, BitVec.toInt_ofInt, Int.bmod_def]; omega

-- The bounds are attained, and the nibble mask is what makes them hold.
theorem maddubs_bound_tight : (15:Int)*(-128)+15*(-128) = -3840 ∧ (15:Int)*127+15*127 = 3810 := by decide
theorem unmasked_byte_would_saturate : satS16 (255*(-128)+255*(-128)) ≠ 255*(-128)+255*(-128) := by decide

theorem toInt32 (z : Int) (h : -2147483648 ≤ z ∧ z ≤ 2147483647) : (BitVec.ofInt 32 z).toInt = z := by
  rw [BitVec.toInt_ofInt, Int.bmod_def]; omega

theorem sext (z : Int) (h : -32768 ≤ z ∧ z ≤ 32767) :
    (BitVec.ofInt 16 z).signExtend 32 = BitVec.ofInt 32 z := by
  apply BitVec.eq_of_toInt_eq
  rw [toInt32 z (by omega), BitVec.toInt_signExtend_of_le (by omega), BitVec.toInt_ofInt]
  simp only [Int.bmod_def]; omega

theorem ofInt_sub' {n : Nat} (a b : Int) :
    BitVec.ofInt n (a - b) = BitVec.ofInt n a - BitVec.ofInt n b := by
  rw [Int.sub_eq_add_neg, BitVec.ofInt_add, BitVec.ofInt_neg, BitVec.sub_eq_add_neg]

theorem chk_ok (z : Int) (h : -2147483648 ≤ z ∧ z ≤ 2147483647) : chk z = some z := by
  simp [chk, h]

/-! ## 7. Sums and loops -/

theorem sum_congr (n) (f g : Nat → Int) (h : ∀ i, i < n → f i = g i) : sum n f = sum n g := by
  induction n with
  | zero => rfl
  | succ n ih => simp only [sum]; rw [ih (fun i hi => h i (by omega)), h n (by omega)]

theorem sum_bound (n : Nat) (f : Nat → Int) (L U : Int) (h : ∀ i, i < n → L ≤ f i ∧ f i ≤ U) :
    n*L ≤ sum n f ∧ sum n f ≤ n*U := by
  induction n with
  | zero => simp [sum]
  | succ n ih =>
    have := ih (fun i hi => h i (by omega)); have := h n (by omega)
    simp only [sum, Int.natCast_add, Int.add_mul]; omega

theorem sum_block (B : Nat) (f : Nat → Int) :
    sum (64*B) f = sum B fun b => sum 64 fun k => f (64*b+k) := by
  have split : ∀ m n, sum (m+n) f = sum m f + sum n fun k => f (m+k) := by
    intro m n
    induction n with
    | zero => simp [sum]
    | succ n ih => rw [← Nat.add_assoc]; simp only [sum]; rw [ih]; omega
  induction B with
  | zero => rfl
  | succ B ih => rw [Nat.mul_succ, split, ih]; simp only [sum]

/-- A checked accumulation loop succeeds and equals the exact sum when n*B fits in int32. -/
theorem loop_sum (n : Nat) (B : Int) (f : Nat → Int) (body : Nat → Int → Option Int)
    (hB : 0 ≤ B) (hn : n*B ≤ 2147483647)
    (hf : ∀ i, i < n → -B ≤ f i ∧ f i ≤ B)
    (hb : ∀ i, i < n → ∀ s, -(i*B) ≤ s ∧ s ≤ i*B → body i s = some (s + f i)) :
    loop body n 0 = some (sum n f) := by
  induction n with
  | zero => rfl
  | succ n ih =>
    have e : ((n+1 : Nat) : Int)*B = n*B + B := by rw [Int.natCast_add, Int.add_mul]; simp
    have hs := sum_bound n f (-B) B (fun i hi => hf i (by omega))
    rw [Int.mul_neg] at hs
    simp only [loop, sum]
    rw [ih (by omega) (fun i hi => hf i (by omega)) (fun i hi => hb i (by omega))]
    exact hb n (by omega) _ hs

theorem loop_none {α} (body : Nat → α → Option α) (k n : Nat) (hk : k < n)
    (h : ∀ s, body k s = none) (s : α) : loop body n s = none := by
  induction n with
  | zero => omega
  | succ n ih =>
    simp only [loop]
    by_cases e : k = n
    · subst e; cases loop body k s <;> simp [h]
    · rw [ih (by omega)]; rfl

/-! ## 8. Offset-correction algebra -/

/-- PROPERTY: Σ (u-8)x = Σ u x - 8 Σ x -/
theorem offset_correction (w x) : blockSpec w x = rawSum w x - corrOf x := by
  have : ∀ n, (sum n fun j => (nib w j - 8) * (x j).toInt) =
      (sum n fun j => nib w j * (x j).toInt) - 8 * sum n fun j => (x j).toInt := by
    intro n
    induction n with
    | zero => rfl
    | succ n ih => simp only [sum]; rw [ih, Int.sub_mul]; omega
  exact this 64

theorem rawSum_bound (w x) : -122880 ≤ rawSum w x ∧ rawSum w x ≤ 121920 := by
  have := sum_bound 64 (fun j => nib w j * (x j).toInt) (-1920) 1905
    (fun j _ => prod_bound _ _ (nib_bound w j).1 (nib_bound w j).2 (x_bound _))
  unfold rawSum; omega

theorem corr_bound (x) : -65536 ≤ corrOf x ∧ corrOf x ≤ 65024 := by
  have := sum_bound 64 (fun j => (x j).toInt) (-128) 127 (fun j _ => x_bound _)
  unfold corrOf; omega

theorem blockSpec_bound (w x) : -65024 ≤ blockSpec w x ∧ blockSpec w x ≤ 65536 := by
  have := sum_bound 64 (fun j => (nib w j - 8) * (x j).toInt) (-1016) 1024
    (fun j _ => cprod_bound _ _ (nib_bound w j).1 (nib_bound w j).2 (x_bound _))
  unfold blockSpec; omega

/-! ## 9. Horizontal sum and lane layout -/

/-- hsum adds all eight dwords, modulo 2^32, whatever order the lanes take. -/
theorem hsum_ofInt (r : Reg) (z : Nat → Int) (h : ∀ i, i < 8 → get32 r i = BitVec.ofInt 32 (z i))
    (hb : -2147483648 ≤ sum 8 z ∧ sum 8 z ≤ 2147483647) : hsum r = sum 8 z := by
  have ext : ∀ i, get32 (extracti128_1 r) i = get32 r (4+i) := by
    intro i
    simp only [get32, get16, extracti128_1]
    congr 2 <;> congr 1 <;> omega
  simp only [hsum, cvtsi128_si32, hadd_epi32, add_epi32, get32_mk32, castLow128, ext]
  simp only [Nat.mul_zero, Nat.zero_add, Nat.mul_one, Nat.reduceAdd, Nat.reduceLT, ite_true]
  rw [h 0 (by omega), h 1 (by omega), h 2 (by omega), h 3 (by omega),
      h 4 (by omega), h 5 (by omega), h 6 (by omega), h 7 (by omega)]
  simp only [← BitVec.ofInt_add]
  rw [toInt32]
  · simp only [sum]; omega
  · simp only [sum] at hb; omega

/-- products as the SIMD code sees them -/
def L (w x : Nat → BitVec 8) (k : Nat) : Int := ((w k).toNat % 16 : Nat) * (x k).toInt
def H (w x : Nat → BitVec 8) (k : Nat) : Int := ((w k).toNat / 16 : Nat) * (x (32+k)).toInt

theorem L_bound (w x k) : -1920 ≤ L w x k ∧ L w x k ≤ 1905 :=
  prod_bound _ _ (by omega) (by omega) (x_bound _)
theorem H_bound (w x k) : -1920 ≤ H w x k ∧ H w x k ≤ 1905 := by
  have := (w k).isLt
  exact prod_bound _ _ (by omega) (by omega) (x_bound _)

/-- dword lane i of the uncentred accumulator -/
def rawLane (w x : Nat → BitVec 8) (i : Nat) : Int :=
  L w x (4*i) + L w x (4*i+1) + L w x (4*i+2) + L w x (4*i+3) +
  (H w x (4*i) + H w x (4*i+1) + H w x (4*i+2) + H w x (4*i+3))

def xLane (x : Nat → BitVec 8) (i : Nat) : Int :=
  (x (4*i)).toInt + (x (4*i+1)).toInt + (x (4*i+2)).toInt + (x (4*i+3)).toInt +
  ((x (32+4*i)).toInt + (x (32+(4*i+1))).toInt + (x (32+(4*i+2))).toInt + (x (32+(4*i+3))).toInt)

/-- PROPERTY (layout): the eight lanes together contain exactly nibble j times x[j], j<64. -/
theorem rawLane_sum (w x) : sum 8 (rawLane w x) = rawSum w x := by
  simp [sum, rawLane, rawSum, L, H, nib]; omega

theorem xLane_sum (x) : 8 * sum 8 (xLane x) = corrOf x := by
  simp [sum, xLane, corrOf]; omega

theorem sum_sub8 (n) (f g : Nat → Int) : (sum n fun i => f i - 8 * g i) = sum n f - 8 * sum n g := by
  induction n with
  | zero => rfl
  | succ n ih => simp only [sum]; rw [ih]; omega

theorem centredLane_sum (w x) : (sum 8 fun i => rawLane w x i - 8 * xLane x i) = blockSpec w x := by
  rw [sum_sub8, rawLane_sum, xLane_sum, offset_correction]

/-! ### VNNI lanes -/

theorem vnni_lane (w x) (i : Nat) :
    get32 (dpbusd (dpbusd setzero (lo w) (loadu x 0)) (hi w) (loadu x 32)) i =
      BitVec.ofInt 32 (rawLane w x i) := by
  have z : get32 setzero i = BitVec.ofInt 32 0 := by simp [get32, get16, setzero]
  simp only [dpbusd, get32_mk32, z, lo_nib, hi_nib, loadu, Nat.zero_add, ← BitVec.ofInt_add]
  congr 1; simp only [rawLane, L, H]; omega

theorem vnni_corr_lane (x) (i : Nat) :
    get32 (dpbusd (dpbusd setzero (set1_epi8 8#8) (loadu x 0)) (set1_epi8 8#8) (loadu x 32)) i =
      BitVec.ofInt 32 (8 * xLane x i) := by
  have z : get32 setzero i = BitVec.ofInt 32 0 := by simp [get32, get16, setzero]
  have e : (((8#8 : BitVec 8).toNat : Nat) : Int) = 8 := by decide
  simp only [dpbusd, get32_mk32, z, set1_epi8, e, loadu, Nat.zero_add, ← BitVec.ofInt_add]
  congr 1; simp only [xLane]; omega

/-! ### AVX2 lanes -/

theorem maddubs_lo (w x) (i : Nat) : get16 (maddubs (lo w) (loadu x 0)) i =
    BitVec.ofInt 16 (L w x (2*i) + L w x (2*i+1)) := by
  have a := L_bound w x (2*i); have b := L_bound w x (2*i+1)
  simp only [maddubs, get16_mk16, lo_nib, loadu, Nat.zero_add]
  congr 1
  show satS16 (L w x (2*i) + L w x (2*i+1)) = _
  unfold satS16; omega

theorem maddubs_hi (w x) (i : Nat) : get16 (maddubs (hi w) (loadu x 32)) i =
    BitVec.ofInt 16 (H w x (2*i) + H w x (2*i+1)) := by
  have a := H_bound w x (2*i); have b := H_bound w x (2*i+1)
  simp only [maddubs, get16_mk16, hi_nib, loadu]
  congr 1
  show satS16 (H w x (2*i) + H w x (2*i+1)) = _
  unfold satS16; omega

theorem maddubs_eight (x) (off i : Nat) : get16 (maddubs (set1_epi8 8#8) (loadu x off)) i =
    BitVec.ofInt 16 (8 * (x (off+2*i)).toInt + 8 * (x (off+(2*i+1))).toInt) := by
  have a := x_bound (x (off+2*i)); have b := x_bound (x (off+(2*i+1)))
  have e : (((8#8 : BitVec 8).toNat : Nat) : Int) = 8 := by decide
  simp only [maddubs, get16_mk16, set1_epi8, loadu, e]
  congr 1; unfold satS16; omega

/-- madd by ones widens and adds neighbouring words exactly, for any in-range words. -/
theorem madd_ones (r : Reg) (v : Nat → Int) (i : Nat)
    (h : ∀ k, get16 r k = BitVec.ofInt 16 (v k)) (hv : ∀ k, -32768 ≤ v k ∧ v k ≤ 32767) :
    get32 (madd_epi16 r (set1_epi16 1#16)) i = BitVec.ofInt 32 (v (2*i) + v (2*i+1)) := by
  have one : (1#16 : BitVec 16).signExtend 32 = 1#32 := by decide
  simp only [madd_epi16, get32_mk32, set1_epi16, get16_mk16, one, h, BitVec.mul_one]
  rw [sext _ (hv _), sext _ (hv _), ← BitVec.ofInt_add]

/-! ## 10. Block theorems -/

theorem step_ok (u x : BitVec 8) (hu : u.toNat ≤ 15) (s : Int) (hs : -1000000 ≤ s ∧ s ≤ 1000000) :
    step u x s = some (s + ((u.toNat : Int) - 8) * x.toInt) := by
  have := cprod_bound (u.toNat : Int) x.toInt (by omega) (by omega) (x_bound x)
  simp only [step]
  rw [chk_ok _ (by omega), Option.bind_some, chk_ok _ (by omega), Option.bind_some, chk_ok _ (by omega)]

theorem scalar_correct (w x) (c : Int) : scalar w x c = some (blockSpec w x) := by
  let f : Nat → Int := fun j => (nib w j - 8) * (x j).toInt
  have fb : ∀ j, -1016 ≤ f j ∧ f j ≤ 1024 := fun j =>
    cprod_bound _ _ (nib_bound w j).1 (nib_bound w j).2 (x_bound _)
  have bl : ∀ i, (w i &&& 15#8).toNat ≤ 15 := fun i => by rw [and15]; omega
  have bh : ∀ i, (w i >>> 4).toNat ≤ 15 := fun i => by have := (w i).isLt; rw [shr4]; omega
  have el : ∀ i, i < 32 → (((w i &&& 15#8).toNat : Int) - 8) * (x i).toInt = f i := fun i hi => by
    simp [f, nib, hi, and15, -BitVec.toNat_and]
  have eh : ∀ i, (((w i >>> 4).toNat : Int) - 8) * (x (i+32)).toInt = f (i+32) := fun i => by
    simp [f, nib, shr4, -BitVec.toNat_ushiftRight, show ¬ (i+32 < 32) by omega]
  unfold scalar
  rw [loop_sum 32 2048 (fun i => f i + f (i+32)) _ (by omega) (by omega)
      (fun i _ => by have := fb i; have := fb (i+32); omega)
      (fun i hi s hs => by
        have := fb i
        rw [step_ok _ _ (bl i) _ (by omega), Option.bind_some, el i hi,
          step_ok _ _ (bh i) _ (by omega), eh i]
        congr 1; omega)]
  congr 1
  show _ = sum 64 f
  clear_value f
  simp only [sum, Nat.reduceAdd, Nat.zero_add]; omega

theorem explicit_avx2_correct (w x) (c : Int) : explicit_avx2 w x c = some (blockSpec w x) := by
  have key := madd_ones
    (add_epi16 (sub_epi16 (maddubs (lo w) (loadu x 0)) (maddubs (set1_epi8 8#8) (loadu x 0)))
      (sub_epi16 (maddubs (hi w) (loadu x 32)) (maddubs (set1_epi8 8#8) (loadu x 32))))
    (fun i => ((L w x (2*i) + L w x (2*i+1)) - (8 * (x (2*i)).toInt + 8 * (x (2*i+1)).toInt)) +
      ((H w x (2*i) + H w x (2*i+1)) - (8 * (x (32+2*i)).toInt + 8 * (x (32+(2*i+1))).toInt)))
  simp only [explicit_avx2]
  congr 1
  rw [← centredLane_sum]
  apply hsum_ofInt
  · intro i _
    rw [key i]
    · congr 1
      have e0 : 2*(2*i) = 4*i := by omega
      have e1 : 2*(2*i+1) = 4*i+2 := by omega
      simp only [e0, e1, rawLane, xLane, Nat.add_assoc, Nat.reduceAdd]; omega
    · intro k
      simp only [add_epi16, sub_epi16, get16_mk16, maddubs_lo, maddubs_hi, maddubs_eight,
        ← BitVec.ofInt_add, ← ofInt_sub', Nat.zero_add]
    · intro k
      have := L_bound w x (2*k); have := L_bound w x (2*k+1)
      have := H_bound w x (2*k); have := H_bound w x (2*k+1)
      have := x_bound (x (2*k)); have := x_bound (x (2*k+1))
      have := x_bound (x (32+2*k)); have := x_bound (x (32+(2*k+1)))
      omega
  · rw [centredLane_sum]; have := blockSpec_bound w x; omega

theorem avx_vnni_correct (w x) (c : Int) : avx_vnni w x c = some (blockSpec w x) := by
  simp only [avx_vnni]
  congr 1
  rw [← centredLane_sum]
  apply hsum_ofInt
  · intro i _
    simp only [sub_epi32, get32_mk32, vnni_lane, vnni_corr_lane, ← ofInt_sub']
  · rw [centredLane_sum]; have := blockSpec_bound w x; omega

theorem avx2_raw (w x) : hsum (madd_epi16 (add_epi16 (maddubs (lo w) (loadu x 0))
    (maddubs (hi w) (loadu x 32))) (set1_epi16 1#16)) = rawSum w x := by
  rw [← rawLane_sum]
  apply hsum_ofInt
  · intro i _
    rw [madd_ones _ (fun i => (L w x (2*i) + L w x (2*i+1)) + (H w x (2*i) + H w x (2*i+1))) i]
    · congr 1
      have e0 : 2*(2*i) = 4*i := by omega
      have e1 : 2*(2*i+1) = 4*i+2 := by omega
      simp only [e0, e1, rawLane, Nat.add_assoc, Nat.reduceAdd]; omega
    · intro k
      simp only [add_epi16, get16_mk16, maddubs_lo, maddubs_hi, ← BitVec.ofInt_add]
    · intro k
      have := L_bound w x (2*k); have := L_bound w x (2*k+1)
      have := H_bound w x (2*k); have := H_bound w x (2*k+1)
      omega
  · rw [rawLane_sum]; have := rawSum_bound w x; omega

theorem vnni_raw (w x) : hsum (dpbusd (dpbusd setzero (lo w) (loadu x 0)) (hi w) (loadu x 32))
    = rawSum w x := by
  rw [← rawLane_sum]
  apply hsum_ofInt
  · intro i _; exact vnni_lane w x i
  · rw [rawLane_sum]; have := rawSum_bound w x; omega

theorem avx2_precomputed_correct (w x) :
    avx2_precomputed w x (corrOf x) = some (blockSpec w x) := by
  have := blockSpec_bound w x
  simp only [avx2_precomputed]
  rw [avx2_raw, ← offset_correction, chk_ok _ (by omega)]

theorem vnni_precomputed_correct (w x) :
    vnni_precomputed w x (corrOf x) = some (blockSpec w x) := by
  have := blockSpec_bound w x
  simp only [vnni_precomputed]
  rw [vnni_raw, ← offset_correction, chk_ok _ (by omega)]

/-- PRECONDITION is necessary: the precomputed kernels are right only for the exact correction. -/
theorem precomputed_needs_exact_corr (w x) (c : Int)
    (h : vnni_precomputed w x c = some (blockSpec w x)) : c = corrOf x := by
  simp only [vnni_precomputed, vnni_raw, chk] at h
  split at h
  · have := offset_correction w x; simp at h; omega
  · simp at h

/-! ## 11. matvec -/

inductive Variant | scalar | explicit_avx2 | avx_vnni | avx2_precomputed | vnni_precomputed
  deriving Inhabited

def Variant.run : Variant → Kernel
  | .scalar => Q4.scalar
  | .explicit_avx2 => Q4.explicit_avx2
  | .avx_vnni => Q4.avx_vnni
  | .avx2_precomputed => Q4.avx2_precomputed
  | .vnni_precomputed => Q4.vnni_precomputed

theorem block_equiv (v : Variant) (w x) : v.run w x (corrOf x) = some (blockSpec w x) := by
  cases v
  · exact scalar_correct w x (corrOf x)
  · exact explicit_avx2_correct w x (corrOf x)
  · exact avx_vnni_correct w x (corrOf x)
  · exact avx2_precomputed_correct w x
  · exact vnni_precomputed_correct w x

/-- `int corr[128]`: `none` entries are uninitialised. -/
abbrev Corr := Nat → Option Int
def write (c : Corr) (i : Nat) (v : Int) : Option Corr :=
  if i < 128 then some (fun k => if k = i then some v else c k) else none
def read (c : Corr) (i : Nat) : Option Int := if i < 128 then c i else none

/-- iterations of `for (j = 0; j < d; j += 64)` -/
def iters (d : Nat) : Nat := (d + 63) / 64

/-- `int a=0; for (k..) a += x[j+k]; corr[j/64] = 8*a;` -/
def corrBody (x : Nat → BitVec 8) (b : Nat) (c : Corr) : Option Corr :=
  let j := 64*b
  (loop (fun k a => chk (a + (x (j+k)).toInt)) 64 0).bind fun a =>
  (chk (8*a)).bind fun v => write c (j/64) v

def initCorr (x : Nat → BitVec 8) (d : Nat) : Option Corr :=
  loop (corrBody x) (iters d) (fun _ => none)

def row (f : Kernel) (w x : Nat → BitVec 8) (c : Corr) (d i : Nat) : Option Int :=
  loop (fun b s => let j := 64*b
    (read c (j/64)).bind fun q =>
    (f (fun k => w (i*d/2 + j/2 + k)) (fun k => x (j+k)) q).bind fun t => chk (s + t)) (iters d) 0

/-- out[i] -/
def matvec (f : Kernel) (w x : Nat → BitVec 8) (d i : Nat) : Option Int :=
  (initCorr x d).bind fun c => row f w x c d i

/-- Weight of row i, column j: 32-byte blocks, low nibbles for positions 0..31, high for 32..63. -/
def weight (w : Nat → BitVec 8) (d i j : Nat) : Int :=
  nib (fun k => w (i*(d/2) + 32*(j/64) + k)) (j%64) - 8

def dot (w x : Nat → BitVec 8) (d i : Nat) : Int := sum d fun j => weight w d i j * (x j).toInt

theorem corr_loop (x : Nat → BitVec 8) (off : Nat) :
    loop (fun k a => chk (a + (x (off+k)).toInt)) 64 0 = some (sum 64 fun k => (x (off+k)).toInt) :=
  loop_sum 64 128 _ _ (by omega) (by omega)
    (fun i _ => by have := x_bound (x (off+i)); omega)
    (fun i hi s hs => by have := x_bound (x (off+i)); exact chk_ok _ (by omega))

/-- PROPERTY: corr[] is big enough, every entry read is initialised with the right value. -/
theorem initCorr_ok (x) (B : Nat) (hB : B ≤ 128) : ∃ c, initCorr x (64*B) = some c ∧
    ∀ b, b < B → read c b = some (corrOf fun k => x (64*b+k)) := by
  have hi : iters (64*B) = B := by unfold iters; omega
  unfold initCorr; rw [hi]; clear hi
  induction B with
  | zero => exact ⟨_, rfl, fun b h => by omega⟩
  | succ B ih =>
    obtain ⟨c, hc, hr⟩ := ih (by omega)
    have cb := corr_bound (fun k => x (64*B+k))
    have ix : 64*B/64 = B := by omega
    refine ⟨fun k => if k = B then some (corrOf fun k => x (64*B+k)) else c k, ?_, ?_⟩
    · show (loop (corrBody x) B _).bind (corrBody x B) = _
      rw [hc, Option.bind_some]
      simp only [corrBody, Option.bind_some, corr_loop, ix]
      rw [show (8 * sum 64 fun k => (x (64*B+k)).toInt) = corrOf fun k => x (64*B+k) from rfl,
        chk_ok _ (by omega)]
      simp [write, show B < 128 by omega]
    · intro b hb
      by_cases e : b = B
      · subst e; simp [read, show b < 128 by omega]
      · have := hr b (by omega)
        simp only [read, show b < 128 by omega, ite_true, e, ite_false] at this ⊢
        exact this

/-- MAIN THEOREM. Any variant, any weight bytes, any int8 x, any row, any d = 64B ≤ 8192:
    matvec finishes without overflow or bad corr[] access and returns the exact dot product. -/
theorem matvec_correct (v : Variant) (w x) (d i : Nat) (h64 : d % 64 = 0) (hd : d ≤ 8192) :
    matvec v.run w x d i = some (dot w x d i) := by
  obtain ⟨B, rfl⟩ : ∃ B, d = 64*B := ⟨d/64, by omega⟩
  obtain ⟨c, hc, hr⟩ := initCorr_ok x B (by omega)
  have hi : iters (64*B) = B := by unfold iters; omega
  simp only [matvec, hc, Option.bind_some, row, hi]
  let t : Nat → Int := fun b =>
    blockSpec (fun k => w (i*(64*B)/2 + 64*b/2 + k)) (fun k => x (64*b+k))
  have ht : ∀ b, -65536 ≤ t b ∧ t b ≤ 65536 := fun b => by
    have := blockSpec_bound (fun k => w (i*(64*B)/2 + 64*b/2 + k)) (fun k => x (64*b+k))
    simp only [t]; omega
  rw [loop_sum B 65536 t _ (by omega) (by omega) (fun b _ => ht b)]
  · congr 1
    unfold dot; rw [sum_block]
    apply sum_congr; intro b _
    simp only [t, blockSpec]
    apply sum_congr; intro k hk
    have e1 : (64*b+k)/64 = b := by omega
    have e2 : (64*b+k)%64 = k := by omega
    have e3 : i*(64*B)/2 = i*(64*B/2) := by
      rw [show 64*B/2 = 32*B by omega, show 64*B = 2*(32*B) by omega, Nat.mul_left_comm]; omega
    have e4 : 64*b/2 = 32*b := by omega
    simp only [weight, e1, e2, e3, e4]
  · intro b hb s hs
    have := ht b
    simp only [show 64*b/64 = b by omega, hr b hb, Option.bind_some]
    rw [block_equiv, Option.bind_some]
    exact chk_ok _ (by simp only [t] at this ⊢; omega)

theorem all_variants_equal_scalar (v : Variant) (w x) (d i : Nat) (h : d % 64 = 0) (hd : d ≤ 8192) :
    matvec v.run w x d i = matvec Variant.scalar.run w x d i := by
  rw [matvec_correct v w x d i h hd, matvec_correct .scalar w x d i h hd]

/-- Every load stays inside w[rows*d/2] and x[d], and size_t offsets are far below 2^64. -/
theorem loads_in_bounds (rows B b i k : Nat) (hi : i < rows) (hr : rows ≤ 32768)
    (hB : B ≤ 128) (hb : b < B) :
    (k < 32 → i*(64*B)/2 + 64*b/2 + k < rows*(64*B)/2) ∧ (k < 64 → 64*b+k < 64*B) ∧
    rows*(64*B) ≤ 268435456 := by
  have a : (i+1)*(32*B) ≤ rows*(32*B) := Nat.mul_le_mul_right _ hi
  have e : ∀ n, n*(64*B) = 2*(n*(32*B)) := fun n => by
    rw [show 64*B = 2*(32*B) by omega, Nat.mul_left_comm]
  have c : rows*(64*B) ≤ 32768*8192 := Nat.mul_le_mul hr (by omega)
  rw [Nat.add_mul] at a
  refine ⟨fun _ => ?_, by omega, by omega⟩
  rw [e, e]; omega

/-- REFUTATION outside scope: matvec has no guard, and any d > 8192 overruns corr[128]. -/
theorem corr_overflows_past_8192 (f : Kernel) (w x) (d i : Nat) (hd : 8192 < d) :
    matvec f w x d i = none := by
  have : initCorr x d = none := by
    unfold initCorr
    apply loop_none _ 128 _ (by unfold iters; omega)
    intro s
    simp only [corrBody, corr_loop, Option.bind_some, write]
    cases chk (8 * sum 64 fun k => (x (64*128+k)).toInt) <;> simp
  simp [matvec, this]

/-- Arithmetic alone would allow d < 2^21; at d = 2^21 the worst case is exactly 2^31. -/
theorem int32_headroom : (8192:Int)*1024 = 8388608 ∧ (2097152:Int)*1024 = 2147483648 := by decide

end Q4

#print axioms Q4.offset_correction
#print axioms Q4.maddubs_no_sat
#print axioms Q4.add16_no_wrap
#print axioms Q4.hi_nib
#print axioms Q4.rawLane_sum
#print axioms Q4.block_equiv
#print axioms Q4.precomputed_needs_exact_corr
#print axioms Q4.initCorr_ok
#print axioms Q4.matvec_correct
#print axioms Q4.all_variants_equal_scalar
#print axioms Q4.loads_in_bounds
#print axioms Q4.corr_overflows_past_8192
