# Magnetismus Chain Solver

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![License](https://img.shields.io/badge/Lizenz-CC%20BY--NC%204.0-lightgrey)](https://creativecommons.org/licenses/by-nc/4.0/)
[![PyQt6](https://img.shields.io/badge/GUI-PyQt6-41CD52?logo=qt&logoColor=white)](https://pypi.org/project/PyQt6/)
[![Schwesterprogramm](https://img.shields.io/badge/Schwesterprogramm-Magnetismus__Rechner-8a2be2)](../Magnetismus_Rechner/)

**Inhalt:** [Download](#download) • [Konzept](#konzept) • [Architektur](#architektur) • [Algorithmus](#algorithmus) • [Installation](#installation) • [Verwendung](#verwendung) • [Ordnerstruktur](#ordnerstruktur) • [Lizenz](#lizenz)

> Schwesterprogramm zum **Magnetismus-Rechner** — verkettet automatisch
> mehrere Formeln, bis die gesuchte Größe gelöst ist.

## Download

Vorgepackte Windows-Anwendung (kein Python erforderlich):
**[MagnetismusChainSolver.exe](dist/MagnetismusChainSolver.exe)** (≈ 135 MB, Git LFS)

---

## Konzept

Die bestehende App (`Magnetismus_Rechner`) lässt dich **eine** Formel
auswählen und genau diese Formel mit den dort deklarierten Variablen
lösen. In der Praxis verlangt eine Aufgabe oft **mehrere Formeln
nacheinander**: Du hast `B`, `μᵣ`, `I`, `μ₀` und brauchst `N` — dazu
musst du erst `H` aus `B` berechnen, dann mit `H` in die Toroid-Formel.

Dieses Programm erkennt das automatisch und führt dich durch fünf
Schritte:

1. **Suchen.** Tippe was du berechnen willst — auch mit Tippfehlern,
   Synonymen oder nur dem Variablensymbol. Die Suche durchläuft alle
   Namen, Beschreibungen und einen umfangreichen Synonym-Katalog
   (`data/synonyms.py`).
2. **Eingeben.** Statt nur die Variablen *einer* Formel zu zeigen,
   sammelt das Programm jede Variable aus jeder Formel, die über
   geteilte Variablen mit deiner Zielformel verbunden ist, und zeigt
   sie alle in einem einzigen Eingabeformular. Trage ein, was du
   gegeben hast — leere Felder bleiben unbekannt.
3. **Berechnen.** Die Engine probiert vier Strategien in Reihe
   (Backward-Chain → Greedy-Forward → BFS → gekoppeltes Sympy-System,
   siehe [Algorithmus](#algorithmus)).
4. **Lösungsweg.** Jeder Schritt der Kette wird als eigenes
   4-stufiges Lösungswegblatt gerendert (Grundformel → Umgeformte
   Formel → mit Zahlen → Ergebnis), inklusive der bestehenden
   Visualisierung der jeweiligen Formel.
5. **Fehlt etwas?** Statt eines kryptischen Sympy-Fehlers werden die
   Eingabefelder, deren Wert die Engine zum Fortschritt bräuchte,
   **rot markiert** mit Tooltip.

---

## Architektur

Drei UI-Seiten in einem `QStackedWidget`, eine schlanke Engine
darunter, vier Strategien als austauschbare Module — die schwere
Solver- und Formel-Logik bleibt im Schwester-Projekt
`Magnetismus_Rechner/src/calculator/`.

![Architektur](docs/architecture.png)

<details>
<summary>Mermaid-Quelle (zur Bearbeitung)</summary>

```mermaid
flowchart TB
    subgraph UI["UI-Flow (QStackedWidget)"]
        S1["Seite 1<br/>SearchPanel<br/>(Fuzzy-Suche)"]
        S2["Seite 2<br/>InputForm<br/>(Universal-Eingabe)"]
        S3["Seite 3<br/>ResultsView<br/>(Lösungsweg-Karten)"]
        SW["SolveWorker<br/>(QThread)"]
        S1 -->|"Ziel gewählt"| S2
        S2 -->|"Berechnen"| SW
        SW --> S3
    end

    subgraph ENG["Engine (chain_solver.core)"]
        FG[FormulaGraph<br/>Variablen-Sharing]
        SC["solve_chain()<br/>Strategie-Orchestrator"]
        CS[ChainStep / FailureMode]
        PC[_persistent_cache<br/>lambdify-Speicher]
        FG --> SC --> CS
        SC <--> PC
    end

    subgraph STRAT["Strategien (in dieser Reihenfolge probiert)"]
        T1[1. Backward Chain]
        T2[2. Greedy Forward]
        T3[3. BFS Wissensgraph]
        T4[4. Coupled Sympy]
    end

    SW --> SC
    SC --> T1 --> T2 --> T3 --> T4

    DB[("output/formulas/<br/>formulas.json")]
    SRC[("src.calculator.*<br/>(Magnetismus_Rechner)")]
    SC --> SRC
    SC --> DB
```

</details>

---

## Algorithmus

`solve_chain(target_formula_id, target_var, knowns, geometry)` aus
`core/chain_solver.py` ist die einzige öffentliche Engine-Funktion.
Sie arbeitet diese Pipeline ab:

![Algorithmus](docs/algorithm_flow.png)

Was passiert in Klartext:

1. **Variablen-Graph** — `FormulaGraph.universe()` läuft rückwärts-BFS
   über alle Formeln, die über geteilte Variablen mit der Zielformel
   verbunden sind. Das Universum kann je nach Themengebiet 5–80
   Formeln umfassen.
2. **Kontext + Aliase** — `detect_context()` filtert nach Geometrie
   (Toroid, gerader Leiter, Spule, …); `expand_knowns()` kopiert
   Werte auf historische Synonyme (z.B. `H` → `H_Fe`).
3. **Strategie 1 – Backward Chain** *(primär, schnell, zielgerichtet)*
   — startet bei der Zielvariable und sucht rückwärts nach jeder
   möglichen Erzeuger-Formel. Bevorzugt Ketten, die möglichst viele
   **Benutzer-Eingaben** verwenden (entspricht der Aufgabenstellung).
4. **Strategie 2 – Greedy Forward** *(Fallback)* — solange eine
   Formel genau eine Unbekannte hat, wird diese gelöst. Schnell,
   findet die kürzeste Kette in den meisten Fällen.
5. **Strategie 3 – BFS über Wissens-Frozensets** *(garantiert kürzest
   im Limit)* — `(Zustand = Set bekannter Variablen)` → Übergänge
   sind anwendbare Formeln. Bounded mit `MAX_BFS_DEPTH=12` und
   `MAX_BFS_STATES=30000`.
6. **Strategie 4 – Coupled Sympy** *(letzter Ausweg)* — sammelt alle
   Gleichungen, die transitiv mit der Zielvariable verbunden sind
   (Cap: 12 Gleichungen nach Substitution), und löst das System
   gekoppelt mit `sympy.solve`.
7. **Diagnose** — schlägt jede Strategie fehl, ermittelt
   `diagnose_missing()`, **welche** Variablen fehlen, und liefert
   einen `MissingVarsError` mit `failure_mode` (`MISSING_INPUTS`
   oder `SYSTEM_TOO_LARGE`). Die UI färbt die entsprechenden
   Eingabefelder rot.

Alle Strategien teilen sich `_persistent_cache.fast_solve()` —
gerichtete `lambdify`-Aufrufe pro `(formula, target)` werden auf der
Festplatte zwischengespeichert, sodass wiederholte Auswertungen im
Mikrosekunden-Bereich liegen.

---

## Installation

### Abhängigkeit zur Schwester-App

Der Chain Solver ist **kein eigenständiges Rechenwerk** — er teilt
sich Solver, Formel-Datenbank und LaTeX-Render mit dem Magnetismus
Rechner. Beim Start werden zur Laufzeit folgende Pfade aufgelöst
(siehe `paths.py`):

| Ressource | Suchreihenfolge |
|---|---|
| `formulas.json` | `./output/formulas/formulas.json` → `../Magnetismus_Rechner/output/formulas/formulas.json` |
| `src.calculator.*`, `src.gui.*`, `src.desktop.*` | benachbarter `Magnetismus_Rechner/`-Ordner wird automatisch auf `sys.path` gelegt |
| Icons | lokale `assets/icon.{ico,png}` (siehe `make_chain_icon.py`) |
| Cache / Logs | `~/.magnetismus_rechner/` (mit Schwester-App geteilt) |

Beide Layouts werden unterstützt:

```
Layout A (Subprojekt):              Layout B (Schwesterordner):
Magnetismus_Rechner/                Rechner_Git/
├── src/                            ├── Magnetismus_Rechner/
└── chain_solver/      ← Code       │   └── src/
    └── main.py                     └── Magnetismus_Chain_Solver/  ← Code
                                        └── main.py
```

### `paths.py` — lokales Pfad-Modul

Frühere Versionen importierten Pfad-Konstanten via `from src.paths
import …`. Sobald der Chain Solver in einem eigenen Ordner ohne
`src/`-Geschwister ausgecheckt wird, schlug das mit `ModuleNotFoundError:
src` fehl. Das lokale `paths.py` löst die Konstanten jetzt eigenständig
auf (`ICON_PATH`, `ICON_PNG_PATH`, `USER_DATA_ROOT`, `FORMULAS_JSON`)
und funktioniert sowohl im Dev-Modus als auch als gebündelte
PyInstaller-EXE.

### Installation der Abhängigkeiten

```bash
pip install -r requirements.txt
```

(siehe [requirements.txt](#requirementstxt) am Ende.)

---

## Verwendung

### Dev-Modus

```bash
python main.py
```

### Standalone Windows-EXE

```bash
build_exe.bat
```

erzeugt `dist/MagnetismusChainSolver.exe` (one-file, kein Konsolenfenster,
mit eigenem Icon).

---

## Ordnerstruktur

```
Magnetismus_Chain_Solver/
├── main.py                       Einstiegspunkt + sys.path-Bootstrap
├── paths.py                      Lokale Pfad-Konstanten (Standalone-Fix)
├── build_exe.bat                 EXE-Build per PyInstaller
├── ChainSolver.spec              PyInstaller-Spec (One-File, ohne Konsole)
├── requirements.txt              PyQt6, sympy, matplotlib, rapidfuzz
├── core/
│   ├── chain_solver.py           Öffentliche solve_chain() + Greedy
│   ├── _backward_strategy.py     Strategie 1: zielgerichtet rückwärts
│   ├── _bfs_strategy.py          Strategie 3: BFS über Wissens­zustände
│   ├── _system_strategy.py       Strategie 4: gekoppeltes Sympy-System
│   ├── _strategy_helpers.py      gemeinsame Helfer (solvable_targets, …)
│   ├── _persistent_cache.py      lambdify-Cache (Disk + Process-Pool)
│   ├── _fast_solver.py           Numerische Schnellauswertung
│   ├── _logging_setup.py         File-Logging in ~/.magnetismus_rechner
│   ├── graph.py                  Variable-Sharing-Graph & Universum
│   ├── search.py                 Fuzzy-Suche mit Synonym-Expansion
│   └── step_record.py            ChainStep / FailureMode / MissingVarsError
├── ui/
│   ├── main_window.py            QStackedWidget mit den 3 Seiten + Settings
│   ├── search_panel.py           Seite 1: Zielsuche
│   ├── input_form.py             Seite 2: Universal-Eingabeformular
│   ├── var_row.py                Eine Zeile mit Symbol, Wert, Einheit
│   ├── results_view.py           Seite 3: Lösungsweg-Karten
│   ├── settings_view.py          Theme & Anzeige-Stellen
│   └── solve_worker.py           QThread-Wrapper um solve_chain
├── data/
│   ├── synonyms.py               DE-Synonyme/Aliasse pro Formel & Variable
│   ├── formula_contexts.py       Geometrie-Filter (Toroid, gerade, …)
│   └── variable_aliases.py       Variablen-Aliase (H ↔ H_Fe, …)
├── docs/
│   ├── architecture.png          Architektur-Diagramm
│   ├── algorithm_flow.png        solve_chain()-Flowchart
│   ├── generate_architecture.py  matplotlib-Quelle des ersten Diagramms
│   └── generate_algorithm_flow.py matplotlib-Quelle des zweiten
├── assets/
│   ├── icon.ico                  App-Icon (Windows)
│   └── icon.png                  App-Icon (PNG-Variante)
└── tests/
    ├── test_chain_solver.py
    ├── test_zastrow_chain.py
    ├── test_full_coverage.py
    ├── test_search.py
    └── test_graph.py
```

---

## Lizenz

[Creative Commons BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) —
freie Nutzung für Lehre, Studium und private Zwecke unter Namensnennung;
kommerzielle Verwertung nur nach Rücksprache.

---

## requirements.txt

```text
PyQt6>=6.5
sympy>=1.12
matplotlib>=3.7
rapidfuzz>=3.0
```
