from __future__ import annotations

import argparse
from typing import List

from data_batik import get_batik_wecono_asri_dummy
from simplex_solver import SimplexIteration, SimplexProblem, format_fraction, format_rupiah, solve_simplex_max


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
        lines.append("|" + "|".join(f" {cell.rjust(widths[i]) if i > 0 else cell.ljust(widths[i])} " for i, cell in enumerate(row)) + "|")
    lines.append(sep)
    return "\n".join(lines)


def print_model(problem: SimplexProblem) -> None:
    print("=" * 78)
    print(problem.title)
    print(f"Periode: {problem.period}")
    if problem.is_dummy:
        print(f"[DATA DUMMY] {problem.notes}")
    print("=" * 78)

    z_terms = [f"{format_fraction(c)} X{i + 1}" for i, c in enumerate(problem.objective_coeffs)]
    print("\n1. Fungsi Tujuan (Maksimasi Keuntungan):")
    print(f"   Z_max = {' + '.join(z_terms)}")

    print("\n2. Fungsi Kendala:")
    for i, name in enumerate(problem.constraint_names):
        terms = [f"{format_fraction(a)} X{j + 1}" for j, a in enumerate(problem.constraint_matrix[i])]
        print(f"   ({i + 1}) {' + '.join(terms)} <= {format_fraction(problem.rhs[i])}  [{name}, {problem.constraint_units[i]}]")
    print("   Non-negativitas: " + ", ".join(f"X{j + 1}" for j in range(len(problem.variable_names))) + " >= 0")


def print_iteration(it: SimplexIteration, mode: str) -> None:
    print(f"\n--- Tabel Iterasi {it.iteration} ---")
    headers = it.headers + (["Rasio"] if not it.is_optimal else [])
    rows: List[List[str]] = []

    for r_idx, row in enumerate(it.tableau):
        vb = it.basis[r_idx]
        if it.pivot_row == r_idx:
            vb = f"*{vb}"
        formatted_cells = []
        for c_idx, val in enumerate(row):
            txt = format_fraction(val, mode=mode)
            if it.pivot_row == r_idx and it.pivot_col == c_idx:
                txt = f"[{txt}]"
            formatted_cells.append(txt)
        if not it.is_optimal:
            ratio = it.ratios[r_idx]
            formatted_cells.append("-" if ratio is None else format_fraction(ratio, mode=mode))
        rows.append([vb] + formatted_cells)

    print(render_ascii_table(headers, rows))
    print(f"Keterangan: {it.status_note}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Kalkulator Metode Simpleks (CLI) — Batik Wecono Asri")
    parser.add_argument(
        "--format",
        choices=["fraction", "decimal", "both"],
        default="fraction",
        help="Format tampilan angka tabel iterasi (default: fraction).",
    )
    args = parser.parse_args()

    problem = get_batik_wecono_asri_dummy()
    print_model(problem)

    result = solve_simplex_max(problem)
    for it in result.iterations:
        print_iteration(it, mode=args.format)

    print("\n" + "=" * 78)
    print(f"STATUS: {result.status.upper()} — {result.message}")
    if result.status == "optimal" and result.optimal_z is not None:
        print(f"Keuntungan Maksimal (Z_max): {format_rupiah(result.optimal_z)} ({format_fraction(result.optimal_z, 'both')})")
        print("\nKombinasi Produksi Optimal:")
        for code, name, val, unit in result.variable_values:
            print(f"  - {code} ({name}): {format_fraction(val, 'both')} {unit}")
        print("\nPenggunaan & Sisa Kapasitas Sumber Daya (Slack):")
        for code, name, used, slack, unit in result.slack_values:
            status = "HABIS TERPAKAI (Binding)" if slack == 0 else f"SISA {format_fraction(slack, 'both')} {unit}"
            print(f"  - {code} ({name}): Terpakai {format_fraction(used, 'both')} {unit} | {status}")
        if result.has_alternative_optimal:
            print(f"\nCatatan: Terdeteksi solusi optimal alternatif pada variabel non-basis: {', '.join(result.alternative_vars)}")
    print("=" * 78)


if __name__ == "__main__":
    main()
