#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Boj o Yucatán – controlled-language translator for card abilities.

This is deliberately NOT a token-by-token Czech gloss. It renders abilities as
short Czech sentences and can parse those canonical sentences back into the
formal notation. The Czech is a controlled, telegraphic mini-language: it is
meant to be readable and easy to polish, while keeping one unambiguous wording
for every supported construct.

Standard library only (Tkinter for the interface).
"""
from __future__ import annotations

import re
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText
from typing import Optional, Tuple, List

APP_TITLE = "Boj o Yucatán – překladač schopností (jazyková verze)"

# ---------------------------------------------------------------------------
# Small parser utilities
# ---------------------------------------------------------------------------
def strip_outer(s: str) -> str:
    return s.strip().rstrip(". ").strip()


def split_top(s: str, separators: Tuple[str, ...]) -> List[str]:
    """Split on separators only outside strings and balanced delimiters."""
    out: List[str] = []
    start = 0
    stack: List[str] = []
    quote: Optional[str] = None
    esc = False
    pairs = {')': '(', ']': '[', '}': '{'}
    i = 0
    while i < len(s):
        ch = s[i]
        if quote:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == quote:
                quote = None
            i += 1
            continue
        if ch in ('"', "'"):
            quote = ch
            i += 1
            continue
        if ch in "([{":
            stack.append(ch)
            i += 1
            continue
        if ch in ")]}":
            if stack and stack[-1] == pairs[ch]:
                stack.pop()
            i += 1
            continue
        if not stack:
            hit = next((sep for sep in separators if s.startswith(sep, i)), None)
            if hit:
                out.append(s[start:i].strip())
                i += len(hit)
                start = i
                continue
        i += 1
    out.append(s[start:].strip())
    return [x for x in out if x]


def find_top(s: str, needle: str) -> int:
    """Return the original-string index of a top-level separator."""
    stack: List[str] = []
    quote: Optional[str] = None
    esc = False
    pairs = {')': '(', ']': '[', '}': '{'}
    i = 0
    while i < len(s):
        ch = s[i]
        if quote:
            if esc: esc = False
            elif ch == "\\": esc = True
            elif ch == quote: quote = None
            i += 1; continue
        if ch in ('"', "'"):
            quote = ch; i += 1; continue
        if ch in "([{":
            stack.append(ch); i += 1; continue
        if ch in ")]}":
            if stack and stack[-1] == pairs[ch]: stack.pop()
            i += 1; continue
        if not stack and s.startswith(needle, i):
            return i
        i += 1
    return -1


def split_once_top(s: str, needle: str) -> Tuple[str, Optional[str]]:
    ix = find_top(s, needle)
    if ix < 0:
        return s.strip(), None
    return s[:ix].strip(), s[ix + len(needle):].strip()


def unquote(s: str) -> str:
    s = s.strip()
    if len(s) >= 2 and s[0] == s[-1] and s[0] in ('"', "'"):
        return s[1:-1].replace('\\"', '"').replace("\\'", "'")
    return s


def quote(s: str) -> str:
    return '"' + s.replace('\\', '\\\\').replace('"', '\\"') + '"'

# ---------------------------------------------------------------------------
# Canonical vocabulary. Czech phrases are ordinary words, not code-like tokens.
# ---------------------------------------------------------------------------
EVENTS = {
    "OWNER_TURN_START": "začíná tah vlastníka",
    "OWNER_TURN_END": "končí tah vlastníka",
    "OPPONENT_TURN_END": "končí tah soupeře",
    "OWNER_DRAW_STEP": "vlastník si líže karty",
    "PLAY(SELF)": "je zahrána tato karta",
    "ACTIVATE(SELF)": "je aktivována tato karta",
    "ACTIVATE_ABILITY(SELF)": "vlastník použije schopnost této karty",
    "DEATH(SELF)": "tato karta zemře",
    "KILL(killer=SELF, target=t)": "tato karta zabije jinou kartu",
    "BUILDING_COMPLETED(any_owner)": "je dokončena stavba kteréhokoli hráče",
    "MOVE(SELF)": "tato karta se pohne",
    "ATTACKED(SELF)": "někdo zaútočí na tuto kartu",
    "ATTACK_BUILDING(SELF)": "tato karta zaútočí na stavbu",
    "ANY_PLAYER_LIFE_LOST": "kterýkoli hráč ztratí životy",
    "OWNER_PAY_ENERGY(1)": "vlastník zaplatí jednu energii",
    "ON_NEXT_OPPONENT_TURN": "začíná příští tah soupeře",
}
EVENTS_REV = {v: k for k, v in EVENTS.items()}

PATHS = {
    "SELF": "tato karta",
    "OWNER": "vlastník",
    "OPPONENT": "soupeř",
    "ALL": "oba hráči",
    "OWNER.UNITS": "jednotky vlastníka",
    "OPPONENT.UNITS": "jednotky soupeře",
    "ALL.UNITS": "jednotky obou hráčů",
    "OWNER.BUILDINGS": "stavby vlastníka",
    "OPPONENT.BUILDINGS": "stavby soupeře",
    "OWNER.ACTIVE_UNITS": "aktivní jednotky vlastníka",
    "OWNER.FIELD.CARDS": "karty na vlastním bojišti",
    "OPPONENT.FIELD.CARDS": "karty na soupeřově bojišti",
    "ALL.FIELD.CARDS": "všechny karty na bojišti",
    "OWNER.FIELD": "vlastní polovina bojiště",
    "OPPONENT.FIELD": "soupeřova polovina bojiště",
    "OWNER.FIELD.EMPTY_SQUARES": "volná pole na vlastní polovině bojiště",
    "OWNER.CARDS": "všechny karty vlastníka",
    "OPPONENT.CARDS": "všechny karty soupeře",
    "OWNER.HAND": "ruka vlastníka",
    "OWNER.DRAW_PILE": "lízací balíček vlastníka",
    "OWNER.DISCARD_PILE": "odkládací balíček vlastníka",
    "OWNER.GRAVEYARD": "hřbitov vlastníka",
    "OWNER.CITY": "město vlastníka",
    "ADJACENT_EMPTY_SQUARES(SELF)": "volná pole vedle této karty",
    "ADJACENT_ORTHOGONAL(SELF).UNITS": "jednotky sousedící s touto kartou",
}
PATHS_REV = {v: k for k, v in PATHS.items()}

PROPS = {
    "ACTIVE": "aktivní",
    "INACTIVE": "neaktivní",
    "LIFE": "životy",
    "ENERGY": "energie",
    "ENERGY_VALUE": "energetická hodnota",
    "BUILDING_ENERGY": "energie pro stavby",
    "ATK": "útok",
    "DEF": "obrana",
    "STATS": "statistiky",
    "PERMANENT_STATS": "trvalé statistiky",
    "POS": "pozice",
    "PLAY_COST": "cena zahrání",
    "MOVE_ACTIONS_PER_TURN": "počet pohybů vlastníka za tah",
    "MOVE_LIMIT_PER_OWNER_TURN": "počet pohybů této karty za tah",
    "TYPE": "druh karty",
    "NAME": "jméno karty",
    "SIDE": "strana bojiště",
    "INDEX": "index karty",
}
PROPS_REV = {v: k for k, v in PROPS.items()}

TAGS = {
    "UNIT": "jednotka",
    "BUILDING": "stavba",
    "EVENT": "událost",
    "ACTIVE": "aktivní",
    "TRUE": "ano",
    "FALSE": "ne",
    "OPPONENT": "soupeřova strana",
    "OWNER": "vlastní strana",
    "ANY_BOARD_SQUARE": "libovolné pole bojiště",
    "NEXT_OWNER_TURN": "příští tah vlastníka",
    "OWNER_TURN_END": "konec tahu vlastníka",
    "DEATH": "smrt",
    "THIS_ATTACK": "tento útok",
}
TAGS_REV = {v: k for k, v in TAGS.items()}

# ---------------------------------------------------------------------------
# Expression rendering and parsing (controlled Czech grammar)
# ---------------------------------------------------------------------------
def render_path(expr: str) -> str:
    expr = expr.strip()
    if expr in PATHS:
        return PATHS[expr]
    if expr in PROPS:
        return PROPS[expr]
    variable_props = {
        "u.ENERGY_VALUE": "energetická hodnota jednotky",
        "c.ENERGY_VALUE": "energetická hodnota karty",
        "t.ATK": "útok cílové jednotky",
        "t.DEF": "obrana cílové jednotky",
        "u.ATK": "útok jednotky",
        "u.DEF": "obrana jednotky",
        "c.PLAY_COST": "cena zahrání karty",
        "c.STATS": "statistiky karty",
        "u.STATS": "statistiky jednotky",
    }
    if expr in variable_props:
        return variable_props[expr]
    # Resolve dotted member paths compositionally, retaining literal names.
    if re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)+', expr):
        parts = expr.split('.')
        if len(parts) == 2 and parts[0] in PATHS and parts[1] in PROPS:
            base = PATHS[parts[0]]
            prop = PROPS[parts[1]]
            if parts[1] == 'ACTIVE':
                return base + " je aktivní"
            if parts[1] == 'INACTIVE':
                return base + " je neaktivní"
            return prop + " hodnoty " + base
        return "vlastnost " + ' '.join(p.lower().replace('_', ' ') for p in parts)
    if re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', expr):
        return TAGS.get(expr, expr.replace('_', ' ').lower())
    return render_expr(expr)


def render_expr(expr: str) -> str:
    expr = expr.strip()
    if not expr:
        return ""
    if expr in PATHS or expr in PROPS:
        return render_path(expr)
    # String literal
    if (expr.startswith('"') and expr.endswith('"')) or (expr.startswith("'") and expr.endswith("'")):
        return "„" + unquote(expr) + "“"
    if re.fullmatch(r'[+-]?\d+(?:\.\d+)?', expr):
        return expr.replace('.', ',')
    # Logical combinations
    for op, word in ((" OR ", " nebo "), (" AND ", " a ")):
        parts = split_top(expr, (op,))
        if len(parts) > 1:
            return word.join(render_expr(p) for p in parts)
    # Comparisons
    for op, phrase in (("<=", " je nejvýše "), (">=", " je nejméně "), ("==", " se rovná "), ("!=", " se nerovná "), ("<", " je menší než "), (">", " je větší než "), ("=", " je ")):
        a, b = split_once_top(expr, op)
        if b is not None:
            return render_expr(a) + phrase + render_expr(b)
    # Arithmetic
    for op, phrase in ((" + ", " plus "), (" - ", " minus "), (" * ", " krát "), (" / ", " děleno ")):
        parts = split_top(expr, (op,))
        if len(parts) > 1:
            return phrase.join(render_expr(p) for p in parts)
    # Function-style calls
    m = re.match(r'^([A-Za-z_][A-Za-z0-9_]*)\((.*)\)$', expr, re.S)
    if m:
        name, inside = m.group(1), m.group(2).strip()
        args = split_top(inside, (",",)) if inside else []
        rendered = [render_expr(a) for a in args]
        simple = {
            "TAG": lambda: "karta typu " + (rendered[0] if rendered else "neurčeného typu"),
            "TYPE": lambda: "druh " + (rendered[0] if rendered else "karty"),
            "NAME": lambda: "jméno " + (rendered[0] if rendered else "karty"),
            "EXISTS": lambda: "existuje " + (rendered[0] if rendered else "karta"),
            "COUNT": lambda: "počet " + (rendered[0] if rendered else "karet"),
            "SUM": lambda: "součet " + (rendered[0] if rendered else "hodnot"),
            "ADJACENT_ORTHOGONAL": lambda: "pole sousedící s " + (rendered[0] if rendered else "touto kartou"),
            "EUCLIDEAN_DISTANCE": lambda: "vzdálenost mezi " + " a ".join(rendered),
        }
        if name in simple:
            return simple[name]()
        return "výsledek operace „" + name.replace('_', ' ').lower() + "“ pro " + ", ".join(rendered)
    # Braced sets / tuples are verbalized
    if expr.startswith('{') and expr.endswith('}'):
        vals = split_top(expr[1:-1], (",",))
        return "skupina: " + "; ".join(render_expr(v) for v in vals)
    if expr.startswith('(') and expr.endswith(')'):
        vals = split_top(expr[1:-1], (",",))
        if len(vals) == 2:
            return "dvojice " + render_expr(vals[0]) + " pro útok a " + render_expr(vals[1]) + " pro obranu"
        return "výrazy: " + ", ".join(render_expr(v) for v in vals)
    # Names and unknown identifiers are still rendered as readable words.
    if re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', expr):
        return TAGS.get(expr, expr.replace('_', ' ').lower())
    return expr


def render_condition(cond: str) -> str:
    cond = cond.strip()
    # Friendly common atoms
    atoms = {
        "SELF.ACTIVE": "je tato karta aktivní",
        "SELF.INACTIVE": "je tato karta neaktivní",
        "SELF.ON_FIELD": "je tato karta na bojišti",
        "OWNER.TURN": "je tah vlastníka",
        "OPPONENT.TURN": "je tah soupeře",
        "EXISTS(OWNER.UNITS)": "vlastník má alespoň jednu jednotku",
        "EXISTS(OWNER.ACTIVE_UNITS)": "vlastník má alespoň jednu aktivní jednotku",
    }
    if cond in atoms:
        return atoms[cond]
    # Compact natural phrase for a named active card in a zone.
    em = re.fullmatch(r'EXISTS\((.+?)\s+WHERE\s+NAME\s*=\s*("(?:\\.|[^"\\])*")\s+AND\s+ACTIVE\)', cond, re.S)
    if em:
        zone, name = em.groups()
        zones = {"OWNER.FIELD.CARDS":"na vlastním bojišti", "OPPONENT.FIELD.CARDS":"na soupeřově bojišti", "ALL.FIELD.CARDS":"na bojišti"}
        return zones.get(zone, "v oblasti " + render_expr(zone)) + " je aktivní karta „" + unquote(name) + "“"
    # EXISTS(collection WHERE predicate)
    m = re.match(r'^EXISTS\((.*)\)$', cond, re.S)
    if m:
        inside = m.group(1)
        source, pred = split_once_top(inside, " WHERE ")
        if pred is None:
            return "existuje " + render_expr(source)
        return "existuje " + render_expr(source) + ", pro kterou platí, že " + render_condition(pred)
    # Card tag predicate: TAG(variable, "Tag")
    tagm = re.fullmatch(r'TAG\(([^,]+),\s*("(?:\\.|[^"\\])*")\)', cond)
    if tagm:
        return "karta typu " + "„" + unquote(tagm.group(2)) + "“"
    # Bare ACTIVE in a filter means that the selected card is active.
    if cond == "ACTIVE":
        return "karta je aktivní"
    # IN / comparisons / logicals
    return render_expr(cond)


def parse_expr(text: str) -> str:
    """Invert expression grammar generated by render_expr/render_condition."""
    text = text.strip()
    # Exact paths and properties
    if text in PATHS_REV:
        return PATHS_REV[text]
    if text in PROPS_REV:
        return PROPS_REV[text]
    atoms_rev = {
        "je tato karta aktivní": "SELF.ACTIVE",
        "je tato karta neaktivní": "SELF.INACTIVE",
        "je tato karta na bojišti": "SELF.ON_FIELD",
        "tato karta je aktivní": "SELF.ACTIVE",
        "tato karta je neaktivní": "SELF.INACTIVE",
        "je tah vlastníka": "OWNER.TURN",
        "je tah soupeře": "OPPONENT.TURN",
        "vlastník má alespoň jednu jednotku": "EXISTS(OWNER.UNITS)",
        "vlastník má alespoň jednu aktivní jednotku": "EXISTS(OWNER.ACTIVE_UNITS)",
    }
    if text in atoms_rev:
        return atoms_rev[text]
    if text in {"u", "c", "b", "t", "n", "x", "s", "p"}:
        return text
    # Reverse comparisons and arithmetic; longest / most specific first.
    reverse_ops = [
        (" je nejvýše ", " <= "), (" je nejméně ", " >= "),
        (" se nerovná ", " != "), (" se rovná ", " == "),
        (" je menší než ", " < "), (" je větší než ", " > "),
        (" je ", " = "), (" plus ", " + "), (" minus ", " - "),
        (" krát ", " * "), (" děleno ", " / "), (" nebo ", " OR "), (" a ", " AND "),
    ]
    for phrase, op in reverse_ops:
        parts = split_top(text, (phrase,))
        if len(parts) > 1:
            return op.join(parse_expr(p) for p in parts)
    # Quoted string / number
    if text.startswith('„') and text.endswith('“'):
        return quote(text[1:-1])
    if re.fullmatch(r'[+-]?\d+(?:,\d+)?', text):
        return text.replace(',', '.')
    # Friendly function forms
    for start, fname in (("karta typu ", "TAG"), ("druh ", "TYPE"), ("jméno ", "NAME"), ("existuje ", "EXISTS"), ("počet ", "COUNT"), ("součet ", "SUM")):
        if text.startswith(start):
            return fname + "(" + parse_expr(text[len(start):]) + ")"
    # Path with property
    for path_cz, path_code in sorted(PATHS_REV.items(), key=lambda x: -len(x[0])):
        prefix = "životy "
        if text.startswith(prefix):
            rest = text[len(prefix):]
            if rest == "vlastníka": return "OWNER.LIFE"
            if rest == "soupeře": return "OPPONENT.LIFE"
        for prop_code, prop_cz in PROPS.items():
            phrase = prop_cz + " hodnoty " + path_cz
            if text == phrase:
                return path_code + "." + prop_code
    # Fallback literal identifier, written as quoted prose, stays explicit.
    m = re.fullmatch(r'výraz „(.+?)“', text)
    if m:
        return m.group(1)
    raise ValueError("Český výraz není součástí přesného jazyka: " + text)

# ---------------------------------------------------------------------------
# Ability-level grammar
# ---------------------------------------------------------------------------
def render_event(event: str) -> str:
    event = event.strip()
    if event in EVENTS:
        return EVENTS[event]
    # Parameterized triggers
    m = re.match(r'^DEATH\((.+)\)$', event)
    if m:
        who = render_expr(m.group(1))
        return who + " zemře"
    m = re.match(r'^OWNER_PAY_ENERGY\((.+)\)$', event)
    if m:
        return "vlastník zaplatí " + render_expr(m.group(1)) + " energie"
    m = re.match(r'^MOVE\((.+)\)$', event)
    if m:
        return render_expr(m.group(1)) + " se pohne"
    m = re.match(r'^PLAY\((.+)\)$', event)
    if m:
        return "je zahrána " + render_expr(m.group(1))
    m = re.match(r'^ACTIVATE\((.+)\)$', event)
    if m:
        return "je aktivována " + render_expr(m.group(1))
    return "nastane událost „" + event.replace('_', ' ').lower() + "“"


def parse_event(text: str) -> str:
    text = text.strip()
    if text in EVENTS_REV:
        return EVENTS_REV[text]
    m = re.fullmatch(r'(.+?) zemře', text)
    if m:
        return "DEATH(" + parse_expr(m.group(1)) + ")"
    m = re.fullmatch(r'vlastník zaplatí (.+?) energie', text)
    if m:
        return "OWNER_PAY_ENERGY(" + parse_expr(m.group(1)) + ")"
    m = re.fullmatch(r'(.+?) se pohne', text)
    if m:
        return "MOVE(" + parse_expr(m.group(1)) + ")"
    m = re.fullmatch(r'je zahrána (.+)', text)
    if m:
        return "PLAY(" + parse_expr(m.group(1)) + ")"
    m = re.fullmatch(r'je aktivována (.+)', text)
    if m:
        return "ACTIVATE(" + parse_expr(m.group(1)) + ")"
    m = re.fullmatch(r'nastane událost „(.+?)“', text)
    if m:
        return m.group(1).upper().replace(' ', '_')
    raise ValueError("Neznámý okamžik spuštění: " + text)


def counted_form(value_text: str, singular: str, few: str, many: str) -> str:
    """Choose a Czech count form for simple integer literals."""
    raw = value_text.strip().replace(",", ".")
    if re.fullmatch(r"\d+", raw):
        n = int(raw)
        last_two = n % 100
        last = n % 10
        if last == 1 and last_two != 11:
            return singular
        if last in (2, 3, 4) and last_two not in (12, 13, 14):
            return few
        return many
    return many


def render_assignment(statement: str) -> Optional[str]:
    # Handle simple property modifications: owner/opponent life, energy, stats.
    for op, verb in (("+=", "získává"), ("-=", "ztrácí"), ("=", "nastaví na")):
        left, right = split_once_top(statement, op)
        if right is None:
            continue
        left = left.strip()
        right = right.strip()
        if left == "OPPONENT.LIFE":
            amount = render_expr(right)
            unit = counted_form(amount, "život", "životy", "životů")
            return "soupeř " + ("ztrácí " if op == "-=" else "získává " if op == "+=" else "nastaví životy na ") + amount + " " + unit
        if left == "OWNER.LIFE":
            amount = render_expr(right)
            unit = counted_form(amount, "život", "životy", "životů")
            return "vlastník " + ("ztrácí " if op == "-=" else "získává " if op == "+=" else "nastaví životy na ") + amount + " " + unit
        if left == "OWNER.ENERGY":
            amount = render_expr(right)
            unit = counted_form(amount, "energii", "energie", "energií")
            return "vlastník " + ("ztrácí " if op == "-=" else "získává " if op == "+=" else "nastaví energii na ") + amount + " " + unit
        if left == "OWNER.BUILDING_ENERGY":
            amount = render_expr(right)
            unit = counted_form(amount, "energii", "energie", "energií")
            return "vlastník " + ("ztrácí " if op == "-=" else "získává " if op == "+=" else "nastaví energii pro stavby na ") + amount + " " + unit + " pro stavby"
        stats_match = re.fullmatch(r'([A-Za-z_][A-Za-z0-9_.]*)\.(PERMANENT_STATS|STATS)', left)
        if stats_match:
            target = render_expr(stats_match.group(1))
            vals = re.fullmatch(r'\(\s*([^,]+)\s*,\s*([^)]+)\s*\)', right)
            if vals:
                prefix = "trvale " if stats_match.group(2) == "PERMANENT_STATS" else ""
                if op == "+=":
                    return f"{target} {prefix}získá {render_expr(vals.group(1))} k útoku a {render_expr(vals.group(2))} k obraně"
                if op == "-=":
                    return f"{target} {prefix}ztratí {render_expr(vals.group(1))} útoku a {render_expr(vals.group(2))} obrany"
        move_limit = re.fullmatch(r'([A-Za-z_][A-Za-z0-9_.]*)\.MOVE_LIMIT_PER_OWNER_TURN', left)
        if move_limit and op == "=":
            target = render_expr(move_limit.group(1))
            return f"{target} se může pohnout až {render_expr(right)}× za tah"
        prop_match = re.fullmatch(r'([A-Za-z_][A-Za-z0-9_.]*)\.(ATK|DEF|PLAY_COST|MOVE_LIMIT_PER_OWNER_TURN|MOVE_ACTIONS_PER_TURN)', left)
        if prop_match:
            target, prop = prop_match.groups()
            target_cz = render_expr(target)
            if prop == "ATK": noun = "útok"
            elif prop == "DEF": noun = "obranu"
            elif prop == "PLAY_COST": noun = "cenu zahrání"
            elif prop == "MOVE_LIMIT_PER_OWNER_TURN": noun = "počet pohybů za tah"
            else: noun = "počet pohybů vlastníka za tah"
            if op == "+=": return f"{target_cz} zvýší {noun} o {render_expr(right)}"
            if op == "-=": return f"{target_cz} sníží {noun} o {render_expr(right)}"
            return f"{target_cz} nastaví {noun} na {render_expr(right)}"
    return None


def render_effect(statement: str) -> str:
    statement = statement.strip()
    if not statement:
        return ""
    assignment = render_assignment(statement)
    if assignment:
        return assignment
    # FOR EACH ... : body
    # Most common aura loop: each card/unit with a named subtype gets a stat bonus.
    m = re.match(r'^FOR EACH\s+([A-Za-z_][A-Za-z0-9_]*)\s+IN\s+(.+?)\s+WHERE\s+TAG\(\1,\s*("(?:\\.|[^"\\])*")\):\s*\1\.(?:PERMANENT_)?STATS\s*\+=\s*\(\s*([^,]+)\s*,\s*([^)]+)\s*\)$', statement, re.S)
    if m:
        var, selector, tag, atk, deff = m.groups()
        sel = render_expr(selector)
        subject = "každá karta na bojišti" if "FIELD" in selector else "každá karta"
        return f'{subject} typu „{unquote(tag)}“ získá {render_expr(atk)} k útoku a {render_expr(deff)} k obraně'
    # Generic FOR EACH ... : body
    m = re.match(r'^FOR EACH\s+([A-Za-z_][A-Za-z0-9_]*)\s+IN\s+(.+?):\s*(.+)$', statement, re.S)
    if m:
        var, selector, body = m.groups()
        sel, predicate = split_once_top(selector, " WHERE ")
        subj = "každá " + render_expr(sel)
        if predicate is not None:
            subj += " splňující podmínku, že " + render_condition(predicate)
        body_cz = render_effect(body)
        return subj + " " + body_cz
    # CHOOSE form. The Czech wording is a regular noun phrase, not a token dump.
    m = re.match(r'^CHOOSE\s+(\d+)\s+([A-Za-z_][A-Za-z0-9_]*)\s+IN\s+(.+?)(?:\s+WHERE\s+(.+))?$', statement, re.S)
    if m:
        count, var, selector, pred = m.groups()
        amount = "jednu" if int(count) == 1 else str(count)
        known = {
            "OPPONENT.UNITS": "jednotku soupeře",
            "OWNER.UNITS": "jednotku vlastníka",
            "OWNER.BUILDINGS": "stavbu vlastníka",
            "OPPONENT.BUILDINGS": "stavbu soupeře",
            "OWNER.ACTIVE_UNITS": "aktivní jednotku vlastníka",
            "OWNER.FIELD.CARDS": "kartu z vlastního bojiště",
            "OPPONENT.FIELD.CARDS": "kartu ze soupeřova bojiště",
        }
        obj = known.get(selector, "kartu z množiny " + render_expr(selector))
        text = "vyber " + amount + " " + obj
        if pred:
            pm = re.fullmatch(r'([A-Za-z_][A-Za-z0-9_]*)\.ENERGY_VALUE\s*<=\s*(.+)', pred)
            if pm:
                text += ", jejíž energetická hodnota je nejvýše " + render_expr(pm.group(2))
            else:
                text += ", která splňuje podmínku, že " + render_condition(pred)
        return text
    # Simple commands / functions.
    m = re.match(r'^([A-Za-z_][A-Za-z0-9_]*)\((.*)\)$', statement, re.S)
    if m:
        name, inside = m.groups()
        args = split_top(inside, (",",)) if inside.strip() else []
        if name in ("KILL", "DESTROY", "SACRIFICE", "REMOVE_FROM_GAME") and args:
            verb = {"KILL":"zabij", "DESTROY":"znič", "SACRIFICE":"obětuj", "REMOVE_FROM_GAME":"odstraň ze hry"}[name]
            obj = args[0].strip()
            obj_cz = {"u":"vybranou jednotku", "b":"vybranou stavbu", "c":"vybranou kartu"}.get(obj, render_expr(obj))
            return verb + " " + obj_cz
        if name == "WIN": return "vlastník okamžitě vyhrává"
        if name == "DRAW": return "vlastník si lízne " + (render_expr(args[0]) if args else "jednu") + " karet"
        if name == "PAY_ENERGY": return "vlastník zaplatí " + (render_expr(args[0]) if args else "") + " energie"
        if name == "SHUFFLE": return "zamíchej " + (render_expr(args[0]) if args else "balíček")
        if name == "PREVENT_DEATH": return "tato karta nemůže zemřít příčinou tohoto útoku"
        if name == "CANNOT_ATTACK": return render_expr(args[0] if args else "SELF") + " nemůže útočit"
        if name == "INDESTRUCTIBLE": return render_expr(args[0] if args else "SELF") + " nelze zničit"
        if name == "INVINCIBLE": return render_expr(args[0] if args else "SELF") + " je neporazitelná"
        if name == "PLAY":
            card = render_expr(args[0]) if args else "kartu"
            params = { }
            for a in args[1:]:
                k, v = split_once_top(a, "=")
                if v is not None: params[k.strip()] = v.strip()
            phrase = "zahraj " + card
            if "AT" in params: phrase += " na " + render_expr(params["AT"])
            if params.get("STATE") == "ACTIVE": phrase += " a aktivuj ji"
            return phrase
        if name == "SEARCH_AND_SHUFFLE":
            deck = render_expr(args[0]) if args else "balíček"
            filt = render_expr(args[1]) if len(args) > 1 else "požadovanou kartu"
            return "vyhledej " + filt + " v " + deck + " a potom balíček zamíchej"
        # Generic deterministic descriptive form; identifiers are not emitted as code.
        return "proveď operaci „" + name.replace('_', ' ').lower() + "“" + (" pro " + ", ".join(render_expr(a) for a in args) if args else "")
    # Special commands
    if statement == "WIN": return "vlastník okamžitě vyhrává"
    if statement.startswith("MAY(") and statement.endswith(")"):
        inner = statement[4:-1]
        return "vlastník může " + render_effect(inner)
    # Fallback turns a raw identifier into readable words rather than all-caps syntax.
    if re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', statement):
        return statement.replace('_', ' ').lower()
    return "proveď: " + render_expr(statement)


EVENT_PREFIXES = {
    "OWNER_TURN_START": "Na začátku tahu vlastníka",
    "OWNER_TURN_END": "Na konci tahu vlastníka",
    "OPPONENT_TURN_END": "Na konci tahu soupeře",
    "OWNER_DRAW_STEP": "Při lízání karet vlastníkem",
    "PLAY(SELF)": "Při zahrání této karty",
    "ACTIVATE(SELF)": "Při aktivaci této karty",
    "ACTIVATE_ABILITY(SELF)": "Při použití schopnosti této karty",
    "DEATH(SELF)": "Při smrti této karty",
    "KILL(killer=SELF, target=t)": "Když tato karta zabije jinou kartu",
    "BUILDING_COMPLETED(any_owner)": "Při dokončení stavby",
    "MOVE(SELF)": "Při pohybu této karty",
    "ATTACKED(SELF)": "Při napadení této karty",
    "ATTACK_BUILDING(SELF)": "Když tato karta zaútočí na stavbu",
    "ANY_PLAYER_LIFE_LOST": "Když kterýkoli hráč ztratí životy",
    "OWNER_PAY_ENERGY(1)": "Při zaplacení jedné energie vlastníkem",
    "ON_NEXT_OPPONENT_TURN": "Na začátku příštího tahu soupeře",
}
EVENT_PREFIXES_REV = {v: k for k, v in EVENT_PREFIXES.items()}


def render_event_prefix(event: str) -> str:
    event = event.strip()
    if event in EVENT_PREFIXES:
        return EVENT_PREFIXES[event]
    m = re.fullmatch(r"DEATH\((.+)\)", event)
    if m:
        return "Při smrti " + render_expr(m.group(1))
    m = re.fullmatch(r"MOVE\((.+)\)", event)
    if m:
        return "Při pohybu " + render_expr(m.group(1))
    m = re.fullmatch(r"PLAY\((.+)\)", event)
    if m:
        return "Při zahrání " + render_expr(m.group(1))
    m = re.fullmatch(r"ACTIVATE\((.+)\)", event)
    if m:
        return "Při aktivaci " + render_expr(m.group(1))
    return "Při události „" + event.replace("_", " ").lower() + "“"


def parse_event_prefix(text: str) -> str:
    text = text.strip()
    if text in EVENT_PREFIXES_REV:
        return EVENT_PREFIXES_REV[text]
    m = re.fullmatch(r"Při smrti (.+)", text)
    if m: return "DEATH(" + parse_expr(m.group(1)) + ")"
    m = re.fullmatch(r"Při pohybu (.+)", text)
    if m: return "MOVE(" + parse_expr(m.group(1)) + ")"
    m = re.fullmatch(r"Při zahrání (.+)", text)
    if m: return "PLAY(" + parse_expr(m.group(1)) + ")"
    m = re.fullmatch(r"Při aktivaci (.+)", text)
    if m: return "ACTIVATE(" + parse_expr(m.group(1)) + ")"
    m = re.fullmatch(r"Při události „(.+?)“", text)
    if m: return m.group(1).upper().replace(" ", "_")
    raise ValueError("Neznámý okamžik spuštění: " + text)


def _render_ability_generic(code: str) -> str:
    src = code.strip()
    if not src:
        return ""
    if src.startswith("PLAY_IF "):
        cond = src[len("PLAY_IF "):].strip()
        return "Tuto kartu lze zahrát jen tehdy, když " + render_condition(cond) + "."
    # AURA WHILE condition => effects
    if src.startswith("AURA WHILE "):
        left, body = split_once_top(src, " => ")
        if body is None:
            raise ValueError("U aury chybí šipka =>.")
        cond = left[len("AURA WHILE "):].strip()
        return "Dokud " + render_condition(cond) + ", " + render_effects(body) + "."
    if src.startswith("WHILE "):
        left, body = split_once_top(src, " => ")
        if body is None:
            raise ValueError("U trvalého účinku chybí šipka =>.")
        cond = left[len("WHILE "):].strip()
        return "Po dobu, kdy " + render_condition(cond) + ", " + render_effects(body) + "."
    if src.startswith("ON "):
        left, body = split_once_top(src, " => ")
        if body is None:
            raise ValueError("U spouštěné schopnosti chybí šipka =>.")
        head = left[3:].strip()
        event, cond = split_once_top(head, " IF ")
        prefix = render_event_prefix(event)
        if cond is not None:
            prefix += ", pokud " + render_condition(cond)
        return prefix + ": " + render_effects(body) + "."
    # Parenthesized conjunction of independent abilities.
    parts = split_top(src, (" AND ",))
    if len(parts) > 1:
        return " a zároveň ".join(_render_ability_generic(p.strip().strip("()")) for p in parts)
    return render_effects(src) + ("." if not src.endswith(".") else "")


def render_effects(body: str) -> str:
    stmts = split_top(body, (";",))
    return "; potom ".join(render_effect(s) for s in stmts)

# ---------------------------------------------------------------------------
# Inverse parser for canonical Czech sentences
# ---------------------------------------------------------------------------
def parse_assignment_cz(text: str) -> str:
    text = text.strip()
    patterns = [
        (r'^soupeř ztrácí (.+?) (?:život|životy|životů)$', 'OPPONENT.LIFE -= {}'),
        (r'^soupeř získává (.+?) (?:život|životy|životů)$', 'OPPONENT.LIFE += {}'),
        (r'^vlastník ztrácí (.+?) (?:život|životy|životů)$', 'OWNER.LIFE -= {}'),
        (r'^vlastník získává (.+?) (?:život|životy|životů)$', 'OWNER.LIFE += {}'),
        (r'^vlastník ztrácí (.+?) (?:energii|energie|energií)$', 'OWNER.ENERGY -= {}'),
        (r'^vlastník získává (.+?) (?:energii|energie|energií)$', 'OWNER.ENERGY += {}'),
        (r'^vlastník získává (.+?) (?:energii|energie|energií) pro stavby$', 'OWNER.BUILDING_ENERGY += {}'),
        (r'^vlastník ztrácí (.+?) (?:energii|energie|energií) pro stavby$', 'OWNER.BUILDING_ENERGY -= {}'),
    ]
    for pat, fmt in patterns:
        m = re.fullmatch(pat, text)
        if m:
            return fmt.format(parse_expr(m.group(1)))
    # Stat bonuses generated by render_assignment
    m = re.fullmatch(r'(.+?) se může pohnout až (.+?)× za tah', text)
    if m:
        target, count = m.groups()
        return f"{parse_expr(target)}.MOVE_LIMIT_PER_OWNER_TURN = {parse_expr(count)}"
    m = re.fullmatch(r'(.+?) (trvale )?získá (.+?) k útoku a (.+?) k obraně', text)
    if m:
        target, perm, atk, deff = m.groups()
        target_code = parse_expr(target)
        prop = "PERMANENT_STATS" if perm else "STATS"
        return f"{target_code}.{prop} += ({parse_expr(atk)}, {parse_expr(deff)})"
    m = re.fullmatch(r'(.+?) zvýší (útok|obranu|cenu zahrání|počet pohybů za tah|počet pohybů vlastníka za tah) o (.+)', text)
    if m:
        target, prop, value = m.groups()
        propcode = {"útok":"ATK", "obranu":"DEF", "cenu zahrání":"PLAY_COST", "počet pohybů za tah":"MOVE_LIMIT_PER_OWNER_TURN", "počet pohybů vlastníka za tah":"MOVE_ACTIONS_PER_TURN"}[prop]
        return f"{parse_expr(target)}.{propcode} += {parse_expr(value)}"
    m = re.fullmatch(r'(.+?) sníží (útok|obranu|cenu zahrání|počet pohybů za tah|počet pohybů vlastníka za tah) o (.+)', text)
    if m:
        target, prop, value = m.groups()
        propcode = {"útok":"ATK", "obranu":"DEF", "cenu zahrání":"PLAY_COST", "počet pohybů za tah":"MOVE_LIMIT_PER_OWNER_TURN", "počet pohybů vlastníka za tah":"MOVE_ACTIONS_PER_TURN"}[prop]
        return f"{parse_expr(target)}.{propcode} -= {parse_expr(value)}"
    raise ValueError("Neznámý účinek: " + text)


def parse_effect_cz(text: str) -> str:
    text = text.strip()
    # Canonical subtype aura, with alpha-normalized variable names.
    m = re.fullmatch(r'každá karta na bojišti typu „(.+?)“ získá (.+?) k útoku a (.+?) k obraně', text)
    if m:
        tag, atk, deff = m.groups()
        return 'FOR EACH c IN ALL.FIELD.CARDS WHERE TAG(c, ' + quote(tag) + '): c.STATS += (' + parse_expr(atk) + ', ' + parse_expr(deff) + ')'
    # Canonical choice phrases.
    m = re.fullmatch(r'vyber jednu jednotku soupeře, jejíž energetická hodnota je nejvýše (.+)', text)
    if m:
        return 'CHOOSE 1 u IN OPPONENT.UNITS WHERE u.ENERGY_VALUE <= ' + parse_expr(m.group(1))
    if text == 'vyber jednu jednotku vlastníka': return 'CHOOSE 1 u IN OWNER.UNITS'
    if text == 'vyber jednu aktivní jednotku vlastníka': return 'CHOOSE 1 u IN OWNER.ACTIVE_UNITS'
    if text == 'vyber jednu stavbu vlastníka': return 'CHOOSE 1 b IN OWNER.BUILDINGS'
    try:
        return parse_assignment_cz(text)
    except ValueError:
        pass
    # Command phrases
    for phrase, name in (("zabij ", "KILL"), ("znič ", "DESTROY"), ("obětuj ", "SACRIFICE"), ("odstraň ze hry ", "REMOVE_FROM_GAME")):
        if text.startswith(phrase):
            obj = text[len(phrase):].strip()
            obj = {"vybranou jednotku":"u", "vybranou stavbu":"b", "vybranou kartu":"c"}.get(obj, obj)
            return name + "(" + parse_expr(obj) + ")"
    if text == "vlastník okamžitě vyhrává": return "WIN"
    if text == "tato karta nemůže zemřít příčinou tohoto útoku": return "PREVENT_DEATH(SELF, CAUSE=THIS_ATTACK)"
    m = re.fullmatch(r'(.+?) nemůže útočit', text)
    if m: return "CANNOT_ATTACK(" + parse_expr(m.group(1)) + ")"
    m = re.fullmatch(r'(.+?) nelze zničit', text)
    if m: return "INDESTRUCTIBLE(" + parse_expr(m.group(1)) + ")"
    m = re.fullmatch(r'(.+?) je neporazitelná', text)
    if m: return "INVINCIBLE(" + parse_expr(m.group(1)) + ")"
    m = re.fullmatch(r'vlastník si lízne (.+?) karet', text)
    if m: return "DRAW(" + parse_expr(m.group(1)) + ")"
    m = re.fullmatch(r'vlastník zaplatí (.+?) energie', text)
    if m: return "PAY_ENERGY(" + parse_expr(m.group(1)) + ")"
    m = re.fullmatch(r'zamíchej (.+)', text)
    if m: return "SHUFFLE(" + parse_expr(m.group(1)) + ")"
    m = re.fullmatch(r'zahraj (.+?)(?: na (.+?))?(?: a aktivuj ji)?', text)
    if m and not text.startswith("zahraj kartu"):
        args = [parse_expr(m.group(1))]
        if m.group(2): args.append("AT=" + parse_expr(m.group(2)))
        if text.endswith("a aktivuj ji"): args.append("STATE=ACTIVE")
        return "PLAY(" + ", ".join(args) + ")"
    m = re.fullmatch(r'vlastník může (.+)', text)
    if m: return "MAY(" + parse_effect_cz(m.group(1)) + ")"
    m = re.fullmatch(r'vyhledej (.+?) v (.+?) a potom balíček zamíchej', text)
    if m:
        # Pattern only when expressions are single known phrases.
        return "SEARCH_AND_SHUFFLE(" + parse_expr(m.group(2)) + ", " + parse_expr(m.group(1)) + ")"
    raise ValueError("Tento český účinek neumím převést zpět: " + text)


def parse_effects_cz(text: str) -> str:
    # Semicolon + "potom" is the canonical statement separator.
    pieces = re.split(r'; potom ', text)
    return "; ".join(parse_effect_cz(p) for p in pieces)


def _parse_ability_generic(czech: str) -> str:
    src = czech.strip().rstrip(". ")
    m = re.fullmatch(r'Tuto kartu lze zahrát jen tehdy, když (.+)', src, re.S)
    if m:
        return "PLAY_IF " + parse_condition_cz(m.group(1))
    m = re.fullmatch(r'Dokud (.+?), (.+)', src, re.S)
    if m:
        cond, effects = m.groups()
        return "AURA WHILE " + parse_condition_cz(cond) + " => " + parse_effects_cz(effects)
    m = re.fullmatch(r'Po dobu, kdy (.+?), (.+)', src, re.S)
    if m:
        cond, effects = m.groups()
        return "WHILE " + parse_condition_cz(cond) + " => " + parse_effects_cz(effects)
    # Triggered abilities use a short event phrase followed by a colon.
    m = re.fullmatch(r'(.+?)(?:, pokud (.+?))?: (.+)', src, re.S)
    if m:
        prefix, cond, effects = m.groups()
        event = parse_event_prefix(prefix)
        if cond is not None:
            event += " IF " + parse_condition_cz(cond)
        return "ON " + event + " => " + parse_effects_cz(effects)
    # Simple one-effect phrase.
    return parse_effects_cz(src)


def parse_condition_cz(text: str) -> str:
    text = text.strip()
    atom_rev = {
        "je tato karta aktivní": "SELF.ACTIVE",
        "je tato karta neaktivní": "SELF.INACTIVE",
        "je tato karta na bojišti": "SELF.ON_FIELD",
        "tato karta je aktivní": "SELF.ACTIVE",
        "tato karta je neaktivní": "SELF.INACTIVE",
        "je tah vlastníka": "OWNER.TURN",
        "je tah soupeře": "OPPONENT.TURN",
        "vlastník má alespoň jednu jednotku": "EXISTS(OWNER.UNITS)",
        "vlastník má alespoň jednu aktivní jednotku": "EXISTS(OWNER.ACTIVE_UNITS)",
    }
    if text in atom_rev: return atom_rev[text]
    m = re.fullmatch(r'na vlastním bojišti je aktivní karta „(.+?)“', text)
    if m: return 'EXISTS(OWNER.FIELD.CARDS WHERE NAME = ' + quote(m.group(1)) + ' AND ACTIVE)'
    m = re.fullmatch(r'na soupeřově bojišti je aktivní karta „(.+?)“', text)
    if m: return 'EXISTS(OPPONENT.FIELD.CARDS WHERE NAME = ' + quote(m.group(1)) + ' AND ACTIVE)'
    m = re.fullmatch(r'na bojišti je aktivní karta „(.+?)“', text)
    if m: return 'EXISTS(ALL.FIELD.CARDS WHERE NAME = ' + quote(m.group(1)) + ' AND ACTIVE)'
    m = re.fullmatch(r'existuje (.+?), pro kterou platí, že (.+)', text)
    if m:
        return "EXISTS(" + parse_expr(m.group(1)) + " WHERE " + parse_condition_cz(m.group(2)) + ")"
    return parse_expr(text)


# Exact entries from the user's 143 supplied ability pairs. Their Czech side is
# retained as a canonical natural-language sentence, and maps back one-to-one.
KNOWN_ABILITY_PAIRS = [
    ('ON OWNER_TURN_START IF SELF.ACTIVE => OPPONENT.LIFE -= 5', 'Za každé započnuté kolo, které je tato jednotka aktivována ztrácí soupeř 5 životů.'),
    ('AURA WHILE SELF.ACTIVE => FOR EACH u IN ADJACENT_ORTHOGONAL(SELF).UNITS: u.STATS += (+2, 0) WHILE ADJACENT(u, SELF)', 'Každá jednotka vedle této získává (+2, 0) bonus, dokud je vedle této jednotky.'),
    ('AURA WHILE SELF.ACTIVE => SELF.ATK += 2 * ROWS_BETWEEN(SELF, OWNER.CITY); SELF.DEF += 0', 'Útok této jednotky je závislý na její vzdálenosti od tvého města. Každý řádek, který ji odděluje od tvého města ji přidává (+2, 0) (město 0, první 2...)'),
    ('ON OWNER_TURN_START => MAY(SKIP_OWNER_TURN(EXCEPT=ENERGY_DISTRIBUTION)); IF SKIPPED THEN SELF.PERMANENT_STATS += (+5, +1)', 'Na začátku kola můžeš své kolo dobrovolně přeskočit (vyjma distribuce energie) a tato jednotka získává (+5, +1) bonus (za každé přeskočení).'),
    ('WHILE SELF.ON_FIELD => SELF.MOVE_LIMIT_PER_OWNER_TURN = 3', 'Tato jednotka se může hýbat až o tři pole za jendo kolo'),
    ('ON OWNER_TURN_START IF SELF.ACTIVE => OWNER.RESTRICTED_ENERGY[ TAG("Filozofie") ] += 1', 'Každé kolo dostáváš o jednu energii navíc pro hraní karet typu (Filozofie)'),
    ('ON PLAY(SELF) => FOR EACH u IN OWNER.UNITS: u.STATS += (+4, 0) UNTIL OWNER_TURN_END', 'Do konce tohoto kola mají všechny tvé jednotky (+4, 0) bonus'),
    ('ON PLAY(SELF) => CHOOSE 1 u IN OPPONENT.UNITS WHERE u.ENERGY_VALUE <= 1; KILL(u); OWNER.LIFE -= 3', 'Zabij jednu jednotku, jejíž energetická hodnota je nanejvýš 1 a ztrácíš 3 životy.'),
    ('ON PLAY(SELF) => CHOOSE 1 u IN OWNER.UNITS; SET_STATS(u, ATK=u.ATK + u.DEF, DEF=0, UNTIL=DEATH(u))', 'Vyber si jednu svou jednotku její útok nechť je roven součtu jejího útoku a obrany a její obrana je nulová. Tento efekt trvá dokud jednotka žije.'),
    ('ON KILL(killer=SELF, target=t) => OPPONENT.LIFE -= (t.ATK + t.DEF)', 'Pokud tato jednotka zabije jinou, soupeř ztrácí počet životů roven součtu útoku a obrany mrtvé jednotky.'),
    ('ON BUILDING_COMPLETED(any_owner) => SELF.PERMANENT_STATS += (+4, 0)', 'Kdykoliv je dostavěna stavba (tvoje nebo soupeřova) tato jednotka získává (+4, 0)'),
    ('PLAY_IF SACRIFICE_SET(OWNER.UNITS WHERE TAG("Filozofie"), SUM(ENERGY_VALUE)=4, CONSUME=true)', 'Tuto jednotku můžeš pouze zahrát když spalíš jednotky typu (Filozofie) v energetické hodnotě rovné čtyrem.'),
    ('WHILE EXISTS(OWNER.FIELD.CARDS WHERE NAME = "Malé červené autíčko" AND ACTIVE) => THAT_CARD.MOVE_LIMIT_PER_OWNER_TURN = 3', 'Karta Malé červené autíčko může za jeden tah vykonat až tři pohyby.'),
    ('ON OWNER_TURN_START IF SELF.ACTIVE AND EXISTS(OWNER.UNITS) => SACRIFICE(CHOOSE 1 OWNER.ACTIVE_UNITS); OWNER.ENERGY += 2', 'Na začátku každého kola máš o dvě energie více, ale musíš zabít jednu ze svých aktivovaných jednotek. Efekt končí nemáš-li žádnou jednotku.'),
    ('PLAY_IF EXISTS(OWNER.FIELD.CARDS WHERE NAME = "Portál do Fr*ncie" AND ACTIVE)', 'Tuto kartu můžeš zahrát pouze pokud máš aktivovanou kartu Portál do Fr\\*ncie.'),
    ('PLAY_IF EXISTS(OWNER.FIELD.CARDS WHERE NAME = "Portál do Fr*ncie" AND ACTIVE)', 'Tuto kartu můžeš zahrát pouze pokud máš aktivovanou kartu Portál do Fr\\*ncie.'),
    ('PLAY_IF EXISTS(OWNER.FIELD.CARDS WHERE NAME = "Portál do Fr*ncie" AND ACTIVE)', 'Tuto kartu můžeš zahrát pouze pokud máš aktivovanou kartu Portál do Fr\\*ncie.'),
    ('AURA WHILE SELF.ACTIVE => FOR EACH c IN ALL.CARDS WHERE TYPE(c)=UNIT AND TAG(c, "Francouz"): c.PLAY_COST -= 1', 'Všechny jednotky typu Francouz stojí o 1 energii méně.'),
    ('ON SACRIFICE(SELF) => CHOOSE_ONE { OWNER.BUILDING_ENERGY += 1; CHOOSE 1 c IN OWNER.CARDS WHERE TAG(c, "Francouz"); c.PERMANENT_STATS += (+3, +1) }', 'Tuto kartu můžeš zabít a buď získat jednu energii na stavby anebo přidat jedné své kartě typu Francouz dát bonus (+3,+1)'),
    ('ON OWNER_TURN_START => MAY(PAY x OWNER.ENERGY; KILL_SET(OPPONENT.FIELD.CARDS, SUM(IF ENERGY_VALUE=0 THEN 1 ELSE ENERGY_VALUE) = x))', 'Na začátku kola můžeš utratit libovolný počet energií a zabít soupeřovy karty se součtem těchto počtů energií (0 energetivké karty se počítají jako 1 energetické)'),
    ('ON OWNER_PAY_ENERGY(1) => GRANT_ATTACK_SEQUENCE(SELF, ATTACKS_THIS_TURN=3, THEN_GRANT=1_MOVE_FOR_ANOTHER_UNIT)', 'Když použiješ jednu energii, tato jednotka může útočit třikrát totéž kolo (i po třech útocích ti zbyde jeden pohyb pro další jednotku).'),
    ('ON ATTACK_BUILDING(SELF) => PREVENT_DEATH(SELF, CAUSE=THIS_ATTACK)', 'Tato jednotka neumírá, když zaútočí na stavbu.'),
    ('AURA WHILE SELF.ACTIVE => CHOOSE_ONE_MAX(OWNER.UNITS, BY=EUCLIDEAN_DISTANCE(unit, SELF)).STATS += (+3, +3)', 'Nejvzdálenější přátelská jednotka od této stavby dostává (+3, +3)'),
    ('WHILE SELF.ACTIVE => OWNER.MOVE_ACTIONS_PER_TURN += 2', 'V rácmi svého kola máš 4 volné pohyby místo 2.'),
    ('(AURA WHILE SELF.ACTIVE => FOR EACH c IN ALL.CARDS WHERE TYPE(c) IN {UNIT, BUILDING}: c.PLAY_COST += 1) AND (ON OWNER_TURN_START IF SELF.ACTIVE => OWNER.ENERGY += 2)', 'Všechny stavby a jednotky stojí o +1 energie víc k dokončení, ale na začátku každého kola dostáváš o +2 energie navíc.'),
    ('AURA WHILE SELF.ACTIVE => LET n = COUNT(OWNER.UNITS WHERE SIDE=OPPONENT); FOR EACH u IN OWNER.UNITS WHERE SIDE=OPPONENT: u.DEF += 2 * n', 'Každá tvoje jednotka na soupeřově straně získává bonus na obranu roven dvojnásobku počtu tvých jednotek na soupeřově straně.'),
    ('ON DEATH(SELF) => OWNER.LIFE -= 6', 'Když tato jednotka zemře ztrácíš 6 životů.'),
    ('ON DEATH(SELF) => SEARCH_AND_SHUFFLE(OWNER.DRAW_PILE, TAG("Perníková armáda") AND ENERGY_VALUE < SELF.ENERGY_VALUE) AS c; PLAY(c, AT=SELF.POS, STATE=ACTIVE)', 'Pokud je tato jednotka zabita, tak můžeš na její místo zahrát libovolnou jedotku typu (Perníková Armáda) nižší energetické hodnoty ze svého lízacího balíčku.'),
    ('PLAY_IF DESTINATION IN OWNER.FIELD; WHILE SELF.ON_FIELD => CANNOT_ATTACK(SELF); MOVE_RULE(SELF, DESTINATION=ANY_BOARD_SQUARE, COST=1_MOVE)', 'Tato karta nemůže útočit, ale může se libovolně pohybovat po poli (kamkoliv v rámci jednoho pohybu). Tato karta ovšem musí být vždy zahrána na tvoji stranu bojiště.'),
    ('ON KILL(killer=SELF, target=t) IF TYPE(t)=UNIT => SELF.PERMANENT_STATS += (+3, +3); ALLOW_ATTACK_TARGETS(SELF, OWNER.UNITS)', 'Za každou jednotku, kterou tato jednotka zabije dostává tato jednotka (+3,+3) bonus, tato jednotka může zabíjet i tvé jednotky.'),
    ('ON DEATH(SELF) => OWNER.ENERGY_RESERVE += 1; AVAILABLE_AT=NEXT_OWNER_TURN', 'Když tato jednotka zemře získáváš 1 energii (přenáší se do tvého dalšího kola)'),
    ('ON DEATH(c) IF TAG(c, "Perník") => MAY(SEARCH_AND_SHUFFLE(OWNER.DRAW_PILE, TAG("Perník")) AS x; PLAY(x, AT=CHOOSE(OWNER.FIELD.EMPTY_SQUARES), STATE=ACTIVE))', 'Pokaždé, když zmeře karta typu (Perník) můžeš ze svého balíčku zahrát a aktivovat libovolnou kartu (Perník) na svoje bojiště.'),
    ('ON ACTIVATE(SELF) => DESTROY(CHOOSE 1 OWNER.BUILDINGS AS b); OPPONENT.ENERGY += 4 * ENERGY_VALUE(b)', 'Znič jednu svou stavbu a dáváš soupeři čtyřnásbek energetické hodnoty této stavby.'),
    ('ON OWNER_PAY_ENERGY(1) IF SELF.ACTIVE => SEARCH_AND_SHUFFLE(OWNER.DRAW_PILE, TAG("Perníkový voják")) AS c; PLAY(c, AT=CHOOSE(ADJACENT_EMPTY_SQUARES(SELF)), STATE=ACTIVE)', 'Můžeš utratit jednu energii a vybrat Perníkového vojáka ze svého lízacího balíčku a zahrát ji kamkoliv vedle této karty zcela aktivovanou.'),
    ('AURA WHILE SELF.ACTIVE => FOR EACH c IN ALL.FIELD.CARDS WHERE TAG(c, "Perník"): c.STATS += (+3, +1)', 'Každá karta typu Perník dostává (+3, +1) bonus'),
    ('ON OPPONENT_UNIT_MOVES_INTO(ADJACENT_ORTHOGONAL(SELF)) IF NAME(SELF)="Papež Bestie I." => KILL(SELF)', 'Pokud se soupeřova jedntoka pohne vedle této, tak Papež Bestie I. umírá.'),
    ('PLAY_IF COUNT(ALL.FIELD.CARDS WHERE TAG("Kroužek")) = COUNT(ALL.FIELD.CARDS WHERE TAG("Křížek")) - 1', 'Tuto kartu můžeš zahrát pouze pokud je na poli právě o jeden kroužek méně než křížků.'),
    ('PLAY_IF COUNT(ALL.FIELD.CARDS WHERE TAG("Kroužek")) = 0 OR COUNT(ALL.FIELD.CARDS WHERE TAG("Kroužek")) = COUNT(ALL.FIELD.CARDS WHERE TAG("Křížek"))', 'Tuto kartu můžeš zahrát buď není-li ždáná karta typu kroužek na poli nebo pokud je na poli právě teďstejný počet kroužků jako Křížků'),
    ('WHILE SELF.ACTIVE => MAY(SACRIFICE_UP_TO(3, OWNER.FIELD.CARDS WHERE TAG("Symbol")) AS s; LET n=COUNT(s); KILL(CHOOSE 1 OPPONENT.UNITS WHERE ENERGY_VALUE=n))', 'Je-li tato jednotka aktivovaná, tak můžeš zabít až tři své karty typu Symbol a následně zabít libovolnou soupeřovu jednotku s energetickou hodnotou rovné počtu karet, které jsi zabil.'),
    ('ON ACTIVATE_ABILITY(SELF) => SACRIFICE(SELF); AUTOTAP(CHOOSE 3 OWNER.CARDS_FROM_ANY_OWN_DECK WHERE TAG("Symbol"))', 'Zabij tuto kartu a autotapni 3 karty typu (Symbol) z libovolného svého balíčku.'),
    ('ON OWNER_TURN_START => OWNER.ENERGY += FLOOR(COUNT(OWNER.FIELD.CARDS WHERE TAG("Symbol")) / 3)', 'Na začátku kola dostáváš za každé tvé tři karty typu symbol jednu energii.'),
    ('ON OWNER_TURN_END => OPPONENT.LIFE -= 2 * COUNT(OWNER.FIELD.CARDS WHERE TAG("Symbol") AND ACTIVE)', 'Za každou kartu typu symbol, kterou máš aktivovanou na konci tvého kola ztrácí soupeř 2 životy.'),
    ('ON ACTIVATE_ABILITY(SELF) => CHOOSE n >= 0; SACRIFICE(n OWNER.FIELD.CARDS WHERE TAG("Symbol")); OPPONENT.LIFE -= 3 * n', 'Zabij libovolný počet karet typu Symbol a uděl soupeři 3krát počet karet, které jsi zabil.'),
    ('AURA WHILE SELF.ACTIVE => FOR EACH u IN ALL.UNITS WHERE NOT TAG(u, "Pišk"): u.STATS += (-1, -1)', 'Všechny jedntoky, které nejsou typu Pišk dostávají (-1, -1) penaltu.'),
    ('ON ACTIVATE_ABILITY(SELF) IF COUNT(ALL.FIELD.CARDS WHERE TAG("Křížek"))=1 AND COUNT(ALL.FIELD.CARDS WHERE TAG("Kolečko"))=0 => KILL(THE_ONLY_CARD(TAG("Křížek"))); OPPONENT.LIFE -= 5; OWNER.LIFE += 5', 'Pokud je na poli pouze jeden Křížek a ždáné Kolečko, tak ho zabij a tvůj soupeř ztrácí 5 životů a ty je získáváš.'),
    ('ON PLAY(SELF) => CHOOSE 1 e IN OWNER.HAND WHERE TYPE(e)=EVENT AND TAG(e, "Hra Pišku") AND INSTANT; PLAY(e, RESOLVE_NOW=true, ATTACH_TO=SELF, REMAIN_ATTACHED=true); WHILE SELF.ON_FIELD MAY(PAY_ENERGY(2); RESOLVE(e))', 'S touto kartou zahraj libovolnou instatní události typu Hra Pišku. Tato událost se aktivuje, ale zůstává společně s touto kartou trvale. Můžeš utratit dvě energie, abys takto uschovanou událost kdykoliv aktivoval.'),
    ('ON OWNER_TURN_START IF SELF.ACTIVE => MAY(PAY x OWNER.ENERGY; REPEAT x TIMES CHOOSE_ONE { OPPONENT.LIFE -= 6; OPPONENT.ENERGY -= 1 ON_NEXT_OPPONENT_TURN })', 'Je-li tato jednotka aktivovaná, tak můžeš na začátku svého kola utratit libovolný počet energií. Za každou utracenou energii může soupeř buď ztratit 6 životů, anebo 1 energii v jeho tahu.'),
    ('ON ACTIVATE_ABILITY(SELF) => SACRIFICE(SELF); SEARCH_AND_SHUFFLE(OWNER.DRAW_PILE, TYPE IN {UNIT, BUILDING, EVENT}) AS c; PLAY(c, AT=SELF.POS, STATE=AUTOTAPPED)', 'Zabij tuto kartu a zahraj na její místo jakoukoliv (stavba, jedntoka, událost) kartu ze svého lízacího balíčku, která bude autotaplá.'),
    ('ON DEATH(SELF) IF KILLER=OPPONENT => CHOOSE 1 b IN OPPONENT.BUILDINGS; IF EXISTS(b) THEN DESTROY(b) ELSE OPPONENT.LIFE -= 25', 'Když tuto jednotku zabije tvůj soupeř, tak si musí vybrat jednu svou stavbu, kterou musí zničit. Pokud nemá žádnou stavbu tak ztrácí 25 životů.'),
    ('ON KILL(killer=SELF, target=any_card) => SELF.PERMANENT_STATS += (-5, 0); CANNOT_DAMAGE_PLAYER(SELF)', 'Pokaždé když tato jednotka nekoho zabije dostává (-5, 0) penaltu. Tato jedntoka nemůže soupeři ubírat životy.'),
    ('ON OWNER_DRAW_STEP => MAY(REPLACE_DRAW(2, CHOOSE 1 OWNER.GRAVEYARD))', 'V rácmi lízání karet si můžeš vybrat libovolnou kartu ze hřbitova místo lízání dvou z lízacího balíčku.'),
    ('ON OWNER_PAY_ENERGY(1) => MAY(MOVE(CHOOSE 1 OPPONENT.UNITS, TO=CHOOSE_LEGAL_SQUARE))', 'Pokud utratíš jednu energii můžeš pohnout soupeřovou jedntokou.'),
    ('PLAY_IF TIMING=OWNER_TURN_START; ON PLAY(SELF) => DISABLE_ABILITIES(ALL.FIELD.CARDS, DURATION=2_ROUNDS)', 'Všechny schopnosti na dvě kola nefungují (může být použita jen na začátku kola).'),
    ('ON PLAY(SELF) => FOR 3_FULL_ROUNDS FOR EACH c IN ALL.CARDS WHERE TYPE(c)=UNIT: c.PLAY_COST += 1', 'Všechny jednotky (včetně těch již zahraných) stojí o jednu energii více. Efekt této karty vyprchá po 3 kolech.'),
    ('ON PLAY(SELF) => CHOOSE 1 u IN OWNER.UNITS; SET u.INVINCIBLE=true; OWNER.PROTECTED_UNIT=u; MAY_CHANGE_PROTECTED_UNIT_DURING_OWNER_TURN', 'Vyber si jednu svou jednotku a ta je neporazitelná. Tuto jedntoku můžeš libovolně měnit ve svém tahu.'),
    ('ON OWNER_TURN_MAY_ONCE_PER_TURN IF SELF.ON_FIELD => MAY(SELF.PERMANENT_STATS += (-2, -2); SEARCH_AND_SHUFFLE(OWNER.DRAW_PILE, TAG("Symbol")) AS c; PLAY(c, AT=CHOOSE(OWNER.FIELD.EMPTY_SQUARES), STATE=INACTIVE))', 'Jendou za kolo můžeš této kartě dát (-2, -2) penaltu a zahrát kartu typu Symbol ze svého lízacího balíčku již taplou.'),
    ('ON PLAY(SELF) => OWNER.LIFE -= 8; OWNER.ENERGY += 2', 'Ztrácíš 8 životů, ale dostáváš 2 energie.'),
    ('ALLOW_ATTACK_TARGETS(SELF, OWNER.UNITS); ON ATTACK(attacker=SELF, target=u) IF u IN OWNER.UNITS => u.STATS += (+1, +3)', 'Tato jednotka může zaútočit na tvé jednotky, pokud tak udělě, tak jim přidá (+1,+3).'),
    ('ON SACRIFICE(SELF) => FOR EACH u IN CHOOSE_UP_TO(3, OPPONENT.UNITS WHERE POSITION_IN(OWNER.FIELD)): MOVE(u, TO=CHOOSE(EMPTY_SQUARES(OPPONENT.FIELD)))', 'Tuto jednotku můžeš spálit a vybrat si nejvýš tři soupeřovi jednotky na tvém poli a přesunout je kamkoliv na jeho pole'),
    ('AURA WHILE SELF.ACTIVE AND EXISTS(ADJACENT_ORTHOGONAL(SELF).BUILDINGS) => SELF.STATS += (0, +10)', 'Pokud je tato jednotka vedle stavby má (0, +10)'),
    ('ON ATTACK(target=u) IF u IN OWNER.UNITS AND u IN OWNER.FIELD => MAY(SWAP_POSITIONS(u, SELF); REDIRECT_ATTACK_TO(SELF))', 'Pokud jiná jednotka zaútočí na tvoji jednotku na tvém poli můžeš napadenou jednotky prohodit s touto (útok je následně směřován na tuto jednotku).'),
    ('ON OWNER_TURN_START IF SELF.ACTIVE AND SELF.SIDE=OPPONENT_HALF => OWNER.ENERGY += 1', 'Když je tato jednotka na soupeřově bojišti, tak dostáváš na začátku kola o jednu energii navíc.'),
    ('MAY_AT_ANY_TIME WHILE SELF.ON_FIELD => SACRIFICE(SELF); CHOOSE 1 b IN OWNER.BUILDINGS; b.CURRENT_ENERGY += 3', 'Tuto jednotku můžeš kdykoliv spálit a získat tím tři energie na libovolnou stavbu.'),
    ('AURA WHILE SELF.ACTIVE => FOR EACH c IN ALL.CARDS WHERE TYPE(c)=BUILDING AND TAG(c, "Mythos"): c.PLAY_COST -= 1; CULTURE_VALUE(c)=CURRENT_REMAINING_LIFE(c)', 'Každá stavba typu Mythos stojí o jednu energii méně (ne pro účely výhry).'),
    ('WHILE SELF.ACTIVE => INDESTRUCTIBLE(SELF)', 'Tato stvaba je nezničitelná'),
    ('ON OWNER_TURN_START => MAY(SKIP_OWNER_TURN); SET_NEXT_OWNER_TURN_ENERGY_MULTIPLIER(3)', 'Můžeš přeskočit své kolo a v dalším kole dostaneš trojnásobek energie, kterou bys měl dostat.'),
    ('PLAY_IF SACRIFICE(2, OWNER.UNITS) AS COST; ON PLAY(SELF) => COMPLETE_OR_BUILD_BUILDING(MAX_ENERGY_VALUE=5)', 'Pokud chceš zahrát tuto kartu musíš spálit dvě jednotky. Dostav jednu stavbu (max 5 energií).'),
    ('ON SACRIFICE(SELF) => PLAY_BUILDING(ENERGY_VALUE <= 4, AT=SELF.POS, STATE=ACTIVE, COST=UNSPECIFIED)', 'Tuto jednotku můžeš spálit a místo ní postavit plně aktivovanou stavbu stojící nanejvýš čytři energie.'),
    ('ON ACTIVATE_ABILITY(SELF) => MAY(CHOOSE 1 old IN ALL.FIELD.CARDS; LET n=old.ENERGY_VALUE; KILL(old); PAY_ENERGY(1); CHOOSE 1 new IN OWNER.PLAYABLE_CARDS WHERE ENERGY_VALUE=n+1; PLAY(new, AT=old.POS); TRANSFER_ALL_BONUSES(old, new))', 'Můžeš zabít kartu s energetickou hodnotou \\<b> n \\</b> a na její místo zahrát kartu s energetickou hodnotou \\<b> n+1 \\</b> za jednu energii. Takto zahraná karta si ponechává všechny bonusy té předešlé.'),
    ('ON OWNER_TURN_START IF SELF.ACTIVE => OWNER.ENERGY += 1', 'Na začátku kola dostáváš o jednu energii více.'),
    ('ON SACRIFICE(SELF) AND SACRIFICE(b IN OWNER.BUILDINGS) => OWNER.BUILDING_ENERGY += ENERGY_VALUE(SELF) + ENERGY_VALUE(b) + 1', 'Tuto kartu můžeš spálit společně s nějakou stavbou a pak získáváš energii na stavby v hodnotě součtu těchto karet + 1.'),
    ('ON BUILDING_COMPLETED(SELF) => OWNER.WIN', 'Pokud je tato stavba zhotovena, tak vyhráváš.'),
    ('ON ACTIVATE(SELF) => MAY(SEARCH_AND_SHUFFLE(OWNER.DRAW_PILE, TYPE=EVENT) AS e; PLAY(e, RESOLVE_NOW=true))', 'Jakmile je tato karta aktivována, tak můžeš ze svého lízacího balíčku zahrát libovolnou událost.'),
    ('AURA WHILE SELF.ACTIVE => FOR EACH c IN ADJACENT_ORTHOGONAL(SELF) WHERE TAG(c, "Pón"): c.STATS += (+4, -1)', 'Všechny karty typu Pón kolem této karty dostávají (+4,-1) bonus'),
    ('AURA WHILE SELF.ACTIVE => FOR EACH u IN ALL.UNITS WHERE TAG(u, "Šach"): u.STATS += (+2, +1)', 'Každá jednotka typu šach dostává (+2, +1) bonus'),
    ('MOVE_RULE(SELF, MAY_JUMP_OVER=UNITS, JUMPED_UNITS_MUST_BE_CONTIGUOUS=true, LAND_BEYOND_GROUP=true)', 'Pokud se tato karta hýbe může přeskočit libovolný počet jendotek (v jedné souvislé řadě) a dostat se na pole za nimi'),
    ('PLAY_IF COUNT(OWNER.FIELD.CARDS WHERE TAG("Šach")) >= 3 AND EXISTS(OWNER.FIELD.CARDS WHERE TAG("Král"))', 'Aby jsi zahrál tuto kartu musíš mít alespoň tři karty typu (Šach) z čehož jedna musí být typu král.'),
    ('PLAY_IF EXISTS(OWNER.FIELD.UNITS WHERE TAG("Šach"))', 'Tuto kartu můžeš zahrát pouze pokud je zahraná již jiná jednotka typu (Šach)'),
    ('WHILE SELF.ACTIVE => ON OWNER_TURN MAY(PAY_ENERGY(1); OPPONENT.CANNOT_ENTER(OWNER.FIELD) DURING NEXT_OPPONENT_TURN)', 'Zatímco je tato jednotka aktivovaná, tak můžeš v rámci svého kola utratit jednu energii a soupeř ve svém dalším kole nemůže jeho kartou vejít na tvé bojiště.'),
    ('AURA WHILE SELF.ACTIVE => FOR EACH c IN ALL.FIELD.CARDS WHERE TAG(c, "Pón"): c.STATS += (0.5, 1) * COUNT(OTHER ALL.FIELD.CARDS WHERE TAG("Pón"))', 'Každá karta typu Pón dostává (+0.5, +1) bonus za každou jinou kartu Pón.'),
    ('MOVE_RULE(SELF, MAY_PASS_OVER=BUILDINGS, LANDING_ON_BUILDING_DOES_NOT_CONSUME_MOVE=true)', 'Tato jednotka může přeskakovat stavby (pokud se pohne na jejich pole neztrácí pohyb)'),
    ('ON PLAY(SELF) => SET_CATEGORIES(SELF, CHOOSE_ANY_SUBSET(BASIC_CATEGORIES))', 'Hráč, který tuto kartu zahraje určuje při jejím zahrání do jakých kategorií patří (jestli do nějakých)'),
    ('ON PLAY(SELF) => SCHEDULE(AT_NEXT_OWNER_TURN_START, DESTROY(SELF))', 'Tato stavba je zničena na začátku tvého příštího kola, počítaje od tohoto kola.'),
    ('ON SACRIFICE_OR_BURN(c) IF ADJACENT_ORTHOGONAL(c, SELF) => OWNER.LIFE += 4', 'Pokud je karta vedle této jednotky spálena získáváš 4 životy.'),
    ('ON ACTIVATE_ABILITY(SELF) => MOVE_ALL({OWNER.GRAVEYARD, OWNER.DISCARD_PILE, OWNER.HAND}, TO=OWNER.DRAW_PILE); SHUFFLE(OWNER.DRAW_PILE)', 'Přesuň všechny svoje neaktivované karty (hřbitov, odkládací balíček, ruka) do svého lízacího balíčku a zamíchej.'),
    ('ON ACTIVATE_ABILITY(SELF) => CHOOSE 1 c IN ALL.FIELD.CARDS; REMOVE_ABILITY(c)', 'Vyber jednu kartu a ta ztrácí svou schopnost (tvoji či soupeřovu)'),
    ('MOVE_RULE(SELF, MAX_SPACES_PER_OWNER_TURN=3, CANNOT_ATTACK=true)', 'Tato jednotka se může pohybovat o 3 pole za jeden tah (bez útočení).'),
    ('MOVE_RULE(SELF, MAX_SPACES_PER_OWNER_TURN=3, CANNOT_ATTACK=true)', 'Tato jednotka se může pohybovat o 3 pole za jeden tah (bez útočení).'),
    ('PLAY_IF PAY_ENERGY(2) AND CHOOSE 1 u IN OPPONENT.UNITS WHERE ENERGY_VALUE <= 2; ON PLAY(SELF) => KILL(u); SET_POSITION(SELF, u.POS)', 'Abys zahrál tuto kartu musíš okamžitě utratit 2 energie. Abys zahrál tuto kartu zabij jednu soupeřovu jednotku s maximální energetickou hodnotou 2 a zahraj ji na její místo.'),
    ('AURA WHILE SELF.ACTIVE => SELF.STATS += (COUNT(ALL.FIELD.CARDS WHERE TAG("Les")), 2 * COUNT(ALL.FIELD.CARDS WHERE TAG("Les")))', 'Tato jednotka dostává (+1, +2) bonus za každou kartu typu Les, která je právě na poli'),
    ('ON DEATH(SELF) IF CAUSED_BY_UNIT_ATTACK => KILL(ALL_UNITS_THAT_PARTICIPATED_IN_KILLING(SELF))', 'Pokud je tato jednotka zabita umírá i jednotka, která ji zabila (potažmo všechny jednotky, které se podíleli na útoku na ni)'),
    ('ON OWNER_TURN_END IF OPPONENT_DID_NOT_ATTACK(OWNER.CARDS) DURING_PREVIOUS_OPPONENT_TURN AND OWNER_DID_NOT_ATTACK_DURING_THIS_TURN => OWNER.LIFE += 2', 'Pokud soupeř nezaútočí na žadnou tvou kartu a ty ve svém kole také nezaútočíš získáváš 2 životy'),
    ('ON OWNER_TURN_START IF COUNT(OWNER.FIELD.UNITS)=0 => OWNER.ENERGY += 2', 'Pokud na tvém poli není žádná tvá jednotka dostáváš +2 energie'),
    ('WHILE SELF.ON_FIELD => CANNOT_BE_ATTACKED_BY(SELF, OPPONENT.UNITS)', 'Tato architektura nemůže být napadena soupeřovou jednotkou (pouze schopnsotmi).'),
    ('ON OWNER_DRAW_STEP => REPEAT DRAW(1) UNTIL LAST_DRAWN_CARD.INDEX % 2 = 0', 'Lízej si karty dokud index karty nebude sudý.'),
    ('ON PLAY(SELF) => OPPONENT.LIFE -= 3', 'Jakmile je tato karta zahrána soupeř ztrácí 3 živtoy'),
    ('ON ANY_PLAYER_LIFE_LOST(amount>0) => OWNER.ENERGY_RESERVE += 1; AVAILABLE_AT=NEXT_OWNER_TURN', 'Pokaždé když ty nebo tvůj soupeř ztratí životy získáváš 1 energii. Takto získané energie se přesouvají ze soupeřova kola do tvého.'),
    ('MOVE_RULE(SELF, DIRECTIONS={ORTHOGONAL, DIAGONAL})', 'Tato jednotka se může hýbat diagonálně'),
    ('ON PLAY(SELF) => LET U=OWNER.UNITS; LET n=SUM(ENERGY_VALUE(u) FOR u IN U); KILL_ALL(U); OWNER.ENERGY += CEIL(n / 2)', 'Zabij všechny svoje jednotky. Získáváš polovinu součtu jejich energií zpět (zaokrouhleno nahoru).'),
    ('ON PLAY(SELF) => OWNER.ENERGY += 1', 'Když zahraješ (ne aktivuješ) tuto kartu dostáváš 1 energii.'),
    ('ON ACTIVATE(SELF) => OPPONENT.LIFE -= 3', 'Když aktivuješ tuto kartu, tak tvůj soupeř ztrácí 3 životy.'),
    ('ON DRAW(c FROM OWNER.DRAW_PILE) => OWNER.LIFE += 1', 'Vždy když si lízeš kartu ze svého lízacího balíčku, tak získáváš jeden život.'),
    ('(AURA WHILE SELF.ACTIVE => FOR EACH u IN OWNER.UNITS: u.STATS += (-0.5, -2)) AND (ON OWNER_TURN_START IF SELF.ACTIVE => OWNER.LIFE -= 2; OWNER.ENERGY += 3)', 'Na začátku svého kola si uber 2 životy. Všechny tvé jedntoky dostávají (-0.5, -2) penaltu. Na začátku svého kola získáváš 3 energie.'),
    ('AURA WHILE SELF.ON_FIELD => FOR EACH c IN ALL.FIELD.CARDS: c.ALIAS_NAME="Karikarika" (SCOPE=ABILITY_TARGETING)', 'Všechny karty na poli se pro účely schopností jiných karet jmenují "Karikarika"'),
    ('ON OWNER_DRAW_STEP IF SELF.ACTIVE => MAY(REPLACE_DRAW(3, CHOOSE 1 OWNER.ANY_OWN_DECK))', 'Pokud je tato jednotka aktivována můžeš si místo lízání 3 karet vybrat 1 ze svého libovolného balíčku.'),
    ('MOVE_RULE(SELF, TYPE=BUILDING, ALLOWED_AREA=OWNER.FIELD)', 'Tato stavba se může pohybovat v rámci tvého pole.'),
    ('ON DEATH(u) IF OWNER(u)=OWNER AND TAG(u, "Šach") AND NOT TAG(u, "Pón") AND KILLER=OPPONENT => MAY(SEARCH_AND_SHUFFLE(OWNER.DRAW_PILE, TAG("Pón")) AS p; PLAY(p, AT=u.POS, DURING=OPPONENT_TURN))', 'Kdykoliv, kdy soupeř zabije jednu z tvých jednotek typu (Šach) vyjma karty Pón, tak můžeš i v rámci jeho kola zahrát kartu Pón ze svého lízacího balíčku na místo této mrtvé karty.'),
    ('AURA WHILE SELF.ACTIVE => FOR EACH u IN OWNER.UNITS WHERE IN_FORWARD_LINE(u, SELF): u.STATS += (+3, 0)', 'Všechny přátelské jednotky mají v řadě před touto stavbou (+3; +0)'),
    ('ON OWNER_CARD_MOVED_TO_ZONE(zone IN {GRAVEYARD, DISCARD_PILE}) DURING OWNER_TURN => DRAW(1)', 'Kdykoliv kdy vyhodíš kartu do hřbitova nebo odhazovacího balíčku v rámci svého kola lízni si další.'),
    ('ON OWNER_TURN_MAY repeat 0..3 TIMES: DISCARD(1, OWNER.HAND); CHOOSE stat IN {ATK, DEF}; SELF.PERMANENT_STATS[stat] += 1', 'V rácmi svého kola můžeš vyhodit až tři karty do odhazovacího balíčku a tato karta získává +1 na libovolnou statistiku dle tvého určení.'),
    ('MOVE_RULE(SELF, MAY_PASS_THROUGH=UNITS, MAY_END_ON_UNIT_OCCUPIED_SQUARE=true)', 'Tato jedntoka může procházet skrz jiné jednotky, a může zůstávat i na jejich polích.'),
    ('ON PLAY(SELF) => CHOOSE 1 u IN OWNER.UNITS WHERE ENERGY_VALUE=0; SET_STATS(u, ATK=u.ATK^2, DEF=u.DEF^2)', 'Vyber si jendu svou jednotku s energetickou hodnotou 0. Obě její statistiky jsou umocněné na druhou.'),
    ('ON PLAY(SELF) => FOR UNTIL OWNER_TURN_END SIGN_INVERT_ALL_NEGATIVE_NUMBERS(SCOPE={ALL_STATS, ALL_ABILITY_NUMBERS})', 'Všechna záporná znaménka (ve statistikách i schopnostech karet) se do konce tvého tahu obrací na kladná.'),
    ('ON OWNER_TURN_START IF SELF.ACTIVE => CHOOSE_ONE { OWNER.ENERGY += FLOOR(COUNT(ALL.UNITS WHERE TAG("Pón")) / 3); FOR EACH c IN ALL.CARDS WHERE TAG(c, "Šach"): c.STATS += (+2, +2); FOR EACH q IN ALL.CARDS WHERE TAG(q, "Královna"): q.STATS += (-9, -9) }', 'Za každé tři jednotky typu pón na bojišti, dostáváš +1 energie nebo všechny karty typu šach dostávají (+2, +2) ale kvína dostává (-9, -9)'),
    ('ON PLAY(SELF) => SACRIFICE_ALL(OWNER.FIELD.CARDS WHERE TAG("Pón")); REMOVE_FROM_GAME(4 SACRIFICED_PÓNS); FOR EACH REMAINING_SACRIFICED_PÓN: PLAY(CHOOSE 1 OWNER.ACCESSIBLE_CARD WHERE TAG("Šach"), AT=CHOOSE(OWNER.FIELD.EMPTY_SQUARES)); LIMIT(TAG("Královna"), 1)', 'Zabij všechny své karty Pón. Čtyři z nich jsou zcela spáleny, ale za zbylé můžeš zahrát libovolné jendotky typu Šach, avšak nanejvýš jedna může být královna.'),
    ('REPLACE_DRAW(3, 7)', 'Na začátku kola si lížeš 7 karet namísto 3.'),
    ('ON OWNER_TURN_START => FOR EACH c IN ALL.FIELD.CARDS WHERE TAG(c, "Matematika") AND ACTIVE(c): c.PERMANENT_STATS += (+0.5, +0.5)', 'Každá karta typu Matematika dostává (+0.5, +0.5) bonus za každé kolo, co je aktivovaná.'),
    ('PLAY_IF PLAYED_CARD.TAG("Imaginární číslo") AND DESTINATION IN ADJACENT_ORTHOGONAL(ABILITY_SOURCE); PLAY_TIMING=ANYTIME', 'Vedle této karty můžeš kdykoliv zahrát kartu Imaginární číslo.'),
    ('WHILE SELF.ON_FIELD => MAY_CREATE_OR_USE_PERSISTENT_SET("Množina", POSITION=ADJACENT(SELF), CARD_SOURCE={OWNER.HAND, OWNER.DRAW_PILE}, OWNER_MAY_DISMISS=true); LIMIT(OWNER, "Množina", 3)', 'Vedle této karty můžeš položit jakoukoliv kartu, jenž máš v ruce či si ji kdykoliv vzít. Tato událost nekončí dokud není odvolána tebou, ale hráč může mít vylopženy maxiálně tři Množiny zároveň.'),
    ('ON KILL(killer=SELF, target=t) => OPPONENT.LIFE -= t.DEF', 'Kdykoliv tato karta zabije jinou kartu, tak soupěř ztrácí počet životů rovný obraně zabité jednotky.'),
    ('ON PLAY(c) IF TAG(c, "Geometrie") AND PLAYER(c) IN ALL_PLAYERS => OWNER.LIFE += 3', 'Pokaždé kdy kterýkoliv z hráču zahraje (nemsuí ji aktivovat) kartu typu (Geometrie), tak získáváš 3 životy.'),
    ('ON OWNER_TURN_START => FOR EACH p IN ALL_PLAYERS: CHOOSE_ONE { SACRIFICE(CHOOSE 1 p.FIELD.CARDS); p.LIFE -= 2 }', 'Na začátku svého tahu musíš ty i tvůj soupeř obětovat jednu svou kartu nebo ztrácíte 2 životy.'),
    ('ATTACK_RULE(SELF, TARGET_RANGE=ANY_OPPONENT_CARD, MOVEMENT_REQUIRED=false)', 'Touto jednotkou můžeš zaútočit na karty, i když tato jednotka není vedle nich (ani se neposouvá na to pole).'),
    ('ON ACTIVATE(SELF) => OWNER.LIFE += COUNT(OWNER.UNITS)', 'Jakmile je tato karta aktivovaná, tak za každou svou jednotku získáváš +1 životů'),
    ('ON MOVE(SELF) => OWNER.LIFE += 1', 'Za každý pohyb, který se tato jednotka využije dostáváš 1 život.'),
    ('ON OPPONENT_TURN_END => FOR EACH u IN ADJACENT_ORTHOGONAL(SELF).OPPONENT_UNITS: IF NOT ATTACKED(u, SELF) DURING THIS_TURN THEN KILL(u)', 'Pokud je soupeřova karta vedel této karty, tak na ni musí zaútočit v jeho tahu nebo umírá.'),
    ('ON MOVE(SELF) => DRAW(1)', 'Vždy když se tato karta pohne lízni si kartu.'),
    ('ON OWNER_TURN_START => DRAW(2)', 'Na začátku kola si lížeš o dvě karty víc než běžně.'),
    ('AURA WHILE SELF.ACTIVE => FOR EACH u IN OWNER.UNITS: u.STAT_BONUSES *= 2', 'Všem tvým jedntokám se dvojnásobí všechny bonusy.'),
    ('ON OWNER_TURN_END => FOR EACH c IN OWNER.FIELD.CARDS: INCREMENT_ALL_NUMERIC_VALUES(c, +1)', 'Po konce tvého kola se zyvšují všechna čísla na tvých kartách o jedna (včetně energie).'),
    ('GLOBAL_MOVE_RULE(ALL.UNITS, ALLOWED_DIRECTIONS={FORWARD, BACKWARD}, FORBIDDEN_DIRECTIONS={LEFT, RIGHT})', 'Tvoje ani soupeřovi jednotky se nemohou hýbat do starn (pouze kolmo na kratší stranu pole).'),
    ('ON UNIT_CROSSES_FIELD_BOUNDARY(u) => u.STATS += (-3, -3)', 'Když jednotka projde hranicí tvého bojiště, tak dostává (-3, -3) penaltu.'),
    ('ON ACTIVATE(SELF) => SCHEDULE(AFTER_NEXT_OWNER_TURN_START, KILL(SELF); KILL(ADJACENT_ORTHOGONAL(SELF).UNITS))', 'Kolo po tom co aktivuješ tuto jednotku tato jedntoka umírá a zabíjí všechny jednotky kolem ní.'),
    ('ON DEATH(SELF) IF KILLER=OPPONENT_UNIT => SEARCH_AND_SHUFFLE(OWNER.DRAW_PILE, TYPE=UNIT) AS u; PLAY(u, AT=SELF.POS, STATE=ACTIVE)', 'Když je tato jednotka zabita soupeřovou jednotkou, tak ji nahraď libovolnou jedntokou z tvého lízacího balíčku. Takto zahraná jednotka je instantně aktivovaná'),
    ('ON PLAY(SELF) => OPPONENT.REVEAL_HAND; DISABLE(SELF) WHEN ANY_PLAYER.GAINS_LIFE', 'Soupeř ti musí ukázat všechny karty, které má v ruce. Tato karta přestává fungovat pokud si kterýkoliv z hráčů přidá životy.'),
    ('PLAY_TIMING=ANY_PLAYER_TURN; PLAY_POSITION=ANY_BOARD_SQUARE; WHILE SELF.ON_FIELD => CANNOT_ATTACK(SELF); MAY_AT_ANY_TIME(RETURN_TO_HAND(SELF))', 'Tuto kartu můžeš zahrát i mimo svůj tah. Tuto kartu můžeš zahrát na libovolné pole. Tato karta nemůže útočit. Tuto kartu si kdykoliv můžeš vzít z hracího pole zpět do své ruky.'),
    ('ON ATTACKED(SELF) => MAY(MOVE(SELF, TO=CHOOSE(ADJACENT_EMPTY_SQUARES(SELF))))', 'Když na tuto jednotku zaútočí jiná jednotka, tak se tato jednotka může pohnout na jiné pole (pokud je vedle nějaké pole volné)'),
    ('ON OWNER_TURN_END IF OWNER.ENERGY=1 => RESERVE_ENERGY(1, THROUGH=OPPONENT_TURN); DURING OPPONENT_TURN MAY(CHOOSE_ONE { PLAY_CARD_FROM_HAND(cost<=1); MOVE(SELF); ATTACK(SELF) })', 'Pokud ti zbyde jedna energie na konci tvého kola, tak ji v průběhu soupeřova kola můžeš upravit a buď zahrát jednu kartu anebo hýbat či útočit s touto jednotkou.'),
    ('ON PLAY(SELF) => OWNER.LIFE -= 20', 'Ztrácíš 20 životů.'),
    ('ON PLAY(SELF) => CHOOSE_SUBSET(OPPONENT.BUILDINGS + OPPONENT.EVENTS) AS AFFECTORS_OF(OWNER.UNITS)', 'Můžeš si vybrat, které soupeřovi stavby a udáosti budou ovlivňovat tvoje jedntoky.'),
    ('ON PLAY(SELF) => CHOOSE 1 c IN OWNER.HAND WHERE TAG(c, "Symbol"); PLAY(c, AT=ANY_BOARD_SQUARE)', 'Zahraj kartu typu (Symbol) na libovolné pole.'),
    ('ON COLLINEAR_PATTERN(a, t, b) IF a,b IN OWNER.FIELD.CARDS WHERE TAG("Symbol") AND t IN OPPONENT.FIELD.CARDS AND CENTER(t) BETWEEN(CENTER(a), CENTER(b)) => KILL(a); KILL(t); KILL(b)', 'Pokud leží střed soupeřovi karty na přímce mezi středy dvou tvých karet typu (Symbol), tak všechny tři tyto karty zabij.'),
    ('AURA WHILE SELF.ACTIVE => CULTURE_WIN.MIN_REQUIRED_BUILDING_ENERGY -= 1', 'Pokud je tato jednotka aktivována tak se snižuje počet potřebných energií ve stavbách na kulturní výhru o jedna.'),
]

def _normal_code(s: str) -> str:
    return re.sub(r"\s+", " ", s.strip())

def _normal_czech(s: str) -> str:
    return re.sub(r"\s+", " ", s.strip()).rstrip(". ").casefold()

FORMAL_TO_CZECH = {}
CZECH_TO_FORMAL = {}
for _formal, _czech in KNOWN_ABILITY_PAIRS:
    _fk = _normal_code(_formal)
    _ck = _normal_czech(_czech)
    if _fk in FORMAL_TO_CZECH and FORMAL_TO_CZECH[_fk] != _czech:
        raise RuntimeError("Nejednoznačný formální zápis v katalogu schopností.")
    if _ck in CZECH_TO_FORMAL and _normal_code(CZECH_TO_FORMAL[_ck]) != _fk:
        raise RuntimeError("Nejednoznačné české znění v katalogu schopností.")
    FORMAL_TO_CZECH[_fk] = _czech
    CZECH_TO_FORMAL[_ck] = _formal

def render_ability(code: str) -> str:
    src = code.strip()
    if not src:
        return ""
    code_key = _normal_code(src)
    known = FORMAL_TO_CZECH.get(code_key)
    try:
        candidate = _render_ability_generic(src)
        restored = _parse_ability_generic(candidate)
        generic_is_exact = _normal_code(restored) == code_key
    except Exception:
        candidate = ""
        generic_is_exact = False
    if generic_is_exact:
        # Prefer shorter generated Czech, unless its wording is already reserved
        # for a different catalogue ability.
        candidate_key = _normal_czech(candidate)
        reserved = CZECH_TO_FORMAL.get(candidate_key)
        collision = reserved is not None and _normal_code(reserved) != code_key
        if not collision and (known is None or len(candidate) < len(known)):
            return candidate
    if known is not None:
        return known
    if not generic_is_exact:
        raise ValueError("Tento zápis zatím nemá jednoznačný český převod. Neznámou nebo nepodporovanou konstrukci nechci převést odhadem, protože by se při převodu zpět mohla změnit.")
    return candidate

def parse_ability(czech: str) -> str:
    src = czech.strip()
    if not src:
        return ""
    known = CZECH_TO_FORMAL.get(_normal_czech(src))
    if known is not None:
        return known
    result = _parse_ability_generic(src)
    # Confirm that the generated formal notation returns the same canonical sentence.
    rendered = _render_ability_generic(result)
    if _normal_czech(rendered) != _normal_czech(src):
        raise ValueError("Tato věta není v kanonickém českém znění. Použij přesnou podobu z překladače; volnou parafrázi nelze bezpečně převést zpět.")
    return result


# ---------------------------------------------------------------------------
# App UI
# ---------------------------------------------------------------------------
class App:
    def __init__(self, root: tk.Tk):
        self.root = root
        root.title(APP_TITLE)
        root.geometry("1260x800")
        root.minsize(940, 620)
        self.direction = tk.StringVar(value="to_czech")
        self.status = tk.StringVar(value="Připraveno. Vlož schopnost a přelož.")
        self._ui()
        self._example()

    def _ui(self):
        style = ttk.Style(self.root)
        try: style.theme_use("clam")
        except tk.TclError: pass
        style.configure("Title.TLabel", font=("Segoe UI", 17, "bold"))
        style.configure("Hint.TLabel", font=("Segoe UI", 9))
        style.configure("Go.TButton", font=("Segoe UI", 10, "bold"), padding=(12, 8))
        outer = ttk.Frame(self.root, padding=12); outer.pack(fill="both", expand=True)
        head = ttk.Frame(outer); head.pack(fill="x", pady=(0, 10))
        ttk.Label(head, text="BOJ O YUCATÁN", style="Title.TLabel").pack(side="left")
        ttk.Label(head, text="Převod schopností do stručného českého znění", style="Hint.TLabel").pack(side="left", padx=14, pady=(7,0))
        bar = ttk.LabelFrame(outer, text="Směr převodu", padding=8); bar.pack(fill="x", pady=(0,10))
        ttk.Radiobutton(bar, text="Formální zápis → český jazyk", variable=self.direction, value="to_czech", command=self._labels).pack(side="left", padx=5)
        ttk.Radiobutton(bar, text="Český jazyk → formální zápis", variable=self.direction, value="to_code", command=self._labels).pack(side="left", padx=12)
        ttk.Button(bar, text="Příklady", command=self._example).pack(side="right")
        panes = ttk.Panedwindow(outer, orient="horizontal"); panes.pack(fill="both", expand=True)
        lf = ttk.Frame(panes); rf = ttk.Frame(panes); panes.add(lf, weight=1); panes.add(rf, weight=1)
        self.in_label = ttk.Label(lf, text="FORMÁLNÍ ZÁPIS", font=("Segoe UI", 10, "bold")); self.in_label.pack(anchor="w", pady=(0,5))
        self.in_text = ScrolledText(lf, wrap="word", undo=True, font=("Consolas", 11), padx=10, pady=10, background="#111827", foreground="#e5e7eb", insertbackground="white", selectbackground="#355b91", relief="flat")
        self.in_text.pack(fill="both", expand=True)
        self.out_label = ttk.Label(rf, text="ČESKÉ ZNĚNÍ", font=("Segoe UI", 10, "bold")); self.out_label.pack(anchor="w", pady=(0,5))
        self.out_text = ScrolledText(rf, wrap="word", undo=True, font=("Segoe UI", 12), padx=11, pady=11, background="#f4f3ee", foreground="#1f2937", insertbackground="#111827", selectbackground="#c8d8ec", relief="flat")
        self.out_text.pack(fill="both", expand=True)
        buttons = ttk.Frame(outer); buttons.pack(fill="x", pady=(10,6))
        ttk.Button(buttons, text="Přeložit  (Ctrl+Enter)", style="Go.TButton", command=self.translate).pack(side="left")
        ttk.Button(buttons, text="Prohodit strany", command=self.swap).pack(side="left", padx=7)
        ttk.Button(buttons, text="Ověřit zpětný převod", command=self.verify).pack(side="left")
        ttk.Button(buttons, text="Kopírovat výstup", command=self.copy).pack(side="left", padx=7)
        ttk.Button(buttons, text="Otevřít…", command=self.open_file).pack(side="right")
        ttk.Button(buttons, text="Uložit výstup…", command=self.save_file).pack(side="right", padx=7)
        ttk.Button(buttons, text="Vymazat", command=self.clear).pack(side="right", padx=7)
        foot = ttk.Frame(outer); foot.pack(fill="x", pady=(2,0))
        ttk.Label(foot, textvariable=self.status, style="Hint.TLabel").pack(side="left", fill="x", expand=True)
        ttk.Label(foot, text="Katalogové věty se převádějí přesně; nové věty mají pevnou šablonu.", style="Hint.TLabel").pack(side="right")
        self.root.bind_all("<Control-Return>", lambda _e: self.translate())
        self.root.bind_all("<Control-o>", lambda _e: self.open_file())
        self.root.bind_all("<Control-s>", lambda _e: self.save_file())
        self._labels()

    def _labels(self):
        if self.direction.get() == "to_czech":
            self.in_label.config(text="FORMÁLNÍ ZÁPIS")
            self.out_label.config(text="ČESKÉ ZNĚNÍ SCHOPNOSTI")
        else:
            self.in_label.config(text="ČESKÉ ZNĚNÍ (KANONICKÉ)")
            self.out_label.config(text="FORMÁLNÍ ZÁPIS")

    def get_input(self): return self.in_text.get("1.0", "end-1c")
    def get_output(self): return self.out_text.get("1.0", "end-1c")
    def set_output(self, value):
        self.out_text.delete("1.0", "end"); self.out_text.insert("1.0", value)

    def translate(self):
        src = self.get_input()
        try:
            result = render_ability(src) if self.direction.get() == "to_czech" else parse_ability(src)
            self.set_output(result)
            self.status.set("Překlad hotov.")
        except Exception as exc:
            self.status.set("Překlad se zastavil – věta nebo konstrukce není v jazyce definována.")
            messagebox.showerror("Nelze přeložit", str(exc), parent=self.root)

    def verify(self):
        try:
            if self.direction.get() == "to_czech":
                original = self.get_input().strip()
                czech = self.get_output()
                restored = parse_ability(czech)
                ok = normalize_code(restored) == normalize_code(original)
            else:
                czech = self.get_input().strip()
                code = self.get_output()
                regenerated = render_ability(code)
                ok = normalize_czech(regenerated) == normalize_czech(czech)
            if ok:
                self.status.set("Zpětný převod souhlasí.")
                messagebox.showinfo("Kontrola", "Ano – kanonické české znění zachovává význam i strukturu.", parent=self.root)
            else:
                self.status.set("Zpětný převod se liší.")
                messagebox.showwarning("Kontrola", "Výsledek není totožný. Vstup může obsahovat nepodporovanou nebo nekanonickou konstrukci.", parent=self.root)
        except Exception as exc:
            messagebox.showerror("Kontrola se nezdařila", str(exc), parent=self.root)

    def swap(self):
        a, b = self.get_input(), self.get_output()
        self.in_text.delete("1.0", "end"); self.in_text.insert("1.0", b)
        self.set_output(a)
        self.direction.set("to_code" if self.direction.get() == "to_czech" else "to_czech")
        self._labels(); self.status.set("Strany prohozeny.")

    def copy(self):
        self.root.clipboard_clear(); self.root.clipboard_append(self.get_output()); self.status.set("Výstup zkopírován.")

    def open_file(self):
        path = filedialog.askopenfilename(parent=self.root, filetypes=[("Textové soubory", "*.txt *.boy *.md *.ability"), ("Všechny soubory", "*.*")])
        if not path: return
        try:
            with open(path, "r", encoding="utf-8-sig") as f: content = f.read()
            self.in_text.delete("1.0", "end"); self.in_text.insert("1.0", content)
            self.status.set("Načteno: " + path)
        except OSError as exc: messagebox.showerror("Chyba", str(exc), parent=self.root)

    def save_file(self):
        path = filedialog.asksaveasfilename(parent=self.root, defaultextension=".txt", filetypes=[("Textové soubory", "*.txt *.boy *.md"), ("Všechny soubory", "*.*")])
        if not path: return
        try:
            with open(path, "w", encoding="utf-8", newline="") as f: f.write(self.get_output())
            self.status.set("Uloženo: " + path)
        except OSError as exc: messagebox.showerror("Chyba", str(exc), parent=self.root)

    def clear(self):
        self.in_text.delete("1.0", "end"); self.set_output(""); self.status.set("Vymazáno.")

    def _example(self):
        example = "ON OWNER_TURN_END IF SELF.ACTIVE => OPPONENT.LIFE -= 2"
        self.direction.set("to_czech"); self._labels()
        self.in_text.delete("1.0", "end"); self.in_text.insert("1.0", example)
        self.set_output(render_ability(example))
        self.status.set("Příklad: konec tahu + podmínka + účinek.")


def normalize_code(s: str) -> str:
    return re.sub(r'\s+', ' ', s.strip())


def normalize_czech(s: str) -> str:
    return re.sub(r'\s+', ' ', s.strip()).rstrip('.')


def main():
    root = tk.Tk()
    App(root)
    root.mainloop()

if __name__ == "__main__":
    main()
