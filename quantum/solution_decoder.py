"""Decode QUBO solutions back to SAT models and verify satisfiability."""

from typing import Dict, List


def decode_qubo_to_model(
    qubo_result: Dict[int, int],
    var_map: Dict[int, int],
) -> List[int]:
    """Convert a QUBO binary solution to a PySAT-style model.

    Parameters
    ----------
    qubo_result : dict
        Mapping {qubo_var_index: 0 or 1} from the solver output.
    var_map : dict
        Mapping {sat_variable: qubo_var_index} used during encoding.

    Returns
    -------
    list of int
        Model in PySAT format: positive literal means True, negative means
        False.  Sorted by variable number (ascending).
    """
    model: List[int] = []
    for sat_var, qubo_idx in var_map.items():
        value = qubo_result.get(qubo_idx, 0)
        model.append(sat_var if value == 1 else -sat_var)
    model.sort(key=lambda lit: abs(lit))
    return model


def verify_model(model: List[int], formula) -> bool:
    """Check whether *model* satisfies every hard clause in *formula*.

    Parameters
    ----------
    model : list of int
        PySAT-style variable assignment.
    formula : WCNFPlus (or compatible)
        Weighted CNF formula whose hard clauses will be checked.

    Returns
    -------
    bool
        True if all hard clauses are satisfied, False otherwise.
    """
    true_lits = set(model)
    for clause in formula.hard:
        if not any(lit in true_lits for lit in clause):
            return False
    return True
