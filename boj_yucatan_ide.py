#!/usr/bin/env python3
"""Boj o Yucatán ability-notation editor.

A small, dependency-free Tkinter editor with syntax highlighting, completion,
line numbers, bracket matching, templates, and lightweight diagnostics.

Run: python boj_yucatan_ide.py
"""
from __future__ import annotations

import re
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

APP_TITLE = "Boj o Yucatán — Ability Editor"

# Vocabulary is based on the formal-notation documentation. Values inside
# quoted TAG/NAME strings are intentionally free-form and are not highlighted.
KEYWORDS = {
    "ON", "AURA", "WHILE", "PLAY_IF", "IF", "THEN", "ELSE", "AND", "OR",
    "NOT", "FOR", "EACH", "IN", "WHERE", "LET", "AS", "MAY", "CHOOSE",
    "CHOOSE_ONE", "CHOOSE_ONE_MAX", "CHOOSE_SUBSET", "CHOOSE_ANY_SUBSET",
    "CHOOSE_UP_TO", "EXISTS", "COUNT", "SUM", "TYPE", "TAG", "NAME",
    "UNTIL", "DURING", "REPEAT", "TIMES", "WHEN", "BY", "FROM", "TO",
    "EXCEPT", "BETWEEN", "CONSUME", "STATE", "AT", "SCOPE", "DURATION",
}

EVENTS = {
    "PLAY", "ACTIVATE", "ACTIVATE_ABILITY", "OWNER_TURN_START", "OWNER_TURN_END",
    "OPPONENT_TURN_END", "DEATH", "KILL", "BUILDING_COMPLETED", "MOVE",
    "ATTACKED", "ANY_PLAYER_LIFE_LOST", "DRAW", "SACRIFICE", "SACRIFICE_OR_BURN",
    "ATTACK_BUILDING", "OWNER_PAY_ENERGY", "OWNER_DRAW_STEP",
    "OWNER_CARD_MOVED_TO_ZONE", "OPPONENT_UNIT_MOVES_INTO", "COLLINEAR_PATTERN",
    "ON_NEXT_OPPONENT_TURN", "AT_NEXT_OWNER_TURN_START",
}

SELECTORS_AND_PROPERTIES = {
    "SELF", "OWNER", "OPPONENT", "ALL", "OWNER.UNITS", "OPPONENT.UNITS",
    "ALL.UNITS", "OWNER.BUILDINGS", "OPPONENT.BUILDINGS", "ALL.CARDS",
    "ALL.FIELD.CARDS", "OWNER.FIELD.CARDS", "OWNER.FIELD.UNITS", "OWNER.CARDS",
    "OWNER.HAND", "OWNER.DRAW_PILE", "OWNER.DISCARD_PILE", "OWNER.GRAVEYARD",
    "OWNER.FIELD", "OPPONENT.FIELD", "OWNER.FIELD.EMPTY_SQUARES",
    "OWNER.ACTIVE_UNITS", "OWNER.CITY", "OWNER.ENERGY", "OPPONENT.ENERGY",
    "OWNER.LIFE", "OPPONENT.LIFE", "OWNER.ENERGY_RESERVE",
    "OWNER.BUILDING_ENERGY", "OWNER.MOVE_ACTIONS_PER_TURN", "OWNER.WIN",
    "OWNER.RESTRICTED_ENERGY", "ACTIVE", "INACTIVE", "ENERGY_VALUE",
    "CURRENT_ENERGY", "CURRENT_REMAINING_LIFE", "ATK", "DEF", "STATS", "POS",
    "SIDE", "TYPE", "UNIT", "BUILDING", "EVENT", "BUILDINGS", "UNITS",
    "CARDS", "HAND", "DRAW_PILE", "DISCARD_PILE", "GRAVEYARD", "FIELD",
    "ENERGY", "LIFE", "BASIC_CATEGORIES", "INDEX", "PLAY_COST",
    "SELF.ACTIVE", "SELF.ON_FIELD", "SELF.ATK", "SELF.DEF", "SELF.POS",
    "SELF.ENERGY_VALUE", "SELF.STATS", "SELF.PERMANENT_STATS",
    "SELF.MOVE_LIMIT_PER_OWNER_TURN", "THAT_CARD.MOVE_LIMIT_PER_OWNER_TURN",
}

