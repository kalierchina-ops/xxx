"""BridgeJointSuite v47 (Clean Architecture)

✅ What this GUI DOES (by design):
- Manual Calibration (single run) only.
- Loads a JSON config, lets the user edit key values, then runs OpenSees.
- Forces: calibration_mode=True and strict_checks=False (no JGJ/auto-design interference).

❌ What this GUI intentionally DOES NOT do (removed):
- Any bolt auto-design / bolt capacity sizing.
- Any DOE/plan generation logic.
- Any internal coupling between calibration and parametric study.

This matches your requirement: Calibration is a user-owned feature, independent from study generation.
"""

from __future__ import annotations

import json
import os
import threading
from dataclasses import dataclass
from datetime import datetime
from tkinter import Tk, StringVar, DoubleVar, IntVar, filedialog, messagebox
from tkinter import ttk

from opensees.runner import run_opensees_case


@dataclass
class RunContext:
    config_path: str | None = None
    exe_path: str | None = None
    results_root: str = "results"


class Joint3DApp:
    """Main app entry used by main.py"""

    def __init__(self):
        self.root = Tk()
        self.root.title("BridgeJointSuite v47 - Clean (Calibration Only)")
        self.root.geometry("1100x720")

        self.ctx = RunContext()
        self._build_ui()

        # Default: load sample config if present
        default_cfg = os.path.join(os.path.dirname(__file__), "inputs", "config.json")
        if os.path.exists(default_cfg):
            self._load_config_file(default_cfg, silent=True)

    def run(self):
        self.root.mainloop()

    # ================= UI =================
    def _build_ui(self):
        main = ttk.Frame(self.root)
        main.pack(fill="both", expand=True)

        # Sidebar
        sidebar = ttk.Frame(main, width=220, padding=10)
        sidebar.pack(side="left", fill="y")

        ttk.Label(sidebar, text="SYSTEM MODES", font=("Arial", 12, "bold")).pack(anchor="w")
        ttk.Separator(sidebar).pack(fill="x", pady=8)

        ttk.Button(sidebar, text="🛠 Calibration (Single)", command=self._show_calibration).pack(fill="x", pady=4)
        ttk.Button(sidebar, text="📊 DOE (Placeholder)", command=self._show_doe).pack(fill="x", pady=4)
        ttk.Button(sidebar, text="🤖 Prediction (Placeholder)", command=self._show_prediction).pack(fill="x", pady=4)

        ttk.Separator(sidebar).pack(fill="x", pady=10)
        ttk.Label(sidebar, text="Log", font=("Arial", 10, "bold")).pack(anchor="w")

        self.log_box = ttk.Treeview(sidebar, columns=("t", "m"), show="headings", height=18)
        self.log_box.heading("t", text="Time")
        self.log_box.heading("m", text="Message")
        self.log_box.column("t", width=55, anchor="center")
        self.log_box.column("m", width=140, anchor="w")
        self.log_box.pack(fill="both", expand=True, pady=(6, 0))

        # Content
        self.content = ttk.Frame(main, padding=12)
        self.content.pack(side="right", fill="both", expand=True)

        # Frames per mode
        self.frame_calib = ttk.Frame(self.content)
        self.frame_doe = ttk.Frame(self.content)
        self.frame_pred = ttk.Frame(self.content)

        self._build_calibration_frame()
        self._build_placeholder(self.frame_doe, "DOE / Parametric Study", "Placeholder فقط — سيتم بناؤه من جديد حسب مواصفاتك الجديدة.")
        self._build_placeholder(self.frame_pred, "AI Prediction", "Placeholder فقط — سيتم بناؤه لاحقاً.")

        self._show_calibration()

    def _clear_content(self):
        for w in self.content.winfo_children():
            w.pack_forget()

    def _show_calibration(self):
        self._clear_content()
        self.frame_calib.pack(fill="both", expand=True)

    def _show_doe(self):
        self._clear_content()
        self.frame_doe.pack(fill="both", expand=True)

    def _show_prediction(self):
        self._clear_content()
        self.frame_pred.pack(fill="both", expand=True)

    def _build_placeholder(self, parent, title, msg):
        ttk.Label(parent, text=title, font=("Arial", 14, "bold")).pack(anchor="w", pady=(0, 8))
        box = ttk.LabelFrame(parent, text="Status", padding=16)
        box.pack(fill="both", expand=True)
        ttk.Label(box, text=msg, justify="center").pack(expand=True)

    # ================= Calibration Frame =================
    def _build_calibration_frame(self):
        ttk.Label(self.frame_calib, text="🛠 Manual Calibration (Single Run)", font=("Arial", 14, "bold")).pack(anchor="w")
        ttk.Label(
            self.frame_calib,
            text="هذا الوضع لا يقوم بأي Auto-Design للبراغي ولا يطبق strict checks (JGJ).\n"
                 "الهدف: مطابقة عينات مختبرية كما هي.",
        ).pack(anchor="w", pady=(4, 12))

        topbar = ttk.Frame(self.frame_calib)
        topbar.pack(fill="x")

        ttk.Button(topbar, text="Load Config JSON", command=self._browse_config).pack(side="left")
        ttk.Button(topbar, text="Save Config JSON", command=self._save_config).pack(side="left", padx=6)

        ttk.Separator(topbar, orient="vertical").pack(side="left", fill="y", padx=10)

        ttk.Button(topbar, text="Browse OpenSees.exe", command=self._browse_opensees).pack(side="left")

        self.lbl_cfg = ttk.Label(topbar, text="Config: (none)")
        self.lbl_cfg.pack(side="left", padx=10)

        self.lbl_exe = ttk.Label(topbar, text="OpenSees: auto")
        self.lbl_exe.pack(side="left", padx=10)

        # Editable fields (minimal, examiner-proof): focuses on plate_length and primary geometry
        form = ttk.LabelFrame(self.frame_calib, text="Quick Edit (optional)", padding=10)
        form.pack(fill="x", pady=12)

        self.var_span = DoubleVar(value=2500.0)
        self.var_h = DoubleVar(value=500.0)
        self.var_b = DoubleVar(value=300.0)
        self.var_fc = DoubleVar(value=30.0)
        self.var_plate_length = DoubleVar(value=600.0)
        self.var_Pref_kN = DoubleVar(value=100.0)

        rows = [
            ("Span L (mm)", self.var_span),
            ("Beam h (mm)", self.var_h),
            ("Beam b (mm)", self.var_b),
            ("Concrete fc (MPa)", self.var_fc),
            ("plate_length (mm)", self.var_plate_length),
            ("P_ref (kN)", self.var_Pref_kN),
        ]
        for r, (lab, var) in enumerate(rows):
            ttk.Label(form, text=lab).grid(row=r, column=0, sticky="w", padx=6, pady=2)
            ttk.Entry(form, textvariable=var, width=18).grid(row=r, column=1, sticky="w", padx=6, pady=2)

        # Run controls
        runbar = ttk.Frame(self.frame_calib)
        runbar.pack(fill="x", pady=(6, 0))

        ttk.Button(runbar, text="▶ RUN SINGLE MODEL", command=self._run_single).pack(fill="x", ipady=10)

    # ================= Config IO =================
    def _browse_config(self):
        path = filedialog.askopenfilename(
            title="Select config JSON",
            filetypes=[("JSON", "*.json"), ("All", "*.*")],
            initialdir=os.path.join(os.path.dirname(__file__), "inputs"),
        )
        if not path:
            return
        self._load_config_file(path, silent=False)

    def _load_config_file(self, path: str, silent: bool):
        try:
            with open(path, "r", encoding="utf-8") as f:
                self.config = json.load(f)
            self.ctx.config_path = path
            self.lbl_cfg.configure(text=f"Config: {os.path.basename(path)}")
            self._pull_quick_fields_from_config()
            if not silent:
                self._log(f"Loaded config: {os.path.basename(path)}")
        except Exception as e:
            messagebox.showerror("Config Error", str(e))

    def _save_config(self):
        if not hasattr(self, "config"):
            messagebox.showwarning("No config", "Load a config first.")
            return

        # Update config with quick fields
        self._push_quick_fields_to_config()

        path = filedialog.asksaveasfilename(
            title="Save config JSON",
            defaultextension=".json",
            filetypes=[("JSON", "*.json")],
            initialfile=os.path.basename(self.ctx.config_path) if self.ctx.config_path else "config_calib.json",
        )
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(self.config, f, indent=2)
            self.ctx.config_path = path
            self.lbl_cfg.configure(text=f"Config: {os.path.basename(path)}")
            self._log(f"Saved config: {os.path.basename(path)}")
        except Exception as e:
            messagebox.showerror("Save Error", str(e))

    def _pull_quick_fields_from_config(self):
        cfg = getattr(self, "config", {})
        beam = cfg.get("beam", {})
        mats = cfg.get("materials", {})
        plate = cfg.get("connection", {}).get("plate", {})
        ana = cfg.get("analysis", {})

        self.var_span.set(float(beam.get("span_L", self.var_span.get())))
        self.var_h.set(float(beam.get("h", self.var_h.get())))
        self.var_b.set(float(beam.get("b", self.var_b.get())))
        self.var_fc.set(float(mats.get("fc", self.var_fc.get())))
        self.var_plate_length.set(float(plate.get("plate_length", plate.get("Lp", self.var_plate_length.get()))))
        self.var_Pref_kN.set(float(ana.get("P_ref", self.var_Pref_kN.get() * 1000.0)) / 1000.0)

    def _push_quick_fields_to_config(self):
        cfg = getattr(self, "config", {})
        cfg.setdefault("beam", {})
        cfg.setdefault("materials", {})
        cfg.setdefault("connection", {})
        cfg["connection"].setdefault("plate", {})
        cfg.setdefault("analysis", {})

        cfg["beam"]["span_L"] = float(self.var_span.get())
        cfg["beam"]["h"] = float(self.var_h.get())
        cfg["beam"]["b"] = float(self.var_b.get())
        cfg["materials"]["fc"] = float(self.var_fc.get())

        # Rename is enforced: plate_length only
        cfg["connection"]["plate"].pop("Lp", None)
        cfg["connection"]["plate"]["plate_length"] = float(self.var_plate_length.get())

        cfg["analysis"]["P_ref"] = float(self.var_Pref_kN.get()) * 1000.0

        # Force calibration isolation
        cfg["analysis"]["calibration_mode"] = True
        cfg["analysis"]["strict_checks"] = False

        # Force-disable any auto_design toggles if present
        cfg.setdefault("connection", {})
        cfg["connection"].setdefault("auto_design", {})
        cfg["connection"]["auto_design"]["enabled"] = False
        for k in ("web_bolts", "top_anchors"):
            if k in cfg["connection"] and isinstance(cfg["connection"][k], dict):
                cfg["connection"][k].setdefault("auto_design", {})
                cfg["connection"][k]["auto_design"]["enabled"] = False

        self.config = cfg

    # ================= OpenSees path =================
    def _browse_opensees(self):
        path = filedialog.askopenfilename(
            title="Select OpenSees executable",
            filetypes=[("Executable", "*.exe"), ("All", "*.*")],
        )
        if not path:
            return
        self.ctx.exe_path = path
        self.lbl_exe.configure(text=f"OpenSees: {os.path.basename(path)}")
        self._log(f"OpenSees set: {os.path.basename(path)}")

    # ================= Run =================
    def _run_single(self):
        if not hasattr(self, "config"):
            messagebox.showwarning("No config", "Load a config first.")
            return

        # Update config with quick fields and enforce calibration flags
        self._push_quick_fields_to_config()

        # Snapshot params to run
        params = json.loads(json.dumps(self.config))  # deep copy

        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        run_dir_name = f"calib_{stamp}"
        results_root = os.path.join(os.path.dirname(__file__), self.ctx.results_root)
        os.makedirs(results_root, exist_ok=True)

        self._log(f"Running: {run_dir_name}")

        def task():
            try:
                out = run_opensees_case(
                    params,
                    exe_path=self.ctx.exe_path,
                    results_root=results_root,
                )
                maxP = out.get("max_load_kN", None)
                self.root.after(0, lambda: self._log(f"DONE. max_load_kN={maxP if maxP is not None else 'n/a'}"))
                self.root.after(0, lambda: messagebox.showinfo("Done", f"Finished: {run_dir_name}"))
            except Exception as e:
                self.root.after(0, lambda: self._log(f"ERROR: {e}"))
                self.root.after(0, lambda: messagebox.showerror("Run Error", str(e)))

        threading.Thread(target=task, daemon=True).start()

    # ================= Logging =================
    def _log(self, msg: str):
        t = datetime.now().strftime("%H:%M:%S")
        self.log_box.insert("", "end", values=(t, msg))
        # auto-scroll
        children = self.log_box.get_children()
        if children:
            self.log_box.see(children[-1])


if __name__ == "__main__":
    app = Joint3DApp()
    app.run()
