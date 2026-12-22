from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction
from typing import List, Optional, Sequence, Tuple


def to_fraction(value: int | float | str | Fraction) -> Fraction:
    """Convert numeric or string input to an exact Fraction."""
    if isinstance(value, Fraction):
        return value
    if isinstance(value, bool):
        raise ValueError("Nilai boolean tidak valid untuk angka.")
    if isinstance(value, int):
        return Fraction(value)
    if isinstance(value, float):
        if value != value or value in (float("inf"), float("-inf")):
            raise ValueError("Nilai tidak boleh NaN atau tak hingga.")
        return Fraction(str(value))
    if isinstance(value, str):
        cleaned = value.strip().replace(",", ".")
        if not cleaned:
            raise ValueError("Nilai numerik tidak boleh kosong.")
        return Fraction(cleaned)
    raise ValueError(f"Tipe angka tidak didukung: {type(value).__name__}")


def format_fraction(val: Fraction, mode: str = "fraction", decimals: int = 2) -> str:
    """Format a Fraction as exact fraction, decimal, or both."""
    if mode == "decimal":
        return f"{float(val):,.{decimals}f}".replace(",", "_").replace(".", ",").replace("_", ".")
    if val.denominator == 1:
        return str(val.numerator)
    frac_str = f"{val.numerator}/{val.denominator}"
    if mode == "both":
        dec_str = f"{float(val):.{decimals}f}".replace(".", ",")
        return f"{frac_str} ({dec_str})"
    return frac_str


def format_rupiah(val: Fraction) -> str:
    """Format a numeric value as Indonesian Rupiah."""
    num = float(val)
    if val.denominator == 1:
        return f"Rp {val.numerator:,}".replace(",", ".")
    return f"Rp {num:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")


@dataclass
class SimplexProblem:
    title: str
    period: str
    variable_names: List[str]
    variable_units: List[str]
    objective_coeffs: List[Fraction]
    constraint_names: List[str]
    constraint_units: List[str]
    constraint_matrix: List[List[Fraction]]
    rhs: List[Fraction]
    is_dummy: bool = False
    notes: str = ""

    def validate(self) -> None:
        n_vars = len(self.variable_names)
        n_cons = len(self.constraint_names)
        if n_vars < 1:
            raise ValueError("Minimal harus ada 1 variabel keputusan.")
        if n_cons < 1:
            raise ValueError("Minimal harus ada 1 fungsi kendala.")
        if len(self.objective_coeffs) != n_vars:
            raise ValueError("Jumlah koefisien fungsi tujuan harus sama dengan jumlah variabel.")
        if len(self.variable_units) != n_vars:
            raise ValueError("Jumlah satuan variabel harus sama dengan jumlah variabel.")
        if len(self.constraint_units) != n_cons:
            raise ValueError("Jumlah satuan kendala harus sama dengan jumlah kendala.")
        if len(self.constraint_matrix) != n_cons:
            raise ValueError("Jumlah baris matriks kendala harus sama dengan jumlah kendala.")
        if len(self.rhs) != n_cons:
            raise ValueError("Jumlah nilai kanan (RHS) harus sama dengan jumlah kendala.")
        for i, row in enumerate(self.constraint_matrix):
            if len(row) != n_vars:
                raise ValueError(
                    f"Baris kendala ke-{i + 1} ({self.constraint_names[i]}) harus memiliki {n_vars} koefisien."
                )
        for i, b in enumerate(self.rhs):
            if b < 0:
                raise ValueError(
                    f"Nilai kanan (kapasitas) kendala '{self.constraint_names[i]}' tidak boleh negatif ({b}) "
                    "untuk Metode Simpleks Standar."
                )


@dataclass
class SimplexIteration:
    iteration: int
    headers: List[str]
    basis: List[str]
    tableau: List[List[Fraction]]
    ratios: List[Optional[Fraction]]
    pivot_col: Optional[int] = None
    pivot_row: Optional[int] = None
    pivot_element: Optional[Fraction] = None
    entering_var: Optional[str] = None
    leaving_var: Optional[str] = None
    is_optimal: bool = False
    status_note: str = ""
    obe_steps: List[str] = field(default_factory=list)