FUNCTIONS_AND_EFFECTS = {
    "STATS", "PERMANENT_STATS", "SET_STATS", "OWNER.LIFE", "OPPONENT.LIFE",
    "OWNER.ENERGY", "OPPONENT.ENERGY", "OWNER.BUILDING_ENERGY",
    "OWNER.RESTRICTED_ENERGY", "OWNER.ENERGY_RESERVE", "PAY_ENERGY",
    "PLAY_COST", "KILL", "KILL_SET", "KILL_ALL", "DESTROY", "SACRIFICE",
    "SACRIFICE_SET", "SACRIFICE_UP_TO", "SACRIFICE_ALL", "REMOVE_FROM_GAME",
    "DRAW", "SEARCH_AND_SHUFFLE", "PLAY", "MOVE", "WIN", "INDESTRUCTIBLE",
    "CANNOT_ATTACK", "AURA", "MOVE_RULE", "MOVE_ACTIONS_PER_TURN",
    "MOVE_LIMIT_PER_OWNER_TURN", "ATTACK_RULE", "REPLACE_DRAW", "SET_POSITION",
    "REMOVE_ABILITY", "DISABLE_ABILITIES", "SCHEDULE", "STAT_BONUSES",
    "CULTURE_WIN", "CULTURE_WIN.MIN_REQUIRED_BUILDING_ENERGY", "TAG",
    "ADJACENT_ORTHOGONAL", "ADJACENT_EMPTY_SQUARES", "EUCLIDEAN_DISTANCE",
    "ROWS_BETWEEN", "PREVENT_DEATH", "GRANT_ATTACK_SEQUENCE", "ALLOW_ATTACK_TARGETS",
    "RESERVE_ENERGY", "PLAY_CARD_FROM_HAND", "CHOOSE_LEGAL_SQUARE",
    "SET_CATEGORIES", "SWAP_POSITIONS", "TRANSFER_ALL_BONUSES", "RETURN_TO_HAND",
    "REVEAL_HAND", "INCREMENT_ALL_NUMERIC_VALUES", "SIGN_INVERT_ALL_NEGATIVE_NUMBERS",
    "GLOBAL_MOVE_RULE", "ATTACH_TO", "MAY_PASS_THROUGH", "MAY_PASS_OVER",
    "MAY_JUMP_OVER", "LAND_BEYOND_GROUP", "LANDING_ON_BUILDING_DOES_NOT_CONSUME_MOVE",
    "MOVE_ALL", "COMPLETE_OR_BUILD_BUILDING", "CANNOT_BE_ATTACKED_BY",
    "CANNOT_DAMAGE_PLAYER", "REDIRECT_ATTACK_TO", "SET_NEXT_OWNER_TURN_ENERGY_MULTIPLIER",
    "REMOVE_FROM_GAME", "SHUFFLE", "DISCARD", "RESOLVE", "RESOLVE_NOW",
    "SKIP_OWNER_TURN", "OWNER.TURN_START", "OWNER.TURN_END", "MOVE_POSITION",
}

# Additional formal terms found in the complete specification.
EXTRA_COMPLETIONS = {
    "ABILITY_SOURCE", "ABILITY_TARGETING", "ACCESSIBLE_CARD", "ACTIVE_UNITS",
    "ADJACENT", "AFFECTORS_OF", "AFTER_NEXT_OWNER_TURN_START", "ALIAS_NAME",
    "ALLOWED_AREA", "ALLOWED_DIRECTIONS", "ALL_ABILITY_NUMBERS", "ALL_PLAYERS",
    "ALL_STATS", "ALL_UNITS_THAT_PARTICIPATED_IN_KILLING", "ANY_BOARD_SQUARE",
    "ANY_OPPONENT_CARD", "ANY_OWN_DECK", "ANY_PLAYER", "ANY_PLAYER_TURN",
    "ATTACKS_THIS_TURN", "AUTOTAP", "AUTOTAPPED", "AVAILABLE_AT", "BACKWARD",
    "BASIC_CATEGORIES", "CAUSED_BY_UNIT_ATTACK", "CEIL", "CENTER", "COST",
    "CULTURE_VALUE", "DESTINATION", "DIAGONAL", "DIRECTIONS", "DISABLE",
    "EMPTY_SQUARES", "ENERGY_DISTRIBUTION", "EXISTS", "FIELD.CARDS", "FLOOR",
    "FORBIDDEN_DIRECTIONS", "FORWARD", "GRAVEYARD", "IN_FORWARD_LINE", "INSTANT",
    "INVINCIBLE", "JUMPED_UNITS_MUST_BE_CONTIGUOUS", "MAX_ENERGY_VALUE",
    "MAX_SPACES_PER_OWNER_TURN", "MAY_AT_ANY_TIME", "MAY_CHANGE_PROTECTED_UNIT",
    "MAY_CREATE_OR_USE_PERSISTENT_SET", "MAY_END_ON_UNIT_OCCUPIED_SQUARE",
    "NEXT_OPPONENT_TURN", "NEXT_OWNER_TURN", "OPPONENT_HALF", "OPPONENT_TURN",
    "OPPONENT_DID_NOT_ATTACK", "OWNER_DID_NOT_ATTACK_DURING_THIS_TURN",
    "OWNER_MAY_DISMISS", "OWNER_TURN_MAY", "OWNER_TURN_MAY_ONCE_PER_TURN",
    "PLAY_POSITION", "PLAY_TIMING", "POSITION", "POSITION_IN", "PROTECTED_UNIT",
    "REMAIN_ATTACHED", "REMAINING_SACRIFICED_P", "SACRIFICED_P", "SCOPE",
    "SKIPPED", "TARGET_RANGE", "THE_ONLY_CARD", "THIS_ATTACK", "THIS_TURN",
    "UNSPECIFIED", "UNIT_CROSSES_FIELD_BOUNDARY", "WHEN", "WHILE",
}

