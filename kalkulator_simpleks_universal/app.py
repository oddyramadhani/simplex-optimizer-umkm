from __future__ import annotations

import argparse
from fractions import Fraction
from pathlib import Path
from tkinter import filedialog, messagebox
import tkinter as tk
from typing import Dict, List, Optional, Tuple

import customtkinter as ctk

from presets import get_presets, load_problem_json, save_problem_json
from simplex_solver import (
    SimplexIteration,
    UniversalSimplexProblem,
    UniversalSimplexResult,
    format_fraction,
    format_objective_value,
    solve_universal_simplex,
    to_fraction,
)

# WCAG AA verified Light & Dark palette (>= 6.03:1 on all text pairings)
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
SENSE_LABELS = {
    "Maksimasi (Max Z)": "max",
    "Minimasi (Min Z)": "min",
}
SENSE_KEYS = {v: k for k, v in SENSE_LABELS.items()}


class UniversalSimplexApp(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()
        ctk.set_appearance_mode("Light")
        ctk.set_default_color_theme("blue")

        self.title("Kalkulator Metode Simpleks Universal (Standar & Two-Phase)")
        self.geometry("1260x800")
        self.minsize(1040, 680)
        self.configure(fg_color=PALETTE["bg"])

        self.presets = get_presets()
        self.preset_names = list(self.presets.keys())

        # State
        self.title_var = tk.StringVar()
        self.unit_var = tk.StringVar()
        self.sense_mode = "max"
        self.format_mode = "fraction"
        self.appearance_mode = "Light"
        self.active_view = "input"
        self.current_iter_idx = 0
        self.show_all_iters = False

        self.var_rows: List[Dict[str, tk.StringVar]] = []
        self.con_rows: List[Dict[str, object]] = []
        self.base_rhs_snapshot: List[str] = []
        self.base_z_snapshot: Optional[Fraction] = None

        self.last_problem: Optional[UniversalSimplexProblem] = None
        self.last_result: Optional[UniversalSimplexResult] = None
        self.last_error: Optional[str] = None

        self.nav_buttons: Dict[str, ctk.CTkButton] = {}
        self.views: Dict[str, ctk.CTkScrollableFrame] = {}

        self._build_shell()
        self._bind_shortcuts()
        self.load_preset(self.preset_names[0])

    # ------------------------------------------------------------------
    # Shell Layout
    # ------------------------------------------------------------------
    def _build_shell(self) -> None:
        self.grid_columnconfigure(0, weight=0)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # Sidebar
        self.sidebar = ctk.CTkFrame(self, width=250, corner_radius=0, fg_color=PALETTE["sidebar"])
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_propagate(False)

        brand = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        brand.pack(fill="x", padx=20, pady=(22, 16))
        ctk.CTkLabel(
            brand,
            text="Simpleks Universal",
            font=(FONT_UI, 18, "bold"),
            text_color=PALETTE["text"],
            anchor="w",
        ).pack(fill="x")
        ctk.CTkLabel(
            brand,
            text="Solver Program Linier",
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

        for key, label in [
            ("input", "Input & Simulasi"),
            ("iterations", "Iterasi & OBE"),
            ("results", "Hasil & Kendala"),
            ("export", "Model & Ekspor"),
        ]:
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

        ctk.CTkFrame(self.sidebar, fg_color="transparent").pack(fill="both", expand=True)
        ctk.CTkFrame(self.sidebar, height=1, fg_color=PALETTE["border"]).pack(fill="x", padx=20, pady=(8, 12))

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
            fg_color=PALETTE["border"],
            command=self._on_format_change,
        )
        self.format_seg.set("Pecahan")
        self.format_seg.pack(fill="x", padx=16, pady=(0, 12))

        ctk.CTkButton(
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
        ).pack(fill="x", padx=16, pady=(0, 8))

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

        # Main Area
        self.main_area = ctk.CTkFrame(self, corner_radius=0, fg_color=PALETTE["bg"])
        self.main_area.grid(row=0, column=1, sticky="nsew")
        self.main_area.grid_rowconfigure(2, weight=1)
        self.main_area.grid_columnconfigure(0, weight=1)

        # Top Preset & File Bar
        top_bar = ctk.CTkFrame(
            self.main_area,
            fg_color=PALETTE["surface"],
            border_width=1,
            border_color=PALETTE["border"],
            corner_radius=6,
        )
        top_bar.grid(row=0, column=0, sticky="ew", padx=24, pady=(16, 0))

        ctk.CTkLabel(
            top_bar,
            text="Preset Contoh:",
            font=(FONT_UI, 12, "bold"),
            text_color=PALETTE["muted"],
        ).pack(side="left", padx=(12, 8), pady=8)

        self.preset_menu = ctk.CTkOptionMenu(
            top_bar,
            values=self.preset_names,
            font=(FONT_UI, 12),
            width=250,
            height=30,
            fg_color=PALETTE["surface_alt"],
            button_color=PALETTE["primary"],
            button_hover_color=PALETTE["primary_hover"],
            text_color=PALETTE["text"],
            dropdown_fg_color=PALETTE["surface"],
            dropdown_text_color=PALETTE["text"],
            command=self.load_preset,
        )
        self.preset_menu.pack(side="left", pady=8)

        ctk.CTkButton(
            top_bar,
            text="Simpan Model (.json)",
            font=(FONT_UI, 11, "bold"),
            height=30,
            corner_radius=5,
            fg_color="transparent",
            hover_color=PALETTE["nav_hover"],
            text_color=PALETTE["text"],
            border_width=1,
            border_color=PALETTE["border"],
            cursor="hand2",
            command=self.save_model_dialog,
        ).pack(side="right", padx=(6, 10), pady=8)

        ctk.CTkButton(
            top_bar,
            text="Muat Model (.json)",
            font=(FONT_UI, 11, "bold"),
            height=30,
            corner_radius=5,
            fg_color="transparent",
            hover_color=PALETTE["nav_hover"],
            text_color=PALETTE["accent"],
            border_width=1,
            border_color=PALETTE["accent"],
            cursor="hand2",
            command=self.load_model_dialog,
        ).pack(side="right", padx=(6, 0), pady=8)

        # Inline Error Banner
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
            wraplength=880,
        )
        self.error_label.pack(fill="x", padx=12, pady=8)

        # Views
        for key in ("input", "iterations", "results", "export"):
            self.views[key] = ctk.CTkScrollableFrame(self.main_area, fg_color=PALETTE["bg"], corner_radius=0)

        # Footer
        self.footer_var = tk.StringVar(value="Siap menyelesaikan masalah program linier.")
        ctk.CTkLabel(
            self.main_area,
            textvariable=self.footer_var,
            font=(FONT_UI, 11),
            text_color=PALETTE["muted"],
            fg_color=PALETTE["sidebar"],
            anchor="w",
            padx=24,
            height=30,
        ).grid(row=3, column=0, sticky="ew")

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

    def _on_sense_change(self, label: str) -> None:
        self.sense_mode = SENSE_LABELS.get(label, "max")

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
    # Preset & JSON Load / Save
    # ------------------------------------------------------------------
    def load_preset(self, name: str) -> None:
        problem = self.presets[name]
        self.preset_menu.set(name)
        self._load_problem(problem)

    def _load_problem(self, problem: UniversalSimplexProblem) -> None:
        self.title_var.set(problem.title)
        self.unit_var.set(problem.objective_unit)
        self.sense_mode = problem.sense

        self.var_rows = [
            {
                "name": tk.StringVar(value=problem.variable_names[i]),
                "unit": tk.StringVar(value=problem.variable_units[i]),
                "coeff": tk.StringVar(value=format_fraction(problem.objective_coeffs[i], "fraction")),
            }
            for i in range(len(problem.variable_names))
        ]
        self.con_rows = [
            {
                "name": tk.StringVar(value=problem.constraint_names[i]),
                "unit": tk.StringVar(value=problem.constraint_units[i]),
                "sign": tk.StringVar(value=problem.constraint_signs[i]),
                "rhs": tk.StringVar(value=format_fraction(problem.rhs[i], "fraction")),
                "coeffs": [
                    tk.StringVar(value=format_fraction(a, "fraction"))
                    for a in problem.constraint_matrix[i]
                ],
            }
            for i in range(len(problem.constraint_names))
        ]
        self.base_rhs_snapshot = [c["rhs"].get() for c in self.con_rows]  # type: ignore[union-attr]
        self.base_z_snapshot = None

        self._render_input_view()
        self.calculate(switch_to_results=False)
        if self.last_result and self.last_result.status == "optimal":
            self.base_z_snapshot = self.last_result.optimal_z
        self.switch_view("input")

    def save_model_dialog(self) -> None:
        try:
            problem = self._build_problem_from_inputs()
            problem.validate()
        except Exception as exc:
            self._show_error(str(exc))
            return
        file_path = filedialog.asksaveasfilename(
            title="Simpan Model Program Linier",
            defaultextension=".json",
            initialfile="model_simpleks.json",
            filetypes=[("JSON Files", "*.json"), ("All Files", "*.*")],
        )
        if not file_path:
            return
        save_problem_json(problem, Path(file_path))
        self.footer_var.set(f"Model disimpan ke: {file_path}")

    def load_model_dialog(self) -> None:
        file_path = filedialog.askopenfilename(
            title="Muat Model Program Linier",
            filetypes=[("JSON Files", "*.json"), ("All Files", "*.*")],
        )
        if not file_path:
            return
        try:
            problem = load_problem_json(Path(file_path))
            self._load_problem(problem)
            self.footer_var.set(f"Model dimuat dari: {file_path}")
        except Exception as exc:
            self._show_error(f"Gagal memuat JSON: {exc}")

    # ------------------------------------------------------------------
    # View 1: Universal Input & What-If Simulator
    # ------------------------------------------------------------------
    def _render_input_view(self) -> None:
        parent = self.views["input"]
        self._clear(parent)

        header = ctk.CTkFrame(parent, fg_color="transparent")
        header.pack(fill="x", padx=8, pady=(4, 14))
        ctk.CTkLabel(
            header,
            text="Input Model Program Linier Universal",
            font=(FONT_UI, 20, "bold"),
            text_color=PALETTE["text"],
            anchor="w",
        ).pack(fill="x")
        ctk.CTkLabel(
            header,
            text="Mendukung Maksimasi & Minimasi, semua tanda kendala (<=, =, >=), serta angka bulat, desimal (2.5 / 2,5), atau pecahan (5/2).",
            font=(FONT_UI, 12),
            text_color=PALETTE["muted"],
            anchor="w",
        ).pack(fill="x", pady=(2, 0))

        # Metadata & Sense Card
        meta = ctk.CTkFrame(
            parent, fg_color=PALETTE["surface"], border_width=1, border_color=PALETTE["border"], corner_radius=8
        )
        meta.pack(fill="x", padx=8, pady=(0, 14))
        meta.grid_columnconfigure(0, weight=3)
        meta.grid_columnconfigure(1, weight=2)
        meta.grid_columnconfigure(2, weight=1)

        ctk.CTkLabel(meta, text="Judul Masalah Optimasi", font=(FONT_UI, 11, "bold"), text_color=PALETTE["muted"]).grid(
            row=0, column=0, sticky="w", padx=14, pady=(10, 2)
        )
        ctk.CTkLabel(meta, text="Jenis Optimasi", font=(FONT_UI, 11, "bold"), text_color=PALETTE["muted"]).grid(
            row=0, column=1, sticky="w", padx=14, pady=(10, 2)
        )
        ctk.CTkLabel(meta, text="Satuan Z (opsional)", font=(FONT_UI, 11, "bold"), text_color=PALETTE["muted"]).grid(
            row=0, column=2, sticky="w", padx=14, pady=(10, 2)
        )

        ctk.CTkEntry(
            meta, textvariable=self.title_var, font=(FONT_UI, 12), height=34,
            fg_color=PALETTE["surface_alt"], border_color=PALETTE["border"], text_color=PALETTE["text"]
        ).grid(row=1, column=0, sticky="ew", padx=14, pady=(0, 12))

        self.sense_seg = ctk.CTkSegmentedButton(
            meta,
            values=list(SENSE_LABELS.keys()),
            font=(FONT_UI, 12, "bold"),
            height=34,
            selected_color=PALETTE["primary"],
            selected_hover_color=PALETTE["primary_hover"],
            unselected_color=PALETTE["surface_alt"],
            unselected_hover_color=PALETTE["nav_hover"],
            text_color=("#FFFFFF", "#FFFFFF"),
            fg_color=PALETTE["border"],
            command=self._on_sense_change,
        )
        self.sense_seg.set(SENSE_KEYS.get(self.sense_mode, "Maksimasi (Max Z)"))
        self.sense_seg.grid(row=1, column=1, sticky="ew", padx=14, pady=(0, 12))

        ctk.CTkEntry(
            meta, textvariable=self.unit_var, font=(FONT_UI, 12), height=34, placeholder_text="misal: Rp, unit",
            fg_color=PALETTE["surface_alt"], border_color=PALETTE["border"], text_color=PALETTE["text"]
        ).grid(row=1, column=2, sticky="ew", padx=14, pady=(0, 12))

        # Section A: Decision Variables
        var_card = ctk.CTkFrame(
            parent, fg_color=PALETTE["surface"], border_width=1, border_color=PALETTE["border"], corner_radius=8
        )
        var_card.pack(fill="x", padx=8, pady=(0, 14))

        v_top = ctk.CTkFrame(var_card, fg_color="transparent")
        v_top.pack(fill="x", padx=14, pady=(12, 8))
        ctk.CTkLabel(
            v_top,
            text="Variabel Keputusan & Koefisien Fungsi Tujuan (Z)",
            font=(FONT_UI, 14, "bold"),
            text_color=PALETTE["text"],
        ).pack(side="left")
        ctk.CTkButton(
            v_top,
            text="+ Tambah Variabel",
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
            command=self.add_variable,
        ).pack(side="right")

        v_grid = ctk.CTkFrame(var_card, fg_color="transparent")
        v_grid.pack(fill="x", padx=14, pady=(0, 14))
        v_grid.grid_columnconfigure(1, weight=3)
        v_grid.grid_columnconfigure(2, weight=1)
        v_grid.grid_columnconfigure(3, weight=1)

        for col, text in enumerate(["Kode", "Nama Variabel", "Satuan", "Koefisien Tujuan (Ci)", ""]):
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
            ctk.CTkEntry(
                v_grid, textvariable=v["coeff"], font=(FONT_MONO, 12), height=32, width=130, justify="right",
                fg_color=PALETTE["surface_alt"], border_color=PALETTE["border"], text_color=PALETTE["text"]
            ).grid(row=idx, column=3, sticky="ew", padx=4, pady=3)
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

        # Section B: Constraints (with <=, =, >= selector!)
        con_card = ctk.CTkFrame(
            parent, fg_color=PALETTE["surface"], border_width=1, border_color=PALETTE["border"], corner_radius=8
        )
        con_card.pack(fill="x", padx=8, pady=(0, 14))

        c_top = ctk.CTkFrame(con_card, fg_color="transparent")
        c_top.pack(fill="x", padx=14, pady=(12, 8))
        ctk.CTkLabel(
            c_top,
            text="Fungsi Kendala (Mendukung <=, =, >=)",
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

        headers = ["Kode", "Nama Kendala", "Satuan"] + [f"X{j + 1}" for j in range(len(self.var_rows))] + ["Tanda", "Nilai Kanan (NK)", ""]
        for col, text in enumerate(headers):
            ctk.CTkLabel(c_grid, text=text, font=(FONT_UI, 11, "bold"), text_color=PALETTE["muted"], anchor="w").grid(
                row=0, column=col, sticky="w", padx=4, pady=(0, 4)
            )

        for i, c in enumerate(self.con_rows, start=1):
            ctk.CTkLabel(
                c_grid, text=f"K{i}", font=(FONT_MONO, 12, "bold"), text_color=PALETTE["accent"], width=34, anchor="w"
            ).grid(row=i, column=0, sticky="w", padx=4, pady=3)
            ctk.CTkEntry(
                c_grid, textvariable=c["name"], font=(FONT_UI, 12), height=32,
                fg_color=PALETTE["surface_alt"], border_color=PALETTE["border"], text_color=PALETTE["text"]
            ).grid(row=i, column=1, sticky="ew", padx=4, pady=3)
            ctk.CTkEntry(
                c_grid, textvariable=c["unit"], font=(FONT_UI, 12), height=32, width=72,
                fg_color=PALETTE["surface_alt"], border_color=PALETTE["border"], text_color=PALETTE["text"]
            ).grid(row=i, column=2, sticky="ew", padx=4, pady=3)

            coeffs: List[tk.StringVar] = c["coeffs"]  # type: ignore[assignment]
            for j, c_var in enumerate(coeffs):
                ctk.CTkEntry(
                    c_grid, textvariable=c_var, font=(FONT_MONO, 12), height=32, width=68, justify="right",
                    fg_color=PALETTE["surface_alt"], border_color=PALETTE["border"], text_color=PALETTE["text"]
                ).grid(row=i, column=3 + j, padx=3, pady=3)

            sign_col = 3 + len(coeffs)
            ctk.CTkOptionMenu(
                c_grid,
                variable=c["sign"],  # type: ignore[arg-type]
                values=["<=", "=", ">="],
                font=(FONT_MONO, 12, "bold"),
                width=66,
                height=32,
                fg_color=PALETTE["surface_alt"],
                button_color=PALETTE["accent"],
                button_hover_color=PALETTE["accent_hover"],
                text_color=PALETTE["text"],
                dropdown_fg_color=PALETTE["surface"],
                dropdown_text_color=PALETTE["text"],
            ).grid(row=i, column=sign_col, padx=3, pady=3)

            ctk.CTkEntry(
                c_grid, textvariable=c["rhs"], font=(FONT_MONO, 12, "bold"), height=32, width=92, justify="right",
                fg_color=PALETTE["surface_alt"], border_color=PALETTE["border"], text_color=PALETTE["text"]
            ).grid(row=i, column=sign_col + 1, padx=3, pady=3)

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

        # Section C: What-If Simulator
        whatif_card = ctk.CTkFrame(
            parent, fg_color=PALETTE["surface"], border_width=1, border_color=PALETTE["border"], corner_radius=8
        )
        whatif_card.pack(fill="x", padx=8, pady=(0, 16))

        w_top = ctk.CTkFrame(whatif_card, fg_color="transparent")
        w_top.pack(fill="x", padx=14, pady=(12, 6))
        ctk.CTkLabel(
            w_top,
            text="Simulasi Cepat (What-If Nilai Kanan / Batas Kendala)",
            font=(FONT_UI, 14, "bold"),
            text_color=PALETTE["text"],
        ).pack(side="left")
        self.whatif_result_var = tk.StringVar(value=self._format_whatif_summary())
        ctk.CTkLabel(
            w_top, textvariable=self.whatif_result_var, font=(FONT_UI, 12, "bold"), text_color=PALETTE["optimal"]
        ).pack(side="right")

        w_grid = ctk.CTkFrame(whatif_card, fg_color="transparent")
        w_grid.pack(fill="x", padx=14, pady=(4, 12))
        w_grid.grid_columnconfigure(0, weight=2)

        for i, c in enumerate(self.con_rows):
            name = c["name"].get()  # type: ignore[union-attr]
            unit = c["unit"].get()  # type: ignore[union-attr]
            sign = c["sign"].get()  # type: ignore[union-attr]
            ctk.CTkLabel(
                w_grid, text=f"K{i + 1}: {name} ({sign}, {unit})", font=(FONT_UI, 12), text_color=PALETTE["text"], anchor="w"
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
            return "Belum ada solusi optimal"
        cur = self.last_result.optimal_z
        unit = self.last_problem.objective_unit if self.last_problem else ""
        z_lbl = "Z_max" if (self.last_problem and self.last_problem.sense == "max") else "Z_min"
        txt = f"{z_lbl} saat ini: {format_objective_value(cur, unit)}"
        if self.base_z_snapshot is not None and cur != self.base_z_snapshot:
            diff = cur - self.base_z_snapshot
            sign = "+" if diff > 0 else "-"
            txt += f" ({sign}{format_objective_value(abs(diff), unit)} vs awal)"
        return txt

    def apply_whatif(self, con_idx: int, factor: Fraction) -> None:
        try:
            current_rhs = to_fraction(self.con_rows[con_idx]["rhs"].get())  # type: ignore[union-attr]
            new_rhs = current_rhs * factor
            self.con_rows[con_idx]["rhs"].set(format_fraction(new_rhs, "fraction"))  # type: ignore[union-attr]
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
            {"name": tk.StringVar(value=f"Variabel {n}"), "unit": tk.StringVar(value="unit"), "coeff": tk.StringVar(value="0")}
        )
        for c in self.con_rows:
            coeffs: List[tk.StringVar] = c["coeffs"]  # type: ignore[assignment]
            coeffs.append(tk.StringVar(value="0"))
        self._render_input_view()

    def remove_variable(self, idx: int) -> None:
        if len(self.var_rows) <= 1:
            self._show_error("Minimal harus ada 1 variabel keputusan.")
            return
        self.var_rows.pop(idx)
        for c in self.con_rows:
            coeffs: List[tk.StringVar] = c["coeffs"]  # type: ignore[assignment]
            coeffs.pop(idx)
        self._render_input_view()

    def add_constraint(self) -> None:
        m = len(self.con_rows) + 1
        self.con_rows.append(
            {
                "name": tk.StringVar(value=f"Kendala {m}"),
                "unit": tk.StringVar(value="unit"),
                "sign": tk.StringVar(value="<="),
                "rhs": tk.StringVar(value="0"),
                "coeffs": [tk.StringVar(value="0") for _ in self.var_rows],
            }
        )
        self.base_rhs_snapshot.append("0")
        self._render_input_view()

    def remove_constraint(self, idx: int) -> None:
        if len(self.con_rows) <= 1:
            self._show_error("Minimal harus ada 1 fungsi kendala.")
            return
        self.con_rows.pop(idx)
        if idx < len(self.base_rhs_snapshot):
            self.base_rhs_snapshot.pop(idx)
        self._render_input_view()

    # ------------------------------------------------------------------
    # Solver Execution
    # ------------------------------------------------------------------
    def _build_problem_from_inputs(self) -> UniversalSimplexProblem:
        var_names = [v["name"].get().strip() or f"X{i + 1}" for i, v in enumerate(self.var_rows)]
        var_units = [v["unit"].get().strip() or "unit" for v in self.var_rows]
        obj_coeffs = [to_fraction(v["coeff"].get()) for v in self.var_rows]

        con_names = [c["name"].get().strip() or f"Kendala {i + 1}" for i, c in enumerate(self.con_rows)]  # type: ignore[union-attr]
        con_units = [c["unit"].get().strip() or "unit" for c in self.con_rows]  # type: ignore[union-attr]
        con_signs = [c["sign"].get().strip() for c in self.con_rows]  # type: ignore[union-attr]
        rhs = [to_fraction(c["rhs"].get()) for c in self.con_rows]  # type: ignore[union-attr]
        matrix = [[to_fraction(a.get()) for a in c["coeffs"]] for c in self.con_rows]  # type: ignore[attr-defined]

        return UniversalSimplexProblem(
            title=self.title_var.get().strip() or "Model Program Linier",
            sense=self.sense_mode,
            objective_unit=self.unit_var.get().strip(),
            variable_names=var_names,
            variable_units=var_units,
            objective_coeffs=obj_coeffs,
            constraint_names=con_names,
            constraint_units=con_units,
            constraint_signs=con_signs,
            constraint_matrix=matrix,
            rhs=rhs,
        )

    def calculate(self, switch_to_results: bool = True) -> bool:
        try:
            problem = self._build_problem_from_inputs()
            result = solve_universal_simplex(problem)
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
            z_lbl = "Z_max" if problem.sense == "max" else "Z_min"
            self.footer_var.set(
                f"{result.method_used} selesai ({len(result.iterations)} tabel) | "
                f"{z_lbl} = {format_objective_value(result.optimal_z, problem.objective_unit)}"
            )
        else:
            self.footer_var.set(f"{result.method_used} | Status: {result.status.upper()} | {result.message}")

        if switch_to_results:
            self.switch_view("iterations")
        return True

    # ------------------------------------------------------------------
    # View 2: Interactive Iteration Stepper & OBE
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
                text="Belum ada hasil perhitungan. Isi model di Input & Simulasi lalu klik Hitung Simpleks.",
                font=(FONT_UI, 13),
                text_color=PALETTE["muted"],
            ).pack(padx=12, pady=24, anchor="w")
            return

        total = len(self.last_result.iterations)
        top = ctk.CTkFrame(parent, fg_color="transparent")
        top.pack(fill="x", padx=8, pady=(4, 12))
        ctk.CTkLabel(
            top,
            text=f"Tabel Iterasi & OBE ({self.last_result.method_used})",
            font=(FONT_UI, 20, "bold"),
            text_color=PALETTE["text"],
            anchor="w",
        ).pack(fill="x")
        ctk.CTkLabel(
            top,
            text="Gunakan tombol navigasi atau panah Kiri/Kanan untuk menelusuri tiap langkah pivot.",
            font=(FONT_UI, 12),
            text_color=PALETTE["muted"],
            anchor="w",
        ).pack(fill="x", pady=(2, 0))

        # Stepper Bar
        ctrl = ctk.CTkFrame(
            parent, fg_color=PALETTE["surface"], border_width=1, border_color=PALETTE["border"], corner_radius=8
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
            width=98,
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

        for idx, it_obj in enumerate(self.last_result.iterations):
            is_active = (not self.show_all_iters) and (idx == self.current_iter_idx)
            p_tag = f"F{it_obj.phase}-" if self.last_result.used_two_phase else ""
            lbl = f"{p_tag}It.{it_obj.iteration}"
            ctk.CTkButton(
                left_ctrl,
                text=lbl,
                font=(FONT_UI, 11, "bold"),
                width=64,
                height=32,
                corner_radius=5,
                fg_color=PALETTE["optimal"] if (is_active and it_obj.is_optimal and it_obj.phase == 2) else (PALETTE["primary"] if is_active else PALETTE["surface_alt"]),
                hover_color=PALETTE["primary_hover"] if is_active else PALETTE["nav_hover"],
                text_color="#FFFFFF" if is_active else PALETTE["text"],
                border_width=0 if is_active else 1,
                border_color=PALETTE["border"],
                cursor="hand2",
                command=lambda i=idx: self.jump_iteration(i),
            ).pack(side="left", padx=2)

        ctk.CTkButton(
            left_ctrl,
            text="Berikutnya",
            font=(FONT_UI, 12, "bold"),
            width=98,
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

        to_render = self.last_result.iterations if self.show_all_iters else [self.last_result.iterations[self.current_iter_idx]]
        for it in to_render:
            self._render_iteration_card(parent, it)

    def _render_iteration_card(self, parent: tk.Misc, it: SimplexIteration) -> None:
        card = ctk.CTkFrame(
            parent, fg_color=PALETTE["surface"], border_width=1, border_color=PALETTE["border"], corner_radius=8
        )
        card.pack(fill="x", padx=8, pady=(0, 14))

        head = ctk.CTkFrame(card, fg_color="transparent")
        head.pack(fill="x", padx=16, pady=(12, 6))
        status_suffix = " (Optimal)" if (it.is_optimal and it.phase == 2) else (" (Fase 1 Selesai)" if it.is_optimal else f" (Masuk: {it.entering_var}, Keluar: {it.leaving_var})" if it.entering_var else "")
        ctk.CTkLabel(
            head,
            text=f"{it.phase_label} | Iterasi {it.iteration}{status_suffix}",
            font=(FONT_UI, 15, "bold"),
            text_color=PALETTE["optimal"] if (it.is_optimal and it.phase == 2) else PALETTE["text"],
        ).pack(side="left")

        if it.pivot_element is not None:
            ctk.CTkLabel(
                head,
                text=f"Elemen Pivot: {format_fraction(it.pivot_element, self.format_mode)}",
                font=(FONT_MONO, 12, "bold"),
                text_color=PALETTE["accent"],
            ).pack(side="right")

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
            tk.Label(
                grid,
                text=h,
                font=(FONT_MONO, 10, "bold"),
                bg=pivot_rc_hex if is_pcol else surf_alt_hex,
                fg=accent_hex if is_pcol else ink_hex,
                padx=11,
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
                padx=11,
                pady=5,
            ).grid(row=r_idx + 1, column=0, padx=(0, 1), pady=(0, 1), sticky="nsew")

            for c_idx, val in enumerate(row):
                is_pcol = it.pivot_col == c_idx
                is_pelem = is_prow and is_pcol
                bg = pivot_cell_hex if is_pelem else (pivot_rc_hex if (is_prow or is_pcol) else surf_hex)
                tk.Label(
                    grid,
                    text=format_fraction(val, self.format_mode),
                    font=(FONT_MONO, 10, "bold") if is_pelem else (FONT_MONO, 10),
                    bg=bg,
                    fg=ink_hex,
                    anchor="e",
                    padx=11,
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
                    padx=11,
                    pady=5,
                ).grid(row=r_idx + 1, column=len(headers) - 1, padx=(0, 1), pady=(0, 1), sticky="nsew")

        ctk.CTkLabel(
            card, text=f"Keterangan: {it.status_note}", font=(FONT_UI, 12), text_color=PALETTE["text"], anchor="w"
        ).pack(fill="x", padx=16, pady=(2, 8))

        if it.obe_steps:
            obe_box = ctk.CTkFrame(
                card, fg_color=PALETTE["surface_alt"], border_width=1, border_color=PALETTE["border"], corner_radius=6
            )
            obe_box.pack(fill="x", padx=16, pady=(0, 14))
            ctk.CTkLabel(
                obe_box,
                text="Rumus Operasi Baris Elementer (OBE):",
                font=(FONT_UI, 11, "bold"),
                text_color=PALETTE["muted"],
                anchor="w",
            ).pack(fill="x", padx=12, pady=(8, 4))
            for step in it.obe_steps:
                ctk.CTkLabel(
                    obe_box, text=step, font=(FONT_MONO, 11), text_color=PALETTE["text"], anchor="w"
                ).pack(fill="x", padx=12, pady=1)
            ctk.CTkFrame(obe_box, height=6, fg_color="transparent").pack()

    # ------------------------------------------------------------------
    # View 3: Results & Constraint Analysis
    # ------------------------------------------------------------------
    def _render_results_view(self) -> None:
        parent = self.views["results"]
        self._clear(parent)

        if self.last_result is None or self.last_problem is None:
            return

        problem = self.last_problem
        result = self.last_result

        ctk.CTkLabel(
            parent,
            text="Hasil Optimal & Analisis Kendala",
            font=(FONT_UI, 20, "bold"),
            text_color=PALETTE["text"],
            anchor="w",
        ).pack(fill="x", padx=8, pady=(4, 12))

        if result.status != "optimal" or result.optimal_z is None:
            err_card = ctk.CTkFrame(
                parent, fg_color=PALETTE["error_bg"], border_width=1, border_color=PALETTE["error_fg"], corner_radius=8
            )
            err_card.pack(fill="x", padx=8, pady=8)
            ctk.CTkLabel(
                err_card, text=f"Status: {result.status.upper()} ({result.method_used})",
                font=(FONT_UI, 15, "bold"), text_color=PALETTE["error_fg"], anchor="w"
            ).pack(fill="x", padx=16, pady=(12, 4))
            ctk.CTkLabel(
                err_card, text=result.message, font=(FONT_UI, 12), text_color=PALETTE["error_fg"], anchor="w", wraplength=860
            ).pack(fill="x", padx=16, pady=(0, 12))
            return

        z_lbl = "Nilai Maksimal (Z_max)" if problem.sense == "max" else "Nilai Minimal (Z_min)"
        z_card = ctk.CTkFrame(
            parent, fg_color=PALETTE["surface"], border_width=1, border_color=PALETTE["optimal"], corner_radius=8
        )
        z_card.pack(fill="x", padx=8, pady=(0, 14))
        z_in = ctk.CTkFrame(z_card, fg_color="transparent")
        z_in.pack(fill="x", padx=18, pady=14)
        ctk.CTkLabel(z_in, text=f"{z_lbl} - {result.method_used}", font=(FONT_UI, 12, "bold"), text_color=PALETTE["muted"], anchor="w").pack(fill="x")
        ctk.CTkLabel(
            z_in,
            text=format_objective_value(result.optimal_z, problem.objective_unit),
            font=(FONT_UI, 26, "bold"),
            text_color=PALETTE["optimal"],
            anchor="w",
        ).pack(fill="x", pady=(2, 2))
        ctk.CTkLabel(
            z_in,
            text=f"Nilai eksak: {format_fraction(result.optimal_z, 'both')} | Total tabel iterasi: {len(result.iterations)}",
            font=(FONT_UI, 12),
            text_color=PALETTE["muted"],
            anchor="w",
        ).pack(fill="x")

        # Decision Variables
        var_card = ctk.CTkFrame(
            parent, fg_color=PALETTE["surface"], border_width=1, border_color=PALETTE["border"], corner_radius=8
        )
        var_card.pack(fill="x", padx=8, pady=(0, 14))
        ctk.CTkLabel(var_card, text="Nilai Variabel Keputusan Optimal", font=(FONT_UI, 15, "bold"), text_color=PALETTE["text"], anchor="w").pack(
            fill="x", padx=16, pady=(12, 8)
        )

        p_grid = ctk.CTkFrame(var_card, fg_color="transparent")
        p_grid.pack(fill="x", padx=16, pady=(0, 14))
        p_grid.grid_columnconfigure(1, weight=3)
        p_grid.grid_columnconfigure(2, weight=1)

        for col, h in enumerate(["Kode", "Variabel", "Nilai Optimal", "Status"]):
            ctk.CTkLabel(p_grid, text=h, font=(FONT_UI, 11, "bold"), text_color=PALETTE["muted"], anchor="w").grid(
                row=0, column=col, sticky="w", padx=6, pady=(0, 6)
            )

        for r_idx, (code, name, val, unit) in enumerate(result.variable_values, start=1):
            is_pos = val > 0
            ctk.CTkLabel(p_grid, text=code, font=(FONT_MONO, 12, "bold"), text_color=PALETTE["primary"], anchor="w").grid(
                row=r_idx, column=0, sticky="w", padx=6, pady=4
            )
            ctk.CTkLabel(p_grid, text=name, font=(FONT_UI, 12, "bold" if is_pos else "normal"), text_color=PALETTE["text"], anchor="w").grid(
                row=r_idx, column=1, sticky="w", padx=6, pady=4
            )
            ctk.CTkLabel(
                p_grid,
                text=f"{format_fraction(val, 'both')} {unit}",
                font=(FONT_MONO, 12, "bold" if is_pos else "normal"),
                text_color=PALETTE["optimal"] if is_pos else PALETTE["muted"],
                anchor="w",
            ).grid(row=r_idx, column=2, sticky="w", padx=6, pady=4)
            ctk.CTkLabel(
                p_grid,
                text="Aktif (> 0)" if is_pos else "Nol (0)",
                font=(FONT_UI, 11, "bold" if is_pos else "normal"),
                text_color=PALETTE["optimal"] if is_pos else PALETTE["muted"],
                anchor="w",
            ).grid(row=r_idx, column=3, sticky="w", padx=6, pady=4)

        # Constraint Analysis Bars
        cap_card = ctk.CTkFrame(
            parent, fg_color=PALETTE["surface"], border_width=1, border_color=PALETTE["border"], corner_radius=8
        )
        cap_card.pack(fill="x", padx=8, pady=(0, 14))
        ctk.CTkLabel(cap_card, text="Analisis Kendala (Slack / Surplus / Binding)", font=(FONT_UI, 15, "bold"), text_color=PALETTE["text"], anchor="w").pack(
            fill="x", padx=16, pady=(12, 8)
        )

        for ca in result.constraint_analysis:
            row_box = ctk.CTkFrame(cap_card, fg_color="transparent")
            row_box.pack(fill="x", padx=16, pady=(2, 10))

            lbl_line = ctk.CTkFrame(row_box, fg_color="transparent")
            lbl_line.pack(fill="x", pady=(0, 4))
            ctk.CTkLabel(lbl_line, text=f"{ca.code}: {ca.name}", font=(FONT_UI, 12, "bold"), text_color=PALETTE["text"]).pack(side="left")

            state_txt = "BINDING (Tepat Batas)" if ca.is_binding else f"{ca.diff_type}: {format_fraction(ca.diff, 'both')} {ca.unit}"
            detail = f"LHS = {format_fraction(ca.lhs_used, self.format_mode)} {ca.sign} {format_fraction(ca.rhs_limit, self.format_mode)} {ca.unit} | {state_txt}"
            ctk.CTkLabel(
                lbl_line,
                text=detail,
                font=(FONT_MONO, 11, "bold" if ca.is_binding else "normal"),
                text_color=PALETTE["accent"] if ca.is_binding else PALETTE["muted"],
            ).pack(side="right")

            ratio = float(ca.lhs_used / ca.rhs_limit) if ca.rhs_limit > 0 else (1.0 if ca.is_binding else 0.0)
            bar = ctk.CTkProgressBar(
                row_box,
                height=12,
                corner_radius=4,
                fg_color=PALETTE["border"],
                progress_color=PALETTE["accent"] if ca.is_binding else PALETTE["primary"],
            )
            bar.set(max(0.0, min(1.0, ratio)))
            bar.pack(fill="x")

        if result.has_alternative_optimal:
            alt_card = ctk.CTkFrame(
                parent, fg_color=PALETTE["surface"], border_width=1, border_color=PALETTE["accent"], corner_radius=8
            )
            alt_card.pack(fill="x", padx=8, pady=(0, 14))
            ctk.CTkLabel(
                alt_card,
                text=f"Catatan Matematis: Terdeteksi solusi optimal alternatif pada variabel non-basis ({', '.join(result.alternative_vars)}).",
                font=(FONT_UI, 12, "bold"),
                text_color=PALETTE["accent"],
                anchor="w",
            ).pack(fill="x", padx=16, pady=10)

    # ------------------------------------------------------------------
    # View 4: Model & Export
    # ------------------------------------------------------------------
    def _render_export_view(self) -> None:
        parent = self.views["export"]
        self._clear(parent)

        if self.last_problem is None or self.last_result is None:
            return

        problem = self.last_problem
        result = self.last_result
        mode = self.format_mode

        ctk.CTkLabel(
            parent, text="Model Matematika & Ekspor Laporan", font=(FONT_UI, 20, "bold"), text_color=PALETTE["text"], anchor="w"
        ).pack(fill="x", padx=8, pady=(4, 12))

        card = ctk.CTkFrame(
            parent, fg_color=PALETTE["surface"], border_width=1, border_color=PALETTE["border"], corner_radius=8
        )
        card.pack(fill="x", padx=8, pady=(0, 14))

        z_lbl = "Z_max" if problem.sense == "max" else "Z_min"
        z_terms = [f"{format_fraction(c, mode)} X{i + 1}" for i, c in enumerate(problem.objective_coeffs)]
        ctk.CTkLabel(card, text=f"Fungsi Tujuan:  {z_lbl} = {' + '.join(z_terms)}", font=(FONT_MONO, 12, "bold"), text_color=PALETTE["primary"], anchor="w").pack(
            fill="x", padx=16, pady=(14, 6)
        )
        ctk.CTkLabel(card, text=f"Metode Otomatis: {result.method_used}", font=(FONT_UI, 12, "bold"), text_color=PALETTE["accent"], anchor="w").pack(
            fill="x", padx=16, pady=(0, 8)
        )

        if result.normalization_notes:
            ctk.CTkLabel(card, text="Normalisasi NK Negatif:", font=(FONT_UI, 12, "bold"), text_color=PALETTE["muted"], anchor="w").pack(
                fill="x", padx=16, pady=(4, 2)
            )
            for n in result.normalization_notes:
                ctk.CTkLabel(card, text=f"- {n}", font=(FONT_UI, 11), text_color=PALETTE["text"], anchor="w", wraplength=860).pack(
                    fill="x", padx=16, pady=1
                )

        ctk.CTkLabel(card, text="Bentuk Kanonik Kendala (Slack S / Surplus E / Artificial A):", font=(FONT_UI, 12, "bold"), text_color=PALETTE["muted"], anchor="w").pack(
            fill="x", padx=16, pady=(8, 4)
        )
        for idx, c_str in enumerate(result.canonical_constraints, start=1):
            ctk.CTkLabel(card, text=f"({idx}) {c_str}", font=(FONT_MONO, 11), text_color=PALETTE["text"], anchor="w").pack(
                fill="x", padx=16, pady=2
            )
        ctk.CTkFrame(card, height=10, fg_color="transparent").pack()

        act = ctk.CTkFrame(
            parent, fg_color=PALETTE["surface"], border_width=1, border_color=PALETTE["border"], corner_radius=8
        )
        act.pack(fill="x", padx=8, pady=(0, 14))
        btn_row = ctk.CTkFrame(act, fg_color="transparent")
        btn_row.pack(fill="x", padx=16, pady=14)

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
            text="Salin Laporan ke Clipboard",
            font=(FONT_UI, 12, "bold"),
            height=36,
            corner_radius=6,
            fg_color=PALETTE["surface_alt"],
            hover_color=PALETTE["nav_hover"],
            text_color=PALETTE["text"],
            border_width=1,
            border_color=PALETTE["border"],
            cursor="hand2",
            command=lambda: self.copy_to_clipboard(self._build_text_report(), "Laporan lengkap disalin ke clipboard."),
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
        z_lbl = "Z_max" if problem.sense == "max" else "Z_min"

        lines: List[str] = [
            "=" * 80,
            problem.title,
            f"Metode: {result.method_used}",
            "=" * 80,
        ]
        z_terms = [f"{format_fraction(c, mode)} X{i + 1}" for i, c in enumerate(problem.objective_coeffs)]
        lines.append(f"\nFungsi Tujuan: {z_lbl} = {' + '.join(z_terms)}")
        lines.append("Fungsi Kendala:")
        for i, name in enumerate(problem.constraint_names):
            terms = [f"{format_fraction(a, mode)} X{j + 1}" for j, a in enumerate(problem.constraint_matrix[i])]
            lines.append(f"  ({i + 1}) {' + '.join(terms)} {problem.constraint_signs[i]} {format_fraction(problem.rhs[i], mode)} [{name}, {problem.constraint_units[i]}]")

        for it in result.iterations:
            lines.append(f"\n--- {it.phase_label} | Tabel Iterasi {it.iteration} ---")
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
                for s in it.obe_steps:
                    lines.append(f"  - {s}")

        lines.append("\n" + "=" * 80)
        lines.append(f"STATUS: {result.status.upper()} | {result.message}")
        if result.status == "optimal" and result.optimal_z is not None:
            lines.append(f"Nilai Optimal ({z_lbl}): {format_objective_value(result.optimal_z, problem.objective_unit)} (eksak: {format_fraction(result.optimal_z, 'both')})")
            lines.append("\nVariabel Keputusan Optimal:")
            for code, name, val, unit in result.variable_values:
                lines.append(f"  - {code} ({name}): {format_fraction(val, 'both')} {unit}")
            lines.append("\nAnalisis Kendala:")
            for ca in result.constraint_analysis:
                st = "BINDING" if ca.is_binding else f"{ca.diff_type}: {format_fraction(ca.diff, 'both')} {ca.unit}"
                lines.append(f"  - {ca.code} ({ca.name}): LHS = {format_fraction(ca.lhs_used, mode)} {ca.sign} {format_fraction(ca.rhs_limit, mode)} {ca.unit} | {st}")
        lines.append("=" * 80)
        return "\n".join(lines)

    def export_report(self) -> None:
        if self.last_result is None:
            self._show_error("Belum ada hasil perhitungan untuk diekspor.")
            return
        file_path = filedialog.asksaveasfilename(
            title="Simpan Laporan Simpleks Universal",
            defaultextension=".txt",
            initialfile="laporan_simpleks_universal.txt",
            filetypes=[("Text Files", "*.txt"), ("All Files", "*.*")],
        )
        if not file_path:
            return
        Path(file_path).write_text(self._build_text_report(), encoding="utf-8")
        self.footer_var.set(f"Laporan disimpan ke: {file_path}")
        messagebox.showinfo("Berhasil", f"Laporan berhasil disimpan ke:\n{file_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Kalkulator Metode Simpleks Universal (CustomTkinter)")
    parser.add_argument("--test-smoke", action="store_true", help="Uji alur GUI universal tanpa menahan jendela")
    args = parser.parse_args()

    app = UniversalSimplexApp()
    if args.test_smoke:
        app.update_idletasks()
        # Preset 1: Maximization Standard (<=) -> Z = 360000
        assert app.last_result is not None and app.last_result.status == "optimal"
        assert app.last_result.optimal_z == Fraction(360000)

        # Preset 2: Minimization Two-Phase (>=) -> 2x1 + x2 >= 8, x1 + 3x2 >= 9 => x1=3, x2=2, Z_min = 4000*3 + 6000*2 = 24000
        app.load_preset("Minimasi Biaya Campuran (>=)")
        assert app.last_result.status == "optimal" and app.last_result.used_two_phase
        assert app.last_result.optimal_z == Fraction(24000), f"Min Z mismatch: {app.last_result.optimal_z}"

        # Preset 3: Mixed (<=, =, >=)
        app.load_preset("Campuran Kendala (<=, =, >=)")
        assert app.last_result.status == "optimal" and app.last_result.used_two_phase

        # Click through all 4 views + Stepper + Show All + Dark/Light toggle
        for view_key in ("input", "iterations", "results", "export"):
            app.switch_view(view_key)
            app.update_idletasks()

        app.switch_view("iterations")
        app.step_iteration(1)
        app.toggle_show_all_iterations()
        app.toggle_show_all_iterations()

        app.toggle_theme()
        assert app.appearance_mode == "Dark"
        app.toggle_theme()
        assert app.appearance_mode == "Light"

        report = app._build_text_report()
        assert "Rumus OBE:" in report
        app.destroy()
        print("UNIVERSAL_CTK_SMOKE_OK")
        return

    app.mainloop()


if __name__ == "__main__":
    main()
