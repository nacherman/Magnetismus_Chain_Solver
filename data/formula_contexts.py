"""Manually-curated physical context labels per formula.

Manuell verifiziert: 2026-05-03
-------------------------------
Jede der 63 Formeln wurde EINZELN gegen ihren Eintrag in
output/formulas/formulas.json (name_de, circuit_description, notes,
variables) geprüft. Die Zuordnung ist bewusst KONSERVATIV gehalten:
nur tags, die physikalisch korrekt sind, werden gesetzt. Hilfsformeln
ohne geometrische Bindung sind als ``general`` getaggt; reine
Info-Einträge als ``info_only``. Nicht-triviale Reklassifizierungen
sind direkt darüber kommentiert.

Used by the chain solver to filter out chains that mix formulas from
incompatible geometries (e.g. don't apply cross_section_circle's
A = pi*d^2/4 to a toroid's inner diameter d).

Geometry vocabulary
-------------------
- toroid             : ring core (Ringkern) with inner diameter d, outer D
- solenoid           : long cylindrical coil (Zylinderspule)
- straight_conductor : single straight current-carrying wire (radial r)
- parallel_conductors: two parallel wires (separation a)
- transformer        : primary + secondary windings on a common core
- air_gap_circuit    : magnetic circuit containing iron + air gap
- voice_coil         : speaker / DC motor moving coil in radial gap
- point_charge       : single moving charge in B-field (Lorentz)
- general            : applies regardless of geometry
- circuit_rl         : RL transient / AC circuit (no specific geometry)
- resonant_lc        : resonant LC circuit
- info_only          : descriptive, not a real solver formula
"""

