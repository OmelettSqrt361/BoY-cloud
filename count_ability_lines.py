#!/usr/bin/env python3
"""Tkinter GUI for counting wrapped Card Maker ability-text lines.

Defaults:
    Font family: League Gothic (detected from Windows installed fonts)
    Font size:   56 px
    Text width:  510 px

Paste one ability per line in the left pane. The corresponding wrapped-line
counts appear in the right pane, one number per input line. Empty input lines
are retained and produce 0. Requires Pillow: py -m pip install Pillow
"""

from __future__ import annotations

import argparse
import os
import platform
import queue
import sys
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

try:
    from PIL import Image, ImageDraw, ImageFont, ImageTk
except ImportError as exc:
    Image = ImageDraw = ImageFont = ImageTk = None  # type: ignore[assignment]
    PIL_IMPORT_ERROR = exc
else:
    PIL_IMPORT_ERROR = None

try:
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk
except ImportError as exc:
    tk = None  # type: ignore[assignment]
    filedialog = messagebox = ttk = None  # type: ignore[assignment]
    TK_IMPORT_ERROR = exc
else:
    TK_IMPORT_ERROR = None

FONT_EXTENSIONS = {".ttf", ".otf", ".ttc", ".otc"}
DEFAULT_SIZE = 56
DEFAULT_WIDTH = 510


@dataclass(frozen=True)
class FontMatch:
    path: Path
    index: int
    family: str
    style: str
    source: str


def windows_font_directories() -> list[Path]:
    """Return common Windows system and per-user font folders."""
    directories: list[Path] = []
    if os.name != "nt":
        return directories

    windir = os.environ.get("WINDIR", r"C:\Windows")
    local_app_data = os.environ.get("LOCALAPPDATA")
    app_data = os.environ.get("APPDATA")
    directories.append(Path(windir) / "Fonts")
    if local_app_data:
        directories.append(Path(local_app_data) / "Microsoft" / "Windows" / "Fonts")
    if app_data:
        directories.append(Path(app_data) / "Microsoft" / "Windows" / "Fonts")

    unique: list[Path] = []
    seen: set[str] = set()
    for directory in directories:
        resolved = directory.expanduser()
        try:
            resolved = resolved.resolve()
        except OSError:
            pass
        key = os.path.normcase(str(resolved))
        if key not in seen:
            seen.add(key)
            unique.append(resolved)
    return unique


def registry_font_files() -> tuple[list[tuple[Path, str]], list[str]]:
    """Return font paths registered in Windows, plus diagnostic notes."""
    notes: list[str] = []
    found: list[tuple[Path, str]] = []
    if os.name != "nt":
        notes.append("Windows font registry lookup skipped (not running on Windows).")
        return found, notes

    try:
        import winreg  # type: ignore[import-not-found]
    except ImportError as exc:
        notes.append(f"Could not import winreg: {exc}")
        return found, notes

    locations = [
        (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts", "HKCU"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts", "HKLM"),
    ]
    views = [0]
    for view_name in ("KEY_WOW64_64KEY", "KEY_WOW64_32KEY"):
        view = getattr(winreg, view_name, 0)
        if view and view not in views:
            views.append(view)

    font_dirs = windows_font_directories()
    windir = os.environ.get("WINDIR", r"C:\Windows")
    for hive, subkey, hive_name in locations:
        for view in views:
            try:
                key = winreg.OpenKey(hive, subkey, 0, winreg.KEY_READ | view)
            except OSError:
                continue
            try:
                index = 0
                while True:
                    try:
                        display_name, registered_path, _ = winreg.EnumValue(key, index)
                    except OSError:
                        break
                    index += 1
                    raw_path = os.path.expandvars(str(registered_path).strip().strip('"'))
                    raw_path = raw_path.replace("%SystemRoot%", windir)
                    candidate_path = Path(raw_path)
                    candidates = [candidate_path] if candidate_path.is_absolute() else [d / candidate_path for d in font_dirs]
                    for candidate in candidates:
                        try:
                            if candidate.is_file() and candidate.suffix.casefold() in FONT_EXTENSIONS:
                                found.append((candidate.resolve(), f"Windows font registry ({hive_name}: {display_name})"))
                        except OSError:
                            continue
            finally:
                winreg.CloseKey(key)
    notes.append(f"Font paths obtained from Windows registry: {len(found)}")
    return found, notes