SNIPPETS = {
    "ON OWNER_TURN_START IF SELF.ACTIVE => ":
        "Start-of-turn effect (requires active source)",
    "ON PLAY(SELF) => ": "When this card is played",
    "ON ACTIVATE(SELF) => ": "When this card becomes activated",
    "ON DEATH(SELF) => ": "When this card dies",
    "AURA WHILE SELF.ACTIVE => ": "Continuous effect while active",
    "PLAY_IF ": "Card-play condition",
    "FOR EACH c IN ALL.FIELD.CARDS WHERE :\n    ": "Loop over matching cards",
    "CHOOSE 1 c IN OWNER.UNITS WHERE ;\n": "Choose one friendly unit",
    "IF  THEN \nELSE ": "Conditional effect",
}

ALL_COMPLETIONS = sorted(
    KEYWORDS | EVENTS | SELECTORS_AND_PROPERTIES | FUNCTIONS_AND_EFFECTS | EXTRA_COMPLETIONS,
    key=lambda value: (value.lower(), value),
)


class AbilityEditor:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title(APP_TITLE)
        self.root.geometry("1120x760")
        self.root.minsize(760, 480)
        self.path: Path | None = None
        self._highlight_job: str | None = None
        self._completion_popup: tk.Toplevel | None = None
        self._completion_list: tk.Listbox | None = None
        self._completion_items: list[str] = []
        self._completion_prefix = ""
        self._completion_start = "1.0"
        self._build_ui()
        self._configure_tags()
        self._bind_events()
        self._update_line_numbers()
        self._set_status("Ready · Ctrl+Space for suggestions · Ctrl+S to save")

    def _build_ui(self) -> None:
        self.root.configure(bg="#1e1e1e")
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("TFrame", background="#252526")
        style.configure("Toolbar.TButton", padding=(8, 4), background="#333333", foreground="#eeeeee")
        style.map("Toolbar.TButton", background=[("active", "#454545")])
        style.configure("TLabel", background="#252526", foreground="#cccccc")

        self._make_menu()

        toolbar = ttk.Frame(self.root, padding=(8, 6))
        toolbar.pack(side=tk.TOP, fill=tk.X)
        for label, command in [
            ("New", self.new_file), ("Open", self.open_file), ("Save", self.save_file),
            ("Check", self.check_document),
        ]:
            ttk.Button(toolbar, text=label, command=command, style="Toolbar.TButton").pack(side=tk.LEFT, padx=(0, 5))
        ttk.Label(toolbar, text="Templates:").pack(side=tk.LEFT, padx=(12, 5))
        self.template_var = tk.StringVar(value="Choose a template…")
        choices = list(SNIPPETS.values())
        self.template_menu = ttk.Combobox(toolbar, textvariable=self.template_var, values=choices,
                                          state="readonly", width=34)
        self.template_menu.pack(side=tk.LEFT)
        self.template_menu.bind("<<ComboboxSelected>>", self._insert_selected_template)

        editor_frame = ttk.Frame(self.root)
        editor_frame.pack(fill=tk.BOTH, expand=True, padx=1, pady=(0, 1))

        self.gutter = tk.Text(editor_frame, width=5, padx=7, takefocus=0, wrap=tk.NONE,
                              state=tk.DISABLED, bg="#252526", fg="#858585",
                              insertbackground="#252526", relief=tk.FLAT,
                              font=("Consolas", 11), selectbackground="#252526")
        self.gutter.pack(side=tk.LEFT, fill=tk.Y)

        self.text = tk.Text(editor_frame, undo=True, wrap=tk.NONE, padx=10, pady=8,
                            bg="#1e1e1e", fg="#d4d4d4", insertbackground="#ffffff",
                            selectbackground="#264f78", selectforeground="#ffffff",
                            relief=tk.FLAT, borderwidth=0, font=("Consolas", 11),
                            tabs=("4c",), spacing1=1, spacing3=1)
        self.text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self._vbar = ttk.Scrollbar(editor_frame, orient=tk.VERTICAL, command=self._scroll_both)
        self._vbar.pack(side=tk.RIGHT, fill=tk.Y)
        xbar = ttk.Scrollbar(self.root, orient=tk.HORIZONTAL, command=self.text.xview)
        xbar.pack(side=tk.BOTTOM, fill=tk.X)
        self.text.configure(yscrollcommand=self._on_text_scroll, xscrollcommand=xbar.set)

        self.status = tk.StringVar()
        status_bar = ttk.Frame(self.root, padding=(8, 4))
        status_bar.pack(side=tk.BOTTOM, fill=tk.X)
        ttk.Label(status_bar, textvariable=self.status, anchor=tk.W).pack(side=tk.LEFT, fill=tk.X, expand=True)
        ttk.Label(status_bar, text="BOY notation · UTF-8", anchor=tk.E).pack(side=tk.RIGHT)

        self.text.focus_set()

    def _make_menu(self) -> None:
        menu = tk.Menu(self.root, bg="#252526", fg="#dddddd", tearoff=False)
        file_menu = tk.Menu(menu, tearoff=False)
        file_menu.add_command(label="New", accelerator="Ctrl+N", command=self.new_file)
        file_menu.add_command(label="Open…", accelerator="Ctrl+O", command=self.open_file)
        file_menu.add_command(label="Save", accelerator="Ctrl+S", command=self.save_file)
        file_menu.add_command(label="Save As…", accelerator="Ctrl+Shift+S", command=self.save_as)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.root.destroy)
        menu.add_cascade(label="File", menu=file_menu)

        edit_menu = tk.Menu(menu, tearoff=False)
        edit_menu.add_command(label="Undo", accelerator="Ctrl+Z", command=lambda: self._safe_edit("undo"))
        edit_menu.add_command(label="Redo", accelerator="Ctrl+Y", command=lambda: self._safe_edit("redo"))
        edit_menu.add_separator()
        edit_menu.add_command(label="Autocomplete", accelerator="Ctrl+Space", command=self.show_completions)
        edit_menu.add_command(label="Check notation", command=self.check_document)
        menu.add_cascade(label="Edit", menu=edit_menu)
        self.root.config(menu=menu)

    def _configure_tags(self) -> None:
        self.text.tag_configure("keyword", foreground="#c586c0")
        self.text.tag_configure("event", foreground="#4fc1ff")
        self.text.tag_configure("selector", foreground="#9cdcfe")
        self.text.tag_configure("function", foreground="#dcdcaa")
        self.text.tag_configure("string", foreground="#ce9178")
        self.text.tag_configure("number", foreground="#b5cea8")
        self.text.tag_configure("operator", foreground="#d4d4d4")
        self.text.tag_configure("comment", foreground="#6a9955", font=("Consolas", 11, "italic"))
        self.text.tag_configure("bracket_match", background="#5a4b18", foreground="#ffffff")

    def _bind_events(self) -> None:
        self.text.bind("<<Modified>>", self._on_modified)
        self.text.bind("<KeyRelease>", self._on_key_release)
        self.text.bind("<ButtonRelease-1>", self._on_click)
        self.text.bind("<Return>", self._handle_return)
        self.text.bind("<Tab>", self._handle_tab)
        self.text.bind("<Shift-Tab>", self._unindent_selection)
        self.text.bind("<Control-space>", self._autocomplete_shortcut)
        self.text.bind("<Escape>", lambda _e: self._hide_completion())
        self.text.bind("<Up>", self._completion_up)
        self.text.bind("<Down>", self._completion_down)
        self.text.bind("<Control-s>", self._shortcut_save)
        self.text.bind("<Control-o>", self._shortcut_open)
        self.text.bind("<Control-n>", self._shortcut_new)
        self.text.bind("<Control-Shift-S>", self._shortcut_save_as)
        self.text.bind("<Control-z>", lambda _e: self._safe_edit("undo"))
        self.text.bind("<Control-y>", lambda _e: self._safe_edit("redo"))
        self.text.bind("<Control-slash>", self._toggle_comment)

    def _safe_edit(self, action: str) -> None:
        try:
            self.text.edit_undo() if action == "undo" else self.text.edit_redo()
        except tk.TclError:
            pass

    def _on_text_scroll(self, first: str, last: str) -> None:
        self.gutter.yview_moveto(first)
        self._update_line_numbers()
        # The vertical scrollbar is controlled by this callback's linked view.
        if hasattr(self, "_vbar"):
            self._vbar.set(first, last)

    def _scroll_both(self, *args: str) -> None:
        self.text.yview(*args)
        self.gutter.yview(*args)

    def _update_line_numbers(self) -> None:
        try:
            line_count = int(self.text.index("end-1c").split(".")[0])
        except (ValueError, tk.TclError):
            line_count = 1
        nums = "\n".join(str(i) for i in range(1, line_count + 1))
        self.gutter.configure(state=tk.NORMAL)
        self.gutter.delete("1.0", tk.END)
        self.gutter.insert("1.0", nums)
        self.gutter.configure(state=tk.DISABLED)
        self.gutter.yview_moveto(self.text.yview()[0])

    def _on_modified(self, _event: tk.Event | None = None) -> None:
        if self.text.edit_modified():
            self.text.edit_modified(False)
            if self._highlight_job:
                self.root.after_cancel(self._highlight_job)
            self._highlight_job = self.root.after(120, self._refresh_editor)

    def _refresh_editor(self) -> None:
        self._highlight_job = None
        self._highlight_syntax()
        self._update_line_numbers()
        self._highlight_matching_bracket()
        self._update_cursor_status()

    def _highlight_syntax(self) -> None:
        content = self.text.get("1.0", "end-1c")
        for tag in ("keyword", "event", "selector", "function", "string", "number", "operator", "comment"):
            self.text.tag_remove(tag, "1.0", tk.END)

        patterns = [
            ("comment", re.compile(r"(?m)#.*$")),
            ("string", re.compile(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'')),
            ("number", re.compile(r"(?<![\w.])-?\d+(?:\.\d+)?(?![\w.])")),
            ("operator", re.compile(r"=>|\+=|-=|<=|>=|==|!=|[+*/=<>:;,(){}\[\]]")),
        ]
        # Build word expressions longest-first so dotted names are not split.
        groups = [
            ("keyword", KEYWORDS),
            ("event", EVENTS),
            ("selector", SELECTORS_AND_PROPERTIES),
            ("function", FUNCTIONS_AND_EFFECTS),
        ]
        occupied: list[tuple[int, int]] = []
        # Strings/comments are protected from keyword coloring.
        for tag, pattern in patterns[:2]:
            for match in pattern.finditer(content):
                start, end = match.span()
                occupied.append((start, end))
                self.text.tag_add(tag, f"1.0+{start}c", f"1.0+{end}c")

        def overlaps(start: int, end: int) -> bool:
            return any(start < b and end > a for a, b in occupied)

        for tag, vocab in groups:
            words = sorted(vocab, key=len, reverse=True)
            if not words:
                continue
            expression = re.compile(r"(?<![A-Za-z0-9_])(?:" + "|".join(re.escape(w) for w in words) + r")(?![A-Za-z0-9_])")
            for match in expression.finditer(content):
                start, end = match.span()
                if not overlaps(start, end):
                    self.text.tag_add(tag, f"1.0+{start}c", f"1.0+{end}c")

        # Number/operator highlighting is applied after identifier coloring.
        for tag, pattern in patterns[2:]:
            for match in pattern.finditer(content):
                start, end = match.span()
                if not overlaps(start, end):
                    self.text.tag_add(tag, f"1.0+{start}c", f"1.0+{end}c")

    def _highlight_matching_bracket(self) -> None:
        self.text.tag_remove("bracket_match", "1.0", tk.END)
        try:
            cursor = self.text.index("insert")
            before = self.text.get(f"{cursor}-1c", cursor)
            after = self.text.get(cursor, f"{cursor}+1c")
            bracket = before if before in "()[]{}" else after if after in "()[]{}" else None
            if not bracket:
                return
            offset = int(self.text.count("1.0", cursor, "chars")[0])
            content = self.text.get("1.0", "end-1c")
            # Ignore quoted strings and comments when matching delimiters.
            mask = list(content)
            in_string: str | None = None
            escaped = False
            in_comment = False
            for i, char in enumerate(mask):
                if in_comment:
                    if char == "\n":
                        in_comment = False
                    else:
                        mask[i] = " "
                    continue
                if in_string:
                    if escaped:
                        escaped = False
                    elif char == "\\":
                        escaped = True
                    elif char == in_string:
                        in_string = None
                    mask[i] = " "
                    continue
                if char == "#":
                    in_comment = True
                    mask[i] = " "
                elif char in "\"'":
                    in_string = char
                    mask[i] = " "
            clean = "".join(mask)
            pairs = {"(": ")", "[": "]", "{": "}"}
            reverse = {v: k for k, v in pairs.items()}
            if bracket in pairs:
                pos = offset - 1 if before == bracket else offset
                depth = 0
                for i in range(pos, len(clean)):
                    if clean[i] == bracket:
                        depth += 1
                    elif clean[i] == pairs[bracket]:
                        depth -= 1
                        if depth == 0:
                            self.text.tag_add("bracket_match", f"1.0+{pos}c", f"1.0+{pos+1}c")
                            self.text.tag_add("bracket_match", f"1.0+{i}c", f"1.0+{i+1}c")
                            return
            else:
                pos = offset - 1 if before == bracket else offset
                depth = 0
                for i in range(pos, -1, -1):
                    if clean[i] == bracket:
                        depth += 1
                    elif clean[i] == reverse[bracket]:
                        depth -= 1
                        if depth == 0:
                            self.text.tag_add("bracket_match", f"1.0+{pos}c", f"1.0+{pos+1}c")
                            self.text.tag_add("bracket_match", f"1.0+{i}c", f"1.0+{i+1}c")
                            return
        except (tk.TclError, IndexError, TypeError):
            return

    def _on_key_release(self, event: tk.Event) -> None:
        self._update_cursor_status()
        if event.keysym in {"Up", "Down", "Left", "Right", "Escape", "Return", "Tab"}:
            return
        if event.char and (event.char.isalnum() or event.char in "_."):
            self._show_completion(automatic=True)
        elif event.keysym in {"BackSpace", "Delete"}:
            self._show_completion(automatic=True)
        else:
            self._hide_completion()

    def _current_prefix(self) -> tuple[str, str]:
        cursor = self.text.index("insert")
        line_start = self.text.index(f"{cursor} linestart")
        before = self.text.get(line_start, cursor)
        match = re.search(r"[A-Za-z_][A-Za-z0-9_.]*$", before)
        if not match:
            return "", cursor
        start = f"{line_start}+{match.start()}c"
        return match.group(0), start

    def _show_completion(self, automatic: bool = False) -> None:
        prefix, start = self._current_prefix()
        if automatic and len(prefix) < 2:
            self._hide_completion()
            return
        candidates = [item for item in ALL_COMPLETIONS if item.upper().startswith(prefix.upper()) and item.upper() != prefix.upper()]
        # Add snippets to the top-level suggestions when their leading word matches.
        if not candidates or not prefix:
            if automatic:
                self._hide_completion()
                return
        candidates = candidates[:18]
        if not candidates:
            self._hide_completion()
            return
        self._completion_prefix = prefix
        self._completion_start = start
        self._completion_items = candidates
        if self._completion_popup is None or not self._completion_popup.winfo_exists():
            self._completion_popup = tk.Toplevel(self.root)
            self._completion_popup.overrideredirect(True)
            self._completion_popup.configure(bg="#3c3c3c")
            self._completion_list = tk.Listbox(
                self._completion_popup, height=min(10, len(candidates)), width=32,
                bg="#252526", fg="#d4d4d4", selectbackground="#094771",
                selectforeground="#ffffff", relief=tk.FLAT, borderwidth=1,
                highlightthickness=1, highlightbackground="#555555",
                font=("Consolas", 10), activestyle="none",
            )
            self._completion_list.pack(fill=tk.BOTH, expand=True)
            self._completion_list.bind("<ButtonRelease-1>", self._accept_completion)
            self._completion_list.bind("<Double-Button-1>", self._accept_completion)
        assert self._completion_list is not None
        self._completion_list.delete(0, tk.END)
        for item in candidates:
            self._completion_list.insert(tk.END, item)
        self._completion_list.selection_clear(0, tk.END)
        self._completion_list.selection_set(0)
        self._completion_list.activate(0)
        self._completion_list.configure(height=min(10, len(candidates)))
        bbox = self.text.bbox("insert")
        if bbox:
            x, y, _w, h = bbox
            self._completion_popup.geometry(f"+{self.text.winfo_rootx()+x}+{self.text.winfo_rooty()+y+h+2}")
            self._completion_popup.deiconify()
        else:
            self._hide_completion()

    def show_completions(self) -> None:
        self._show_completion(automatic=False)

    def _hide_completion(self) -> None:
        if self._completion_popup is not None and self._completion_popup.winfo_exists():
            self._completion_popup.withdraw()

    def _completion_up(self, _event: tk.Event) -> str | None:
        if self._completion_visible():
            self._move_completion_selection(-1)
            return "break"
        return None

    def _completion_down(self, _event: tk.Event) -> str | None:
        if self._completion_visible():
            self._move_completion_selection(1)
            return "break"
        return None

    def _completion_visible(self) -> bool:
        return bool(self._completion_popup is not None and self._completion_popup.winfo_exists()
                    and self._completion_popup.state() != "withdrawn")

    def _move_completion_selection(self, step: int) -> None:
        if not self._completion_list:
            return
        selection = self._completion_list.curselection()
        current = selection[0] if selection else 0
        nxt = max(0, min(self._completion_list.size() - 1, current + step))
        self._completion_list.selection_clear(0, tk.END)
        self._completion_list.selection_set(nxt)
        self._completion_list.activate(nxt)
        self._completion_list.see(nxt)

    def _accept_completion(self, _event: tk.Event | None = None) -> str:
        if not self._completion_list:
            return "break"
        selection = self._completion_list.curselection()
        if not selection:
            return "break"
        item = self._completion_list.get(selection[0])
        self.text.delete(self._completion_start, "insert")
        self.text.insert("insert", item)
        self._hide_completion()
        self.text.focus_set()
        return "break"

    def _autocomplete_shortcut(self, _event: tk.Event) -> str:
        self.show_completions()
        return "break"

    def _handle_tab(self, _event: tk.Event) -> str:
        if self._completion_visible():
            return self._accept_completion()
        try:
            self.text.insert("insert", "    ")
        except tk.TclError:
            pass
        return "break"

    def _handle_return(self, _event: tk.Event) -> str | None:
        if self._completion_visible():
            return self._accept_completion()
        # Basic indentation continuation inside an open parenthesis/bracket/brace.
        line = self.text.get("insert linestart", "insert")
        indent = re.match(r"\s*", line).group(0) if line else ""
        if line.rstrip().endswith(("(", "[", "{")):
            indent += "    "
            self.text.insert("insert", "\n" + indent)
            return "break"
        return None

    def _unindent_selection(self, _event: tk.Event) -> str:
        try:
            start = self.text.index("sel.first linestart")
            end = self.text.index("sel.last lineend")
            line = start
            while self.text.compare(line, "<=", end):
                if self.text.get(line, f"{line}+4c") == "    ":
                    self.text.delete(line, f"{line}+4c")
                elif self.text.get(line, f"{line}+1c") == "\t":
                    self.text.delete(line, f"{line}+1c")
                line = self.text.index(f"{line}+1line")
        except tk.TclError:
            pass
        return "break"

    def _toggle_comment(self, _event: tk.Event) -> str:
        try:
            start = self.text.index("sel.first linestart")
            end = self.text.index("sel.last lineend")
        except tk.TclError:
            start = self.text.index("insert linestart")
            end = self.text.index("insert lineend")
        lines = self.text.get(start, end).splitlines()
        uncomment = all(line.lstrip().startswith("#") for line in lines if line.strip())
        transformed = []
        for line in lines:
            if uncomment:
                transformed.append(re.sub(r"^(\s*)# ?", r"\1", line, count=1))
            else:
                transformed.append(re.sub(r"^(\s*)", r"\1# ", line, count=1))
        self.text.delete(start, end)
        self.text.insert(start, "\n".join(transformed))
        return "break"

    def _insert_selected_template(self, _event: tk.Event | None = None) -> None:
        description = self.template_var.get()
        for snippet, label in SNIPPETS.items():
            if label == description:
                self.text.insert("insert", snippet)
                self.template_var.set("Choose a template…")
                self.text.focus_set()
                break

    def _on_click(self, _event: tk.Event) -> None:
        self._hide_completion()
        self._update_cursor_status()

    def _update_cursor_status(self) -> None:
        try:
            line, col = self.text.index("insert").split(".")
            filename = self.path.name if self.path else "Untitled"
            self._set_status(f"{filename}  ·  Ln {line}, Col {int(col)+1}")
        except tk.TclError:
            pass

    def _set_status(self, message: str) -> None:
        self.status.set(message)

    def check_document(self) -> None:
        content = self.text.get("1.0", "end-1c")
        issues: list[str] = []
        stack: list[tuple[str, int, int]] = []
        pairs = {")": "(", "]": "[", "}": "{"}
        in_string: str | None = None
        escaped = False
        in_comment = False
        line = 1
        col = 0
        for char in content:
            if char == "\n":
                line += 1
                col = 0
                in_comment = False
                continue
            col += 1
            if in_comment:
                continue
            if in_string:
                if escaped:
                    escaped = False
                elif char == "\\":
                    escaped = True
                elif char == in_string:
                    in_string = None
                continue
            if char == "#":
                in_comment = True
            elif char in "\"'":
                in_string = char
            elif char in "([{":
                stack.append((char, line, col))
            elif char in ")]}" :
                if not stack:
                    issues.append(f"Line {line}, col {col}: unexpected '{char}'")
                elif stack[-1][0] != pairs[char]:
                    opening, open_line, open_col = stack.pop()
                    issues.append(f"Line {line}, col {col}: '{char}' does not match '{opening}' from line {open_line}, col {open_col}")
                else:
                    stack.pop()
        if in_string:
            issues.append("Unclosed quoted string")
        for opening, open_line, open_col in stack:
            issues.append(f"Unclosed '{opening}' from line {open_line}, col {open_col}")

        # Lightweight structural checks only; this is not a full parser.
        for idx, raw_line in enumerate(content.splitlines(), start=1):
            stripped = raw_line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            if re.match(r"^(ON|AURA|WHILE)\b", stripped) and "=>" not in stripped and not stripped.endswith("=>"):
                issues.append(f"Line {idx}: triggered/continuous ability appears to be missing '=>' ")
            if stripped.startswith("PLAY_IF") and len(stripped) == len("PLAY_IF"):
                issues.append(f"Line {idx}: PLAY_IF needs a condition")

        if issues:
            messagebox.showwarning("Notation check", "Possible issues found:\n\n" + "\n".join(issues[:20]))
            self._set_status(f"Check: {len(issues)} possible issue(s)")
        else:
            messagebox.showinfo("Notation check", "No obvious structural problems found.\n\nThis is a lightweight check, not a full grammar validator.")
            self._set_status("Check passed · no obvious structural problems")

    def _confirm_discard(self) -> bool:
        # Basic modified-state prompt. Tk's modified flag tracks text edits.
        if not self.text.edit_modified():
            return True
        answer = messagebox.askyesnocancel("Unsaved changes", "Save changes before continuing?")
        if answer is None:
            return False
        if answer:
            return self.save_file()
        return True

    def new_file(self) -> None:
        if not self._confirm_discard():
            return
        self.text.delete("1.0", tk.END)
        self.path = None
        self.text.edit_modified(False)
        self.root.title(APP_TITLE)
        self._refresh_editor()

    def open_file(self) -> None:
        if not self._confirm_discard():
            return
        filename = filedialog.askopenfilename(
            title="Open ability notation",
            filetypes=[("Notation/text", "*.boy *.txt *.md *.csv"), ("All files", "*.*")],
        )
        if not filename:
            return
        try:
            data = Path(filename).read_text(encoding="utf-8-sig")
        except (OSError, UnicodeError) as exc:
            messagebox.showerror("Open failed", f"Could not open file:\n{exc}")
            return
        self.text.delete("1.0", tk.END)
        self.text.insert("1.0", data)
        self.path = Path(filename)
        self.text.edit_modified(False)
        self.root.title(f"{self.path.name} — {APP_TITLE}")
        self._refresh_editor()

    def save_file(self) -> bool:
        if self.path is None:
            return self.save_as()
        return self._write_file(self.path)

    def save_as(self) -> bool:
        filename = filedialog.asksaveasfilename(
            title="Save ability notation",
            defaultextension=".boy",
            filetypes=[("Boj o Yucatán notation", "*.boy"), ("Text", "*.txt"), ("Markdown", "*.md"), ("All files", "*.*")],
        )
        if not filename:
            return False
        self.path = Path(filename)
        return self._write_file(self.path)

    def _write_file(self, path: Path) -> bool:
        try:
            path.write_text(self.text.get("1.0", "end-1c"), encoding="utf-8")
        except OSError as exc:
            messagebox.showerror("Save failed", f"Could not save file:\n{exc}")
            return False
        self.text.edit_modified(False)
        self.root.title(f"{path.name} — {APP_TITLE}")
        self._set_status(f"Saved · {path}")
        return True

    def _shortcut_save(self, _event: tk.Event) -> str:
        self.save_file()
        return "break"

    def _shortcut_save_as(self, _event: tk.Event) -> str:
        self.save_as()
        return "break"

    def _shortcut_open(self, _event: tk.Event) -> str:
        self.open_file()
        return "break"

    def _shortcut_new(self, _event: tk.Event) -> str:
        self.new_file()
        return "break"


def main() -> None:
    root = tk.Tk()
    AbilityEditor(root)
    root.mainloop()


if __name__ == "__main__":
    main()
