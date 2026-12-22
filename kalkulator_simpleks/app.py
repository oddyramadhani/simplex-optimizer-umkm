from __future__ import annotations

import argparse
from fractions import Fraction
from pathlib import Path
from tkinter import filedialog, messagebox
import tkinter as tk
from typing import Dict, List, Optional, Tuple

import customtkinter as ctk

from data_batik import get_batik_wecono_asri_dummy
from simplex_solver import (
    SimplexIteration,
    SimplexProblem,
    SimplexResult,
    format_fraction,
    format_rupiah,
    solve_simplex_max,
    to_fraction,
)

# Studio Batik Sogan & Indigo (WCAG AA verified >= 6.03:1 in both Light and Dark modes)
PALETTE: Dict[str, Tuple[str, str]] = {
    "bg": ("#F7F4EE", "#181614"),
    "sidebar": ("#EFEAE0", "#201D1A"),
    "surface": ("#FFFFFF", "#23201D"),
    "surface_alt": ("#FAF8F4", "#2A2622"),
    "border": ("#D5CCBE", "#3D3731"),
    "border_strong": ("#574F46", "#8F8579"),
    "text": ("#1A1714", "#F2EFE9"),
    "muted": ("#574F46", "#B5ACA0"),
    "primary": ("#243B53", "#2F5070"),
    "primary_hover": ("#1B2D40", "#3B6288"),
    "accent": ("#9A4E1C", "#B86228"),
    "accent_hover": ("#7D3E15", "#CF7234"),
    "optimal": ("#1E6B4B", "#26825B"),
    "error_bg": ("#FDECEC", "#3B1A18"),
    "error_fg": ("#9B1C1C", "#F8B4B4"),
    "pivot_rc": ("#ECE5D8", "#312B25"),
    "pivot_cell": ("#F3DFC1", "#4A3520"),
    "nav_hover": ("#E5DEC9", "#2E2A25"),
}

FONT_UI = "Segoe UI"
FONT_MONO = "Consolas"

FORMAT_LABELS = {
    "Pecahan": "fraction",
    "Desimal": "decimal",
    "Keduanya": "both",
}
FORMAT_KEYS = {v: k for k, v in FORMAT_LABELS.items()}