def iter_font_files(directories: list[Path]) -> tuple[list[tuple[Path, str]], list[str]]:
    files: list[tuple[Path, str]] = []
    notes: list[str] = []
    for directory in directories:
        if not directory.exists():
            notes.append(f"Font folder not found: {directory}")
            continue
        try:
            for path in directory.rglob("*"):
                try:
                    if path.is_file() and path.suffix.casefold() in FONT_EXTENSIONS:
                        files.append((path.resolve(), f"folder scan: {directory}"))
                except OSError:
                    continue
        except OSError as exc:
            notes.append(f"Could not scan {directory}: {exc}")
    notes.append(f"Font files found by folder scan: {len(files)}")
    return files, notes


def inspect_font(path: Path, source: str) -> list[FontMatch]:
    if ImageFont is None:
        return []
    matches: list[FontMatch] = []
    max_faces = 16 if path.suffix.casefold() in {".ttc", ".otc"} else 1
    for face_index in range(max_faces):
        try:
            font = ImageFont.truetype(str(path), 16, index=face_index)
            family, style = font.getname()
        except (OSError, ValueError, AttributeError, IndexError):
            if face_index == 0:
                return []
            break
        normalized = " ".join(family.casefold().replace("-", " ").split())
        if "league gothic" in normalized:
            matches.append(FontMatch(path, face_index, family, style, source))
    return matches


def discover_league_gothic() -> tuple[Optional[FontMatch], list[str], list[FontMatch]]:
    """Find League Gothic by embedded family name in installed Windows fonts."""
    directories = windows_font_directories()
    registry_files, registry_notes = registry_font_files()
    folder_files, folder_notes = iter_font_files(directories)
    notes = [f"Operating system: {platform.platform()}"]
    notes.extend(f"Checked font folder: {folder}" for folder in directories)
    notes.extend(registry_notes)
    notes.extend(folder_notes)

    combined = registry_files + folder_files
    unique: dict[str, tuple[Path, str]] = {}
    for path, source in combined:
        unique.setdefault(os.path.normcase(str(path)), (path, source))

    matches: list[FontMatch] = []
    for path, source in unique.values():
        matches.extend(inspect_font(path, source))
    notes.append(f"Font files inspected for League Gothic: {len(unique)}")
    notes.append(f"League Gothic font faces found: {len(matches)}")

    if not matches:
        return None, notes, []

    def rank(match: FontMatch) -> tuple[int, int, str]:
        style = match.style.casefold()
        penalty = sum(word in style for word in ("bold", "italic", "oblique", "black", "light"))
        regular_bonus = 0 if "regular" in style or "normal" in style else 1
        return penalty, regular_bonus, str(match.path).casefold()

    matches.sort(key=rank)
    return matches[0], notes, matches


def split_long_word(word: str, font, max_width: float) -> list[str]:
    """Break a single unspaced word if it is wider than the text box."""
    chunks: list[str] = []
    chunk = ""
    for char in word:
        candidate = chunk + char
        if chunk and font.getlength(candidate) > max_width:
            chunks.append(chunk)
            chunk = char
        else:
            chunk = candidate
    if chunk:
        chunks.append(chunk)
    return chunks