# ---------------------------------------------------------------------------
# Geometry contexts a formula belongs to
# ---------------------------------------------------------------------------
FORMULA_GEOMETRY = {
    # ===================================================================
    # A_grundgroessen
    # ===================================================================
    # permeability: μ = μ₀·μᵣ ist eine reine Materialbeziehung — gilt
    # in jedem Kontext (Vakuum, Eisen, Luftspalt, Leiter ...).
    "permeability":         ["general"],

    # mmf: Θ = I·N ist die Definition der Durchflutung. Gilt für JEDE
    # Spule (Ringkern, Solenoid, Trafo, Magnetkreis mit Luftspalt).
    # ``general`` reicht aus, weil es als NEUTRAL_GEOMETRY automatisch
    # überall erlaubt ist; spezifische Geometrien zusätzlich nur zu
    # Dokumentationszwecken.
    "mmf":                  ["general", "toroid", "solenoid", "transformer",
                             "air_gap_circuit"],

    # mur_from_bh: μᵣ = B/(μ₀·H) — Materialgesetz, geometrieunabhängig.
    "mur_from_bh":          ["general"],

    # turns_from_al: N = √(L/A_L). A_L ist eine Kerneigenschaft, daher
    # nur sinnvoll bei Kernen mit Datenblatt-A_L. Weder ``general``
    # noch ``straight_conductor``.
    "turns_from_al":        ["toroid", "solenoid", "transformer"],

    # mean_path_toroid: l_m = π·d_m mit d_m = (D+d)/2. EXKLUSIV für
    # Ringkern — d und D sind hier die Ringkern-Durchmesser, NICHT
    # Querschnitts- oder Leiterabstandsmasse.
    "mean_path_toroid":     ["toroid"],

    # cross_section_circle: A = π·d²/4. Reine Geometrieformel — kann
    # für Ringkern-Querschnitt, Solenoid-Querschnitt oder runden
    # Leiterquerschnitt verwendet werden. ``general`` macht sie
    # neutral; OVERLOADED_VARS warnt, dass d hier NICHT der
    # Toroid-Innendurchmesser ist.
    "cross_section_circle": ["general", "toroid", "solenoid",
                             "straight_conductor"],

    # cross_section_rect: A = b_Fe·h_Fe. Rechteckiger Kernquerschnitt
    # (E-I-, UI-Kerne). ``general`` analog zu cross_section_circle, plus
    # alle Eisenkern-Geometrien.
    "cross_section_rect":   ["general", "toroid", "solenoid",
                             "transformer", "air_gap_circuit"],

    # hysteresis_curve: rein deskriptiv (B_r, H_c). Keine Berechnung.
    "hysteresis_curve":     ["info_only"],

    # hysteresis_measurement: Versuchsaufbau mit Primär+Sekundär-
    # Wicklung am Prüfkern (typisch Ringkern). Kein eigentlicher
    # Trafo-Betrieb, aber zwei Wicklungen → ``transformer``-tauglich.
    # hysteresis_measurement: Spezifischer Oszilloskop-Versuchsaufbau
    # (Shunt-R, U_x, N1, N2, U_N2). Variablen R/N1/N2 würden in
    # normalen Trafo-Ketten zu falschen Werten führen (R ≠ Wicklungs-R,
    # N1/N2 ≠ Trafo-Verhältnis). Eigener Tag, nicht ``transformer``.
    "hysteresis_measurement": ["hysteresis_setup"],

    # convert_oersted/convert_gauss: Einheitenumrechnungen.
    # Tag ``unit_conversion`` ist NEUTRAL (immer kompatibel) und stellt
    # sicher, dass die Engine sie nie als Zwischenschritt in eine
    # physikalische Kette einbaut. Ohne dieses eigene Tag würden sie
    # als ``general``-Lieferanten von H_Oe/B_G/etc. in fremde Ketten
    # gezogen — sinnlos, weil B_T ≠ B (verschiedene Symbole).
    "convert_oersted":      ["unit_conversion"],
    "convert_gauss":        ["unit_conversion"],

    # ===================================================================
    # B_field_strength
    # ===================================================================
    # h_toroid: H = I·N/l_m. Gilt nur für Ringkern oder lange Solenoide
    # mit definierter mittlerer Feldlinienlänge l_m. NICHT für gerade
    # Leiter (dort gilt H = I/(2π·r), nicht I·N/l_m). NICHT general.
    "h_toroid":             ["toroid", "solenoid"],

    # h_straight_conductor: H = I/(2π·r). r ist Radialabstand vom Leiter.
    "h_straight_conductor": ["straight_conductor"],

    # h_field_2d: kartesische Komponenten der gleichen Feldformel.
    "h_field_2d":           ["straight_conductor"],

    # h_superposition: Hat leeres ``solve_for`` und keine echten
    # numerischen Variablen (H1, H2 sind freie Symbole, nicht in
    # ``variables``). Nur über Direktauswahl im Searchpanel sinnvoll;
    # darf nicht als Producer in Ketten auftauchen. → info_only.
    "h_superposition":      ["info_only"],

    # ===================================================================
    # C_flux_density
    # ===================================================================
    # b_from_h: B = μ₀·μᵣ·H — Materialgesetz, gilt überall im Material.
    "b_from_h":             ["general"],

    # b_from_flux: B = Φ/A. Definitorisch ja, ABER nur sinnvoll wenn
    # eine echte Querschnittsfläche A senkrecht zum Feld existiert.
    # Bei einem geraden Einzelleiter oder bei Lorentz-Kraft auf eine
    # Punktladung gibt es kein "A" — ``general`` würde hier zu
    # Quatsch-Ketten führen (z.B. cross_section_circle.r → A → Φ).
    # Daher kein ``general``: nur Geometrien mit Eisen-/Luftquerschnitt.
    "b_from_flux":          ["toroid", "solenoid",
                             "air_gap_circuit", "transformer"],

    # ===================================================================
    # D_flux
    # ===================================================================
    # flux: Φ = B·A. Wie b_from_flux: kein ``general``, sonst würde
    # ein straight_conductor- oder point_charge-Problem die Fläche
    # eines Leiterquerschnitts mit der eines Magnetkerns verwechseln.
    "flux":                 ["toroid", "solenoid",
                             "air_gap_circuit", "transformer"],
    "convert_maxwell":      ["unit_conversion"],

    # ===================================================================
    # E_magnetic_circuit
    # ===================================================================
    # reluctance: R_m = l/(μ₀·μᵣ·A). Setzt einen DEFINIERTEN
    # Magnetkreisabschnitt voraus — gerader Leiter oder Punktladung
    # haben kein R_m. Daher KEIN ``general``. Trafo neu hinzu, weil
    # Trafokerne explizit Reluktanzen haben.
    "reluctance":           ["toroid", "solenoid", "air_gap_circuit",
                             "transformer"],

    # ohm_magnetic: Θ = R_m·Φ. Gleiche Logik wie reluctance — NUR im
    # Magnetkreis-Kontext sinnvoll. ``general`` entfernt.
    "ohm_magnetic":         ["toroid", "solenoid", "air_gap_circuit",
                             "transformer"],

    # air_gap_circuit: Θ = H_Fe·l_Fe + H_L·l_L — explizit Luftspalt.
    "air_gap_circuit":      ["air_gap_circuit"],

    # mmf_iron_circuit: Θ = H·l_Fe — REINER Eisenkreis ohne Luftspalt.
    # Brücken-Formel für die häufigste Aufgabenstellung
    # "Magnetkreis ohne Luftspalt". Nutzt H (nicht H_Fe) und l_Fe als
    # Variablennamen — passt zu h_toroid (das H produziert) und zu
    # air_gap_circuit (das l_Fe produziert).
    "mmf_iron_circuit":     ["toroid", "solenoid", "transformer",
                             "air_gap_circuit"],

    # h_airgap_from_b: H_L = B/μ₀ — Luftspalt-spezifisch.
    "h_airgap_from_b":      ["air_gap_circuit"],

    # iron_core_volume: V_Fe = A_Fe·l_Fe — geometrische Hilfsformel
    # für jede Aufgabe mit Eisenvolumen (P_v Eisenverluste, etc.).
    "iron_core_volume":     ["toroid", "solenoid", "transformer",
                             "air_gap_circuit"],

    # ===================================================================
    # F_inductance
    # ===================================================================
    # inductance_basic: L = μ₀·μᵣ·A·N²/l. Klassische Solenoid-/
    # Toroidformel. NICHT für gerade Leiter oder Trafo (Trafo nutzt
    # eher A_L oder die Hauptgleichung).
    "inductance_basic":     ["solenoid", "toroid"],

    # inductance_al: L = A_L·N². Gilt für jeden Kern mit A_L.
    "inductance_al":        ["toroid", "solenoid", "transformer"],

    # inductance_flux: L = Φ·N/I — Definition der Induktivität über
    # verketteten Fluss. Geometrieunabhängig.
    # inductance_flux: L = N·Φ/I. Setzt eine Spule mit definierter
    # Windungszahl N voraus — gerader Leiter, parallele Leiter und
    # Punktladung haben kein L. Daher KEIN ``general``.
    "inductance_flux":      ["toroid", "solenoid", "transformer",
                             "air_gap_circuit"],

    # al_definition: A_L = μ₀·μᵣ·A_Fe/l_Fe. Eisenkern mit definierter
    # Geometrie.
    "al_definition":        ["toroid", "solenoid", "transformer"],

    # ===================================================================
    # G_forces
    # ===================================================================
    # force_on_conductor: F = B·I·l_w·z. Kraft auf einen geraden Leiter
    # im B-Feld. ``air_gap_circuit`` aus dem Vortagging ENTFERNT —
    # diese Formel berechnet keinen Magnetkreis, sondern eine
    # Lorentzkraft. Bleibt: gerader Leiter und Tauchspule (Motor).
    "force_on_conductor":   ["straight_conductor", "voice_coil"],

    # holding_force: F = B²·A/(2μ₀). Maxwell-Zugkraft am Polschuh —
    # nur im Luftspalt-Magnetkreis sinnvoll.
    "holding_force":        ["air_gap_circuit"],

    # force_two_conductors: F/l zwischen zwei parallelen Leitern.
    "force_two_conductors": ["parallel_conductors"],

    # voice_coil_length: l_w = N·π·d_m. Tauchspule.
    "voice_coil_length":    ["voice_coil"],

    # lorentz_force_charge: F = Q·v·B auf einzelne bewegte Ladung.
    "lorentz_force_charge": ["point_charge"],

    # ===================================================================
    # H_energy
    # ===================================================================
    # energy_magnetic: W = ½·L·I². Gilt für jede Induktivität — ``general``
    # macht sie überall erlaubt; ``circuit_rl`` zusätzlich für Klarheit.
    "energy_magnetic":      ["general", "circuit_rl"],

    # hysteresis_energy_loss: nur Visualisierung der Schleifenfläche.
    "hysteresis_energy_loss": ["info_only"],

    # iron_loss_total: P_v = w_H·f·V_Fe. Gilt für JEDEN Eisenkern im
    # Wechselfeld (Trafo, Drossel, Motor). Toroid hinzu, weil
    # Ringkerndrosseln im Wechselfeld auch Eisenverluste haben;
    # ``air_gap_circuit`` entfernt (Luftspalt selbst hat keine
    # Hystereseverluste; das Eisen hat sie unabhängig vom Spalt).
    "iron_loss_total":      ["transformer", "toroid", "solenoid"],

    # ===================================================================
    # I_induction
    # ===================================================================
    # faraday: u₀ = -N·ΔΦ/Δt. Geometrieunabhängiges Grundgesetz.
    "faraday":              ["general", "transformer"],

    # self_induction: u₀ = -L·ΔI/Δt. Gilt für jede Induktivität.
    "self_induction":       ["circuit_rl", "general"],

    # motional_emf: u₀ = B·l·v für EINZELleiter. ``voice_coil`` aus dem
    # Vortagging entfernt — eine Tauchspule hat N Windungen und nutzt
    # motional_emf_turns. Bleibt: ``general`` (Schienen-Generator,
    # Stab im Feld).
    "motional_emf":         ["general"],

    # motional_emf_turns: u_i = N·B·l_w·v. Mehrwindungs-Generator
    # bzw. Tauchspule.
    "motional_emf_turns":   ["voice_coil", "general"],

    # faraday_turns: Umkehrung von Faraday → N gesucht. Geometrie-
    # unabhängig, häufig im Trafo-Kontext.
    "faraday_turns":        ["general", "transformer"],

    # ===================================================================
    # J_rl_transients
    # ===================================================================
    "rl_time_constant":     ["circuit_rl"],
    "rl_current_on":        ["circuit_rl"],
    "rl_voltage_on":        ["circuit_rl"],
    "rl_current_off":       ["circuit_rl"],
    "rl_voltage_on_r":      ["circuit_rl"],
    "rl_voltage_off_l":     ["circuit_rl"],
    "rl_voltage_off":       ["circuit_rl"],
    "rl_switching_time":    ["circuit_rl"],
    "rl_switching_time_off":["circuit_rl"],

    # steady_current: I = U/R — reine Ohm-Beziehung, ``general`` neutral.
    "steady_current":       ["circuit_rl", "general"],

    # ===================================================================
    # K_ac_coil
    # ===================================================================
    "rl_series_ac":         ["circuit_rl"],
    "coil_quality":         ["circuit_rl"],

    # inductive_reactance: X_L = 2π·f·L. Gilt für jede AC-Induktivität.
    "inductive_reactance":  ["circuit_rl", "general"],

    # coils_series/parallel: reine Schaltungstopologie, geometrieunabh.
    "coils_series":         ["general"],
    "coils_parallel":       ["general"],

    "resonance_freq":       ["resonant_lc"],
    "schwingkreis_guete":   ["resonant_lc"],
    "schwingkreis_bandwidth": ["resonant_lc"],
    "resonance_impedance":  ["resonant_lc"],

    # ===================================================================
    # L_transformer
    # ===================================================================
    "transformer_ratio":    ["transformer"],
    "transformer_impedance":["transformer"],
    "transformer_impedance_l": ["transformer"],
    "transformer_impedance_c": ["transformer"],
    "transformer_losses":   ["transformer"],
    "transformer_main_eq":  ["transformer"],
}