@dataclass
class SimplexResult:
    status: str  # "optimal", "unbounded", "max_iterations"
    iterations: List[SimplexIteration] = field(default_factory=list)
    optimal_z: Optional[Fraction] = None
    variable_values: List[Tuple[str, str, Fraction, str]] = field(default_factory=list)
    slack_values: List[Tuple[str, str, Fraction, Fraction, str]] = field(default_factory=list)
    has_alternative_optimal: bool = False
    alternative_vars: List[str] = field(default_factory=list)
    message: str = ""


def solve_simplex_max(problem: SimplexProblem, max_iterations: int = 50) -> SimplexResult:
    """
    Solve a standard maximization linear program using exact Fraction arithmetic:
        Maximize Z = c^T x
        Subject to A x <= b, x >= 0 (with b >= 0)
    Row 0 of the tableau is the Z row: Z - c^T x = 0.
    """
    problem.validate()

    n_vars = len(problem.variable_names)
    n_cons = len(problem.constraint_names)

    var_codes = [f"X{j + 1}" for j in range(n_vars)]
    slack_codes = [f"S{i + 1}" for i in range(n_cons)]
    col_vars = var_codes + slack_codes
    headers = ["VB"] + col_vars + ["NK"]

    # Build initial tableau (Row 0 = Z, Rows 1..n_cons = constraints)
    z_row: List[Fraction] = [-c for c in problem.objective_coeffs] + [Fraction(0)] * n_cons + [Fraction(0)]
    tableau: List[List[Fraction]] = [z_row]

    for i in range(n_cons):
        slack_part = [Fraction(1) if k == i else Fraction(0) for k in range(n_cons)]
        row = list(problem.constraint_matrix[i]) + slack_part + [problem.rhs[i]]
        tableau.append(row)

    basis = ["Z"] + list(slack_codes)
    iterations: List[SimplexIteration] = []

    for it in range(max_iterations + 1):
        z_coeffs = tableau[0][:-1]

        # Select entering variable: most negative coefficient in Z row (tie-break: smallest index)
        min_val = Fraction(0)
        pivot_col: Optional[int] = None
        for col_idx, val in enumerate(z_coeffs):
            if val < min_val:
                min_val = val
                pivot_col = col_idx

        if pivot_col is None:
            # Optimal reached
            iterations.append(
                SimplexIteration(
                    iteration=it,
                    headers=list(headers),
                    basis=list(basis),
                    tableau=[list(r) for r in tableau],
                    ratios=[None] * len(tableau),
                    is_optimal=True,
                    status_note="Semua koefisien baris Z sudah >= 0. Solusi optimal tercapai.",
                )
            )
            return _build_optimal_result(problem, var_codes, slack_codes, col_vars, basis, tableau, iterations)

        # Compute ratios for constraint rows
        ratios: List[Optional[Fraction]] = [None]
        pivot_row: Optional[int] = None
        min_ratio: Optional[Fraction] = None

        for r in range(1, len(tableau)):
            a_rc = tableau[r][pivot_col]
            rhs_r = tableau[r][-1]
            if a_rc > 0:
                ratio = rhs_r / a_rc
                ratios.append(ratio)
                if min_ratio is None or ratio < min_ratio:
                    min_ratio = ratio
                    pivot_row = r
            else:
                ratios.append(None)

        if pivot_row is None:
            iterations.append(
                SimplexIteration(
                    iteration=it,
                    headers=list(headers),
                    basis=list(basis),
                    tableau=[list(r) for r in tableau],
                    ratios=ratios,
                    pivot_col=pivot_col,
                    entering_var=col_vars[pivot_col],
                    is_optimal=False,
                    status_note=(
                        f"Kolom pivot {col_vars[pivot_col]} tidak memiliki koefisien positif pada baris kendala. "
                        "Solusi tidak terbatas (unbounded)."
                    ),
                )
            )
            return SimplexResult(
                status="unbounded",
                iterations=iterations,
                message="Masalah tidak memiliki batas atas (unbounded). Periksa kembali fungsi kendala.",
            )

        pivot_elem = tableau[pivot_row][pivot_col]
        entering = col_vars[pivot_col]
        leaving = basis[pivot_row]

        obe_steps: List[str] = [
            f"Baris Pivot Baru ({entering}) = Baris Lama ({leaving}) / {format_fraction(pivot_elem)}"
        ]
        for r in range(len(tableau)):
            if r == pivot_row:
                continue
            factor = tableau[r][pivot_col]
            row_label = basis[r]
            if factor == 0:
                obe_steps.append(f"Baris Baru ({row_label}) = Tetap (koefisien kolom pivot sudah 0)")
            else:
                obe_steps.append(
                    f"Baris Baru ({row_label}) = Baris Lama ({row_label}) - ({format_fraction(factor)}) x Baris Pivot Baru ({entering})"
                )

        iterations.append(
            SimplexIteration(
                iteration=it,
                headers=list(headers),
                basis=list(basis),
                tableau=[list(r) for r in tableau],
                ratios=ratios,
                pivot_col=pivot_col,
                pivot_row=pivot_row,
                pivot_element=pivot_elem,
                entering_var=entering,
                leaving_var=leaving,
                is_optimal=False,
                status_note=(
                    f"Variabel masuk: {entering} (kolom pivot), variabel keluar: {leaving} (baris pivot), "
                    f"elemen pivot = {format_fraction(pivot_elem)}."
                ),
                obe_steps=obe_steps,
            )
        )

        if it == max_iterations:
            return SimplexResult(
                status="max_iterations",
                iterations=iterations,
                message=f"Iterasi dihentikan setelah mencapai batas maksimum ({max_iterations} iterasi).",
            )

        # Perform Gauss-Jordan pivoting
        new_tableau = [list(r) for r in tableau]
        new_pivot_row = [val / pivot_elem for val in new_tableau[pivot_row]]
        new_tableau[pivot_row] = new_pivot_row

        for r in range(len(new_tableau)):
            if r == pivot_row:
                continue
            factor = new_tableau[r][pivot_col]
            if factor != 0:
                new_tableau[r] = [
                    new_tableau[r][c] - factor * new_pivot_row[c]
                    for c in range(len(new_pivot_row))
                ]

        tableau = new_tableau
        basis[pivot_row] = entering

    return SimplexResult(
        status="max_iterations",
        iterations=iterations,
        message=f"Iterasi dihentikan setelah mencapai batas maksimum ({max_iterations} iterasi).",
    )