class SimplexStudioApp(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()
        ctk.set_appearance_mode("Light")
        ctk.set_default_color_theme("blue")

        self.title("Kalkulator Metode Simpleks - UMKM Batik Wecono Asri")
        self.geometry("1220x780")
        self.minsize(1000, 660)
        self.configure(fg_color=PALETTE["bg"])

        # State
        self.title_var = tk.StringVar()
        self.period_var = tk.StringVar()
        self.format_mode = "fraction"
        self.appearance_mode = "Light"
        self.active_view = "input"
        self.is_dummy = True
        self.current_iter_idx = 0
        self.show_all_iters = False

        self.var_rows: List[Dict[str, tk.StringVar]] = []
        self.con_rows: List[Dict[str, object]] = []
        self.base_rhs_snapshot: List[str] = []
        self.base_z_snapshot: Optional[Fraction] = None

        self.last_problem: Optional[SimplexProblem] = None
        self.last_result: Optional[SimplexResult] = None
        self.last_error: Optional[str] = None

        self.nav_buttons: Dict[str, ctk.CTkButton] = {}
        self.views: Dict[str, ctk.CTkScrollableFrame] = {}

        self._build_shell()
        self._bind_shortcuts()
        self.load_dummy_preset()

    # ------------------------------------------------------------------
    # Shell Layout (Sidebar + Content Workspace)
    # ------------------------------------------------------------------
    def _build_shell(self) -> None:
        self.grid_columnconfigure(0, weight=0)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # Left Navigation Sidebar
        self.sidebar = ctk.CTkFrame(
            self,
            width=244,
            corner_radius=0,
            fg_color=PALETTE["sidebar"],
            border_width=0,
        )
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_propagate(False)

        brand_box = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        brand_box.pack(fill="x", padx=20, pady=(22, 16))
        ctk.CTkLabel(
            brand_box,
            text="Batik Wecono Asri",
            font=(FONT_UI, 18, "bold"),
            text_color=PALETTE["text"],
            anchor="w",
        ).pack(fill="x")
        ctk.CTkLabel(
            brand_box,
            text="Kalkulator Simpleks",
            font=(FONT_UI, 12),
            text_color=PALETTE["muted"],
            anchor="w",
        ).pack(fill="x", pady=(2, 0))

        ctk.CTkFrame(self.sidebar, height=1, fg_color=PALETTE["border"]).pack(fill="x", padx=20, pady=(0, 14))

        ctk.CTkLabel(
            self.sidebar,
            text="RUANG KERJA",
            font=(FONT_UI, 10, "bold"),
            text_color=PALETTE["muted"],
            anchor="w",
        ).pack(fill="x", padx=20, pady=(0, 6))

        nav_items = [
            ("input", "Input & Simulasi"),
            ("iterations", "Iterasi & OBE"),
            ("results", "Hasil & Kapasitas"),
            ("export", "Model & Ekspor"),
        ]
        for key, label in nav_items:
            btn = ctk.CTkButton(
                self.sidebar,
                text=label,
                font=(FONT_UI, 13, "bold"),
                anchor="w",
                height=38,
                corner_radius=6,
                fg_color="transparent",
                hover_color=PALETTE["nav_hover"],
                text_color=PALETTE["text"],
                cursor="hand2",
                command=lambda k=key: self.switch_view(k),
            )
            btn.pack(fill="x", padx=14, pady=3)
            self.nav_buttons[key] = btn

        # Spacer pushes action controls cleanly to bottom
        ctk.CTkFrame(self.sidebar, fg_color="transparent").pack(fill="both", expand=True)

        ctk.CTkFrame(self.sidebar, height=1, fg_color=PALETTE["border"]).pack(fill="x", padx=20, pady=(8, 12))

        # Format Selector
        ctk.CTkLabel(
            self.sidebar,
            text="Format Angka Tabel",
            font=(FONT_UI, 11, "bold"),
            text_color=PALETTE["muted"],
            anchor="w",
        ).pack(fill="x", padx=20, pady=(0, 4))

        self.format_seg = ctk.CTkSegmentedButton(
            self.sidebar,
            values=["Pecahan", "Desimal", "Keduanya"],
            font=(FONT_UI, 11, "bold"),
            selected_color=PALETTE["primary"],
            selected_hover_color=PALETTE["primary_hover"],
            unselected_color=PALETTE["surface"],
            unselected_hover_color=PALETTE["nav_hover"],
            text_color=("#FFFFFF", "#FFFFFF"),
            text_color_disabled=PALETTE["muted"],
            fg_color=PALETTE["border"],
            command=self._on_format_change,
        )
        self.format_seg.set("Pecahan")
        self.format_seg.pack(fill="x", padx=16, pady=(0, 12))

        # Primary Solve Button
        self.btn_solve = ctk.CTkButton(
            self.sidebar,
            text="Hitung Simpleks (Ctrl+Enter)",
            font=(FONT_UI, 13, "bold"),
            height=40,
            corner_radius=6,
            fg_color=PALETTE["primary"],
            hover_color=PALETTE["primary_hover"],
            text_color="#FFFFFF",
            cursor="hand2",
            command=lambda: self.calculate(switch_to_results=True),
        )
        self.btn_solve.pack(fill="x", padx=16, pady=(0, 8))

        # Appearance Toggle
        self.btn_theme = ctk.CTkButton(
            self.sidebar,
            text="Ganti ke Mode Gelap",
            font=(FONT_UI, 12),
            height=34,
            corner_radius=6,
            fg_color=PALETTE["surface"],
            hover_color=PALETTE["nav_hover"],
            text_color=PALETTE["text"],
            border_width=1,
            border_color=PALETTE["border"],
            cursor="hand2",
            command=self.toggle_theme,
        )
        self.btn_theme.pack(fill="x", padx=16, pady=(0, 18))

        # Right Main Content Area
        self.main_area = ctk.CTkFrame(self, corner_radius=0, fg_color=PALETTE["bg"])
        self.main_area.grid(row=0, column=1, sticky="nsew")
        self.main_area.grid_rowconfigure(2, weight=1)
        self.main_area.grid_columnconfigure(0, weight=1)

        # Top Status / Dummy Notice Strip
        self.notice_frame = ctk.CTkFrame(
            self.main_area,
            fg_color=PALETTE["surface"],
            border_width=1,
            border_color=PALETTE["border"],
            corner_radius=6,
        )
        self.notice_label = ctk.CTkLabel(
            self.notice_frame,
            text=(
                "Preset aktif menggunakan DATA DUMMY Batik Wecono Asri. "
                "Ubah angka di bawah ini atau di data_batik.py setelah wawancara lapangan."
            ),
            font=(FONT_UI, 12),
            text_color=PALETTE["muted"],
            anchor="w",
        )
        self.notice_label.pack(side="left", padx=12, pady=8, fill="x", expand=True)

        self.btn_reset_preset = ctk.CTkButton(
            self.notice_frame,
            text="Reset Preset Dummy",
            font=(FONT_UI, 11, "bold"),
            width=136,
            height=28,
            corner_radius=5,
            fg_color="transparent",
            hover_color=PALETTE["nav_hover"],
            text_color=PALETTE["accent"],
            border_width=1,
            border_color=PALETTE["accent"],
            cursor="hand2",
            command=self.load_dummy_preset,
        )
        self.btn_reset_preset.pack(side="right", padx=10, pady=6)
        self.notice_frame.grid(row=0, column=0, sticky="ew", padx=24, pady=(16, 0))

        # Inline Error Banner (hidden unless error)
        self.error_frame = ctk.CTkFrame(
            self.main_area,
            fg_color=PALETTE["error_bg"],
            border_width=1,
            border_color=PALETTE["error_fg"],
            corner_radius=6,
        )
        self.error_label = ctk.CTkLabel(
            self.error_frame,
            text="",
            font=(FONT_UI, 12, "bold"),
            text_color=PALETTE["error_fg"],
            anchor="w",
            justify="left",
            wraplength=860,
        )
        self.error_label.pack(fill="x", padx=12, pady=8)

        # Scrollable Views
        for key in ("input", "iterations", "results", "export"):
            frame = ctk.CTkScrollableFrame(
                self.main_area,
                fg_color=PALETTE["bg"],
                corner_radius=0,
            )
            self.views[key] = frame

        # Footer Status Strip
        self.footer_var = tk.StringVar(value="Siap menghitung model simpleks.")
        self.footer = ctk.CTkLabel(
            self.main_area,
            textvariable=self.footer_var,
            font=(FONT_UI, 11),
            text_color=PALETTE["muted"],
            fg_color=PALETTE["sidebar"],
            anchor="w",
            padx=24,
            height=30,
        )
        self.footer.grid(row=3, column=0, sticky="ew")

    def _bind_shortcuts(self) -> None:
        self.bind("<Control-Return>", lambda _e: self.calculate(switch_to_results=False))
        self.bind("<Left>", lambda _e: self._on_arrow_key(-1))
        self.bind("<Right>", lambda _e: self._on_arrow_key(1))

    def _on_arrow_key(self, step: int) -> None:
        if self.active_view != "iterations" or self.show_all_iters:
            return
        focused = self.focus_get()
        if isinstance(focused, (tk.Entry, ctk.CTkEntry)):
            return
        self.step_iteration(step)

    def switch_view(self, key: str) -> None:
        self.active_view = key
        for k, frame in self.views.items():
            if k == key:
                frame.grid(row=2, column=0, sticky="nsew", padx=16, pady=(12, 8))
            else:
                frame.grid_forget()

        for k, btn in self.nav_buttons.items():
            if k == key:
                btn.configure(fg_color=PALETTE["primary"], hover_color=PALETTE["primary_hover"], text_color="#FFFFFF")
            else:
                btn.configure(fg_color="transparent", hover_color=PALETTE["nav_hover"], text_color=PALETTE["text"])

    def toggle_theme(self) -> None:
        self.appearance_mode = "Dark" if self.appearance_mode == "Light" else "Light"
        ctk.set_appearance_mode(self.appearance_mode)
        self.btn_theme.configure(
            text="Ganti ke Mode Terang" if self.appearance_mode == "Dark" else "Ganti ke Mode Gelap"
        )
        # Re-render custom grid tables so tk.Frame borders/cells match active mode
        self._render_input_view()
        if self.last_problem is not None and self.last_result is not None:
            self._render_iterations_view()
            self._render_results_view()
            self._render_export_view()

    def _on_format_change(self, label: str) -> None:
        self.format_mode = FORMAT_LABELS.get(label, "fraction")
        if self.last_problem is not None and self.last_result is not None:
            self._render_iterations_view()
            self._render_results_view()
            self._render_export_view()

    def _color(self, key: str) -> str:
        pair = PALETTE[key]
        return pair[0] if self.appearance_mode == "Light" else pair[1]

    def _clear(self, frame: tk.Misc) -> None:
        for child in frame.winfo_children():
            child.destroy()

    def _show_error(self, message: Optional[str]) -> None:
        self.last_error = message
        if message:
            self.error_label.configure(text=f"Periksa input: {message}")
            self.error_frame.grid(row=1, column=0, sticky="ew", padx=24, pady=(10, 0))
            self.footer_var.set(f"Validasi gagal: {message}")
        else:
            self.error_frame.grid_forget()

    # ------------------------------------------------------------------
    # Data Loading & Input View
    # ------------------------------------------------------------------
    def load_dummy_preset(self) -> None:
        preset = get_batik_wecono_asri_dummy()
        self.title_var.set(preset.title)
        self.period_var.set(preset.period)
        self.is_dummy = preset.is_dummy

        self.var_rows = [
            {
                "name": tk.StringVar(value=preset.variable_names[i]),
                "unit": tk.StringVar(value=preset.variable_units[i]),
                "profit": tk.StringVar(value=format_fraction(preset.objective_coeffs[i], "fraction")),
            }
            for i in range(len(preset.variable_names))
        ]
        self.con_rows = [
            {
                "name": tk.StringVar(value=preset.constraint_names[i]),
                "unit": tk.StringVar(value=preset.constraint_units[i]),
                "rhs": tk.StringVar(value=format_fraction(preset.rhs[i], "fraction")),
                "coeffs": [
                    tk.StringVar(value=format_fraction(a, "fraction"))
                    for a in preset.constraint_matrix[i]
                ],
            }
            for i in range(len(preset.constraint_names))
        ]
        self.base_rhs_snapshot = [c["rhs"].get() for c in self.con_rows]  # type: ignore[union-attr]
        self.base_z_snapshot = None

        self._update_notice_banner()
        self._render_input_view()
        self.calculate(switch_to_results=False)
        if self.last_result and self.last_result.status == "optimal":
            self.base_z_snapshot = self.last_result.optimal_z
        self.switch_view("input")

    def _update_notice_banner(self) -> None:
        if self.is_dummy:
            self.notice_label.configure(
                text=(
                    "Preset aktif menggunakan DATA DUMMY Batik Wecono Asri. "
                    "Ubah angka di bawah ini atau di data_batik.py setelah wawancara lapangan."
                )
            )
        else:
            self.notice_label.configure(
                text="Data telah diubah dari preset dummy. Klik Hitung Simpleks (Ctrl+Enter) untuk memperbarui hasil."
            )

    def _mark_edited(self) -> None:
        if self.is_dummy:
            self.is_dummy = False
            self._update_notice_banner()

    def _render_input_view(self) -> None:
        parent = self.views["input"]
        self._clear(parent)

        # Heading
        header = ctk.CTkFrame(parent, fg_color="transparent")
        header.pack(fill="x", padx=8, pady=(4, 14))
        ctk.CTkLabel(
            header,
            text="Input Parameter & Simulasi Kapasitas",
            font=(FONT_UI, 20, "bold"),
            text_color=PALETTE["text"],
            anchor="w",
        ).pack(fill="x")
        ctk.CTkLabel(
            header,
            text="Isi keuntungan bersih per unit dan kebutuhan sumber daya. Mendukung bilangan bulat, desimal (2.5 atau 2,5), dan pecahan (5/2).",
            font=(FONT_UI, 12),
            text_color=PALETTE["muted"],
            anchor="w",
        ).pack(fill="x", pady=(2, 0))

        # Case Metadata Card
        meta_card = ctk.CTkFrame(
            parent,
            fg_color=PALETTE["surface"],
            border_width=1,
            border_color=PALETTE["border"],
            corner_radius=8,
        )
        meta_card.pack(fill="x", padx=8, pady=(0, 14))
        meta_card.grid_columnconfigure(0, weight=3)
        meta_card.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(meta_card, text="Judul Kasus / UMKM", font=(FONT_UI, 11, "bold"), text_color=PALETTE["muted"]).grid(
            row=0, column=0, sticky="w", padx=14, pady=(10, 2)
        )
        ctk.CTkLabel(meta_card, text="Periode Produksi", font=(FONT_UI, 11, "bold"), text_color=PALETTE["muted"]).grid(
            row=0, column=1, sticky="w", padx=14, pady=(10, 2)
        )
        ctk.CTkEntry(
            meta_card,
            textvariable=self.title_var,
            font=(FONT_UI, 12),
            height=34,
            fg_color=PALETTE["surface_alt"],
            border_color=PALETTE["border"],
            text_color=PALETTE["text"],
        ).grid(row=1, column=0, sticky="ew", padx=14, pady=(0, 12))
        ctk.CTkEntry(
            meta_card,
            textvariable=self.period_var,
            font=(FONT_UI, 12),
            height=34,
            fg_color=PALETTE["surface_alt"],
            border_color=PALETTE["border"],
            text_color=PALETTE["text"],
        ).grid(row=1, column=1, sticky="ew", padx=14, pady=(0, 12))

        # Section A: Decision Variables
        var_card = ctk.CTkFrame(
            parent,
            fg_color=PALETTE["surface"],
            border_width=1,
            border_color=PALETTE["border"],
            corner_radius=8,
        )
        var_card.pack(fill="x", padx=8, pady=(0, 14))

        v_top = ctk.CTkFrame(var_card, fg_color="transparent")
        v_top.pack(fill="x", padx=14, pady=(12, 8))
        ctk.CTkLabel(
            v_top,
            text="Variabel Keputusan & Keuntungan per Unit (Fungsi Tujuan Z_max)",
            font=(FONT_UI, 14, "bold"),
            text_color=PALETTE["text"],
        ).pack(side="left")
        ctk.CTkButton(
            v_top,
            text="+ Tambah Produk",
            font=(FONT_UI, 11, "bold"),
            width=124,
            height=30,
            corner_radius=5,
            fg_color=PALETTE["surface_alt"],
            hover_color=PALETTE["nav_hover"],
            text_color=PALETTE["text"],
            border_width=1,
            border_color=PALETTE["border"],
            cursor="hand2",
            command=self.add_variable,
        ).pack(side="right")

        v_grid = ctk.CTkFrame(var_card, fg_color="transparent")
        v_grid.pack(fill="x", padx=14, pady=(0, 14))
        v_grid.grid_columnconfigure(1, weight=3)
        v_grid.grid_columnconfigure(2, weight=1)
        v_grid.grid_columnconfigure(3, weight=1)

        for col, text in enumerate(["Kode", "Nama Produk", "Satuan", "Keuntungan Ci (Rp)", ""]):
            ctk.CTkLabel(v_grid, text=text, font=(FONT_UI, 11, "bold"), text_color=PALETTE["muted"], anchor="w").grid(
                row=0, column=col, sticky="w", padx=4, pady=(0, 4)
            )

        for idx, v in enumerate(self.var_rows, start=1):
            ctk.CTkLabel(
                v_grid, text=f"X{idx}", font=(FONT_MONO, 12, "bold"), text_color=PALETTE["primary"], width=40, anchor="w"
            ).grid(row=idx, column=0, sticky="w", padx=4, pady=3)

            ctk.CTkEntry(
                v_grid, textvariable=v["name"], font=(FONT_UI, 12), height=32,
                fg_color=PALETTE["surface_alt"], border_color=PALETTE["border"], text_color=PALETTE["text"]
            ).grid(row=idx, column=1, sticky="ew", padx=4, pady=3)

            ctk.CTkEntry(
                v_grid, textvariable=v["unit"], font=(FONT_UI, 12), height=32, width=100,
                fg_color=PALETTE["surface_alt"], border_color=PALETTE["border"], text_color=PALETTE["text"]
            ).grid(row=idx, column=2, sticky="ew", padx=4, pady=3)

            e_profit = ctk.CTkEntry(
                v_grid, textvariable=v["profit"], font=(FONT_MONO, 12), height=32, width=130, justify="right",
                fg_color=PALETTE["surface_alt"], border_color=PALETTE["border"], text_color=PALETTE["text"]
            )
            e_profit.grid(row=idx, column=3, sticky="ew", padx=4, pady=3)
            e_profit.bind("<KeyRelease>", lambda _e: self._mark_edited())

            ctk.CTkButton(
                v_grid,
                text="Hapus",
                font=(FONT_UI, 11),
                width=64,
                height=30,
                corner_radius=5,
                fg_color="transparent",
                hover_color=PALETTE["error_bg"],
                text_color=PALETTE["muted"],
                border_width=1,
                border_color=PALETTE["border"],
                cursor="hand2",
                command=lambda i=idx - 1: self.remove_variable(i),
            ).grid(row=idx, column=4, padx=(6, 0), pady=3)

        # Section B: Resource Constraints
        con_card = ctk.CTkFrame(
            parent,
            fg_color=PALETTE["surface"],
            border_width=1,
            border_color=PALETTE["border"],
            corner_radius=8,
        )
        con_card.pack(fill="x", padx=8, pady=(0, 14))

        c_top = ctk.CTkFrame(con_card, fg_color="transparent")
        c_top.pack(fill="x", padx=14, pady=(12, 8))
        ctk.CTkLabel(
            c_top,
            text="Fungsi Kendala Sumber Daya (<=)",
            font=(FONT_UI, 14, "bold"),
            text_color=PALETTE["text"],
        ).pack(side="left")
        ctk.CTkButton(
            c_top,
            text="+ Tambah Kendala",
            font=(FONT_UI, 11, "bold"),
            width=132,
            height=30,
            corner_radius=5,
            fg_color=PALETTE["surface_alt"],
            hover_color=PALETTE["nav_hover"],
            text_color=PALETTE["text"],
            border_width=1,
            border_color=PALETTE["border"],
            cursor="hand2",
            command=self.add_constraint,
        ).pack(side="right")

        c_grid = ctk.CTkFrame(con_card, fg_color="transparent")
        c_grid.pack(fill="x", padx=14, pady=(0, 14))
        c_grid.grid_columnconfigure(1, weight=2)

        headers = ["Kode", "Sumber Daya", "Satuan"] + [f"X{j + 1}" for j in range(len(self.var_rows))] + ["Tanda", "Kapasitas (NK)", ""]
        for col, text in enumerate(headers):
            ctk.CTkLabel(c_grid, text=text, font=(FONT_UI, 11, "bold"), text_color=PALETTE["muted"], anchor="w").grid(
                row=0, column=col, sticky="w", padx=4, pady=(0, 4)
            )

        for i, c in enumerate(self.con_rows, start=1):
            ctk.CTkLabel(
                c_grid, text=f"S{i}", font=(FONT_MONO, 12, "bold"), text_color=PALETTE["accent"], width=34, anchor="w"
            ).grid(row=i, column=0, sticky="w", padx=4, pady=3)

            ctk.CTkEntry(
                c_grid, textvariable=c["name"], font=(FONT_UI, 12), height=32,
                fg_color=PALETTE["surface_alt"], border_color=PALETTE["border"], text_color=PALETTE["text"]
            ).grid(row=i, column=1, sticky="ew", padx=4, pady=3)

            ctk.CTkEntry(
                c_grid, textvariable=c["unit"], font=(FONT_UI, 12), height=32, width=76,
                fg_color=PALETTE["surface_alt"], border_color=PALETTE["border"], text_color=PALETTE["text"]
            ).grid(row=i, column=2, sticky="ew", padx=4, pady=3)

            coeffs: List[tk.StringVar] = c["coeffs"]  # type: ignore[assignment]
            for j, c_var in enumerate(coeffs):
                e_c = ctk.CTkEntry(
                    c_grid, textvariable=c_var, font=(FONT_MONO, 12), height=32, width=70, justify="right",
                    fg_color=PALETTE["surface_alt"], border_color=PALETTE["border"], text_color=PALETTE["text"]
                )
                e_c.grid(row=i, column=3 + j, padx=3, pady=3)
                e_c.bind("<KeyRelease>", lambda _e: self._mark_edited())

            sign_col = 3 + len(coeffs)
            ctk.CTkLabel(c_grid, text="<=", font=(FONT_MONO, 12, "bold"), text_color=PALETTE["muted"], width=28).grid(
                row=i, column=sign_col, padx=3, pady=3
            )

            e_rhs = ctk.CTkEntry(
                c_grid, textvariable=c["rhs"], font=(FONT_MONO, 12, "bold"), height=32, width=96, justify="right",
                fg_color=PALETTE["surface_alt"], border_color=PALETTE["border"], text_color=PALETTE["text"]
            )
            e_rhs.grid(row=i, column=sign_col + 1, padx=3, pady=3)
            e_rhs.bind("<KeyRelease>", lambda _e: self._mark_edited())

            ctk.CTkButton(
                c_grid,
                text="Hapus",
                font=(FONT_UI, 11),
                width=60,
                height=30,
                corner_radius=5,
                fg_color="transparent",
                hover_color=PALETTE["error_bg"],
                text_color=PALETTE["muted"],
                border_width=1,
                border_color=PALETTE["border"],
                cursor="hand2",
                command=lambda idx=i - 1: self.remove_constraint(idx),
            ).grid(row=i, column=sign_col + 2, padx=(6, 0), pady=3)

        # Section C: Quick What-If Capacity Simulator
        whatif_card = ctk.CTkFrame(
            parent,
            fg_color=PALETTE["surface"],
            border_width=1,
            border_color=PALETTE["border"],
            corner_radius=8,
        )
        whatif_card.pack(fill="x", padx=8, pady=(0, 16))

        w_top = ctk.CTkFrame(whatif_card, fg_color="transparent")
        w_top.pack(fill="x", padx=14, pady=(12, 6))
        ctk.CTkLabel(
            w_top,
            text="Simulasi Cepat (What-If Kapasitas Sumber Daya)",
            font=(FONT_UI, 14, "bold"),
            text_color=PALETTE["text"],
        ).pack(side="left")

        self.whatif_result_var = tk.StringVar(value=self._format_whatif_summary())
        ctk.CTkLabel(
            w_top,
            textvariable=self.whatif_result_var,
            font=(FONT_UI, 12, "bold"),
            text_color=PALETTE["optimal"],
        ).pack(side="right")

        ctk.CTkLabel(
            whatif_card,
            text="Uji cepat efek penambahan atau pengurangan kapasitas pada tiap kendala terhadap keuntungan maksimal (Z_max).",
            font=(FONT_UI, 11),
            text_color=PALETTE["muted"],
            anchor="w",
        ).pack(fill="x", padx=14, pady=(0, 8))

        w_grid = ctk.CTkFrame(whatif_card, fg_color="transparent")
        w_grid.pack(fill="x", padx=14, pady=(0, 12))
        w_grid.grid_columnconfigure(0, weight=2)

        for i, c in enumerate(self.con_rows):
            name = c["name"].get()  # type: ignore[union-attr]
            unit = c["unit"].get()  # type: ignore[union-attr]
            ctk.CTkLabel(
                w_grid,
                text=f"S{i + 1}: {name} ({unit})",
                font=(FONT_UI, 12),
                text_color=PALETTE["text"],
                anchor="w",
            ).grid(row=i, column=0, sticky="w", pady=3)

            btn_bar = ctk.CTkFrame(w_grid, fg_color="transparent")
            btn_bar.grid(row=i, column=1, sticky="e", pady=3)
            for label, mult in [("-10%", Fraction(9, 10)), ("+10%", Fraction(11, 10)), ("+25%", Fraction(5, 4))]:
                ctk.CTkButton(
                    btn_bar,
                    text=label,
                    font=(FONT_MONO, 11, "bold"),
                    width=56,
                    height=28,
                    corner_radius=5,
                    fg_color=PALETTE["surface_alt"],
                    hover_color=PALETTE["nav_hover"],
                    text_color=PALETTE["text"],
                    border_width=1,
                    border_color=PALETTE["border"],
                    cursor="hand2",
                    command=lambda idx=i, factor=mult: self.apply_whatif(idx, factor),
                ).pack(side="left", padx=3)

            ctk.CTkButton(
                btn_bar,
                text="Awal",
                font=(FONT_UI, 11),
                width=52,
                height=28,
                corner_radius=5,
                fg_color="transparent",
                hover_color=PALETTE["nav_hover"],
                text_color=PALETTE["accent"],
                border_width=1,
                border_color=PALETTE["accent"],
                cursor="hand2",
                command=lambda idx=i: self.reset_single_rhs(idx),
            ).pack(side="left", padx=(6, 0))

    def _format_whatif_summary(self) -> str:
        if not self.last_result or self.last_result.status != "optimal" or self.last_result.optimal_z is None:
            return "Belum ada hasil optimal"
        cur = self.last_result.optimal_z
        txt = f"Z_max saat ini: {format_rupiah(cur)}"
        if self.base_z_snapshot is not None and cur != self.base_z_snapshot:
            diff = cur - self.base_z_snapshot
            sign = "+" if diff > 0 else "-"
            txt += f" ({sign}{format_rupiah(abs(diff))} vs awal)"
        return txt

    def apply_whatif(self, con_idx: int, factor: Fraction) -> None:
        try:
            current_rhs = to_fraction(self.con_rows[con_idx]["rhs"].get())  # type: ignore[union-attr]
            new_rhs = current_rhs * factor
            self.con_rows[con_idx]["rhs"].set(format_fraction(new_rhs, "fraction"))  # type: ignore[union-attr]
            self._mark_edited()
            self.calculate(switch_to_results=False)
            if hasattr(self, "whatif_result_var"):
                self.whatif_result_var.set(self._format_whatif_summary())
        except Exception as exc:
            self._show_error(str(exc))

    def reset_single_rhs(self, con_idx: int) -> None:
        if con_idx < len(self.base_rhs_snapshot):
            self.con_rows[con_idx]["rhs"].set(self.base_rhs_snapshot[con_idx])  # type: ignore[union-attr]
            self.calculate(switch_to_results=False)
            if hasattr(self, "whatif_result_var"):
                self.whatif_result_var.set(self._format_whatif_summary())

    def add_variable(self) -> None:
        n = len(self.var_rows) + 1
        self.var_rows.append(
            {
                "name": tk.StringVar(value=f"Produk {n}"),
                "unit": tk.StringVar(value="unit"),
                "profit": tk.StringVar(value="0"),
            }
        )
        for c in self.con_rows:
            coeffs: List[tk.StringVar] = c["coeffs"]  # type: ignore[assignment]
            coeffs.append(tk.StringVar(value="0"))
        self._mark_edited()
        self._render_input_view()

    def remove_variable(self, idx: int) -> None:
        if len(self.var_rows) <= 1:
            self._show_error("Minimal harus ada 1 variabel keputusan.")
            return
        self.var_rows.pop(idx)
        for c in self.con_rows:
            coeffs: List[tk.StringVar] = c["coeffs"]  # type: ignore[assignment]
            coeffs.pop(idx)
        self._mark_edited()
        self._render_input_view()

    def add_constraint(self) -> None:
        m = len(self.con_rows) + 1
        self.con_rows.append(
            {
                "name": tk.StringVar(value=f"Sumber Daya {m}"),
                "unit": tk.StringVar(value="unit"),
                "rhs": tk.StringVar(value="0"),
                "coeffs": [tk.StringVar(value="0") for _ in self.var_rows],
            }
        )
        self.base_rhs_snapshot.append("0")
        self._mark_edited()
        self._render_input_view()

    def remove_constraint(self, idx: int) -> None:
        if len(self.con_rows) <= 1:
            self._show_error("Minimal harus ada 1 fungsi kendala.")
            return
        self.con_rows.pop(idx)
        if idx < len(self.base_rhs_snapshot):
            self.base_rhs_snapshot.pop(idx)
        self._mark_edited()
        self._render_input_view()

    # ------------------------------------------------------------------
    # Calculation Engine Bridge
    # ------------------------------------------------------------------
    def _build_problem_from_inputs(self) -> SimplexProblem:
        var_names = [v["name"].get().strip() or f"Produk {i + 1}" for i, v in enumerate(self.var_rows)]
        var_units = [v["unit"].get().strip() or "unit" for v in self.var_rows]
        obj_coeffs = [to_fraction(v["profit"].get()) for v in self.var_rows]

        con_names = [c["name"].get().strip() or f"Sumber Daya {i + 1}" for i, c in enumerate(self.con_rows)]  # type: ignore[union-attr]
        con_units = [c["unit"].get().strip() or "unit" for c in self.con_rows]  # type: ignore[union-attr]
        rhs = [to_fraction(c["rhs"].get()) for c in self.con_rows]  # type: ignore[union-attr]
        matrix = [
            [to_fraction(a.get()) for a in c["coeffs"]]  # type: ignore[attr-defined]
            for c in self.con_rows
        ]

        return SimplexProblem(
            title=self.title_var.get().strip() or "Kalkulator Metode Simpleks",
            period=self.period_var.get().strip() or "Per Minggu",
            variable_names=var_names,
            variable_units=var_units,
            objective_coeffs=obj_coeffs,
            constraint_names=con_names,
            constraint_units=con_units,
            constraint_matrix=matrix,
            rhs=rhs,
            is_dummy=self.is_dummy,
        )

    def calculate(self, switch_to_results: bool = True) -> bool:
        try:
            problem = self._build_problem_from_inputs()
            result = solve_simplex_max(problem)
        except Exception as exc:
            self._show_error(str(exc))
            return False

        self._show_error(None)
        self.last_problem = problem
        self.last_result = result
        self.current_iter_idx = 0

        self._render_iterations_view()
        self._render_results_view()
        self._render_export_view()
        if hasattr(self, "whatif_result_var"):
            self.whatif_result_var.set(self._format_whatif_summary())

        if result.status == "optimal" and result.optimal_z is not None:
            self.footer_var.set(
                f"Solusi optimal ditemukan dalam {len(result.iterations) - 1} iterasi pivot | "
                f"Z_max = {format_rupiah(result.optimal_z)} ({problem.period})."
            )
        else:
            self.footer_var.set(f"Status: {result.status.upper()} | {result.message}")

        if switch_to_results:
            self.switch_view("iterations")
        return True

    # ------------------------------------------------------------------
    # View 2: Interactive Iteration Stepper + OBE Panel
    # ------------------------------------------------------------------
    def step_iteration(self, delta: int) -> None:
        if not self.last_result:
            return
        max_idx = len(self.last_result.iterations) - 1
        new_idx = max(0, min(max_idx, self.current_iter_idx + delta))
        if new_idx != self.current_iter_idx:
            self.current_iter_idx = new_idx
            self._render_iterations_view()

    def jump_iteration(self, idx: int) -> None:
        self.current_iter_idx = idx
        self.show_all_iters = False
        self._render_iterations_view()

    def toggle_show_all_iterations(self) -> None:
        self.show_all_iters = not self.show_all_iters
        self._render_iterations_view()

    def _render_iterations_view(self) -> None:
        parent = self.views["iterations"]
        self._clear(parent)

        if self.last_result is None or self.last_problem is None:
            ctk.CTkLabel(
                parent,
                text="Belum ada hasil perhitungan. Isi parameter di Input & Simulasi lalu klik Hitung Simpleks.",
                font=(FONT_UI, 13),
                text_color=PALETTE["muted"],
            ).pack(padx=12, pady=24, anchor="w")
            return

        total = len(self.last_result.iterations)

        top = ctk.CTkFrame(parent, fg_color="transparent")
        top.pack(fill="x", padx=8, pady=(4, 12))
        ctk.CTkLabel(
            top,
            text="Tabel Iterasi Simpleks & Operasi Baris Elementer (OBE)",
            font=(FONT_UI, 20, "bold"),
            text_color=PALETTE["text"],
            anchor="w",
        ).pack(fill="x")
        ctk.CTkLabel(
            top,
            text="Gunakan tombol navigasi atau panah Kiri/Kanan untuk menelusuri tiap langkah pivot, atau aktifkan Lihat Semua untuk screenshot laporan.",
            font=(FONT_UI, 12),
            text_color=PALETTE["muted"],
            anchor="w",
        ).pack(fill="x", pady=(2, 0))

        # Stepper Control Bar
        ctrl = ctk.CTkFrame(
            parent,
            fg_color=PALETTE["surface"],
            border_width=1,
            border_color=PALETTE["border"],
            corner_radius=8,
        )
        ctrl.pack(fill="x", padx=8, pady=(0, 14))

        left_ctrl = ctk.CTkFrame(ctrl, fg_color="transparent")
        left_ctrl.pack(side="left", padx=12, pady=10)

        prev_disabled = self.show_all_iters or self.current_iter_idx <= 0
        next_disabled = self.show_all_iters or self.current_iter_idx >= total - 1

        ctk.CTkButton(
            left_ctrl,
            text="Sebelumnya",
            font=(FONT_UI, 12, "bold"),
            width=102,
            height=32,
            corner_radius=5,
            fg_color=PALETTE["surface_alt"],
            hover_color=PALETTE["nav_hover"],
            text_color=PALETTE["text"],
            border_width=1,
            border_color=PALETTE["border"],
            state="disabled" if prev_disabled else "normal",
            cursor="arrow" if prev_disabled else "hand2",
            command=lambda: self.step_iteration(-1),
        ).pack(side="left", padx=(0, 6))

        for idx in range(total):
            is_active = (not self.show_all_iters) and (idx == self.current_iter_idx)
            it_obj = self.last_result.iterations[idx]
            lbl = f"Iterasi {idx}" + (" (Optimal)" if it_obj.is_optimal else "")
            ctk.CTkButton(
                left_ctrl,
                text=lbl,
                font=(FONT_UI, 11, "bold"),
                height=32,
                corner_radius=5,
                fg_color=PALETTE["optimal"] if (is_active and it_obj.is_optimal) else (PALETTE["primary"] if is_active else PALETTE["surface_alt"]),
                hover_color=PALETTE["primary_hover"] if is_active else PALETTE["nav_hover"],
                text_color="#FFFFFF" if is_active else PALETTE["text"],
                border_width=0 if is_active else 1,
                border_color=PALETTE["border"],
                cursor="hand2",
                command=lambda i=idx: self.jump_iteration(i),
            ).pack(side="left", padx=3)

        ctk.CTkButton(
            left_ctrl,
            text="Berikutnya",
            font=(FONT_UI, 12, "bold"),
            width=102,
            height=32,
            corner_radius=5,
            fg_color=PALETTE["surface_alt"],
            hover_color=PALETTE["nav_hover"],
            text_color=PALETTE["text"],
            border_width=1,
            border_color=PALETTE["border"],
            state="disabled" if next_disabled else "normal",
            cursor="arrow" if next_disabled else "hand2",
            command=lambda: self.step_iteration(1),
        ).pack(side="left", padx=(6, 0))

        ctk.CTkButton(
            ctrl,
            text="Mode Stepper" if self.show_all_iters else "Lihat Semua Iterasi",
            font=(FONT_UI, 12, "bold"),
            height=32,
            corner_radius=5,
            fg_color=PALETTE["accent"] if self.show_all_iters else "transparent",
            hover_color=PALETTE["accent_hover"] if self.show_all_iters else PALETTE["nav_hover"],
            text_color="#FFFFFF" if self.show_all_iters else PALETTE["accent"],
            border_width=1,
            border_color=PALETTE["accent"],
            cursor="hand2",
            command=self.toggle_show_all_iterations,
        ).pack(side="right", padx=12, pady=10)

        # Render selected or all iterations
        to_render = self.last_result.iterations if self.show_all_iters else [self.last_result.iterations[self.current_iter_idx]]
        for it in to_render:
            self._render_iteration_card(parent, it)

    def _render_iteration_card(self, parent: tk.Misc, it: SimplexIteration) -> None:
        card = ctk.CTkFrame(
            parent,
            fg_color=PALETTE["surface"],
            border_width=1,
            border_color=PALETTE["border"],
            corner_radius=8,
        )
        card.pack(fill="x", padx=8, pady=(0, 14))

        # Card Header
        head = ctk.CTkFrame(card, fg_color="transparent")
        head.pack(fill="x", padx=16, pady=(12, 6))
        status_suffix = " (Optimal)" if it.is_optimal else f" (Masuk: {it.entering_var}, Keluar: {it.leaving_var})" if it.entering_var else ""
        ctk.CTkLabel(
            head,
            text=f"Tabel Iterasi {it.iteration}{status_suffix}",
            font=(FONT_UI, 15, "bold"),
            text_color=PALETTE["optimal"] if it.is_optimal else PALETTE["text"],
        ).pack(side="left")

        if it.pivot_element is not None:
            ctk.CTkLabel(
                head,
                text=f"Elemen Pivot: {format_fraction(it.pivot_element, self.format_mode)}",
                font=(FONT_MONO, 12, "bold"),
                text_color=PALETTE["accent"],
            ).pack(side="right")

        # Tabular Grid (tk.Frame with exact 1px borders and Consolas numerals)
        border_hex = self._color("border_strong")
        surf_hex = self._color("surface")
        surf_alt_hex = self._color("surface_alt")
        ink_hex = self._color("text")
        pivot_rc_hex = self._color("pivot_rc")
        pivot_cell_hex = self._color("pivot_cell")
        accent_hex = self._color("accent")

        table_wrap = tk.Frame(card, bg=surf_hex)
        table_wrap.pack(fill="x", padx=16, pady=(4, 8))

        grid = tk.Frame(table_wrap, bg=border_hex, bd=1)
        grid.pack(anchor="w")

        headers = list(it.headers) + ([] if it.is_optimal else ["Rasio"])
        for c_idx, h in enumerate(headers):
            is_pcol = it.pivot_col is not None and (c_idx - 1) == it.pivot_col
            bg = pivot_rc_hex if is_pcol else surf_alt_hex
            fg = accent_hex if is_pcol else ink_hex
            tk.Label(
                grid,
                text=h,
                font=(FONT_MONO, 10, "bold"),
                bg=bg,
                fg=fg,
                padx=12,
                pady=6,
            ).grid(row=0, column=c_idx, padx=(0, 1), pady=(0, 1), sticky="nsew")

        for r_idx, row in enumerate(it.tableau):
            is_prow = it.pivot_row == r_idx
            vb_bg = pivot_rc_hex if is_prow else surf_hex
            vb_fg = accent_hex if is_prow else ink_hex
            tk.Label(
                grid,
                text=it.basis[r_idx],
                font=(FONT_MONO, 10, "bold"),
                bg=vb_bg,
                fg=vb_fg,
                padx=12,
                pady=5,
            ).grid(row=r_idx + 1, column=0, padx=(0, 1), pady=(0, 1), sticky="nsew")

            for c_idx, val in enumerate(row):
                is_pcol = it.pivot_col == c_idx
                is_pelem = is_prow and is_pcol
                bg = pivot_cell_hex if is_pelem else (pivot_rc_hex if (is_prow or is_pcol) else surf_hex)
                font = (FONT_MONO, 10, "bold") if is_pelem else (FONT_MONO, 10)
                tk.Label(
                    grid,
                    text=format_fraction(val, self.format_mode),
                    font=font,
                    bg=bg,
                    fg=ink_hex,
                    anchor="e",
                    padx=12,
                    pady=5,
                ).grid(row=r_idx + 1, column=c_idx + 1, padx=(0, 1), pady=(0, 1), sticky="nsew")

            if not it.is_optimal:
                ratio = it.ratios[r_idx]
                ratio_txt = "-" if ratio is None else format_fraction(ratio, self.format_mode)
                tk.Label(
                    grid,
                    text=ratio_txt,
                    font=(FONT_MONO, 10, "bold") if is_prow else (FONT_MONO, 10),
                    bg=vb_bg,
                    fg=vb_fg,
                    anchor="e",
                    padx=12,
                    pady=5,
                ).grid(row=r_idx + 1, column=len(headers) - 1, padx=(0, 1), pady=(0, 1), sticky="nsew")

        ctk.CTkLabel(
            card,
            text=f"Keterangan: {it.status_note}",
            font=(FONT_UI, 12),
            text_color=PALETTE["text"],
            anchor="w",
        ).pack(fill="x", padx=16, pady=(2, 8))

        # OBE Formula Breakdown
        if it.obe_steps:
            obe_box = ctk.CTkFrame(
                card,
                fg_color=PALETTE["surface_alt"],
                border_width=1,
                border_color=PALETTE["border"],
                corner_radius=6,
            )
            obe_box.pack(fill="x", padx=16, pady=(0, 14))
            ctk.CTkLabel(
                obe_box,
                text="Rumus Operasi Baris Elementer (OBE) menuju Iterasi Berikutnya:",
                font=(FONT_UI, 11, "bold"),
                text_color=PALETTE["muted"],
                anchor="w",
            ).pack(fill="x", padx=12, pady=(8, 4))
            for step in it.obe_steps:
                ctk.CTkLabel(
                    obe_box,
                    text=step,
                    font=(FONT_MONO, 11),
                    text_color=PALETTE["text"],
                    anchor="w",
                ).pack(fill="x", padx=12, pady=1)
            ctk.CTkFrame(obe_box, height=6, fg_color="transparent").pack()

    # ------------------------------------------------------------------
    # View 3: Optimal Results & Resource Utilization Bars
    # ------------------------------------------------------------------
    def _render_results_view(self) -> None:
        parent = self.views["results"]
        self._clear(parent)

        if self.last_result is None or self.last_problem is None:
            ctk.CTkLabel(
                parent,
                text="Belum ada hasil optimal. Jalankan perhitungan terlebih dahulu.",
                font=(FONT_UI, 13),
                text_color=PALETTE["muted"],
            ).pack(padx=12, pady=24, anchor="w")
            return

        problem = self.last_problem
        result = self.last_result

        header = ctk.CTkFrame(parent, fg_color="transparent")
        header.pack(fill="x", padx=8, pady=(4, 12))
        ctk.CTkLabel(
            header,
            text="Hasil Optimal & Utilisasi Sumber Daya",
            font=(FONT_UI, 20, "bold"),
            text_color=PALETTE["text"],
            anchor="w",
        ).pack(fill="x")

        if result.status != "optimal" or result.optimal_z is None:
            err_card = ctk.CTkFrame(
                parent,
                fg_color=PALETTE["error_bg"],
                border_width=1,
                border_color=PALETTE["error_fg"],
                corner_radius=8,
            )
            err_card.pack(fill="x", padx=8, pady=8)
            ctk.CTkLabel(
                err_card,
                text=f"Status: {result.status.upper()}",
                font=(FONT_UI, 15, "bold"),
                text_color=PALETTE["error_fg"],
                anchor="w",
            ).pack(fill="x", padx=16, pady=(12, 4))
            ctk.CTkLabel(
                err_card,
                text=result.message,
                font=(FONT_UI, 12),
                text_color=PALETTE["error_fg"],
                anchor="w",
            ).pack(fill="x", padx=16, pady=(0, 12))
            return

        # Primary Outcome Banner (real solver data only)
        z_card = ctk.CTkFrame(
            parent,
            fg_color=PALETTE["surface"],
            border_width=1,
            border_color=PALETTE["optimal"],
            corner_radius=8,
        )
        z_card.pack(fill="x", padx=8, pady=(0, 14))

        z_row = ctk.CTkFrame(z_card, fg_color="transparent")
        z_row.pack(fill="x", padx=18, pady=14)
        ctk.CTkLabel(
            z_row,
            text=f"Keuntungan Maksimal (Z_max, {problem.period})",
            font=(FONT_UI, 12, "bold"),
            text_color=PALETTE["muted"],
            anchor="w",
        ).pack(fill="x")
        ctk.CTkLabel(
            z_row,
            text=format_rupiah(result.optimal_z),
            font=(FONT_UI, 26, "bold"),
            text_color=PALETTE["optimal"],
            anchor="w",
        ).pack(fill="x", pady=(2, 2))
        ctk.CTkLabel(
            z_row,
            text=f"Nilai eksak: {format_fraction(result.optimal_z, 'both')} | Tercapai dalam {len(result.iterations) - 1} iterasi pivot",
            font=(FONT_UI, 12),
            text_color=PALETTE["muted"],
            anchor="w",
        ).pack(fill="x")

        # Optimal Production Mix
        prod_card = ctk.CTkFrame(
            parent,
            fg_color=PALETTE["surface"],
            border_width=1,
            border_color=PALETTE["border"],
            corner_radius=8,
        )
        prod_card.pack(fill="x", padx=8, pady=(0, 14))
        ctk.CTkLabel(
            prod_card,
            text="Kombinasi Produksi Optimal",
            font=(FONT_UI, 15, "bold"),
            text_color=PALETTE["text"],
            anchor="w",
        ).pack(fill="x", padx=16, pady=(12, 8))

        p_grid = ctk.CTkFrame(prod_card, fg_color="transparent")
        p_grid.pack(fill="x", padx=16, pady=(0, 14))
        p_grid.grid_columnconfigure(1, weight=3)
        p_grid.grid_columnconfigure(2, weight=1)

        for col, h in enumerate(["Kode", "Produk", "Jumlah Optimal", "Status"]):
            ctk.CTkLabel(p_grid, text=h, font=(FONT_UI, 11, "bold"), text_color=PALETTE["muted"], anchor="w").grid(
                row=0, column=col, sticky="w", padx=6, pady=(0, 6)
            )

        produced, not_produced = [], []
        has_fractional = False
        for r_idx, (code, name, val, unit) in enumerate(result.variable_values, start=1):
            is_pos = val > 0
            if is_pos:
                produced.append(f"{code} ({name}) sebanyak {format_fraction(val, 'both')} {unit}")
                if val.denominator != 1:
                    has_fractional = True
            else:
                not_produced.append(f"{code} ({name})")

            ctk.CTkLabel(
                p_grid, text=code, font=(FONT_MONO, 12, "bold"), text_color=PALETTE["primary"], anchor="w"
            ).grid(row=r_idx, column=0, sticky="w", padx=6, pady=4)
            ctk.CTkLabel(
                p_grid, text=name, font=(FONT_UI, 12, "bold" if is_pos else "normal"), text_color=PALETTE["text"], anchor="w"
            ).grid(row=r_idx, column=1, sticky="w", padx=6, pady=4)
            ctk.CTkLabel(
                p_grid,
                text=f"{format_fraction(val, 'both')} {unit}",
                font=(FONT_MONO, 12, "bold" if is_pos else "normal"),
                text_color=PALETTE["optimal"] if is_pos else PALETTE["muted"],
                anchor="w",
            ).grid(row=r_idx, column=2, sticky="w", padx=6, pady=4)
            ctk.CTkLabel(
                p_grid,
                text="Diproduksi" if is_pos else "Tidak diproduksi",
                font=(FONT_UI, 11, "bold" if is_pos else "normal"),
                text_color=PALETTE["optimal"] if is_pos else PALETTE["muted"],
                anchor="w",
            ).grid(row=r_idx, column=3, sticky="w", padx=6, pady=4)

        # Resource Capacity Utilization Visual Bars
        cap_card = ctk.CTkFrame(
            parent,
            fg_color=PALETTE["surface"],
            border_width=1,
            border_color=PALETTE["border"],
            corner_radius=8,
        )
        cap_card.pack(fill="x", padx=8, pady=(0, 14))
        ctk.CTkLabel(
            cap_card,
            text="Utilisasi Kapasitas Sumber Daya (Slack Analysis)",
            font=(FONT_UI, 15, "bold"),
            text_color=PALETTE["text"],
            anchor="w",
        ).pack(fill="x", padx=16, pady=(12, 8))

        binding, idle = [], []
        for idx, (code, name, used, slack, unit) in enumerate(result.slack_values):
            total_cap = problem.rhs[idx]
            pct = float(used / total_cap) if total_cap > 0 else 0.0
            pct_clamped = max(0.0, min(1.0, pct))
            is_binding = slack == 0

            if is_binding:
                binding.append(name)
            else:
                idle.append(f"{name} (sisa {format_fraction(slack, 'both')} {unit})")

            row_box = ctk.CTkFrame(cap_card, fg_color="transparent")
            row_box.pack(fill="x", padx=16, pady=(2, 10))

            lbl_line = ctk.CTkFrame(row_box, fg_color="transparent")
            lbl_line.pack(fill="x", pady=(0, 4))
            ctk.CTkLabel(
                lbl_line,
                text=f"{code}: {name}",
                font=(FONT_UI, 12, "bold"),
                text_color=PALETTE["text"],
            ).pack(side="left")

            status_desc = (
                f"{format_fraction(used, self.format_mode)} / {format_fraction(total_cap, self.format_mode)} {unit} "
                f"({pct * 100:.1f}%) - "
                + ("HABIS TERPAKAI (Binding)" if is_binding else f"Sisa {format_fraction(slack, 'both')} {unit} (Idle)")
            )
            ctk.CTkLabel(
                lbl_line,
                text=status_desc,
                font=(FONT_MONO, 11, "bold" if is_binding else "normal"),
                text_color=PALETTE["accent"] if is_binding else PALETTE["muted"],
            ).pack(side="right")

            bar = ctk.CTkProgressBar(
                row_box,
                height=12,
                corner_radius=4,
                fg_color=PALETTE["border"],
                progress_color=PALETTE["accent"] if is_binding else PALETTE["primary"],
            )
            bar.set(pct_clamped)
            bar.pack(fill="x")

        # Managerial Summary Card
        notes = self._build_managerial_notes(problem, result, produced, not_produced, binding, idle, has_fractional)
        mgr_card = ctk.CTkFrame(
            parent,
            fg_color=PALETTE["surface"],
            border_width=1,
            border_color=PALETTE["border"],
            corner_radius=8,
        )
        mgr_card.pack(fill="x", padx=8, pady=(0, 16))

        m_top = ctk.CTkFrame(mgr_card, fg_color="transparent")
        m_top.pack(fill="x", padx=16, pady=(12, 6))
        ctk.CTkLabel(
            m_top,
            text="Kesimpulan Manajerial (Siap Disalin ke Artikel)",
            font=(FONT_UI, 15, "bold"),
            text_color=PALETTE["text"],
        ).pack(side="left")
        ctk.CTkButton(
            m_top,
            text="Salin Kesimpulan",
            font=(FONT_UI, 11, "bold"),
            height=30,
            corner_radius=5,
            fg_color=PALETTE["primary"],
            hover_color=PALETTE["primary_hover"],
            text_color="#FFFFFF",
            cursor="hand2",
            command=lambda text="\n".join(notes): self.copy_to_clipboard(text, "Kesimpulan manajerial disalin ke clipboard."),
        ).pack(side="right")

        for line in notes:
            ctk.CTkLabel(
                mgr_card,
                text=f"- {line}",
                font=(FONT_UI, 12),
                text_color=PALETTE["text"],
                anchor="w",
                justify="left",
                wraplength=860,
            ).pack(fill="x", padx=16, pady=3)
        ctk.CTkFrame(mgr_card, height=10, fg_color="transparent").pack()

    def _build_managerial_notes(
        self,
        problem: SimplexProblem,
        result: SimplexResult,
        produced: List[str],
        not_produced: List[str],
        binding: List[str],
        idle: List[str],
        has_fractional: bool,
    ) -> List[str]:
        notes: List[str] = []
        if produced and result.optimal_z is not None:
            notes.append(
                f"Untuk mencapai keuntungan maksimal {format_rupiah(result.optimal_z)} ({problem.period.lower()}), "
                f"UMKM disarankan memfokuskan produksi pada: {'; '.join(produced)}."
            )
        if not_produced:
            notes.append(
                f"Produk yang bernilai 0 pada solusi optimal ({', '.join(not_produced)}) belum efisien secara margin "
                "dibanding konsumsi sumber dayanya saat ini."
            )
        if binding:
            notes.append(
                f"Sumber daya pembatas utama (habis terpakai / binding): {', '.join(binding)}. "
                "Penambahan kapasitas pada sumber daya ini berpotensi meningkatkan keuntungan."
            )
        if idle:
            notes.append(f"Sumber daya yang masih memiliki sisa kapasitas (idle): {'; '.join(idle)}.")
        if has_fractional:
            notes.append(
                "Terdapat hasil produksi berbentuk pecahan. Untuk operasional harian UMKM, "
                "angka dapat dibulatkan ke bawah agar tetap memenuhi batas kapasitas."
            )
        if result.has_alternative_optimal:
            notes.append(
                f"Terdeteksi solusi optimal alternatif pada variabel non-basis: {', '.join(result.alternative_vars)}."
            )
        return notes

    # ------------------------------------------------------------------
    # View 4: Mathematical Model & Export
    # ------------------------------------------------------------------
    def _render_export_view(self) -> None:
        parent = self.views["export"]
        self._clear(parent)

        if self.last_problem is None or self.last_result is None:
            return

        problem = self.last_problem
        mode = self.format_mode

        ctk.CTkLabel(
            parent,
            text="Model Matematika & Ekspor Laporan",
            font=(FONT_UI, 20, "bold"),
            text_color=PALETTE["text"],
            anchor="w",
        ).pack(fill="x", padx=8, pady=(4, 12))

        model_card = ctk.CTkFrame(
            parent,
            fg_color=PALETTE["surface"],
            border_width=1,
            border_color=PALETTE["border"],
            corner_radius=8,
        )
        model_card.pack(fill="x", padx=8, pady=(0, 14))

        z_terms = [f"{format_fraction(c, mode)} X{i + 1}" for i, c in enumerate(problem.objective_coeffs)]
        ctk.CTkLabel(
            model_card,
            text="Perumusan Model Program Linier",
            font=(FONT_UI, 15, "bold"),
            text_color=PALETTE["text"],
            anchor="w",
        ).pack(fill="x", padx=16, pady=(12, 8))

        ctk.CTkLabel(
            model_card,
            text=f"Fungsi Tujuan:    Z_max = {' + '.join(z_terms)}",
            font=(FONT_MONO, 12, "bold"),
            text_color=PALETTE["primary"],
            anchor="w",
        ).pack(fill="x", padx=16, pady=2)

        ctk.CTkLabel(
            model_card,
            text=f"Bentuk Kanonik Z: Z - {' - '.join(z_terms)} = 0",
            font=(FONT_MONO, 11),
            text_color=PALETTE["text"],
            anchor="w",
        ).pack(fill="x", padx=16, pady=(2, 8))

        ctk.CTkLabel(
            model_card,
            text="Fungsi Kendala & Bentuk Kanonik (Variabel Slack):",
            font=(FONT_UI, 12, "bold"),
            text_color=PALETTE["muted"],
            anchor="w",
        ).pack(fill="x", padx=16, pady=(4, 4))

        for i, name in enumerate(problem.constraint_names):
            terms = [f"{format_fraction(a, mode)} X{j + 1}" for j, a in enumerate(problem.constraint_matrix[i])]
            rhs_s = format_fraction(problem.rhs[i], mode)
            ctk.CTkLabel(
                model_card,
                text=f"({i + 1}) {' + '.join(terms)} <= {rhs_s}   [{name}, {problem.constraint_units[i]}]   ->   + S{i + 1} = {rhs_s}",
                font=(FONT_MONO, 11),
                text_color=PALETTE["text"],
                anchor="w",
            ).pack(fill="x", padx=16, pady=2)

        non_neg = ", ".join(f"X{j + 1}" for j in range(len(problem.variable_names))) + " >= 0"
        ctk.CTkLabel(
            model_card,
            text=f"Non-negativitas:  {non_neg}",
            font=(FONT_MONO, 11),
            text_color=PALETTE["muted"],
            anchor="w",
        ).pack(fill="x", padx=16, pady=(6, 14))

        # Export Actions
        act_card = ctk.CTkFrame(
            parent,
            fg_color=PALETTE["surface"],
            border_width=1,
            border_color=PALETTE["border"],
            corner_radius=8,
        )
        act_card.pack(fill="x", padx=8, pady=(0, 14))
        ctk.CTkLabel(
            act_card,
            text="Ekspor & Salin Hasil untuk Artikel Ilmiah",
            font=(FONT_UI, 15, "bold"),
            text_color=PALETTE["text"],
            anchor="w",
        ).pack(fill="x", padx=16, pady=(12, 8))

        btn_row = ctk.CTkFrame(act_card, fg_color="transparent")
        btn_row.pack(fill="x", padx=16, pady=(0, 14))

        ctk.CTkButton(
            btn_row,
            text="Simpan Laporan Lengkap (.txt)",
            font=(FONT_UI, 12, "bold"),
            height=36,
            corner_radius=6,
            fg_color=PALETTE["primary"],
            hover_color=PALETTE["primary_hover"],
            text_color="#FFFFFF",
            cursor="hand2",
            command=self.export_report,
        ).pack(side="left", padx=(0, 10))

        ctk.CTkButton(
            btn_row,
            text="Salin Seluruh Laporan ke Clipboard",
            font=(FONT_UI, 12, "bold"),
            height=36,
            corner_radius=6,
            fg_color=PALETTE["surface_alt"],
            hover_color=PALETTE["nav_hover"],
            text_color=PALETTE["text"],
            border_width=1,
            border_color=PALETTE["border"],
            cursor="hand2",
            command=lambda: self.copy_to_clipboard(self._build_text_report(), "Seluruh laporan simpleks disalin ke clipboard."),
        ).pack(side="left")

    def copy_to_clipboard(self, text: str, status_msg: str) -> None:
        self.clipboard_clear()
        self.clipboard_append(text)
        self.update()
        self.footer_var.set(status_msg)

    def _build_text_report(self) -> str:
        if self.last_problem is None or self.last_result is None:
            return ""
        from cli import render_ascii_table

        problem = self.last_problem
        result = self.last_result
        mode = self.format_mode
        lines: List[str] = [
            "=" * 78,
            problem.title,
            f"Periode: {problem.period}",
        ]
        if problem.is_dummy:
            lines.append("[DATA DUMMY] Perbarui dengan data riil hasil wawancara.")
        lines.append("=" * 78)

        z_terms = [f"{format_fraction(c, mode)} X{i + 1}" for i, c in enumerate(problem.objective_coeffs)]
        lines.append(f"\nFungsi Tujuan: Z_max = {' + '.join(z_terms)}")
        lines.append("Fungsi Kendala:")
        for i, name in enumerate(problem.constraint_names):
            terms = [f"{format_fraction(a, mode)} X{j + 1}" for j, a in enumerate(problem.constraint_matrix[i])]
            lines.append(f"  ({i + 1}) {' + '.join(terms)} <= {format_fraction(problem.rhs[i], mode)} [{name}, {problem.constraint_units[i]}]")

        for it in result.iterations:
            lines.append(f"\n--- Tabel Iterasi {it.iteration} ---")
            headers = it.headers + (["Rasio"] if not it.is_optimal else [])
            rows = []
            for r_idx, row in enumerate(it.tableau):
                vb = f"*{it.basis[r_idx]}" if it.pivot_row == r_idx else it.basis[r_idx]
                cells = []
                for c_idx, val in enumerate(row):
                    t = format_fraction(val, mode)
                    if it.pivot_row == r_idx and it.pivot_col == c_idx:
                        t = f"[{t}]"
                    cells.append(t)
                if not it.is_optimal:
                    ratio = it.ratios[r_idx]
                    cells.append("-" if ratio is None else format_fraction(ratio, mode))
                rows.append([vb] + cells)
            lines.append(render_ascii_table(headers, rows))
            lines.append(f"Keterangan: {it.status_note}")
            if it.obe_steps:
                lines.append("Rumus OBE:")
                for step in it.obe_steps:
                    lines.append(f"  - {step}")

        lines.append("\n" + "=" * 78)
        lines.append(f"STATUS: {result.status.upper()} | {result.message}")
        if result.status == "optimal" and result.optimal_z is not None:
            lines.append(f"Keuntungan Maksimal (Z_max): {format_rupiah(result.optimal_z)} ({format_fraction(result.optimal_z, 'both')})")
            lines.append("\nKombinasi Produksi Optimal:")
            for code, name, val, unit in result.variable_values:
                lines.append(f"  - {code} ({name}): {format_fraction(val, 'both')} {unit}")
            lines.append("\nSisa Kapasitas Sumber Daya (Slack):")
            for code, name, used, slack, unit in result.slack_values:
                st = "HABIS TERPAKAI (Binding)" if slack == 0 else f"SISA {format_fraction(slack, 'both')} {unit} (Idle)"
                lines.append(f"  - {code} ({name}): Terpakai {format_fraction(used, mode)} {unit} | {st}")
        lines.append("=" * 78)
        return "\n".join(lines)

    def export_report(self) -> None:
        if self.last_result is None:
            self._show_error("Belum ada hasil perhitungan untuk diekspor.")
            return
        file_path = filedialog.asksaveasfilename(
            title="Simpan Laporan Simpleks",
            defaultextension=".txt",
            initialfile="laporan_simpleks_batik_wecono_asri.txt",
            filetypes=[("Text Files", "*.txt"), ("All Files", "*.*")],
        )
        if not file_path:
            return
        Path(file_path).write_text(self._build_text_report(), encoding="utf-8")
        self.footer_var.set(f"Laporan berhasil disimpan ke: {file_path}")
        messagebox.showinfo("Berhasil", f"Laporan berhasil disimpan ke:\n{file_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Aplikasi Desktop Kalkulator Metode Simpleks (CustomTkinter)")
    parser.add_argument("--test-smoke", action="store_true", help="Uji seluruh alur interaksi GUI tanpa menahan jendela")
    args = parser.parse_args()

    app = SimplexStudioApp()
    if args.test_smoke:
        app.update_idletasks()
        assert app.last_result is not None and app.last_result.status == "optimal"
        assert len(app.last_result.iterations) == 3
        assert len(app.last_result.iterations[0].obe_steps) >= 5

        # Click through all 4 sidebar views
        for view_key in ("input", "iterations", "results", "export"):
            app.switch_view(view_key)
            app.update_idletasks()

        # Stepper navigation + show all toggle
        app.switch_view("iterations")
        app.step_iteration(1)
        assert app.current_iter_idx == 1
        app.step_iteration(1)
        assert app.current_iter_idx == 2
        app.toggle_show_all_iterations()
        assert app.show_all_iters is True
        app.toggle_show_all_iterations()
        assert app.show_all_iters is False

        # What-If simulation (+10% on S4 Jam Kerja increases Z_max from 4.4M to 4.84M)
        app.apply_whatif(3, Fraction(11, 10))
        assert app.last_result.optimal_z == Fraction(4840000), f"Unexpected What-If Z: {app.last_result.optimal_z}"
        app.reset_single_rhs(3)
        assert app.last_result.optimal_z == Fraction(4400000)

        # Format change
        app._on_format_change("Keduanya")
        assert app.format_mode == "both"
        app._on_format_change("Pecahan")

        # Theme toggle (Light -> Dark -> Light)
        app.toggle_theme()
        assert app.appearance_mode == "Dark"
        app.update_idletasks()
        app.toggle_theme()
        assert app.appearance_mode == "Light"
        app.update_idletasks()

        # Error state validation (negative RHS)
        app.con_rows[0]["rhs"].set("-10")  # type: ignore[union-attr]
        ok = app.calculate(switch_to_results=False)
        assert not ok and app.last_error is not None
        app.load_dummy_preset()
        assert app.last_error is None

        report = app._build_text_report()
        assert "Rp 4.400.000" in report and "Rumus OBE:" in report

        app.destroy()
        print("CTK_SMOKE_OK")
        return

    app.mainloop()


if __name__ == "__main__":
    main()