# ---------------------------------------------------------------------------
# Per-formula required physical setup (German free-form note)
# ---------------------------------------------------------------------------
REQUIRES_INPUTS = {
    "permeability":           "Materialeigenschaft, gilt überall (lineare Bereich)",
    "mmf":                    "Spule mit N Windungen und Strom I",
    "mur_from_bh":            "Linearer Bereich der B-H-Kurve, vor Sättigung",
    "turns_from_al":          "Kern mit bekanntem A_L-Wert (Datenblatt)",
    "mean_path_toroid":       "Ringkern mit Innen- und Aussendurchmesser",
    "cross_section_circle":   "Runde Querschnittsfläche (Kern oder Leiter)",
    "hysteresis_curve":       "Info-only — keine Berechnung",
    "hysteresis_measurement": "Versuchsaufbau mit Primär+Sekundärwicklung am Oszilloskop",
    "convert_oersted":        "Einheitenumrechnung CGS↔SI",
    "convert_gauss":          "Einheitenumrechnung CGS↔SI",

    "h_toroid":               "Ringkern oder lange Zylinderspule, mittlere Feldlinienlänge l_m",
    "h_straight_conductor":   "Langer gerader Leiter, radialer Abstand r vom Leiter",
    "h_field_2d":             "Langer gerader Leiter im Ursprung, kartesische Koordinaten (x,y)",
    "h_superposition":        "Zwei parallele Leiter mit bekannten Positionen",

    "b_from_h":               "Homogenes, isotropes Material, linearer Bereich",
    "b_from_flux":            "Bekannte Querschnittsfläche A senkrecht zu Feldlinien",

    "flux":                   "Homogenes B-Feld senkrecht zur Fläche A",
    "convert_maxwell":        "Einheitenumrechnung CGS↔SI",

    "reluctance":             "Homogener Kernabschnitt, l und A bekannt",
    "ohm_magnetic":           "Magnetkreis mit bekanntem R_m und Θ oder Φ",
    "air_gap_circuit":        "Eisenkern + Luftspalt; Flussdichte konstant über Kreis",
    "mmf_iron_circuit":       "Reiner Eisenkreis ohne Luftspalt; Θ = H·l_Fe",
    "h_airgap_from_b":        "Feldstärke im Luftspalt aus Flussdichte (μᵣ=1)",
    "iron_core_volume":       "Eisenvolumen aus Querschnitt und Pfadlänge",
    "cross_section_rect":     "Rechteckiger Kernquerschnitt (E-I/UI-Kern)",

    "inductance_basic":       "Spule mit homogenem Kern (Toroid/Solenoid)",
    "inductance_al":          "Kern mit bekanntem A_L (typisch Ferrit-Ringkern)",
    "inductance_flux":        "Bekannter verketteter Fluss ψ = N·Φ",
    "al_definition":          "Kerngeometrie A_Fe, l_Fe und Material μᵣ bekannt",

    "force_on_conductor":     "Gerader Leiter senkrecht zu homogenem B-Feld",
    "holding_force":          "Elektromagnet mit definierter Polfläche A und Luftspalt",
    "force_two_conductors":   "Zwei parallele Leiter mit Strömen I1, I2 und Abstand a",
    "voice_coil_length":      "Tauchspule (Lautsprecher/DC-Motor) mit N runden Windungen",
    "lorentz_force_charge":   "Einzelner bewegter Ladungsträger, v ⊥ B",

    "energy_magnetic":        "Spule mit Induktivität L führt Strom I",
    "hysteresis_energy_loss": "Info-only — Hystereseschleife visuell",
    "iron_loss_total":        "Eisenkern im Wechselfeld, Volumen V_Fe und w_H bekannt",

    "faraday":                "Spule mit N Windungen, Flussänderung ΔΦ/Δt",
    "self_induction":         "Spule mit bekannter Induktivität L, Stromänderung ΔI/Δt",
    "motional_emf":           "Einzelleiter Länge l bewegt sich mit v ⊥ B",
    "motional_emf_turns":     "Spule mit N Windungen bewegt sich im B-Feld",
    "faraday_turns":          "Bekannte u₀ und ΔΦ/Δt → Windungszahl gesucht",

    "rl_time_constant":       "RL-Reihenkreis mit L und R",
    "rl_current_on":          "RL-Kreis, Schalter wird zur Zeit t=0 geschlossen",
    "rl_voltage_on":          "RL-Kreis, Spulenspannung beim Einschalten",
    "rl_current_off":         "RL-Kreis, Schalter wird geöffnet",
    "rl_voltage_on_r":        "RL-Kreis, Widerstandsspannung beim Einschalten",
    "rl_voltage_off_l":       "RL-Kreis, Spulenspannung-Betrag beim Ausschalten",
    "rl_voltage_off":         "RL-Kreis, Spannung beim Ausschalten",
    "rl_switching_time":      "RL-Einschalten, Zeit für gegebenen i_L gesucht",
    "rl_switching_time_off":  "RL-Ausschalten, Zeit für gegebenen i_L gesucht",
    "steady_current":         "Eingeschwungener RL-Kreis, U und R bekannt",

    "rl_series_ac":           "RL-Reihenschaltung an sinusförmiger Wechselspannung",
    "coil_quality":           "Reale Spule mit Wicklungswiderstand R_L",
    "inductive_reactance":    "Ideale Induktivität an Wechselspannung",
    "coils_series":           "Mehrere Spulen in Reihe ohne magnetische Kopplung",
    "coils_parallel":         "Mehrere Spulen parallel ohne magnetische Kopplung",
    "resonance_freq":         "LC-Schwingkreis (Reihe oder Parallel)",
    "schwingkreis_guete":     "LC-Schwingkreis mit Verlustwiderstand R_v",
    "schwingkreis_bandwidth": "LC-Schwingkreis, f₀ und Q bekannt",
    "resonance_impedance":    "LC-Schwingkreis, Wellenwiderstand",

    "transformer_ratio":      "Idealer Trafo, Primär+Sekundär",
    "transformer_impedance":  "Trafo zur Impedanzanpassung (Widerstand)",
    "transformer_impedance_l":"Trafo mit reaktiver Last (Induktivität)",
    "transformer_impedance_c":"Trafo mit reaktiver Last (Kapazität)",
    "transformer_losses":     "Realer Trafo mit Eisen+Kupferverlusten",
    "transformer_main_eq":    "Netztrafo (50 Hz), Eisenkernquerschnitt A_Fe in cm²",
}


