# Kalkulator Metode Simpleks (Aplikasi Desktop Python) - UMKM Batik Wecono Asri

Aplikasi desktop native **Metode Simpleks Standar (Maksimasi)** berbasis **Python (`customtkinter`)** dengan palet **Studio Batik Sogan & Indigo** (mendukung Mode Terang dan Mode Gelap, terverifikasi WCAG AA). Perhitungan memakai pecahan eksak (`fractions.Fraction`) agar hasil tabel iterasi cocok 100% dengan hitungan manual.

## Struktur File
- `app.py` - Aplikasi desktop GUI (`customtkinter`) dengan 4 ruang kerja:
  1. **Input & Simulasi:** Input dinamis variabel ($X_1\text{–}X_n$) dan kendala ($\le S_1\text{–}S_m$), validasi langsung, serta **Simulasi Cepat (What-If)** kapasitas sumber daya.
  2. **Iterasi & OBE:** Stepper navigasi iterasi (`Sebelumnya`, `Berikutnya`, `Iterasi 0..N`, panah Kiri/Kanan), mode **Lihat Semua Iterasi**, sorotan elemen pivot, dan **Rumus Operasi Baris Elementer (OBE)** per langkah.
  3. **Hasil & Kapasitas:** Ringkasan $Z_{\max}$, kombinasi produksi optimal, **Bar Utilisasi Sumber Daya** (*Binding* vs *Idle*), serta kesimpulan manajerial siap salin.
  4. **Model & Ekspor:** Perumusan model program linier, bentuk kanonik *slack*, dan ekspor laporan `.txt` / salin clipboard.
- `simplex_solver.py` - Mesin algoritma Metode Simpleks eksak (`fractions.Fraction`) + pencatatan rumus OBE.
- `data_batik.py` - Preset **DATA DUMMY** sementara untuk UMKM Batik Wecono Asri.
- `cli.py` - Versi terminal (CLI) untuk mencetak tabel iterasi langsung di konsol.

## Cara Menjalankan

### 1. Aplikasi Desktop GUI (Utama)
```powershell
cd "d:\Kuliah\SEMESTER 3\Riset Operasi\kalkulator_simpleks"
python app.py
```

### 2. Mode Terminal (CLI)
```powershell
cd "d:\Kuliah\SEMESTER 3\Riset Operasi\kalkulator_simpleks"
python cli.py --format fraction
```

## Cara Memperbarui Data Setelah Wawancara
1. Ubah angka keuntungan (`objective_coeffs`), kebutuhan sumber daya (`constraint_matrix`), dan kapasitas maksimum per minggu (`rhs`) di `data_batik.py`, lalu set `is_dummy=False`.
2. Atau langsung edit di menu **Input & Simulasi** pada aplikasi lalu tekan **Hitung Simpleks (`Ctrl+Enter`)**.