def wrap_text_lines(text: str, font, max_width: float) -> list[str]:
    """Return the greedy word-wrapped lines measured with the selected font.

    An entirely empty or whitespace-only ability has zero lines.
    """
    if max_width <= 0:
        raise ValueError("Text width must be greater than zero.")
    if not text.strip():
        return []

    lines: list[str] = []
    normalized_text = text.replace("\r\n", "\n").replace("\r", "\n")
    for paragraph in normalized_text.split("\n"):
        words = paragraph.split()
        if not words:
            lines.append("")
            continue

        current_line = ""
        for word in words:
            candidate = word if not current_line else current_line + " " + word
            if font.getlength(candidate) <= max_width:
                current_line = candidate
                continue

            if current_line:
                lines.append(current_line)
                current_line = ""

            if font.getlength(word) > max_width:
                pieces = split_long_word(word, font, max_width)
                lines.extend(pieces[:-1])
                current_line = pieces[-1]
            else:
                current_line = word

        if current_line:
            lines.append(current_line)

    return lines


def count_wrapped_lines(text: str, font, max_width: float) -> int:
    """Count lines using the exact same wrapping routine as the visual preview."""
    return len(wrap_text_lines(text, font, max_width))


def render_wrapped_preview(text: str, font, max_width: int) -> "Image.Image":
    """Render the simulated wraps into a bitmap at the configured pixel width."""
    lines = wrap_text_lines(text, font, max_width)
    padding_x = 8
    padding_y = 7
    ascent, descent = font.getmetrics()
    line_height = max(ascent + descent, 1)
    image_height = max(38, padding_y * 2 + len(lines) * line_height)
    image_width = max_width + padding_x * 2

    # The measured text area is exactly max_width; the extra 16 px are visual
    # margins, so long lines are not clipped by the preview border.
    preview = Image.new("RGB", (image_width, image_height), "white")
    draw = ImageDraw.Draw(preview)
    draw.rectangle((0, 0, image_width - 1, image_height - 1), outline="#c8c8c8")

    y = padding_y
    for line in lines:
        # A blank line is retained as vertical space, just as a hard line break is.
        if line:
            draw.text((padding_x, y), line, font=font, fill="#202020", anchor="lt")
        y += line_height

    return preview