# ---------------------------------------------------------------------------
# Per-formula notes on overloaded variables
# Only formulas whose variable meaning genuinely differs from the
# "generic" interpretation other formulas use.
# ---------------------------------------------------------------------------
OVERLOADED_VARS = {
    # mean_path_toroid: hier sind d und D die RINGKERN-Durchmesser
    # (innen/aussen). Diese Bedeutung kollidiert mit dem d aus
    # cross_section_circle (Kreisquerschnitt) und mit dem r aus
    # h_straight_conductor (Radialabstand). Auch d_m steht hier für
    # den mittleren Toroid-Durchmesser, NICHT für den Tauchspulen-d_m
    # (mittlerer Windungsdurchmesser).
    "mean_path_toroid": {
        "d":   "Innendurchmesser des Ringkerns (NICHT Querschnitts-d, NICHT Leiter-Abstand)",
        "D":   "Aussendurchmesser des Ringkerns",
        "d_m": "Mittlerer Toroid-Durchmesser = (D+d)/2 (NICHT Tauchspulen-d_m)",
        "l_m": "Mittlere Feldlinienlänge des Ringkerns = π·d_m",
    },
    # cross_section_circle: hier ist d der KREISDURCHMESSER der Fläche
    # (Kern- oder Leiterquerschnitt) — NICHT der Innendurchmesser
    # eines Ringkerns. r ist der RADIUS dieses Kreises, NICHT der
    # Radialabstand vom Leiter (wie bei h_straight_conductor).
    "cross_section_circle": {
        "d": "Durchmesser des Kreisquerschnitts (Kern oder Leiter) — NICHT Toroid-Innendurchmesser",
        "r": "Radius des Kreisquerschnitts — NICHT Radialabstand vom Leiter",
        "A": "Querschnittsfläche (Kreis), nicht Polfläche / nicht Eisenquerschnitt",
    },
    # cross_section_rect: A = b_Fe·h_Fe. Variablennamen mit _Fe-Suffix
    # vermeiden Kollision mit Schwingkreis-Bandbreite b (Hz) und mit
    # generischem h.
    "cross_section_rect": {
        "A":    "Querschnittsfläche eines Rechteck-Eisenkerns",
        "b_Fe": "Breite des Rechteckquerschnitts in m (NICHT Bandbreite b!)",
        "h_Fe": "Höhe des Rechteckquerschnitts in m (NICHT Höhe einer Spule)",
    },
    # mmf_iron_circuit: Θ = H·l_Fe — H und l_Fe haben hier dieselbe
    # Bedeutung wie in air_gap_circuit (H_Fe·l_Fe), nur ohne Subscript
    # für H, weil das Symbol direkt aus h_toroid/b_from_h kommt und
    # sonst kein Producer für "H_Fe" existiert.
    "mmf_iron_circuit": {
        "H":    "magnetische Feldstärke im Eisen (= H_Fe in air_gap_circuit)",
        "l_Fe": "mittlere Feldlinienlänge im Eisenkern",
    },
    # h_airgap_from_b: H_L = B/μ₀. B ist die Flussdichte im LUFTSPALT
    # (= im Eisen wegen Flusserhaltung). μ₀ als Konstante.
    "h_airgap_from_b": {
        "H_L": "magnetische Feldstärke im Luftspalt",
        "B":   "Flussdichte (im Spalt = im Eisen wegen Flusserhaltung)",
    },
    # iron_core_volume: V_Fe = A_Fe·l_Fe. Kompatibel zu iron_loss_total
    # (V_Fe in m³) und al_definition (A_Fe in m², l_Fe in m).
    "iron_core_volume": {
        "V_Fe": "Eisenkernvolumen in m³",
        "A_Fe": "Eisenkernquerschnitt in m² (für SI-Berechnung)",
        "l_Fe": "Mittlere Feldlinienlänge im Eisen",
    },
    # h_straight_conductor: r ist hier der RADIALABSTAND vom Leiter,
    # NICHT der Radius eines Kreisquerschnitts.
    "h_straight_conductor": {
        "r": "Radialer Abstand vom Leiter (NICHT Radius eines Querschnitts, NICHT Toroid-Mass)",
    },
    "h_field_2d": {
        "x": "Auswertungs-Koordinate, Leiter im Ursprung",
        "y": "Auswertungs-Koordinate, Leiter im Ursprung",
    },
    "h_superposition": {
        "x_conductor1": "x-Position von Leiter 1",
        "x_conductor2": "x-Position von Leiter 2",
        "x_eval": "Punkt an dem H ausgewertet wird",
        "I1": "Strom in Leiter 1 (Vorzeichen = Richtung)",
        "I2": "Strom in Leiter 2 (Vorzeichen = Richtung)",
    },
    # force_two_conductors: a ist der ABSTAND zwischen den beiden
    # Leitern, NICHT eine Spulenlänge oder Rechteckseite.
    "force_two_conductors": {
        "a": "Abstand zwischen zwei parallelen Leitern (NICHT Spulenlänge, NICHT Rechteckseite)",
        "I1": "Strom in Leiter 1",
        "I2": "Strom in Leiter 2",
    },
    "h_toroid": {
        "l_m": "Mittlere Feldlinienlänge im Toroid/Solenoid (für Toroid: l_m = π·d_m)",
        "N": "Windungszahl der gesamten Spule",
    },
    # voice_coil_length: d_m ist hier der MITTLERE WINDUNGSDURCHMESSER
    # der Tauchspule, NICHT der mittlere Toroid-Durchmesser. l_w ist
    # die GESAMTE wirksame Leiterlänge (= N·π·d_m), nicht die Länge
    # eines einzelnen Leiters.
    "voice_coil_length": {
        "d_m": "Mittlerer Windungsdurchmesser der Tauchspule (NICHT Toroid-d_m)",
        "N":   "Windungszahl der Tauchspule",
        "l_w": "Gesamte wirksame Leiterlänge (= N·π·d_m)",
    },
    # force_on_conductor: l_w ist die wirksame Länge des Leiters
    # senkrecht zu B (NICHT die Länge des Eisenpfades l_Fe). z ist
    # die Anzahl PARALLELER Leiter, NICHT eine Tiefe oder Windungszahl.
    "force_on_conductor": {
        "l_w": "Wirksame Leiterlänge senkrecht zu B (NICHT Eisenpfad)",
        "z":   "Anzahl paralleler Leiter (NICHT Tiefe / NICHT Windungszahl)",
    },
    "motional_emf": {
        "l_w": "Wirksame Länge des bewegten Leiters senkrecht zu v und B",
        "v":   "Geschwindigkeit des Leiters senkrecht zu B",
    },
    "motional_emf_turns": {
        "l_w": "Wirksame Leiterlänge je Windung",
        "N":   "Windungszahl der bewegten Spule",
    },
    # lorentz_force_charge: Q ist hier die elektrische LADUNG in
    # Coulomb (z.B. Elektron 1.602e-19 C). Verwechslungsgefahr mit
    # Q_coil (Gütefaktor) und mit Wärme/Blindleistung Q.
    "lorentz_force_charge": {
        "Q": "Elektrische Ladung in Coulomb (NICHT Wärme, NICHT Blindleistung, NICHT Gütefaktor)",
        "v": "Geschwindigkeit der Punktladung (senkrecht zu B)",
    },
    # reluctance: l ist die mittlere Feldlinienlänge im KERNABSCHNITT
    # (für Toroid l = l_m = π·d_m, für Luftspalt l = δ). A ist der
    # Querschnitt des Kerns SENKRECHT zum Fluss.
    "reluctance": {
        "l": "Mittlere Feldlinienlänge im Kernabschnitt (für Toroid l = l_m = π·d_m)",
        "A": "Querschnittsfläche des Kernabschnitts senkrecht zum Fluss",
    },
    # inductance_basic: l ist mittlere Feldlinienlänge der Spule.
    # Verwechslungsgefahr mit l_w (wirksame Leiterlänge bei Kraft/EMF).
    "inductance_basic": {
        "l": "Mittlere Feldlinienlänge der Spule (für Toroid l = π·d_m, für Solenoid Spulenlänge)",
        "A": "Querschnittsfläche des Spulenkerns",
        "N": "Windungszahl der Spule",
    },
    # air_gap_circuit: l_L ist die LUFTSPALTLÄNGE δ (oft sehr klein),
    # NICHT die gesamte Kreislänge.
    "air_gap_circuit": {
        "l_Fe": "Mittlere Feldlinienlänge im Eisenkern",
        "l_L":  "Luftspaltlänge δ (NICHT gesamte Kreislänge)",
        "H_Fe": "H-Feldstärke im Eisen (aus B-H-Kurve)",
        "H_L":  "H-Feldstärke im Luftspalt = B/μ₀",
    },
    # transformer_main_eq: ACHTUNG — A_Fe in cm² (nicht m²)! Konstante
    # 4.44·10⁴ ist auf cm² normiert.
    "transformer_main_eq": {
        "A_Fe": "Eisenkernquerschnitt in cm² (ACHTUNG: cm², nicht m²)",
        "N":    "Windungszahl der betrachteten Wicklung",
    },
    "transformer_ratio": {
        "N1": "Windungszahl primär (Eingang)",
        "N2": "Windungszahl sekundär (Ausgang)",
        "I1": "Primärstrom",
        "I2": "Sekundärstrom",
    },
    "transformer_impedance": {
        "R1": "Eingangs-/Primärwiderstand (transformierter Wert)",
        "R2": "Ausgangs-/Sekundärwiderstand (Last)",
        "u":  "Übersetzungsverhältnis ü = N1/N2",
    },
    "transformer_impedance_l": {
        "L1": "Primärinduktivität",
        "L2": "Sekundärinduktivität",
    },
    # transformer_impedance_c: ACHTUNG Indexvertauschung gegenüber R/L!
    "transformer_impedance_c": {
        "C1": "Primärkapazität",
        "C2": "Sekundärkapazität (ACHTUNG: ü = √(C2/C1), Indexvertauschung!)",
    },
    # holding_force: A ist die GESAMTE Polfläche (bei U-Kern oft
    # 2× Polquerschnitt). B ist die Flussdichte IM LUFTSPALT, nicht
    # im Eisen.
    "holding_force": {
        "A": "Gesamte Polfläche (oft 2× Polquerschnitt bei U-Kern), NICHT Kernquerschnitt allgemein",
        "B": "Flussdichte im Luftspalt",
    },
    "rl_current_off": {
        "I0":  "Anfangsstrom vor dem Abschalten (oft = U/R)",
        "tau": "Zeitkonstante L/R_E (Entladewiderstand!)",
    },
    "rl_voltage_off_l": {
        "U":   "Quellspannung vor dem Abschalten (NICHT aktuelle Spannung)",
        "tau": "Zeitkonstante L/R_E",
    },
    "rl_voltage_off": {
        "U":   "Quellspannung vor dem Abschalten",
        "tau": "Zeitkonstante L/R_E",
    },
    # iron_loss_total: V_Fe ist VOLUMEN in m³, nicht Querschnitt in m².
    "iron_loss_total": {
        "V_Fe": "Eisenkernvolumen in m³ (NICHT Querschnitt)",
        "w_H":  "Hystereseverlustdichte in Ws/m³ (Schleifenfläche)",
    },
    # hysteresis_measurement: R ist hier der MESS-SHUNT im Primärkreis
    # (typisch wenige Ohm), NICHT der Wicklungswiderstand. l ist die
    # mittlere Feldlinienlänge des PRÜFKERNS.
    "hysteresis_measurement": {
        "R": "Mess-Shunt im Primärkreis (NICHT Wicklungswiderstand)",
        "l": "Mittlere Feldlinienlänge des Prüfkerns",
        "N1": "Primärwindungszahl",
        "N2": "Sekundärwindungszahl",
    },
    # schwingkreis_guete: R_v ist VERLUSTwiderstand des Kreises
    # (typisch der Wicklungswiderstand der Spule), NICHT eine Last.
    "schwingkreis_guete": {
        "R_v": "Verlust-/Reihenwiderstand des Schwingkreises (NICHT Lastwiderstand)",
    },
    # coil_quality: R_L ist der WICKLUNGSWIDERSTAND der Spule (Kupfer),
    # NICHT eine Last. Q_coil ist GÜTEFAKTOR — Verwechslungsgefahr
    # mit Q (Ladung) bei lorentz_force_charge.
    "coil_quality": {
        "R_L": "Wicklungs-/Verlustwiderstand der Spule (NICHT Lastwiderstand)",
        "Q_coil": "Gütefaktor der Spule (NICHT Ladung Q!)",
    },
    "inductance_flux": {
        "Phi": "Magnetischer Fluss durch eine Windung (verketteter Fluss = N·Φ)",
        "N":   "Windungszahl",
    },
    "faraday": {
        "dPhi_dt": "Flussänderungsrate ΔΦ/Δt",
        "N": "Windungszahl der Induktionsspule",
    },
    "faraday_turns": {
        "dPhi": "Flussänderung (Betrag)",
        "dt":   "Zeitintervall der Flussänderung",
    },
    # al_definition: A_Fe in m² (für SI-konsistente Rechnung), im
    # Gegensatz zu transformer_main_eq wo A_Fe in cm² steht!
    "al_definition": {
        "A_Fe": "Eisenkernquerschnitt in m² (für SI-Berechnung — ACHTUNG: bei transformer_main_eq in cm²!)",
        "l_Fe": "Mittlere Feldlinienlänge im Eisen",
    },
}


