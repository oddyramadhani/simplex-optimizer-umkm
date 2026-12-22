from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction
from typing import Dict, List, Optional, Sequence, Tuple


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


def format_objective_value(val: Fraction, unit: str = "") -> str:
    """Format optimal Z value with optional currency or custom unit."""
    u = unit.strip()
    if u.lower() in ("rp", "idr", "rupiah"):
        if val.denominator == 1:
            return f"Rp {val.numerator:,}".replace(",", ".")
        return f"Rp {float(val):,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")
    base = format_fraction(val, "decimal") if val.denominator != 1 else f"{val.numerator:,}".replace(",", ".")
    return f"{base} {u}".strip()


@dataclass
class UniversalSimplexProblem:
    title: str
    sense: str  # "max" or "min"
    objective_unit: str
    variable_names: List[str]
    variable_units: List[str]
    objective_coeffs: List[Fraction]
    constraint_names: List[str]
    constraint_units: List[str]
    constraint_signs: List[str]  # "<=", "=", ">="
    constraint_matrix: List[List[Fraction]]
    rhs: List[Fraction]
    notes: str = ""

    def validate(self) -> None:
        if self.sense not in ("max", "min"):
            raise ValueError("Jenis optimasi harus 'max' (Maksimasi) atau 'min' (Minimasi).")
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
        if len(self.constraint_signs) != n_cons:
            raise ValueError("Jumlah tanda pertidaksamaan harus sama dengan jumlah kendala.")
        if len(self.constraint_matrix) != n_cons:
            raise ValueError("Jumlah baris matriks kendala harus sama dengan jumlah kendala.")
        if len(self.rhs) != n_cons:
            raise ValueError("Jumlah nilai kanan (RHS) harus sama dengan jumlah kendala.")
        for i, sign in enumerate(self.constraint_signs):
            if sign not in ("<=", "=", ">="):
                raise ValueError(f"Tanda kendala ke-{i + 1} tidak valid: '{sign}'. Gunakan <=, =, atau >=.")
        for i, row in enumerate(self.constraint_matrix):
            if len(row) != n_vars:
                raise ValueError(
                    f"Baris kendala ke-{i + 1} ({self.constraint_names[i]}) harus memiliki {n_vars} koefisien."
                )


@dataclass
class SimplexIteration:
    iteration: int
    phase: int  # 1 = Phase I (Two-Phase), 2 = Phase II / Standard Simplex
    phase_label: str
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
class ConstraintAnalysis:
    code: str
    name: str
    sign: str
    lhs_used: Fraction
    rhs_limit: Fraction
    diff: Fraction  # slack (>=0 for <=), surplus (>=0 for >=), 0 for =
    diff_type: str  # "Slack", "Surplus", "Tepat"
    is_binding: bool
    unit: str


@dataclass
class UniversalSimplexResult:
    status: str  # "optimal", "unbounded", "infeasible", "max_iterations"
    method_used: str  # "Simpleks Standar" or "Simpleks Dua Fase (Two-Phase)"
    used_two_phase: bool
    normalization_notes: List[str] = field(default_factory=list)
    canonical_constraints: List[str] = field(default_factory=list)
    iterations: List[SimplexIteration] = field(default_factory=list)
    optimal_z: Optional[Fraction] = None
    variable_values: List[Tuple[str, str, Fraction, str]] = field(default_factory=list)
    constraint_analysis: List[ConstraintAnalysis] = field(default_factory=list)
    has_alternative_optimal: bool = False
    alternative_vars: List[str] = field(default_factory=list)
    message: str = ""