class AbilityLineCounter:
    def __init__(self, root: "tk.Tk", size: int = DEFAULT_SIZE, width: float = DEFAULT_WIDTH,
                 initial_font: Optional[Path] = None):
        self.root = root
        self.size = size
        self.width = width
        self.selected_font: Optional[FontMatch] = None
        self.detect_queue: queue.Queue = queue.Queue()
        self.detecting = False
        self.preview_images = []  # Keep Tk image objects alive while displayed.

        root.title("Ability Line Counter")
        root.geometry("1420x780")
        root.minsize(980, 600)

        self._build_ui()
        if initial_font:
            self.load_manual_font(initial_font)
        else:
            self.detect_font_async()

    def _build_ui(self) -> None:
        outer = ttk.Frame(self.root, padding=12)
        outer.pack(fill="both", expand=True)
        outer.columnconfigure(0, weight=3, minsize=260)
        outer.columnconfigure(1, weight=0, minsize=92)
        outer.columnconfigure(2, weight=5, minsize=520)
        outer.rowconfigure(1, weight=1)

        heading = ttk.Frame(outer)
        heading.grid(row=0, column=0, columnspan=3, sticky="ew", pady=(0, 10))
        ttk.Label(heading, text="Ability Line Counter", font=("Segoe UI", 17, "bold")).pack(anchor="w")
        ttk.Label(
            heading,
            text=f"One ability per input line  •  League Gothic  •  {self.size}px  •  {self.width:g}px wrapping width",
        ).pack(anchor="w", pady=(2, 0))
        ttk.Label(
            heading,
            text="Preview shows this script's simulated word breaks; it does not reproduce Card Maker's own renderer or hidden padding.",
            foreground="#666666",
        ).pack(anchor="w", pady=(3, 0))

        left = ttk.Frame(outer)
        middle = ttk.Frame(outer)
        right = ttk.Frame(outer)
        left.grid(row=1, column=0, sticky="nsew", padx=(0, 8))
        middle.grid(row=1, column=1, sticky="nsew", padx=4)
        right.grid(row=1, column=2, sticky="nsew", padx=(8, 0))
        for frame in (left, middle, right):
            frame.rowconfigure(1, weight=1)
        left.columnconfigure(0, weight=1)
        middle.columnconfigure(0, weight=1)
        right.columnconfigure(0, weight=1)

        ttk.Label(left, text="Abilities", font=("Segoe UI", 11, "bold")).grid(
            row=0, column=0, sticky="w", pady=(0, 5)
        )
        ttk.Label(middle, text="Lines", font=("Segoe UI", 11, "bold")).grid(
            row=0, column=0, sticky="w", pady=(0, 5)
        )
        ttk.Label(right, text="Simulated wrapping", font=("Segoe UI", 11, "bold")).grid(
            row=0, column=0, sticky="w", pady=(0, 5)
        )

        input_frame = ttk.Frame(left)
        input_frame.grid(row=1, column=0, sticky="nsew")
        input_frame.rowconfigure(0, weight=1)
        input_frame.columnconfigure(0, weight=1)
        self.input_text = tk.Text(input_frame, wrap="word", undo=True, font=("Segoe UI", 10), padx=8, pady=8)
        input_scroll = ttk.Scrollbar(input_frame, orient="vertical", command=self.input_text.yview)
        self.input_text.configure(yscrollcommand=input_scroll.set)
        self.input_text.grid(row=0, column=0, sticky="nsew")
        input_scroll.grid(row=0, column=1, sticky="ns")

        counts_frame = ttk.Frame(middle)
        counts_frame.grid(row=1, column=0, sticky="nsew")
        counts_frame.rowconfigure(0, weight=1)
        counts_frame.columnconfigure(0, weight=1)
        self.output_text = tk.Text(
            counts_frame, wrap="none", width=5, font=("Consolas", 11), padx=5, pady=8, state="disabled"
        )
        counts_scroll = ttk.Scrollbar(counts_frame, orient="vertical", command=self.output_text.yview)
        self.output_text.configure(yscrollcommand=counts_scroll.set)
        self.output_text.grid(row=0, column=0, sticky="nsew")
        counts_scroll.grid(row=0, column=1, sticky="ns")

        preview_frame = ttk.Frame(right)
        preview_frame.grid(row=1, column=0, sticky="nsew")
        preview_frame.rowconfigure(0, weight=1)
        preview_frame.columnconfigure(0, weight=1)
        self.preview_canvas = tk.Canvas(preview_frame, background="#eeeeee", highlightthickness=0)
        preview_scroll = ttk.Scrollbar(preview_frame, orient="vertical", command=self.preview_canvas.yview)
        self.preview_canvas.configure(yscrollcommand=preview_scroll.set)
        self.preview_canvas.grid(row=0, column=0, sticky="nsew")
        preview_scroll.grid(row=0, column=1, sticky="ns")
        self.preview_inner = ttk.Frame(self.preview_canvas, padding=(8, 8))
        self.preview_window = self.preview_canvas.create_window((0, 0), window=self.preview_inner, anchor="nw")
        self.preview_inner.bind("<Configure>", self._on_preview_inner_configure)
        self.preview_canvas.bind("<Configure>", self._on_preview_canvas_configure)
        self._show_preview_message("Paste abilities and click Calculate to see where the script wraps each one.")

        controls = ttk.Frame(outer)
        controls.grid(row=2, column=0, columnspan=3, sticky="ew", pady=(12, 0))
        self.calculate_button = ttk.Button(controls, text="Calculate and preview", command=self.calculate, state="disabled")
        self.calculate_button.pack(side="left")
        self.copy_button = ttk.Button(controls, text="Copy numbers", command=self.copy_numbers, state="disabled")
        self.copy_button.pack(side="left", padx=(7, 0))
        ttk.Button(controls, text="Clear", command=self.clear).pack(side="left", padx=(7, 0))
        ttk.Button(controls, text="Find font…", command=self.browse_font).pack(side="right")
        ttk.Button(controls, text="Detect installed font", command=self.detect_font_async).pack(side="right", padx=(0, 7))

        self.status_var = tk.StringVar(value="Searching Windows fonts for League Gothic…")
        ttk.Label(outer, textvariable=self.status_var, relief="sunken", anchor="w", padding=(7, 5)).grid(
            row=3, column=0, columnspan=3, sticky="ew", pady=(10, 0)
        )
        self.summary_var = tk.StringVar(value="Paste one ability per line. The preview shows the simulated line breaks.")
        ttk.Label(outer, textvariable=self.summary_var).grid(
            row=4, column=0, columnspan=3, sticky="w", pady=(6, 0)
        )

        self.root.bind("<Control-Return>", lambda _event: self.calculate())
        self.root.bind("<Control-l>", lambda _event: self.input_text.focus_set())

    def _on_preview_inner_configure(self, _event=None) -> None:
        self.preview_canvas.configure(scrollregion=self.preview_canvas.bbox("all"))

    def _on_preview_canvas_configure(self, event) -> None:
        # Keep the preview centered if the pane is wider than its 510 px drawing.
        self.preview_canvas.itemconfigure(self.preview_window, width=max(event.width, 526))

    def _clear_preview(self) -> None:
        for child in self.preview_inner.winfo_children():
            child.destroy()
        self.preview_images.clear()

    def _show_preview_message(self, message: str) -> None:
        self._clear_preview()
        ttk.Label(self.preview_inner, text=message, wraplength=480, justify="left").pack(anchor="w", padx=5, pady=5)

    def _render_preview_cards(self, abilities: list[str], font, line_lists: list[list[str]]) -> None:
        self._clear_preview()
        if Image is None or ImageDraw is None or ImageTk is None:
            self._show_preview_message("Pillow's image preview components are unavailable. Install Pillow again: py -m pip install --upgrade Pillow")
            return

        draw_width = max(1, int(round(self.width)))
        for index, (ability, lines) in enumerate(zip(abilities, line_lists), start=1):
            card = ttk.Frame(self.preview_inner, padding=(4, 5))
            card.pack(anchor="w", fill="x", pady=(0, 8))
            ttk.Label(card, text=f"Ability {index}  —  {len(lines)} simulated line{'s' if len(lines) != 1 else ''}",
                      font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(0, 4))

            image = render_wrapped_preview(ability, font, draw_width)
            photo = ImageTk.PhotoImage(image, master=self.root)
            self.preview_images.append(photo)
            image_label = ttk.Label(card, image=photo)
            image_label.pack(anchor="w")

            # Display the exact strings used by the wrapping algorithm as selectable text too.
            if lines:
                line_text = "\n".join(
                    f"{line_no:>2}. {line if line else '[blank wrapped line]'}"
                    for line_no, line in enumerate(lines, start=1)
                )
            else:
                line_text = "[empty ability — 0 lines]"
            ttk.Label(card, text=line_text, font=("Consolas", 8), foreground="#555555", justify="left").pack(
                anchor="w", pady=(3, 0)
            )

        self.preview_inner.update_idletasks()
        self.preview_canvas.configure(scrollregion=self.preview_canvas.bbox("all"))
        self.preview_canvas.yview_moveto(0)

    def detect_font_async(self) -> None:
        if self.detecting:
            return
        self.detecting = True
        self.status_var.set("Searching Windows installed fonts for League Gothic…")
        self.calculate_button.configure(state="disabled")

        def worker() -> None:
            try:
                result = discover_league_gothic()
                self.detect_queue.put(("ok", result))
            except Exception as exc:
                self.detect_queue.put(("error", exc))

        threading.Thread(target=worker, daemon=True).start()
        self.root.after(100, self._poll_font_detection)

    def _poll_font_detection(self) -> None:
        try:
            kind, payload = self.detect_queue.get_nowait()
        except queue.Empty:
            self.root.after(100, self._poll_font_detection)
            return
        self.detecting = False
        if kind == "error":
            self.status_var.set(f"Font detection failed: {type(payload).__name__}: {payload}")
            messagebox.showerror(
                "Font detection error",
                f"Could not search for League Gothic.\n\n{type(payload).__name__}: {payload}\n\nYou can use ‘Find font…’ to select its .ttf or .otf file."
            )
            return

        selected, notes, matches = payload
        if selected:
            self.selected_font = selected
            self.calculate_button.configure(state="normal")
            self.status_var.set(f"Font ready: {selected.family} ({selected.style}) — {selected.path}")
        else:
            self.selected_font = None
            self.status_var.set("League Gothic was not found automatically. Use ‘Find font…’ to select the font file.")
            details = "\n".join(notes[-8:])
            messagebox.showwarning(
                "League Gothic not found",
                "Windows font search did not find League Gothic.\n\nUse ‘Find font…’ to select the font file manually.\n\nSearch details:\n" + details
            )

    def load_manual_font(self, path: Path) -> None:
        if ImageFont is None:
            messagebox.showerror("Pillow missing", f"Pillow is not installed.\n\nInstall it with:\n{sys.executable} -m pip install Pillow")
            return
        try:
            font = ImageFont.truetype(str(path), self.size)
            family, style = font.getname()
            self.selected_font = FontMatch(path.resolve(), 0, family, style, "manually selected")
            self.calculate_button.configure(state="normal")
            self.status_var.set(f"Font ready: {family} ({style}) — {path}")
            self._show_preview_message("Font loaded. Click Calculate and preview to see the simulated wrapping.")
        except Exception as exc:
            messagebox.showerror("Could not load font", f"The selected font file could not be loaded.\n\nFile: {path}\nError: {type(exc).__name__}: {exc}")

    def browse_font(self) -> None:
        path = filedialog.askopenfilename(
            title="Select League Gothic font file",
            filetypes=[("Font files", "*.ttf *.otf *.ttc *.otc"), ("All files", "*.*")],
        )
        if path:
            self.load_manual_font(Path(path))

    def _get_abilities(self) -> list[str]:
        """Return one entry per input line, preserving blank lines as empty strings."""
        raw = self.input_text.get("1.0", "end-1c")
        if raw == "":
            return []
        normalized = raw.replace("\r\n", "\n").replace("\r", "\n")
        return [line.strip() for line in normalized.split("\n")]

    def calculate(self) -> None:
        if ImageFont is None or Image is None or ImageDraw is None or ImageTk is None:
            messagebox.showerror("Pillow missing or incomplete", "Pillow is required for measurement and preview.\n\nInstall/update it with:\n\npy -m pip install --upgrade Pillow")
            return
        if not self.selected_font:
            messagebox.showerror("Font not ready", "League Gothic has not been loaded. Use ‘Find font…’ to select its font file, or try ‘Detect installed font’ again.")
            return
        abilities = self._get_abilities()
        if not abilities:
            messagebox.showwarning("No abilities", "Paste at least one ability in the left-hand box. Put each ability on its own line.")
            return

        try:
            font = ImageFont.truetype(str(self.selected_font.path), self.size, index=self.selected_font.index)
            # Blank input rows are empty abilities and deliberately count as 0.
            line_lists = [wrap_text_lines(text, font, self.width) if text else [] for text in abilities]
            counts = [len(lines) for lines in line_lists]
            self._render_preview_cards(abilities, font, line_lists)
        except Exception as exc:
            messagebox.showerror(
                "Calculation or preview failed",
                f"Could not calculate or render the simulated lines.\n\nFont: {self.selected_font.path}\nError: {type(exc).__name__}: {exc}"
            )
            self.status_var.set(f"Calculation/preview error: {type(exc).__name__}: {exc}")
            return

        numbers = "\n".join(str(number) for number in counts)
        self.output_text.configure(state="normal")
        self.output_text.delete("1.0", "end")
        self.output_text.insert("1.0", numbers)
        self.output_text.configure(state="disabled")
        self.copy_button.configure(state="normal")
        total_lines = sum(counts)
        self.summary_var.set(
            f"{len(abilities)} input lines  •  {total_lines} simulated lines total  •  Blank input lines produce 0"
        )
        self.status_var.set(
            f"Simulated with {self.selected_font.family}, {self.size}px, {self.width:g}px. "
            "Preview and counts use the same wrapping calculation."
        )

    def copy_numbers(self) -> None:
        numbers = self.output_text.get("1.0", "end-1c").strip()
        if not numbers:
            messagebox.showinfo("Nothing to copy", "Calculate the line counts first.")
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(numbers)
        self.root.update()
        self.status_var.set("Copied line counts to clipboard.")

    def clear(self) -> None:
        self.input_text.delete("1.0", "end")
        self.output_text.configure(state="normal")
        self.output_text.delete("1.0", "end")
        self.output_text.configure(state="disabled")
        self.copy_button.configure(state="disabled")
        self._show_preview_message("Paste abilities and click Calculate to see where the script wraps each one.")
        self.summary_var.set("Paste one ability per line. The preview shows the simulated line breaks.")
        self.input_text.focus_set()