# ---------------------------------------------------------------------------
# Hard-blocklist: if the problem context is geometry X, do NOT use
# any formula tagged exclusively with one of these geometries.
# A formula that is also tagged "general" is still allowed.
# ---------------------------------------------------------------------------
INCOMPATIBLE_GEOMETRIES = {
    # toroid: blockt Geometrien, die mit Ringkern nicht vereinbar sind.
    # circuit_rl bleibt erlaubt (Ringkernspule kann in RL-Kreis sein),
    # transformer ebenfalls (Ringkern-Trafo).
    "toroid": [
        "straight_conductor", "parallel_conductors",
        "voice_coil", "point_charge", "resonant_lc",
    ],
    "solenoid": [
        "straight_conductor", "parallel_conductors",
        "voice_coil", "point_charge",
        # Eine freistehende Solenoid-Drossel hat keinen Magnetkreis
        # mit Luftspalt und auch keine Maxwell'sche Zugkraft. Ohne
        # diesen Block würde holding_force in Solenoid-Ketten gezogen.
        "air_gap_circuit",
    ],
    "straight_conductor": [
        "toroid", "solenoid", "transformer",
        "voice_coil", "air_gap_circuit", "resonant_lc",
    ],
    "parallel_conductors": [
        "toroid", "solenoid", "transformer", "voice_coil",
        "air_gap_circuit", "resonant_lc", "point_charge",
    ],
    "transformer": [
        "straight_conductor", "parallel_conductors",
        "voice_coil", "point_charge",
    ],
    # air_gap_circuit: zusätzlich voice_coil blockiert (Tauchspule hat
    # zwar einen Luftspalt, aber andere Geometrie und Formelmenge).
    "air_gap_circuit": [
        "straight_conductor", "parallel_conductors",
        "point_charge", "resonant_lc", "voice_coil",
    ],
    "voice_coil": [
        "toroid", "solenoid", "straight_conductor",
        "parallel_conductors", "transformer",
        "point_charge", "resonant_lc", "air_gap_circuit",
    ],
    "point_charge": [
        "toroid", "solenoid", "transformer", "voice_coil",
        "air_gap_circuit", "resonant_lc", "parallel_conductors",
        "straight_conductor",
    ],
    "circuit_rl": [
        "voice_coil", "point_charge",
        "straight_conductor", "parallel_conductors",
    ],
    "resonant_lc": [
        "toroid", "solenoid", "straight_conductor",
        "parallel_conductors", "transformer", "voice_coil",
        "point_charge", "air_gap_circuit",
    ],
}


