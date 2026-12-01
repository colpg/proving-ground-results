import Khrapchenko.Statements
import Proofs.flip_flip
import Proofs.length_flip
open Khrapchenko

theorem Khrapchenko.adj_symm : Khrapchenko.adj_symm.Statement := by
  intro x y ⟨i, hi, hy⟩
  refine ⟨i, ?_, ?_⟩
  · rw [hy, Khrapchenko.length_flip i x]; exact hi
  · rfl
