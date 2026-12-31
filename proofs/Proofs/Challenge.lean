-- SPDX-License-Identifier: AGPL-3.0-or-later
-- Commercial license available
-- © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
-- © Code 2020–2026 Miroslav Šotek. All rights reserved.
-- ORCID: 0009-0009-3560-0851
-- Contact: www.anulum.li | protoscience@anulum.li
-- PROBANTIA-EXPERIMENTS — the decision of a planted challenge
/-! What the recipes of one class show: held, failed or undecided.

A share is `hit` parts of `hit + miss`, and the level `part` parts of `parts`. All numbers are whole.
-/

namespace Proofs.Challenge

/-- The weight of a number of successes, one trial after the other. -/
def weight (hit miss : Nat) : Nat → Nat → Nat
  | 0, 0 => 1
  | 0, _ + 1 => 0
  | trials + 1, 0 => weight hit miss trials 0 * miss
  | trials + 1, count + 1 => weight hit miss trials (count + 1) * miss + weight hit miss trials count * hit

/-- The weights of all numbers below one. -/
def below (hit miss trials : Nat) : Nat → Nat
  | 0 => 0
  | count + 1 => below hit miss trials count + weight hit miss trials count

/-- The weight of `right` or more successes. -/
def upper (hit miss recipes right : Nat) : Nat := below hit miss recipes (recipes + 1) - below hit miss recipes right

inductive Finding where
  | failed
  | undecided
  | held
deriving DecidableEq, Repr

/-- The place of a finding in the order from the worst to the best. -/
def Finding.rank : Finding → Nat
  | .failed => 0
  | .undecided => 1
  | .held => 2

/-- So many right recipes would be rare if the share were no larger than asked for. -/
def Holds (hit miss recipes part parts right : Nat) : Prop :=
  upper hit miss recipes right * parts ≤ part * (hit + miss) ^ recipes

/-- So few right recipes would be rare if the share were as large as asked for. -/
def Fails (hit miss recipes part parts questions right : Nat) : Prop :=
  below hit miss recipes (right + 1) * questions * parts ≤ part * (hit + miss) ^ recipes

instance (hit miss recipes part parts right : Nat) : Decidable (Holds hit miss recipes part parts right) :=
  inferInstanceAs (Decidable (_ ≤ _))

instance (hit miss recipes part parts questions right : Nat) :
    Decidable (Fails hit miss recipes part parts questions right) := inferInstanceAs (Decidable (_ ≤ _))

/-- What the recipes of one class show. -/
def decide (hit miss recipes part parts questions right : Nat) : Finding :=
  if Holds hit miss recipes part parts right then .held
  else if Fails hit miss recipes part parts questions right then .failed
  else .undecided

/-- The outcome of all questions together. -/
def outcome (findings : List Finding) : Finding :=
  if .failed ∈ findings then .failed else if .undecided ∈ findings then .undecided else .held

theorem weight_beyond (hit miss : Nat) : ∀ trials more, weight hit miss trials (trials + 1 + more) = 0
  | 0, more => by rw [show 0 + 1 + more = more + 1 by omega]; rfl
  | trials + 1, more => by
      rw [show trials + 1 + 1 + more = (trials + 1 + more) + 1 by omega]
      simp only [weight]
      rw [show trials + 1 + more + 1 = trials + 1 + (more + 1) by omega,
        weight_beyond hit miss trials (more + 1), weight_beyond hit miss trials more]
      simp

theorem below_step (hit miss trials : Nat) : ∀ count, below hit miss (trials + 1) (count + 1) =
    below hit miss trials (count + 1) * miss + below hit miss trials count * hit
  | 0 => by simp [below, weight]
  | count + 1 => by
      rw [below, below_step hit miss trials count]
      simp only [below, weight, Nat.add_mul]
      omega

/-- The weights of all numbers of successes add up to the whole. -/
theorem weights_whole (hit miss : Nat) : ∀ trials, below hit miss trials (trials + 1) = (hit + miss) ^ trials
  | 0 => by simp [below, weight]
  | trials + 1 => by
      rw [below_step, below, show trials + 1 = trials + 1 + 0 by rfl, weight_beyond, Nat.add_zero, Nat.add_zero,
        weights_whole hit miss trials, Nat.pow_succ, Nat.mul_add, Nat.add_comm]

