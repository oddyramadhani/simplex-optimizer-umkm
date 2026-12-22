from __future__ import annotations

import argparse
from pathlib import Path
from typing import List

from presets import get_presets, load_problem_json
from simplex_solver import (
    SimplexIteration,
    UniversalSimplexProblem,
    format_fraction,
    format_objective_value,
    solve_universal_simplex,
)


def render_ascii_table(headers: List[str], rows: List[List[str]]) -> str:
    widths = [len(h) for h in headers]
    for row in rows:
        for idx, cell in enumerate(row):
            widths[idx] = max(widths[idx], len(cell))

    sep = "+" + "+".join("-" * (w + 2) for w in widths) + "+"
    lines = [sep]
    lines.append("|" + "|".join(f" {h.center(widths[i])} " for i, h in enumerate(headers)) + "|")
    lines.append(sep)
    for row in rows:
        lines.append(
            "|"
            + "|".join(
                f" {cell.rjust(widths[i]) if i > 0 else cell.ljust(widths[i])} "
                for i, cell in enumerate(row)
            )
            + "|"
        )
    lines.append(sep)
    return "\n".join(lines)


def print_model(problem: UniversalSimplexProblem) -> None:
    sense_lbl = "Maksimasi (Z_max)" if problem.sense == "max" else "Minimasi (Z_min)"
    print("=" * 80)
    print(problem.title)
    print(f"Tujuan: {sense_lbl}")
    print("=" * 80)

    z_terms = [f"{format_fraction(c)} X{i + 1}" for i, c in enumerate(problem.objective_coeffs)]
    print(f"\nFungsi Tujuan:  {'Z_max' if problem.sense == 'max' else 'Z_min'} = {' + '.join(z_terms)}")
    print("Fungsi Kendala:")
    for i, name in enumerate(problem.constraint_names):
        terms = [f"{format_fraction(a)} X{j + 1}" for j, a in enumerate(problem.constraint_matrix[i])]
        print(
            f"  ({i + 1}) {' + '.join(terms)} {problem.constraint_signs[i]} {format_fraction(problem.rhs[i])}  "
            f"[{name}, {problem.constraint_units[i]}]"
        )
    print("  Non-negativitas: " + ", ".join(f"X{j + 1}" for j in range(len(problem.variable_names))) + " >= 0")


def print_iteration(it: SimplexIteration, mode: str) -> None:
    print(f"\n--- {it.phase_label} | Tabel Iterasi {it.iteration} ---")
    headers = it.headers + (["Rasio"] if not it.is_optimal else [])
    rows: List[List[str]] = []

    for r_idx, row in enumerate(it.tableau):
        vb = f"*{it.basis[r_idx]}" if it.pivot_row == r_idx else it.basis[r_idx]
        cells = []
        for c_idx, val in enumerate(row):
            txt = format_fraction(val, mode=mode)
            if it.pivot_row == r_idx and it.pivot_col == c_idx:
                txt = f"[{txt}]"
            cells.append(txt)
        if not it.is_optimal:
            ratio = it.ratios[r_idx]
            cells.append("-" if ratio is None else format_fraction(ratio, mode=mode))
        rows.append([vb] + cells)

    print(render_ascii_table(headers, rows))
    print(f"Keterangan: {it.status_note}")
    if it.obe_steps:
        print("Rumus OBE:")
        for step in it.obe_steps:
            print(f"  - {step}")


def main() -> None:
    presets = get_presets()
    preset_names = list(presets.keys())

    parser = argparse.ArgumentParser(description="Kalkulator Metode Simpleks Universal (CLI)")
    parser.add_argument("--preset", choices=preset_names, default=preset_names[0], help="Pilih preset contoh.")
    parser.add_argument("--file", type=str, default=None, help="Path file model JSON kustom.")
    parser.add_argument("--format", choices=["fraction", "decimal", "both"], default="fraction", help="Format angka.")
    args = parser.parse_args()

    problem = load_problem_json(Path(args.file)) if args.file else presets[args.preset]
    print_model(problem)

    result = solve_universal_simplex(problem)
    print(f"\nMetode yang digunakan: {result.method_used}")
    if result.normalization_notes:
        print("Normalisasi NK Negatif:")
        for note in result.normalization_notes:
            print(f"  - {note}")

    for it in result.iterations:
        print_iteration(it, mode=args.format)

    print("\n" + "=" * 80)
    print(f"STATUS: {result.status.upper()} | {result.message}")
    if result.status == "optimal" and result.optimal_z is not None:
        z_lbl = "Z_max" if problem.sense == "max" else "Z_min"
        print(
            f"Nilai Optimal ({z_lbl}): {format_objective_value(result.optimal_z, problem.objective_unit)} "
            f"(eksak: {format_fraction(result.optimal_z, 'both')})"
        )
        print("\nNilai Variabel Keputusan Optimal:")
        for code, name, val, unit in result.variable_values:
            print(f"  - {code} ({name}): {format_fraction(val, 'both')} {unit}")
        print("\nAnalisis Kendala (Slack / Surplus / Tepat):")
        for ca in result.constraint_analysis:
            st = "BINDING (Tepat Batas)" if ca.is_binding else f"{ca.diff_type}: {format_fraction(ca.diff, 'both')} {ca.unit}"
            print(
                f"  - {ca.code} ({ca.name}): LHS = {format_fraction(ca.lhs_used, args.format)} "
                f"{ca.sign} {format_fraction(ca.rhs_limit, args.format)} {ca.unit} | {st}"
            )
        if result.has_alternative_optimal:
            print(f"\nCatatan: Terdeteksi solusi optimal alternatif pada variabel: {', '.join(result.alternative_vars)}")
    print("=" * 80)


if __name__ == "__main__":
    main()
