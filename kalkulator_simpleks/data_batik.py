from __future__ import annotations

from fractions import Fraction
from simplex_solver import SimplexProblem


def get_batik_wecono_asri_dummy() -> SimplexProblem:
    """
    Preset DATA DUMMY sementara untuk UMKM Batik Wecono Asri (Kediri).
    Ganti angka-angka di bawah ini setelah wawancara lapangan selesai.
    """
    return SimplexProblem(
        title="UMKM Batik Wecono Asri — Optimasi Produksi Mingguan",
        period="Per Minggu",
        variable_names=[
            "Kain Batik Cap (± 2 m)",
            "Kain Batik Tulis (± 2 m)",
            "Kain Batik Kombinasi (Cap + Tulis)",
            "Kemeja / Pakaian Jadi Batik",
        ],
        variable_units=["lembar", "lembar", "lembar", "potong"],
        # Keuntungan bersih per unit (Rp): Harga Jual - Modal
        objective_coeffs=[
            Fraction(45000),   # X1: Batik Cap
            Fraction(150000),  # X2: Batik Tulis
            Fraction(90000),   # X3: Batik Kombinasi
            Fraction(110000),  # X4: Kemeja Batik
        ],
        constraint_names=[
            "Kain Mori / Kain Bahan",
            "Lilin / Malam Batik",
            "Zat Pewarna / Obat Batik",
            "Jam Kerja Perajin",
        ],
        constraint_units=["meter", "gram", "gram", "jam"],
        # Baris = Kendala (S1..S4), Kolom = Produk (X1..X4)
        constraint_matrix=[
            [Fraction(2), Fraction(2), Fraction(2), Fraction(5, 2)],     # S1: Kain Mori (meter)
            [Fraction(200), Fraction(350), Fraction(300), Fraction(250)], # S2: Lilin / Malam (gram)
            [Fraction(50), Fraction(80), Fraction(70), Fraction(60)],     # S3: Zat Pewarna (gram)
            [Fraction(3), Fraction(16), Fraction(8), Fraction(6)],        # S4: Jam Kerja (jam)
        ],
        # Kapasitas maksimum per minggu (RHS)
        rhs=[
            Fraction(120),    # 120 meter kain mori / minggu
            Fraction(15000),  # 15.000 gram (15 kg) lilin / minggu
            Fraction(3600),   # 3.600 gram pewarna / minggu
            Fraction(240),    # 240 jam kerja / minggu (misal 5 perajin x 8 jam x 6 hari)
        ],
        is_dummy=True,
        notes=(
            "PERHATIAN: Angka pada preset ini masih berupa DATA DUMMY untuk pengujian aplikasi. "
            "Perbarui dengan data riil hasil wawancara Batik Wecono Asri (Jl. Dandangan 1 No.154, Kediri)."
        ),
    )