def _run_simplex_phase(
    phase: int,
    phase_label: str,
    col_vars: List[str],
    basis: List[str],
    tableau: List[List[Fraction]],
    max_iterations: int,
    start_iter: int = 0,
) -> Tuple[str, List[SimplexIteration], List[str], List[List[Fraction]]]:
    """Run maximization simplex pivoting on the supplied canonical tableau."""
    headers = ["VB"] + list(col_vars) + ["NK"]
    iterations: List[SimplexIteration] = []

    for step in range(max_iterations + 1):
        it_num = start_iter + step
        z_coeffs = tableau[0][:-1]

        # Most negative entering column (tie-break: smallest column index / Bland-style)
        min_val = Fraction(0)
        pivot_col: Optional[int] = None
        for col_idx, val in enumerate(z_coeffs):
            if val < min_val:
                min_val = val
                pivot_col = col_idx

        if pivot_col is None:
            note = (
                "Semua koefisien baris W' sudah >= 0. Fase 1 selesai."
                if phase == 1
                else "Semua koefisien baris Z sudah >= 0. Solusi optimal tercapai."
            )
            iterations.append(
                SimplexIteration(
                    iteration=it_num,
                    phase=phase,
                    phase_label=phase_label,
                    headers=list(headers),
                    basis=list(basis),
                    tableau=[list(r) for r in tableau],
                    ratios=[None] * len(tableau),
                    is_optimal=True,
                    status_note=note,
                )
            )
            return "optimal", iterations, basis, tableau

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
                    iteration=it_num,
                    phase=phase,
                    phase_label=phase_label,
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
            return "unbounded", iterations, basis, tableau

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
                iteration=it_num,
                phase=phase,
                phase_label=phase_label,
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

        if step == max_iterations:
            return "max_iterations", iterations, basis, tableau

        # Gauss-Jordan elimination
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

    return "max_iterations", iterations, basis, tableau