# ---------------------------------------------------------------------------
# Heuristic rules to detect the user's physical context from input
# variable names. Order matters — first match wins. Each rule is a tuple
# of (rule_name, required_var_set, geometry_tag).
# Most-specific rules MUST come first.
# ---------------------------------------------------------------------------
DETECT_CONTEXT = [
    # --- Toroid: beide Durchmesser ist das stärkste Signal.
    ("toroid_DandD",            {"D", "d"},                 "toroid"),
    ("toroid_inner_outer_path", {"D", "d", "N"},            "toroid"),
    ("toroid_dm_path",          {"d_m", "N"},               "toroid"),

    # --- Air gap: Eisen- und Luftspaltpfad gleichzeitig spezifiziert.
    ("air_gap_iron_and_gap",    {"l_Fe", "l_L"},            "air_gap_circuit"),
    ("air_gap_holding_force",   {"B", "A", "F"},            "air_gap_circuit"),

    # --- Transformer: zwei Wicklungen oder Primär/Sekundär-Indizes.
    ("transformer_2windings",   {"N1", "N2"},               "transformer"),
    ("transformer_uratio",      {"U1", "U2"},               "transformer"),
    ("transformer_iratio",      {"I1", "I2"},               "transformer"),
    ("transformer_main_iron",   {"A_Fe", "f", "B", "U"},    "transformer"),
    # transformer_imp_R: Primär-/Sekundärwiderstände → Anpasstrafo.
    ("transformer_imp_R",       {"R1", "R2"},               "transformer"),
    # transformer_imp_L/C: Primär-/Sekundärinduktivität bzw. -kapazität.
    ("transformer_imp_L",       {"L1", "L2"},               "transformer"),
    ("transformer_imp_C",       {"C1", "C2"},               "transformer"),
    # transformer_efficiency: Eingangs-/Ausgangsleistung + η.
    ("transformer_efficiency",  {"P1", "P2"},               "transformer"),

    # --- Iron-loss / Eisenkern im Wechselfeld.
    ("iron_loss_volume",        {"w_H", "V_Fe", "f"},       "transformer"),

    # --- Hysteresis-Messung am Prüfkern.
    ("hysteresis_setup",        {"U_x", "N1", "R", "l"},    "transformer"),

    # --- Parallele Leiter: zwei Ströme + Abstand a.
    ("parallel_conductors_a",   {"I1", "I2", "a"},          "parallel_conductors"),
    ("parallel_conductors_F",   {"F_per_l", "I1", "I2"},    "parallel_conductors"),

    # --- 2D-Feld: kartesische Auswertung eines Geradenleiters.
    ("h_field_2d_xy",           {"I", "x", "y"},            "straight_conductor"),
    # --- Überlagerung zweier Geradenleiter.
    ("h_superposition_xs",      {"x_conductor1", "x_conductor2", "x_eval"},
                                                            "straight_conductor"),

    # --- Gerader Leiter: einzelner Strom und radialer Abstand r.
    ("straight_conductor_Ir",   {"I", "r"},                 "straight_conductor"),

    # --- Tauchspule: mittlerer Windungsdurchmesser + N + B (Lautsprecher).
    ("voice_coil_dm",           {"d_m", "N", "B", "I"},     "voice_coil"),
    ("voice_coil_lw_N_dm",      {"l_w", "N", "d_m"},        "voice_coil"),

    # --- Lorentz-Kraft auf Punktladung.
    ("lorentz_charge",          {"Q", "v", "B"},            "point_charge"),

    # --- Resonanter LC-Kreis (vor circuit_rl, weil L+C spezifischer ist).
    ("resonant_lc_LC",          {"L", "C"},                 "resonant_lc"),
    ("resonant_lc_Z0",          {"Z_0", "L", "C"},          "resonant_lc"),
    ("resonant_lc_bandwidth",   {"b", "f0", "Q"},           "resonant_lc"),
    ("resonant_lc_guete",       {"Q", "L", "R_v"},          "resonant_lc"),

    # --- RL-Übergang: Schaltvorgang.
    ("rl_transient_tau",        {"L", "R", "t"},            "circuit_rl"),
    ("rl_steady_current",       {"U", "R", "L"},            "circuit_rl"),
    ("rl_ac_series",            {"R", "X_L"},               "circuit_rl"),
    ("rl_coil_quality",         {"X_L", "R_L"},             "circuit_rl"),
    ("rl_reactance",            {"f", "L"},                 "circuit_rl"),

    # --- Solenoid (lange Spule) mit gegebener Länge l_m und Windungszahl.
    ("solenoid_lm",             {"l_m", "N", "I"},          "solenoid"),
]