theorem below_grows (hit miss trials : Nat) {few many : Nat} (order : few ≤ many) :
    below hit miss trials few ≤ below hit miss trials many := by
  induction order with
  | refl => exact Nat.le_refl _
  | step _ grown => exact Nat.le_trans grown (Nat.le_add_right _ _)

/-- At a level below one half no number of right recipes speaks against both hypotheses. -/
theorem never_both (hit miss recipes part parts questions right : Nat) (level : 2 * part < parts)
    (asked : 0 < questions) (share : 0 < hit + miss) (some : right ≤ recipes) :
    ¬ (Holds hit miss recipes part parts right ∧ Fails hit miss recipes part parts questions right) := by
  rintro ⟨holds, fails⟩
  unfold Holds upper at holds
  unfold Fails at fails
  have whole := weights_whole hit miss recipes
  have least := below_grows hit miss recipes (show right ≤ recipes + 1 by omega)
  have more := below_grows hit miss recipes (show right ≤ right + 1 by omega)
  have positive : 0 < (hit + miss) ^ recipes := Nat.pow_pos share
  rw [whole] at holds least
  generalize (hit + miss) ^ recipes = total at *
  generalize below hit miss recipes right = few at *
  generalize below hit miss recipes (right + 1) = next at *
  have single : next * parts ≤ next * questions * parts :=
    Nat.mul_le_mul_right parts (Nat.le_mul_of_pos_right next asked)
  have parted : total * parts ≤ (total - few) * parts + next * parts := by
    rw [← Nat.add_mul]; exact Nat.mul_le_mul_right parts (by omega)
  have twice : total * parts ≤ total * (2 * part) := by
    have : total * (2 * part) = part * total + part * total := by
      rw [Nat.mul_comm total, Nat.mul_assoc, Nat.two_mul]
    omega
  exact Nat.not_lt.mpr twice (Nat.mul_lt_mul_of_pos_left level positive)

/-- One more right recipe never lowers a finding. -/
theorem never_lowers (hit miss recipes part parts questions : Nat) {right more : Nat} (order : right ≤ more) :
    (decide hit miss recipes part parts questions right).rank ≤
      (decide hit miss recipes part parts questions more).rank := by
  have holds : Holds hit miss recipes part parts right → Holds hit miss recipes part parts more := fun held =>
    Nat.le_trans (Nat.mul_le_mul_right parts (Nat.sub_le_sub_left (below_grows hit miss recipes order) _)) held
  have fails : Fails hit miss recipes part parts questions more → Fails hit miss recipes part parts questions right :=
    fun failed => Nat.le_trans (Nat.mul_le_mul_right parts (Nat.mul_le_mul_right questions
      (below_grows hit miss recipes (Nat.succ_le_succ order)))) failed
  unfold decide
  split
  · rw [ite_eq_left (holds ‹_›)]; exact Nat.le_refl _
  · split
    · exact Nat.zero_le _
    · split
      · decide
      · split
        · exact absurd (fails ‹_›) ‹_›
        · exact Nat.le_refl _

/-- A challenge holds exactly when every question of it holds. -/
theorem outcome_held (findings : List Finding) : outcome findings = .held ↔ ∀ one ∈ findings, one = .held := by
  unfold outcome
  constructor
  · intro held one member
    split at held
    · cases held
    · split at held
      · cases held
      · cases one <;> first | rfl | contradiction
  · intro all
    have failed : Finding.failed ∉ findings := fun member => by cases all _ member
    have undecided : Finding.undecided ∉ findings := fun member => by cases all _ member
    rw [ite_eq_right failed, ite_eq_right undecided]

/-- A challenge fails exactly when one question of it failed. -/
theorem outcome_failed (findings : List Finding) : outcome findings = .failed ↔ .failed ∈ findings := by
  unfold outcome
  split
  · exact ⟨fun _ => ‹_›, fun _ => rfl⟩
  · constructor
    · intro failed; split at failed <;> cases failed
    · intro member; contradiction

end Proofs.Challenge