def solve_universal_simplex(problem: UniversalSimplexProblem, max_iterations: int = 80) -> UniversalSimplexResult:
    """
    Universal exact Linear Programming solver using Standard Simplex or Two-Phase Simplex.
    Supports:
      - Objective: Maximize (max) or Minimize (min)
      - Constraints: <=, =, >=
      - Automatic normalization of negative RHS
      - Exact Fraction arithmetic (no floating-point drift or Big-M approximation)
    """
    problem.validate()

    n_vars = len(problem.variable_names)
    n_cons = len(problem.constraint_names)

    # 1. Normalize negative RHS
    norm_matrix: List[List[Fraction]] = []
    norm_signs: List[str] = []
    norm_rhs: List[Fraction] = []
    norm_notes: List[str] = []

    for i in range(n_cons):
        row = list(problem.constraint_matrix[i])
        sign = problem.constraint_signs[i]
        b = problem.rhs[i]
        if b < 0:
            row = [-a for a in row]
            b = -b
            old_sign = sign
            if sign == "<=":
                sign = ">="
            elif sign == ">=":
                sign = "<="
            norm_notes.append(
                f"Kendala ({i + 1}) '{problem.constraint_names[i]}' memiliki NK negatif: "
                f"dikalikan -1 sehingga tanda berubah dari {old_sign} menjadi {sign} (NK = {format_fraction(b)})."
            )
        norm_matrix.append(row)
        norm_signs.append(sign)
        norm_rhs.append(b)

    # 2. Construct Slack (S), Surplus (E), and Artificial (A) columns
    var_codes = [f"X{j + 1}" for j in range(n_vars)]
    extra_vars: List[str] = []
    artificial_vars: List[str] = []
    row_extra_entries: List[Dict[str, Fraction]] = []
    initial_basis: List[str] = []
    canonical_strs: List[str] = []

    for i in range(n_cons):
        sign = norm_signs[i]
        entries: Dict[str, Fraction] = {}
        terms = [f"{format_fraction(norm_matrix[i][j])} X{j + 1}" for j in range(n_vars)]
        if sign == "<=":
            s_code = f"S{i + 1}"
            extra_vars.append(s_code)
            entries[s_code] = Fraction(1)
            initial_basis.append(s_code)
            terms.append(f"+ {s_code}")
        elif sign == ">=":
            e_code = f"E{i + 1}"
            a_code = f"A{i + 1}"
            extra_vars.append(e_code)
            artificial_vars.append(a_code)
            entries[e_code] = Fraction(-1)
            entries[a_code] = Fraction(1)
            initial_basis.append(a_code)
            terms.append(f"- {e_code} + {a_code}")
        else:  # "="
            a_code = f"A{i + 1}"
            artificial_vars.append(a_code)
            entries[a_code] = Fraction(1)
            initial_basis.append(a_code)
            terms.append(f"+ {a_code}")

        lhs_str = " + ".join(terms[:-1]) + " " + terms[-1]
        canonical_strs.append(f"{lhs_str} = {format_fraction(norm_rhs[i])}")
        row_extra_entries.append(entries)

    use_two_phase = len(artificial_vars) > 0
    method_used = "Simpleks Dua Fase (Two-Phase)" if use_two_phase else "Simpleks Standar"
    all_iterations: List[SimplexIteration] = []

    # Build constraint rows for full column set (X + S/E + A)
    phase1_cols = var_codes + extra_vars + artificial_vars
    con_rows_full: List[List[Fraction]] = []
    for i in range(n_cons):
        row = list(norm_matrix[i])
        for v in extra_vars + artificial_vars:
            row.append(row_extra_entries[i].get(v, Fraction(0)))
        row.append(norm_rhs[i])
        con_rows_full.append(row)

    basis = ["W'" if use_two_phase else ("Z" if problem.sense == "max" else "Z'")] + list(initial_basis)

    if use_two_phase:
        # Phase 1: Maximize W' = -sum(A_k)  =>  W' + sum(A_k) = 0
        art_set = set(artificial_vars)
        w_row = [Fraction(1) if col in art_set else Fraction(0) for col in phase1_cols] + [Fraction(0)]
        # Eliminate artificial variables from W' row using their initial basis rows
        for r_idx, b_var in enumerate(initial_basis):
            if b_var in art_set:
                w_row = [w_row[c] - con_rows_full[r_idx][c] for c in range(len(w_row))]

        p1_tableau = [w_row] + con_rows_full
        status1, iters1, basis1, tab1 = _run_simplex_phase(
            phase=1,
            phase_label="Fase 1 (Eliminasi Variabel Artificial)",
            col_vars=phase1_cols,
            basis=basis,
            tableau=p1_tableau,
            max_iterations=max_iterations,
            start_iter=0,
        )
        all_iterations.extend(iters1)

        if status1 != "optimal":
            return UniversalSimplexResult(
                status=status1,
                method_used=method_used,
                used_two_phase=True,
                normalization_notes=norm_notes,
                canonical_constraints=canonical_strs,
                iterations=all_iterations,
                message=f"Fase 1 berhenti dengan status: {status1}.",
            )

        # Check feasibility: W' optimal must be 0 (otherwise W = -W' > 0 => infeasible)
        if tab1[0][-1] < 0:
            return UniversalSimplexResult(
                status="infeasible",
                method_used=method_used,
                used_two_phase=True,
                normalization_notes=norm_notes,
                canonical_constraints=canonical_strs,
                iterations=all_iterations,
                message=(
                    f"Masalah tidak memiliki solusi layak (INFEASIBLE). "
                    f"Nilai minimum jumlah variabel artificial W = {format_fraction(-tab1[0][-1])} > 0."
                ),
            )

        # Handle degenerate artificial variables remaining in basis at value 0
        non_art_count = len(var_codes) + len(extra_vars)
        keep_rows: List[int] = [0]
        for r in range(1, len(tab1)):
            if basis1[r] in art_set:
                # Attempt to pivot out using any non-zero non-artificial column
                pivot_c = None
                for c in range(non_art_count):
                    if tab1[r][c] != 0:
                        pivot_c = c
                        break
                if pivot_c is not None:
                    piv = tab1[r][pivot_c]
                    tab1[r] = [v / piv for v in tab1[r]]
                    for rr in range(len(tab1)):
                        if rr == r:
                            continue
                        fac = tab1[rr][pivot_c]
                        if fac != 0:
                            tab1[rr] = [tab1[rr][c] - fac * tab1[r][c] for c in range(len(tab1[r]))]
                    basis1[r] = phase1_cols[pivot_c]
                    keep_rows.append(r)
                else:
                    # Redundant constraint (0 = 0), safely drop row
                    continue
            else:
                keep_rows.append(r)

        # Drop artificial columns for Phase 2
        phase2_cols = var_codes + extra_vars
        p2_basis = ["Z" if problem.sense == "max" else "Z'"] + [basis1[r] for r in keep_rows[1:]]
        p2_con_rows = [
            tab1[r][:non_art_count] + [tab1[r][-1]]
            for r in keep_rows[1:]
        ]
    else:
        phase2_cols = var_codes + extra_vars
        p2_basis = basis
        p2_con_rows = con_rows_full

    # 3. Build Phase 2 Objective Row (Standard Maximization Form)
    # Max Z: Z - c^T x = 0  =>  [-c, 0..0 | 0]
    # Min Z (via Max Z' = -Z): Z' + c^T x = 0  =>  [+c, 0..0 | 0]
    sign_mult = Fraction(-1) if problem.sense == "max" else Fraction(1)
    z_row = [sign_mult * c for c in problem.objective_coeffs] + [Fraction(0)] * len(extra_vars) + [Fraction(0)]

    # Canonicalize z_row against current basis
    col_index = {name: idx for idx, name in enumerate(phase2_cols)}
    for r_idx, b_var in enumerate(p2_basis[1:]):
        if b_var in col_index:
            c_idx = col_index[b_var]
            factor = z_row[c_idx]
            if factor != 0:
                z_row = [z_row[c] - factor * p2_con_rows[r_idx][c] for c in range(len(z_row))]

    p2_tableau = [z_row] + p2_con_rows
    p2_label = "Fase 2 (Optimasi Fungsi Tujuan)" if use_two_phase else "Simpleks Standar"

    status2, iters2, final_basis, final_tab = _run_simplex_phase(
        phase=2,
        phase_label=p2_label,
        col_vars=phase2_cols,
        basis=p2_basis,
        tableau=p2_tableau,
        max_iterations=max_iterations,
        start_iter=0,
    )
    all_iterations.extend(iters2)

    if status2 == "unbounded":
        return UniversalSimplexResult(
            status="unbounded",
            method_used=method_used,
            used_two_phase=use_two_phase,
            normalization_notes=norm_notes,
            canonical_constraints=canonical_strs,
            iterations=all_iterations,
            message="Masalah tidak memiliki batas optimal (UNBOUNDED). Periksa kembali fungsi kendala.",
        )

    if status2 != "optimal":
        return UniversalSimplexResult(
            status="max_iterations",
            method_used=method_used,
            used_two_phase=use_two_phase,
            normalization_notes=norm_notes,
            canonical_constraints=canonical_strs,
            iterations=all_iterations,
            message=f"Iterasi dihentikan setelah mencapai batas maksimum ({max_iterations} iterasi).",
        )

    # 4. Extract optimal solution and constraint utilization analysis
    basis_map = {final_basis[r]: final_tab[r][-1] for r in range(1, len(final_tab))}
    raw_z = final_tab[0][-1]
    optimal_z = raw_z if problem.sense == "max" else -raw_z

    var_values: List[Tuple[str, str, Fraction, str]] = []
    x_vec: List[Fraction] = []
    for j, code in enumerate(var_codes):
        val = basis_map.get(code, Fraction(0))
        x_vec.append(val)
        var_values.append((code, problem.variable_names[j], val, problem.variable_units[j]))

    con_analysis: List[ConstraintAnalysis] = []
    for i in range(n_cons):
        lhs_val = sum((problem.constraint_matrix[i][j] * x_vec[j] for j in range(n_vars)), Fraction(0))
        rhs_orig = problem.rhs[i]
        orig_sign = problem.constraint_signs[i]
        if orig_sign == "<=":
            diff = rhs_orig - lhs_val
            diff_type = "Slack"
            is_binding = diff == 0
        elif orig_sign == ">=":
            diff = lhs_val - rhs_orig
            diff_type = "Surplus"
            is_binding = diff == 0
        else:
            diff = abs(lhs_val - rhs_orig)
            diff_type = "Tepat"
            is_binding = True

        con_analysis.append(
            ConstraintAnalysis(
                code=f"K{i + 1}",
                name=problem.constraint_names[i],
                sign=orig_sign,
                lhs_used=lhs_val,
                rhs_limit=rhs_orig,
                diff=diff,
                diff_type=diff_type,
                is_binding=is_binding,
                unit=problem.constraint_units[i],
            )
        )

    basis_set = set(final_basis[1:])
    alt_vars = [
        phase2_cols[c]
        for c in range(len(phase2_cols))
        if phase2_cols[c] not in basis_set and final_tab[0][c] == 0
    ]

    return UniversalSimplexResult(
        status="optimal",
        method_used=method_used,
        used_two_phase=use_two_phase,
        normalization_notes=norm_notes,
        canonical_constraints=canonical_strs,
        iterations=all_iterations,
        optimal_z=optimal_z,
        variable_values=var_values,
        constraint_analysis=con_analysis,
        has_alternative_optimal=len(alt_vars) > 0,
        alternative_vars=alt_vars,
        message="Solusi optimal berhasil ditemukan.",
    )