def print_diagnostics() -> int:
    if ImageFont is None:
        print("ERROR: Pillow is not installed.")
        print(f"Python: {sys.executable}")
        print("Install with: py -m pip install Pillow")
        return 2
    selected, notes, matches = discover_league_gothic()
    print("\n=== League Gothic font diagnostics ===")
    for note in notes:
        print("- " + note)
    if matches:
        print("\nMatching font faces:")
        for match in matches:
            print(f"- {match.family} / {match.style}: {match.path} (face {match.index})")
    print("======================================")
    if selected:
        print(f"Selected font: {selected.path}")
        return 0
    print("RESULT: League Gothic was not found. Use the GUI's ‘Find font…’ button or pass --font.")
    return 2


def main() -> int:
    parser = argparse.ArgumentParser(description="Tkinter interface for counting League Gothic ability lines.")
    parser.add_argument("--font", help="Optional explicit font file path (otherwise searches Windows installed fonts).")
    parser.add_argument("--size", type=int, default=DEFAULT_SIZE, help=f"Font size in pixels (default {DEFAULT_SIZE}).")
    parser.add_argument("--width", type=float, default=DEFAULT_WIDTH, help=f"Text width in pixels (default {DEFAULT_WIDTH}).")
    parser.add_argument("--diagnose", action="store_true", help="Print font detection diagnostics and exit.")
    args = parser.parse_args()

    if args.diagnose:
        return print_diagnostics()
    if args.size <= 0 or args.width <= 0:
        print("ERROR: --size and --width must both be greater than zero.", file=sys.stderr)
        return 2
    if ImageFont is None:
        print("ERROR: Pillow is not installed.")
        print(f"Python used: {sys.executable}")
        print("Install it with: py -m pip install Pillow")
        if PIL_IMPORT_ERROR:
            print(f"Import detail: {PIL_IMPORT_ERROR}")
        input("\nPress Enter to close…")
        return 2
    if tk is None:
        print("ERROR: Tkinter is not available in this Python installation.")
        print(f"Python used: {sys.executable}")
        if TK_IMPORT_ERROR:
            print(f"Import detail: {TK_IMPORT_ERROR}")
        input("\nPress Enter to close…")
        return 2

    root = tk.Tk()
    try:
        initial_font = Path(os.path.expandvars(args.font)).expanduser() if args.font else None
        if initial_font and not initial_font.is_file():
            messagebox.showerror("Font file not found", f"The font file does not exist:\n{initial_font}")
            initial_font = None
        AbilityLineCounter(root, size=args.size, width=args.width, initial_font=initial_font)
        root.mainloop()
        return 0
    except Exception as exc:
        try:
            messagebox.showerror("Application error", f"The application encountered an unexpected error.\n\n{type(exc).__name__}: {exc}")
        except Exception:
            print(f"APPLICATION ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        raise SystemExit(130)
    except Exception as exc:
        print(f"FATAL ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        print(f"Python: {sys.executable}", file=sys.stderr)
        try:
            input("\nPress Enter to close…")
        except EOFError:
            pass
        raise SystemExit(1)
