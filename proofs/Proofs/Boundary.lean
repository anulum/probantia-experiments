-- SPDX-License-Identifier: AGPL-3.0-or-later
-- Commercial license available
-- © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
-- © Code 2020–2026 Miroslav Šotek. All rights reserved.
-- ORCID: 0009-0009-3560-0851
-- Contact: www.anulum.li | protoscience@anulum.li
-- PROBANTIA-EXPERIMENTS — the answers of a boundary study
/-! What the held-out points of a boundary study show together.

A result is `true` when the point passed. A point without a result has `none`.
-/

namespace Proofs.Boundary

structure Row where
  inside : Bool
  predicted : Bool
  found : Option Bool
deriving DecidableEq, Repr

inductive Answer where
  | supported
  | notSupported
  | undecided
  | notEvaluable
deriving DecidableEq, Repr

/-- The point has a result, and it is not the predicted one. -/
def Row.wrong (row : Row) : Bool := row.found == some (!row.predicted)

/-- Whether every point has a result, and the wanted one. -/
def label (wanted : Bool) (rows : List Row) : Answer :=
  if rows.any (·.found == some (!wanted)) then .notSupported
  else if rows.any (·.found == none) then .undecided
  else .supported

/-- Enough points inside pass, so the outside means something. -/
def works (required : Nat) (rows : List Row) : Bool :=
  decide (required ≤ rows.countP fun row => row.inside && row.found == some true)

/-- Whether the predicted boundary is right. -/
def boundary (required : Nat) (rows : List Row) : Answer :=
  if rows.any (·.wrong) then .notSupported
  else if !works required rows || rows.any (·.found == none) then .undecided
  else .supported

def inside (rows : List Row) : Answer := label true (rows.filter (·.inside))

def outside (required : Nat) (rows : List Row) : Answer :=
  if works required rows then label false (rows.filter (!·.inside)) else .notEvaluable

/-- A boundary is supported exactly when enough points inside pass and every point has the predicted result. -/
theorem boundary_supported (required : Nat) (rows : List Row) : boundary required rows = .supported ↔
    works required rows = true ∧ ∀ row ∈ rows, row.found = some row.predicted := by
  unfold boundary
  constructor
  · intro held
    split at held
    · cases held
    · split at held
      · cases held
      · rename_i right whole
        simp only [Bool.or_eq_true, Bool.not_eq_true', not_or, Bool.not_eq_false, List.any_eq_true, beq_iff_eq,
          not_exists, not_and] at whole
        refine ⟨whole.1, fun row member => ?_⟩
        simp only [List.any_eq_true, Row.wrong, beq_iff_eq, not_exists, not_and] at right
        have known := whole.2 row member
        have same := right row member
        rcases row with ⟨_, predicted, found⟩
        cases found with
        | none => exact absurd rfl known
        | some result => cases result <;> cases predicted <;> simp_all
  · rintro ⟨enough, all⟩
    have right : rows.any (·.wrong) = false := by
      rw [List.any_eq_false]
      intro row member
      simp [Row.wrong, all row member]
    simp only [right, enough, Bool.not_true, Bool.false_or, Bool.false_eq_true, ite_false, List.any_eq_true, beq_iff_eq]
    rw [ite_eq_right]
    rintro ⟨row, member, missing⟩
    rw [all row member] at missing
    cases missing

/-- One wrong prediction is enough against a boundary, whatever is missing, and nothing else is. -/
theorem boundary_refuted (required : Nat) (rows : List Row) : boundary required rows = .notSupported ↔
    ∃ row ∈ rows, row.found = some (!row.predicted) := by
  unfold boundary
  constructor
  · intro refuted
    split at refuted
    · rename_i wrong
      simpa [List.any_eq_true, Row.wrong] using wrong
    · split at refuted <;> cases refuted
  · intro wrong
    have : rows.any (·.wrong) = true := by simpa [List.any_eq_true, Row.wrong] using wrong
    simp [this]

/-- The same points after more of them were observed. -/
inductive More : List Row → List Row → Prop where
  | nil : More [] []
  | cons {before after : Row} {first second : List Row} (inside : after.inside = before.inside)
      (predicted : after.predicted = before.predicted) (found : before.found = none ∨ after.found = before.found)
      (rest : More first second) : More (before :: first) (after :: second)

/-- A result that arrives later never changes an answer that was given before. -/
theorem boundary_stays (required : Nat) {first second : List Row} (more : More first second)
    (decided : boundary required first ≠ .undecided) : boundary required second = boundary required first := by
  have refuted : ∀ {first second : List Row}, More first second → (∃ row ∈ first, row.found = some (!row.predicted)) →
      ∃ row ∈ second, row.found = some (!row.predicted) := by
    intro first second more
    induction more with
    | nil => exact fun wrong => wrong
    | @cons before after _ _ _ predicted found _ further =>
        rintro ⟨row, member, wrong⟩
        rcases List.mem_cons.mp member with rfl | member
        · refine ⟨after, List.mem_cons_self, ?_⟩
          rcases found with missing | same
          · rw [missing] at wrong; cases wrong
          · rw [same, predicted]; exact wrong
        · obtain ⟨row, member, wrong⟩ := further ⟨row, member, wrong⟩
          exact ⟨row, List.mem_cons_of_mem _ member, wrong⟩
  have whole : ∀ {first second : List Row}, More first second → (∀ row ∈ first, row.found = some row.predicted) →
      second = first := by
    intro first second more
    induction more with
    | nil => exact fun _ => rfl
    | @cons before after _ _ inside predicted found _ further =>
        intro all
        have known := all before List.mem_cons_self
        have same : after.found = before.found := by
          rcases found with missing | same
          · rw [missing] at known; cases known
          · exact same
        have equal : after = before := by
          cases before; cases after; simp_all
        rw [equal, further fun row member => all row (List.mem_cons_of_mem _ member)]
  cases answer : boundary required first with
  | supported => rw [whole more ((boundary_supported required first).mp answer).2, answer]
  | notSupported => exact (boundary_refuted required second).mpr (refuted more ((boundary_refuted required first).mp answer))
  | undecided => exact absurd answer decided
  | notEvaluable => unfold boundary at answer; split at answer <;> first | cases answer | (split at answer <;> cases answer)

/-- A model that passes nowhere inside has no boundary, although every prediction of a failure came true. -/
theorem nowhere (required : Nat) (rows : List Row) (asked : 0 < required)
    (never : ∀ row ∈ rows, row.inside = true → row.found ≠ some true) :
    boundary required rows ≠ .supported ∧ outside required rows = .notEvaluable := by
  have idle : works required rows = false := by
    have none : rows.countP (fun row => row.inside && row.found == some true) = 0 := by
      rw [List.countP_eq_zero]
      intro row member passed
      simp only [Bool.and_eq_true, beq_iff_eq] at passed
      exact never row member passed.1 passed.2
    unfold works
    rw [none]
    exact decide_eq_false (by omega)
  refine ⟨fun supported => ?_, by simp [outside, idle]⟩
  rw [((boundary_supported required rows).mp supported).1] at idle
  cases idle

end Proofs.Boundary
