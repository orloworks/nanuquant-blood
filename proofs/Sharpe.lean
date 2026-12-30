import Mathlib.Data.Real.Sqrt
import Mathlib.Tactic.FieldSimp
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.Positivity
import Mathlib.Tactic.Ring

namespace NanuQuant

/-- n observations, sum s, and d = n * sum of squares - s². -/
noncomputable def annual (n s d : ℝ) : ℝ :=
  s / n / Real.sqrt (d / (n * (n - 1))) * Real.sqrt 252

theorem positiveFactor {n d : ℝ} (hn : 1 < n) (hd : 0 < d) :
    ∃ k : ℝ, 0 < k ∧ ∀ s, annual n s d = s * k := by
  have : 0 < n - 1 := by linarith
  refine ⟨1 / n / Real.sqrt (d / (n * (n - 1))) * Real.sqrt 252, by positivity, ?_⟩
  intro s
  unfold annual
  ring

theorem signRule {n d s : ℝ} (hn : 1 < n) (hd : 0 < d) :
    (0 < annual n s d ↔ 0 < s) ∧ (0 ≤ annual n s d ↔ 0 ≤ s) := by
  obtain ⟨k, hk, h⟩ := positiveFactor hn hd
  rw [h, mul_pos_iff_of_pos_right hk, mul_nonneg_iff_of_pos_right hk]
  exact ⟨Iff.rfl, Iff.rfl⟩

theorem squareRule {n d s : ℝ} (hn : 1 < n) (hd : 0 < d) :
    n * d * annual n s d ^ 2 = 252 * (n - 1) * s ^ 2 := by
  have hn' : 0 < n := by linarith
  have hm : 0 < n - 1 := by linarith
  unfold annual
  rw [mul_pow, div_pow, div_pow, Real.sq_sqrt (by positivity), Real.sq_sqrt (by positivity)]
  field_simp
  ring

/-- A strict comparison from signs and proportional squared magnitudes. -/
def above (s t left right : ℝ) : Prop :=
  if 0 ≤ s then t < 0 ∨ right < left else t < 0 ∧ left < right

theorem compareSquares {x y a b scale : ℝ} (hp : 0 < scale)
    (ha : (0 ≤ a ↔ 0 ≤ x)) (hb : (0 ≤ b ↔ 0 ≤ y)) :
    above a b (scale * x^2) (scale * y^2) ↔ y < x := by
  have hneg : b < 0 ↔ y < 0 := by rw [← not_le, hb, not_le]
  unfold above
  simp only [ha, hneg, mul_lt_mul_left hp]
  split
  · rename_i hx
    rcases lt_or_ge y 0 with hy | hy
    · exact iff_of_true (Or.inl hy) (lt_of_lt_of_le hy hx)
    · rw [or_iff_right (not_lt.mpr hy), sq_lt_sq₀ hy hx]
  · rename_i hx
    have h : x < 0 := lt_of_not_ge hx
    rcases lt_or_ge y 0 with hy | hy
    · have hsq := sq_lt_sq₀ (neg_nonneg.mpr h.le) (neg_nonneg.mpr hy.le)
      rw [neg_sq, neg_sq, neg_lt_neg_iff] at hsq
      exact ⟨fun p => hsq.mp p.2, fun p => ⟨hy, hsq.mpr p⟩⟩
    · exact iff_of_false (fun p => (not_lt.mpr hy) p.1) (not_lt.mpr (le_trans h.le hy))

theorem thresholdRules {n d s t : ℝ} (hn : 1 < n) (hd : 0 < d) :
    (above s t (252 * (n-1) * s^2) (n*d*t^2) ↔ t < annual n s d) ∧
    (¬ above t s (n*d*t^2) (252 * (n-1) * s^2) ↔ t ≤ annual n s d) := by
  have hp : 0 < n*d := by positivity
  have hs := (signRule (s := s) hn hd).2.symm
  rw [← squareRule hn hd, compareSquares hp hs (Iff.rfl : 0 ≤ t ↔ 0 ≤ t),
      compareSquares hp (Iff.rfl : 0 ≤ t ↔ 0 ≤ t) hs, not_lt]
  exact ⟨Iff.rfl, Iff.rfl⟩

theorem equalityRules {n d s t : ℝ} (hn : 1 < n) (hd : 0 < d) (he : annual n s d = t) :
    ¬ above s t (252 * (n-1) * s^2) (n*d*t^2) ∧
    ¬ above t s (n*d*t^2) (252 * (n-1) * s^2) := by
  obtain ⟨gt, ge⟩ := thresholdRules (s := s) (t := t) hn hd
  rw [gt, ge, he]
  exact ⟨lt_irrefl _, le_rfl⟩

/-- Low limb first, with 32 low bits and 64 high bits. -/
abbrev Limbs := Nat × Nat
def value (z : Limbs) : Nat := z.1 + 4294967296 * z.2

def checkedAdd (z : Limbs) (x : Nat) : Option Limbs :=
  let low := z.1 + x % 4294967296
  let high := z.2 + x / 4294967296 + low / 4294967296
  if high < 18446744073709551616 then some (low % 4294967296, high) else none

theorem addExact {z out : Limbs} {x : Nat} (h : checkedAdd z x = some out) :
    value out = value z + x ∧ value out < 2^96 := by
  simp only [checkedAdd] at h
  split at h
  · cases h
    unfold value
    dsimp
    omega
  · contradiction

def accumulate : Limbs → List Nat → Option Limbs
  | z, [] => some z
  | z, x :: xs => (checkedAdd z x).bind (fun z' => accumulate z' xs)

theorem sumExact {z out : Limbs} {xs : List Nat} (h : accumulate z xs = some out) :
    value out = value z + xs.sum := by
  induction xs generalizing z with
  | nil =>
    simp [accumulate] at h
    simp [h]
  | cons x xs ih =>
    cases step : checkedAdd z x with
    | none => simp [accumulate, step] at h
    | some next =>
      simp [accumulate, step] at h
      rw [ih h, (addExact step).1, List.sum_cons, Nat.add_assoc]

theorem signedExact {pos neg : List Nat} {p m : Limbs}
    (hp : accumulate (0,0) pos = some p) (hm : accumulate (0,0) neg = some m) :
    (value p : ℤ) - value m = (pos.sum : ℤ) - neg.sum := by
  rw [sumExact hp, sumExact hm]
  simp [value]

theorem lowBound {z out : Limbs} {xs : List Nat} (hz : z.1 < 4294967296)
    (h : accumulate z xs = some out) : out.1 < 4294967296 := by
  induction xs generalizing z with
  | nil =>
    simp [accumulate] at h
    exact h ▸ hz
  | cons x xs ih =>
    cases step : checkedAdd z x with
    | none => simp [accumulate, step] at h
    | some next =>
      simp [accumulate, step] at h
      apply ih _ h
      simp only [checkedAdd] at step
      split at step
      · cases step
        exact Nat.mod_lt _ (by decide)
      · contradiction

/-- Comparing high limbs first and then low limbs orders the exact sums.
    Exchanging the two arguments also covers the negative case. -/
theorem limbOrder {pos neg : List Nat} {p m : Limbs}
    (hp : accumulate (0,0) pos = some p) (hm : accumulate (0,0) neg = some m) :
    (m.2 < p.2 ∨ (m.2 = p.2 ∧ m.1 < p.1)) ↔ neg.sum < pos.sum := by
  have pl := lowBound (by decide) hp
  have ml := lowBound (by decide) hm
  have he := signedExact hp hm
  unfold value at he
  omega

end NanuQuant
