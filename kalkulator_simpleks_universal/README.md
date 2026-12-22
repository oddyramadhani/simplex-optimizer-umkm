# Kalkulator Metode Simpleks Universal (Desktop Python)

Aplikasi desktop native untuk menyelesaikan **segala jenis masalah Program Linier (Optimasi)** menggunakan **Metode Simpleks Standar** maupun **Metode Simpleks Dua Fase (Two-Phase Simplex)** dengan aritmetika pecahan eksak (`fractions.Fraction`).

## Fitur Utama
- **Maksimasi (`Max Z`) & Minimasi (`Min Z`)**: Mendukung kedua jenis tujuan optimasi.
- **Semua Tanda Kendala (`<=`, `=`, `>=`)**: Otomatis memilih **Simpleks Standar** (jika seluruh kendala `<=` dengan NK >= 0) atau **Simpleks Dua Fase (Two-Phase)** dengan variabel *Slack* (`S`), *Surplus* (`E`), dan *Artificial* (`A`).
- **Normalisasi NK Negatif Otomatis**: Jika ada ruas kanan (NK) negatif, baris otomatis dikalikan `-1` dan tanda pertidaksamaannya dibalik sebelum iterasi dimulai.
- **Deteksi Kasus Khusus**: Menangani **Optimal**, **Infeasible** (tidak layak), **Unbounded** (tak terbatas), dan **Solusi Optimal Alternatif**.
- **Antarmuka Desktop Modern (`CustomTkinter`)**: Mode Terang & Mode Gelap (WCAG AA), Stepper Iterasi + rumus Operasi Baris Elementer (OBE), Simulasi *What-If*, Bar Analisis Kendala (*Binding* / *Slack* / *Surplus*), serta simpan & muat model `.json`.

## Struktur File
- `app.py` - Aplikasi desktop GUI (`customtkinter`).
- `simplex_solver.py` - Mesin solver Simpleks Standar & Two-Phase eksak.
- `presets.py` - 4 preset contoh universal + utilitas simpan/muat `.json`.
- `cli.py` - Runner mode terminal (mendukung `--preset` dan `--file model.json`).

## Cara Menjalankan

### 1. Aplikasi Desktop GUI
```powershell
cd "d:\Kuliah\SEMESTER 3\Riset Operasi\kalkulator_simpleks_universal"
python app.py
```

### 2. Mode Terminal (CLI)
```powershell
cd "d:\Kuliah\SEMESTER 3\Riset Operasi\kalkulator_simpleks_universal"
python cli.py --preset "Minimasi Biaya Campuran (>=)" --format fraction
```
Atau jalankan dari file JSON kustom:
```powershell
python cli.py --file model_saya.json --format both
```
