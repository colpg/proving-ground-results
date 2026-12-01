import Khrapchenko.Statements
open Khrapchenko

theorem Khrapchenko.adjb_iff : ∀ x y : List Bool, adjb x y = true → Adj x y := by
  intro x y h
  simpa [adjb, Adj, List.any_eq_true, List.mem_range] using h