def _build_optimal_result(
    problem: SimplexProblem,
    var_codes: Sequence[str],
    slack_codes: Sequence[str],
    col_vars: Sequence[str],
    basis: Sequence[str],
    tableau: Sequence[Sequence[Fraction]],
    iterations: List[SimplexIteration],
) -> SimplexResult:
    basis_map = {basis[r]: tableau[r][-1] for r in range(1, len(tableau))}
    optimal_z = tableau[0][-1]

    variable_values = []
    for j, code in enumerate(var_codes):
        val = basis_map.get(code, Fraction(0))
        variable_values.append((code, problem.variable_names[j], val, problem.variable_units[j]))

    slack_values = []
    for i, code in enumerate(slack_codes):
        s_val = basis_map.get(code, Fraction(0))
        used = problem.rhs[i] - s_val
        slack_values.append((code, problem.constraint_names[i], used, s_val, problem.constraint_units[i]))

    basis_set = set(basis[1:])
    alternative_vars = [
        col_vars[c]
        for c in range(len(col_vars))
        if col_vars[c] not in basis_set and tableau[0][c] == 0
    ]

    return SimplexResult(
        status="optimal",
        iterations=iterations,
        optimal_z=optimal_z,
        variable_values=variable_values,
        slack_values=slack_values,
        has_alternative_optimal=len(alternative_vars) > 0,
        alternative_vars=alternative_vars,
        message="Solusi optimal berhasil ditemukan.",
    )
