from __future__ import annotations

import json
from fractions import Fraction
from pathlib import Path
from typing import Any, Dict, List

from simplex_solver import UniversalSimplexProblem, format_fraction, to_fraction


def get_presets() -> Dict[str, UniversalSimplexProblem]:
    """Built-in universal Linear Programming examples."""
    return {
        "Maksimasi Produksi (Standar <=)": UniversalSimplexProblem(
            title="Contoh Maksimasi Keuntungan Produksi (Standar <=)",
            sense="max",
            objective_unit="Rp",
            variable_names=["Produk A", "Produk B"],
            variable_units=["unit", "unit"],
            objective_coeffs=[Fraction(30000), Fraction(50000)],
            constraint_names=["Kapasitas Mesin 1", "Kapasitas Mesin 2", "Jam Kerja Perakitan"],
            constraint_units=["jam", "jam", "jam"],
            constraint_signs=["<=", "<=", "<="],
            constraint_matrix=[
                [Fraction(1), Fraction(0)],
                [Fraction(0), Fraction(2)],
                [Fraction(3), Fraction(2)],
            ],
            rhs=[Fraction(4), Fraction(12), Fraction(18)],
            notes="Contoh klasik Program Linier Maksimasi (Simpleks Standar 1 fase).",
        ),
        "Minimasi Biaya Campuran (>=)": UniversalSimplexProblem(
            title="Contoh Minimasi Biaya Pakan / Campuran (Two-Phase)",
            sense="min",
            objective_unit="Rp",
            variable_names=["Bahan Baku P", "Bahan Baku Q"],
            variable_units=["kg", "kg"],
            objective_coeffs=[Fraction(4000), Fraction(6000)],
            constraint_names=["Kebutuhan Protein Minimum", "Kebutuhan Mineral Minimum"],
            constraint_units=["gram", "gram"],
            constraint_signs=[">=", ">="],
            constraint_matrix=[
                [Fraction(2), Fraction(1)],
                [Fraction(1), Fraction(3)],
            ],
            rhs=[Fraction(8), Fraction(9)],
            notes="Contoh Minimasi dengan kendala >= (otomatis menjalankan Simpleks Dua Fase).",
        ),
        "Campuran Kendala (<=, =, >=)": UniversalSimplexProblem(
            title="Contoh Optimasi dengan Kendala Campuran (<=, =, >=)",
            sense="max",
            objective_unit="unit",
            variable_names=["Variabel X1", "Variabel X2", "Variabel X3"],
            variable_units=["unit", "unit", "unit"],
            objective_coeffs=[Fraction(5), Fraction(4), Fraction(3)],
            constraint_names=["Batas Bahan Maksimum", "Target Produksi Tepat", "Batas Permintaan Minimum"],
            constraint_units=["kg", "unit", "unit"],
            constraint_signs=["<=", "=", ">="],
            constraint_matrix=[
                [Fraction(2), Fraction(3), Fraction(1)],
                [Fraction(1), Fraction(1), Fraction(1)],
                [Fraction(1), Fraction(0), Fraction(2)],
            ],
            rhs=[Fraction(20), Fraction(8), Fraction(6)],
            notes="Contoh gabungan tiga jenis tanda kendala sekaligus menggunakan Two-Phase Simplex.",
        ),
        "Mulai Baru (Kosong 2x2)": UniversalSimplexProblem(
            title="Model Program Linier Baru",
            sense="max",
            objective_unit="",
            variable_names=["Variabel 1", "Variabel 2"],
            variable_units=["unit", "unit"],
            objective_coeffs=[Fraction(0), Fraction(0)],
            constraint_names=["Kendala 1", "Kendala 2"],
            constraint_units=["unit", "unit"],
            constraint_signs=["<=", "<="],
            constraint_matrix=[
                [Fraction(0), Fraction(0)],
                [Fraction(0), Fraction(0)],
            ],
            rhs=[Fraction(0), Fraction(0)],
            notes="Template kosong siap diisi untuk kasus optimasi apa pun.",
        ),
    }


def problem_to_dict(problem: UniversalSimplexProblem) -> Dict[str, Any]:
    return {
        "title": problem.title,
        "sense": problem.sense,
        "objective_unit": problem.objective_unit,
        "notes": problem.notes,
        "variables": [
            {
                "name": problem.variable_names[i],
                "unit": problem.variable_units[i],
                "coeff": format_fraction(problem.objective_coeffs[i], "fraction"),
            }
            for i in range(len(problem.variable_names))
        ],
        "constraints": [
            {
                "name": problem.constraint_names[i],
                "unit": problem.constraint_units[i],
                "sign": problem.constraint_signs[i],
                "rhs": format_fraction(problem.rhs[i], "fraction"),
                "coeffs": [format_fraction(a, "fraction") for a in problem.constraint_matrix[i]],
            }
            for i in range(len(problem.constraint_names))
        ],
    }


def dict_to_problem(data: Dict[str, Any]) -> UniversalSimplexProblem:
    variables = data.get("variables", [])
    constraints = data.get("constraints", [])
    if not isinstance(variables, list) or not isinstance(constraints, list):
        raise ValueError("Format JSON tidak valid: field 'variables' dan 'constraints' harus berupa list.")

    return UniversalSimplexProblem(
        title=str(data.get("title", "Model Program Linier")).strip() or "Model Program Linier",
        sense=str(data.get("sense", "max")).strip().lower(),
        objective_unit=str(data.get("objective_unit", "")).strip(),
        variable_names=[str(v.get("name", f"X{i + 1}")).strip() or f"X{i + 1}" for i, v in enumerate(variables)],
        variable_units=[str(v.get("unit", "unit")).strip() or "unit" for v in variables],
        objective_coeffs=[to_fraction(v.get("coeff", "0")) for v in variables],
        constraint_names=[str(c.get("name", f"Kendala {i + 1}")).strip() or f"Kendala {i + 1}" for i, c in enumerate(constraints)],
        constraint_units=[str(c.get("unit", "unit")).strip() or "unit" for c in constraints],
        constraint_signs=[str(c.get("sign", "<=")).strip() for c in constraints],
        constraint_matrix=[[to_fraction(a) for a in c.get("coeffs", [])] for c in constraints],
        rhs=[to_fraction(c.get("rhs", "0")) for c in constraints],
        notes=str(data.get("notes", "")).strip(),
    )


def save_problem_json(problem: UniversalSimplexProblem, path: Path) -> None:
    path.write_text(json.dumps(problem_to_dict(problem), indent=2, ensure_ascii=False), encoding="utf-8")


def load_problem_json(path: Path) -> UniversalSimplexProblem:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("Isi file JSON harus berupa objek model.")
    return dict_to_problem(raw)