# ---------------------------------------------------------------------------
# Helper — geometries that count as "always allowed". Used by the chain
# solver: a formula tagged "general" or "info_only" never blocks a chain.
# ---------------------------------------------------------------------------
NEUTRAL_GEOMETRIES = {"general", "info_only", "unit_conversion"}


def is_compatible(formula_id: str, active_context: str) -> bool:
    """Return True if `formula_id` may be used while solving in
    `active_context` (a geometry tag from DETECT_CONTEXT).

    Rules:
    - If the formula has any `general` / `info_only` tag, allow.
    - If the formula's tags intersect the active context, allow.
    - If any of the formula's tags is in INCOMPATIBLE_GEOMETRIES[ctx],
      block.
    - Otherwise allow conservatively.
    """
    tags = set(FORMULA_GEOMETRY.get(formula_id, []))
    # Explicit "general-only" mode from the UI must be strict.
    if active_context == "general":
        return bool(tags & NEUTRAL_GEOMETRIES)
    if tags & NEUTRAL_GEOMETRIES:
        return True
    if active_context in tags:
        return True
    blocked = set(INCOMPATIBLE_GEOMETRIES.get(active_context, []))
    if tags & blocked and not (tags - blocked):
        return False
    return True


def detect_context(input_vars):
    """Given an iterable of variable names the user supplied, return the
    first matching geometry tag from DETECT_CONTEXT, or None.
    """
    have = set(input_vars)
    for _name, required, geom in DETECT_CONTEXT:
        if required.issubset(have):
            return geom
    return None
