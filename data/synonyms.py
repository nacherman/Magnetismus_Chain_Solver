"""German synonym / alias dictionary for fuzzy formula search.

Two maps:

* ``FORMULA_ALIASES`` — extra search tokens per formula id. Things
  students naturally type but that don't appear in ``name_de`` or
  ``circuit_description``: nicknames, alternative spellings, related
  problem types ("Spule an Gleichspannung", "Hopkinson", etc.).
* ``VARIABLE_ALIASES`` — extra search tokens per declared variable
  name. Lets a query like "Permeabilitätszahl" find every formula that
  uses ``mu_r``, since "Permeabilitätszahl" expands to ``mu_r``.

The search engine treats both maps as additive — they are concatenated
into the per-formula haystack before fuzzy scoring.
"""

# Manuell verifiziert gegen formulas.json: 2026-05-03
# Jede Alias-Liste wurde gegen name_de, name_en, circuit_description, notes
# und variables[*].description der jeweiligen Formel geprüft.

# Extra synonyms / common typings per formula id.
FORMULA_ALIASES = {
    # name_de "Permeabilität"; description nennt μ₀ (Vakuum/Luft), μᵣ
    # (ferromagnetisch/paramagnetisch/diamagnetisch). "magnetische
    # leitfähigkeit" entfernt — nicht in der Beschreibung und kein
    # gängiger Schweizer Lehrbegriff.
    'permeability': [
        'permeabilität', 'permeabilitaet', 'absolute permeabilität',
        'mu', 'μ', 'μ = μ₀ · μᵣ',
        'ferromagnetisch', 'paramagnetisch', 'diamagnetisch',
        'vakuum permeabilität', 'luft permeabilität',
    ],
    # name_de "Durchflutung (Magnetomotorische Kraft)"; notes:
    # "Auch als 'magnetische Spannung' bezeichnet". Standard-Synonym
    # "Amperewindungen" beibehalten — gängige Bezeichnung in der ET.
    'mmf': [
        'durchflutung', 'magnetomotorische kraft', 'mmf',
        'magnetische spannung', 'theta', 'Θ', 'Θ = I · N', 'I·N', 'IN',
        'amperewindungen', 'ampere-windungen', 'ampere windungen',
        'magnetomotorisch',
    ],
    # name_de "Permeabilitätszahl aus B-H-Kurve"; description nennt
    # B-H-Kurve, Magnetisierungskennlinie, Betriebspunkt.
    'mur_from_bh': [
        'permeabilitätszahl', 'permeabilitaetszahl', 'rel. permeabilität',
        'relative permeabilität', 'mur', 'mu_r', 'μᵣ', 'mu r',
        'b/h', 'aus b und h', 'magnetisierungskennlinie',
        'b-h-kurve', 'b h kurve', 'betriebspunkt',
    ],
    # name_de "Windungszahl aus Kernkonstante A_L"; description
    # erwähnt A_L-Wert, Datenblatt, Kernmaterial.
    'turns_from_al': [
        'windungszahl', 'al-wert', 'a_l-wert', 'kernfaktor',
        'kernkonstante', 'al wert',
        'n aus al', 'a_l', 'al konstante',
        'windungen aus kern',
    ],
    # name_de "Mittlere Feldlinienlänge — Ringkern"; Variablen d_m
    # (mittlerer Durchmesser), D (Aussendurchmesser), d (Innendurchmesser).
    'mean_path_toroid': [
        'mittlere feldlinienlänge', 'feldlinienlaenge', 'l_m',
        'ringkern länge', 'ringkern feldlinie', 'toroid umfang',
        'mittlerer durchmesser', 'd_m', 'aussendurchmesser ringkern',
    ],
    # name_de "Kreisquerschnitt"; Formel A = πd²/4 = πr².
    'cross_section_circle': [
        'querschnitt', 'kreisquerschnitt', 'kreisfläche',
        'fläche kreis', 'a = pi d² / 4', 'pi r²', 'kreisflaeche',
        'querschnittsfläche kreis',
    ],
    # name_de "Magnetischer Widerstand (Reluktanz)"; description
    # nennt Hopkinson nicht direkt, aber ist Standardbegriff für
    # "magnetisches Ohmsches Gesetz" — beibehalten.
    'reluctance': [
        'magnetischer widerstand', 'reluktanz', 'r_m', 'rm',
        'magnetwiderstand', 'hopkinson', 'magnetischer kreis widerstand',
    ],
    # name_de "Ohmsches Gesetz für den Magnetkreis"; description
    # zieht ausdrücklich Analogie zu U=R·I.
    'ohm_magnetic': [
        'ohmsches gesetz magnetkreis', 'ohmsches gesetz magnetisch',
        'theta gleich rm phi', 'Θ = R_m · Φ',
        'magnetisches ohm', 'hopkinson', 'magnetkreis gesetz',
    ],
    # name_de "Induktivität mit A_L-Wert"; Formel L = A_L · N².
    'inductance_al': [
        'induktivität mit al', 'induktivität al-wert', 'al wert',
        'l aus al', 'kernfaktor induktivität',
        'spuleninduktivität al', 'al konstante',
        'L = A_L · N²',
    ],
    # name_de "Magnetische Feldstärke — Ringkern/Zylinderspule";
    # description erwähnt Ringkern, Toroid, Zylinderspule.
    'h_toroid': [
        'feldstärke ringkern', 'feldstärke toroid', 'feldstaerke',
        'h ringkern', 'h zylinderspule', 'h solenoid',
        'feldstärke spule', 'h spule', 'toroid feldstärke',
        'H = I·N / l_m',
    ],
    # name_de "Magnetische Feldstärke — gerader Leiter"; description
    # erwähnt Rechte-Hand-Regel, konzentrische Feldlinien.
    'h_straight_conductor': [
        'feldstärke gerader leiter', 'feldstaerke leiter',
        'h leiter', 'h gerader leiter',
        'durchflossener draht', 'magnetfeld leiter',
        'rechte-hand-regel leiter', 'H = I / (2π·r)',
    ],
    # name_de "H-Feld Komponenten — gerader Leiter (2D)"; description
    # erwähnt kartesische Komponenten, Vektorfeld.
    'h_field_2d': [
        'h feld 2d', 'h-feld komponenten', 'h komponenten',
        'feldkomponenten', 'h_x', 'h_y', 'h_x h_y',
        'vektorfeld leiter', 'kartesische h-komponenten',
    ],
    # name_de "Überlagerung H-Felder zweier Leiter"; description
    # erwähnt Superpositionsprinzip ausdrücklich.
    'h_superposition': [
        'überlagerung', 'ueberlagerung', 'superposition',
        'mehrere leiter', 'h überlagerung', 'h superposition',
        'superpositionsprinzip', 'zwei leiter feld',
    ],
    # name_de "Magnetische Flussdichte aus Feldstärke"; B = μ₀·μᵣ·H.
    'b_from_h': [
        'flussdichte aus feldstärke', 'b gleich mu0 mur h',
        'b aus h', 'tesla aus feldstärke', 'flussdichte berechnen',
        'mu_0 mu_r h', 'B = μ₀·μᵣ·H',
    ],
    # name_de "Magnetische Flussdichte aus Fluss und Fläche"; B = Φ/A.
    'b_from_flux': [
        'flussdichte aus fluss', 'b aus phi', 'b = phi/a', 'B = Φ/A',
        'tesla aus weber', 'flussdichte fläche',
    ],
    # name_de "Magnetischer Fluss"; notes "1 Wb = 1 Vs = 1 T·m²".
    'flux': [
        'magnetischer fluss', 'phi', 'Φ', 'weber', 'fluss berechnen',
        'b mal a', 'flussberechnung', 'Φ = B · A', 'vs', 'wb',
    ],
    # name_de "Magnetischer Kreis mit Luftspalt"; description nennt
    # δ (Luftspaltlänge), Eisenkern, Flusserhaltung.
    'air_gap_circuit': [
        'luftspalt', 'magnetkreis luftspalt', 'eisenkreis luftspalt',
        'luftspalt magnetkreis', 'gemischter magnetkreis',
        'eisen luftspalt', 'delta luftspalt', 'δ',
        'l_fe l_l', 'flusserhaltung luftspalt',
    ],
    # name_de "Induktivität — Grundformel"; L = μ₀·μᵣ·A·N²/l.
    'inductance_basic': [
        'induktivität grundformel', 'induktivitaet', 'spuleninduktivität',
        'l aus geometrie', 'L = μ₀·μᵣ·A·N²/l',
        'spule berechnen', 'henry berechnen', 'induktivität spule',
    ],
    # name_de "Induktivität aus Fluss und Strom"; description erwähnt
    # verketteter Fluss ψ = Φ·N.
    'inductance_flux': [
        'induktivität aus fluss', 'l aus phi', 'l aus flussverkettung',
        'flussverkettung', 'verketteter fluss', 'psi',
        'L = Φ·N / I',
    ],
    # name_de "Kraft auf stromdurchflossenen Leiter im Magnetfeld";
    # description nennt Linke-Hand-Regel, Elektromotor.
    'force_on_conductor': [
        'kraft auf leiter', 'leiterkraft', 'lorentzkraft leiter',
        'F = B · I · l', 'motorkraft', 'kraft b i l',
        'linke-hand-regel', 'elektromotor kraft', 'motorprinzip',
    ],
    # name_de "Haltekraft eines Elektromagneten"; description nennt
    # Anker, Polfläche, U-förmiger Magnet, Maxwell-Zugkraft (implizit).
    'holding_force': [
        'haltekraft', 'elektromagnet', 'magnetkraft elektromagnet',
        'haftkraft', 'maxwellsche zugkraft', 'zugkraft elektromagnet',
        'anker', 'polfläche', 'F = B²·A / (2·μ₀)',
    ],
    # name_de "Kraft zwischen zwei parallelen Leitern"; description
    # nennt Ampere-Definition, Anziehung/Abstossung, Kurzschluss.
    'force_two_conductors': [
        'kraft zwischen leitern', 'parallele leiter',
        'kraft parallele leiter',
        'leiterabstoßung', 'leiteranziehung', 'amperedefinition',
        'ampere definition', 'kurzschlusskraft',
        'F/l = μ₀/(2π) · I₁·I₂/a',
    ],
    # name_de "Lorentz-Kraft auf bewegte Ladung"; description nennt
    # Hall-Effekt, Elektronenstrahlablenkung.
    'lorentz_force_charge': [
        'lorentzkraft', 'lorentz kraft', 'kraft auf ladung',
        'q v b', 'F = Q·v·B', 'bewegte ladung im magnetfeld',
        'hall effekt', 'hall-effekt', 'elektronenstrahlablenkung',
    ],
    # name_de "Wirksame Leiterlänge — Tauchspule"; description nennt
    # Lautsprecher, Gleichstrommotor, Tauchspule.
    'voice_coil_length': [
        'tauchspule', 'lautsprecher', 'voice coil',
        'wirksame länge', 'wirksame leiterlänge', 'l_w',
        'gleichstrommotor wicklung', 'l_w = N·π·d_m',
    ],
    # name_de "Energie des magnetischen Feldes"; description nennt
    # Freilaufdiode, Abschaltspannung; notes Vergleich W_C = ½·C·U².
    'energy_magnetic': [
        'magnetfeldenergie', 'spulenenergie', 'energie spule',
        '1/2 l i²', 'W = ½·L·I²', 'w = 1/2 l i quadrat',
        'gespeicherte energie spule', 'spule energie',
    ],
    # Removed entry "energy_loss" — kein passendes Formel-id;
    # Hystereseverluste werden durch hysteresis_energy_loss /
    # iron_loss_total abgedeckt.
    # name_de "Hystereseverluste pro Zyklus"; description nennt
    # Schleifenfläche, hartmagnetisch, weichmagnetisch, Wirbelstrom.
    'hysteresis_energy_loss': [
        'hystereseverluste', 'hysterese verluste', 'hysteresefläche',
        'schleifenfläche', 'w_h', 'w_H',
        'eisenverluste pro zyklus', 'verluste pro zyklus',
        'hartmagnetisch verluste', 'weichmagnetisch verluste',
    ],
    # name_de "Spulengüte (Verlustfaktor)"; description nennt
    # Kupferwiderstand der Wicklung, Verlustfaktor d.
    'coil_quality': [
        'güte', 'guete', 'spulengüte', 'q-faktor spule', 'q faktor',
        'verlustfaktor', 'gütefaktor spule',
        'd = 1/Q', 'kupferwiderstand wicklung',
    ],
    # name_de "Faradaysches Induktionsgesetz"; description nennt
    # Lenzsche Regel, Minuszeichen.
    'faraday': [
        'faraday', 'faradaysches gesetz', 'induktionsgesetz',
        'induzierte spannung', 'u_0 = -N · ΔΦ/Δt',
        'spannungsinduktion', 'flussänderung', 'lenzsche regel',
        'lenz', 'flussänderungsrate',
    ],
    # name_de "Windungszahl aus Induktionsgesetz"; description: Umkehrung
    # des Faradayschen Gesetzes (Beispiel u₀ = -15V).
    'faraday_turns': [
        'faraday windungen', 'induktion windungen',
        'windungszahl aus induktionsgesetz',
        'windungszahl aus u_0', 'n dphi dt',
        'umkehrung faraday',
    ],
    # Removed entry "faraday_motion" — kein eigenes Formel-id;
    # Bewegungsinduktion läuft unter motional_emf bzw. motional_emf_turns.
    # name_de "Bewegungsinduktion"; description nennt Generator,
    # Schienen-Anordnung, Drei-Finger-Regel; u₀ = B·l·v.
    'motional_emf': [
        'bewegungsinduktion', 'B · l · v', 'b l v',
        'leiterstab im magnetfeld', 'generator induktion',
        'schienen induktion', 'drei-finger-regel',
        'leiter bewegt magnetfeld',
    ],
    # name_de "Bewegungsinduktion mit N Windungen"; description: Spule
    # mit N Windungen → N-fache Spannung, Generator.
    'motional_emf_turns': [
        'bewegungsinduktion windungen', 'bewegungsinduktion spule',
        'N · B · l · v', 'n b l v',
        'generator mehrere windungen',
    ],
    # name_de "Selbstinduktion"; description nennt RL-Kreis,
    # Abschaltspannung, Freilaufdiode.
    'self_induction': [
        'selbstinduktion', 'spannung selbstinduktion',
        'u_0 = -L · di/dt', 'l di dt',
        'abschaltspannung', 'selbstinduktionsspannung',
    ],
    # name_de "Zeitkonstante RL-Kreis"; notes "1τ → 63.2%, 5τ → 99.3%".
    'rl_time_constant': [
        'zeitkonstante', 'zeitkonstante rl', 'tau', 'τ',
        'l/r', 'τ = L/R', 'rl tau',
        'spule zeitkonstante', '63.2%',
    ],
    # name_de "Spulenstrom beim Einschalten"; description nennt
    # exponentiell, U/R Endwert.
    'rl_current_on': [
        'einschalten strom', 'stromaufbau', 'i_l(t) einschalten',
        'rl einschalten', 'spule einschalten strom',
        'einschaltvorgang strom', 'exponentieller stromanstieg',
        'i_L = (U/R)(1 - e^(-t/τ))',
    ],
    # name_de "Spulenstrom beim Ausschalten"; description nennt
    # I₀ exponentiell ab, Freilaufdiode.
    'rl_current_off': [
        'ausschalten strom', 'stromabbau', 'rl ausschalten',
        'spule ausschalten strom', 'ausschaltvorgang strom',
        'i_L = I₀ · e^(-t/τ)', 'exponentieller stromabfall',
    ],
    # name_de "Spulenspannung beim Einschalten"; u_L(t) = U·e^(-t/τ).
    'rl_voltage_on': [
        'einschalten spannung', 'spannung einschalten spule',
        'u_l einschalten', 'spulenspannung einschalten',
        'u_L = U · e^(-t/τ)',
    ],
    # name_de "RL-Kreis — Spannung beim Ausschalten"; description nennt
    # Freilaufdiode, Spannungsspitze.
    'rl_voltage_off': [
        'ausschalten spannung', 'u_l ausschalten',
        'spule ausschaltspannung', 'ausschaltvorgang spannung',
        'spannungsspitze ausschalten', 'freilaufdiode spannung',
    ],
    # name_de "Widerstandsspannung beim Einschalten"; u_R = U·(1 - e^(-t/τ)).
    'rl_voltage_on_r': [
        'einschalten spannung widerstand', 'u_r einschalten',
        'widerstandsspannung einschalten',
        'u_R = U · (1 - e^(-t/τ))',
    ],
    # name_de "Spulenspannung-Betrag beim Ausschalten"; description nennt
    # Lenz, Funkenbildung ohne Freilaufkreis.
    'rl_voltage_off_l': [
        'ausschalten spannung spule', 'u_l ausschalten betrag',
        'spulenspannung ausschalten', 'spannungsspitze spule',
        'funkenbildung schalter',
    ],
    # name_de "RL-Kreis — Zeit für gegebenen Strom"; description:
    # Umkehrrechnung des Einschaltvorgangs.
    'rl_switching_time': [
        'schaltzeit', 'einschaltzeit', 'wann erreicht strom',
        'rl schaltzeit', 'zeit aus strom rl',
        't = -τ·ln(1 - i·R/U)',
    ],
    # name_de "RL-Kreis — Ausschaltzeit für gegebenen Strom".
    'rl_switching_time_off': [
        'ausschaltzeit', 'rl ausschaltzeit',
        'zeit aus strom ausschalten',
        't = -τ·ln(i/I₀)',
    ],
    # name_de "Endwert/Anfangswert Strom (I = U/R)"; description:
    # eingeschwungener RL-Kreis.
    'steady_current': [
        'eingeschwungener strom', 'endwert strom', 'anfangswert strom',
        'i = u/r', 'I = U / R',
        'gleichstrom spule', 'stationärer strom rl',
    ],
    # name_de "Induktiver Blindwiderstand"; description: Gleichstrom
    # f=0 → Kurzschluss; X_L = ωL.
    'inductive_reactance': [
        'induktiver blindwiderstand', 'blindwiderstand spule',
        'x_l', 'X_L', 'reaktanz spule', 'spulenreaktanz',
        'omega l', 'ω·L', '2 pi f l',
        'X_L = 2π·f·L',
    ],
    # name_de "Spulenschaltung — Reihenschaltung"; L_ges = L₁ + L₂ + ...
    'coils_series': [
        'spulen in reihe', 'spulen serie', 'l_ges serie',
        'reihenschaltung spulen', 'gesamtinduktivität reihe',
        'L_ges = L₁ + L₂',
    ],
    # name_de "Spulenschaltung — Parallelschaltung".
    'coils_parallel': [
        'spulen parallel', 'parallelschaltung spulen', 'l_ges parallel',
        'gesamtinduktivität parallel',
        '1/L_ges = 1/L₁ + 1/L₂',
    ],
    # name_de "Resonanzfrequenz Schwingkreis"; description nennt LC,
    # X_L = X_C; Thomson-Formel ist Standard-Synonym.
    'resonance_freq': [
        'resonanzfrequenz', 'thomson', 'thomson formel',
        'thomsonsche schwingungsgleichung',
        'schwingkreis frequenz', 'lc resonanz',
        'f_0 = 1 / (2π·√(L·C))', 'eigenfrequenz schwingkreis',
    ],
    # name_de "Schwingkreis — Gütefaktor Q"; description: Bandbreite,
    # Filter, Empfängerschaltungen.
    'schwingkreis_guete': [
        'schwingkreis güte', 'q schwingkreis',
        'gütefaktor schwingkreis', 'q-faktor schwingkreis',
        'resonanzschärfe', 'Q = ω₀·L/R_v',
    ],
    # name_de "Schwingkreis — Bandbreite"; description -3 dB-Punkte.
    'schwingkreis_bandwidth': [
        'bandbreite', 'schwingkreis bandbreite', 'bandwidth',
        '-3 db bandbreite', 'b = f_0 / Q',
        'selektivität schwingkreis',
    ],
    # name_de "Schwingkreis — Resonanzwiderstand Z₀"; description
    # nennt Wellenwiderstand.
    'resonance_impedance': [
        'resonanzwiderstand', 'wellenwiderstand schwingkreis',
        'characteristic impedance', 'Z_0 = √(L/C)',
        'z_0 schwingkreis',
    ],
    # name_de "RL-Reihenschaltung Wechselstrom"; description nennt
    # Zeigerdiagramm, Scheinwiderstand, Phasenwinkel, cos φ.
    'rl_series_ac': [
        'rl serie wechselspannung', 'rl wechselstrom',
        'rl impedanz wechselstrom', 'scheinwiderstand rl',
        'impedanz rl', 'phasenwinkel rl',
        'leistungsfaktor rl', 'cos phi rl',
        'zeigerdiagramm rl', 'Z = √(R² + X_L²)',
    ],
    # Removed entry "steady_state_ac" — kein Formel-id mit diesem
    # Namen vorhanden.
    # name_de "Transformator — Übersetzungsverhältnis"; description nennt
    # Hochsetzer, Tiefsetzsteller, Leistungserhaltung.
    'transformer_ratio': [
        'übersetzungsverhältnis', 'uebersetzungsverhaeltnis',
        'transformator verhältnis', 'trafo verhältnis',
        'trafo', 'transformator', 'n1/n2', 'u1/u2',
        'leistungserhaltung trafo', 'idealer transformator',
        'U₁/U₂ = N₁/N₂ = I₂/I₁',
    ],
    # name_de "Transformator Hauptgleichung (Windungszahl)"; Faktor 4.44.
    'transformer_main_eq': [
        'transformator hauptgleichung', 'trafo hauptgleichung',
        'effektivspannung trafo', 'u = 4.44 f n a b',
        '4.44 trafo', 'netztransformator windungen',
        'N = U·10⁴ / (4,44·f·B·A_Fe)',
    ],
    # name_de "Transformator — Impedanzanpassung"; description nennt
    # Lautsprecher 8Ω an Verstärker, Anpassung.
    'transformer_impedance': [
        'transformator impedanz', 'angepasster widerstand',
        'trafo impedanz', 'impedanztransformation',
        'impedanzanpassung', 'übertrager anpassung',
        'lautsprecher anpassung', 'ü = √(R₁/R₂)',
    ],
    # name_de "Transformator — Induktivitätsanpassung"; ü = √(L₁/L₂).
    'transformer_impedance_l': [
        'trafo induktivität transformiert', 'trafo l',
        'induktivitätsanpassung übertrager',
        'ü = √(L₁/L₂)',
    ],
    # name_de "Transformator — Kapazitätsanpassung"; ü = √(C₂/C₁).
    'transformer_impedance_c': [
        'trafo kapazität transformiert', 'trafo c',
        'kapazitätsanpassung übertrager',
        'ü = √(C₂/C₁)',
    ],
    # name_de "Transformator mit Verlusten (Wirkungsgrad)"; description
    # nennt Eisen-/Kupferverluste, Hystereseverluste.
    'transformer_losses': [
        'transformator verluste', 'trafo verluste',
        'eisen kupfer verluste trafo', 'wirkungsgrad trafo',
        'kupferverluste trafo', 'eisenverluste trafo',
        'hystereseverluste trafo', 'P₂ = P₁ · η',
    ],
    # name_de "Eisenverlustleistung im Wechselfeld"; description:
    # Gesamtverlust, P_v = w_H·f·V_Fe.
    'iron_loss_total': [
        'eisenverluste gesamt', 'eisenverlustleistung',
        'p_fe', 'P_v = w_H · f · V_Fe',
        'verlustleistung eisenkern',
    ],
    # name_de "Kernkonstante A_L — Definition"; A_L = μ₀·μᵣ·A_Fe/l_Fe.
    'al_definition': [
        'al definition', 'a_l definition',
        'al konstante definition', 'kernfaktor definition',
        'A_L = μ₀·μᵣ·A_Fe/l_Fe',
    ],
    # name_de "Hysteresekurve — Remanenz und Koerzitivfeldstärke";
    # description nennt Bᵣ, Hc, Curie-Temperatur, Entmagnetisierung,
    # Neukurve, hartmagnetisch/weichmagnetisch.
    'hysteresis_curve': [
        'hysterese', 'hysteresekurve', 'hystereseschleife',
        'b-h-kurve', 'b h kurve', 'magnetisierungskurve',
        'sättigung', 'saettigung', 'sättigungspunkt',
        'remanenz', 'koerzitivfeldstärke', 'koerzitivkraft',
        'b_r', 'h_c', 'neukurve', 'curie temperatur',
        'hartmagnetisch', 'weichmagnetisch', 'entmagnetisierung',
    ],
    # name_de "Hysteresekurve messen (Oszilloskop)"; description:
    # Versuchsaufbau, Shunt, Integrator (RC), x/y-Ablenkung.
    'hysteresis_measurement': [
        'hysterese messung', 'hysterese oszilloskop',
        'hysteresekurve messen', 'shunt messung hysterese',
        'integrator hysterese',
        'b-h-kurve oszilloskop', 'versuchsaufbau hysterese',
    ],
    # Removed entry "hysteresis_info" — kein Formel-id; Inhalt durch
    # hysteresis_curve abgedeckt.
    # name_de "Einheitenumrechnung — Oersted ↔ A/m"; 1 Oe ≈ 79.577 A/m.
    'convert_oersted': [
        'oersted', 'oe', 'umrechnung oersted', 'h_oe',
        'cgs feldstärke', 'oersted in a/m',
        '79.577 a/m',
    ],
    # name_de "Einheitenumrechnung — Gauss ↔ Tesla"; 1 G = 10⁻⁴ T.
    'convert_gauss': [
        'gauss', 'umrechnung gauss', 'b_g',
        'gauss tesla', 'cgs flussdichte',
        'gauss in tesla', '10⁻⁴ tesla',
    ],
    # name_de "Einheitenumrechnung — Maxwell ↔ Weber"; 1 M = 10⁻⁸ Wb.
    'convert_maxwell': [
        'maxwell', 'umrechnung maxwell', 'mx weber',
        'cgs fluss', 'maxwell in weber', '10⁻⁸ weber',
    ],
}


# Synonyms attached to declared variable names. When a variable v shows
# up in a formula, all of VARIABLE_ALIASES.get(v, []) get added to the
# search haystack of that formula.
VARIABLE_ALIASES = {
    # mu description: "absolute Permeabilität"
    'mu':    ['permeabilität', 'absolute permeabilität', 'mu', 'μ'],
    # mu_0 description: "magnetische Feldkonstante"
    'mu_0':  ['feldkonstante', 'magnetische feldkonstante',
              'permeabilität vakuum', 'permeabilität luft',
              'mu null', 'μ₀', 'mu0', 'mu_0'],
    # mu_r description: "relative Permeabilität (dimensionslos)"
    'mu_r':  ['permeabilitätszahl', 'rel. permeabilität',
              'relative permeabilität', 'μᵣ', 'mur', 'mu r', 'mu_r'],
    # B description: "magnetische Flussdichte (Tesla)"
    'B':     ['flussdichte', 'magnetische flussdichte', 'tesla',
              'b feld', 'b-feld'],
    # B_Fe used in air_gap_circuit context (description "B im Eisen" implied)
    'B_Fe':  ['flussdichte eisen', 'b im eisen', 'b_fe'],
    'B_L':   ['flussdichte luftspalt', 'b im luftspalt', 'b_l'],
    # B_r description: "Remanenzinduktion"
    'B_r':   ['remanenz', 'remanenzinduktion', 'restmagnetismus', 'b_r'],
    # H description: "magnetische Feldstärke"
    'H':     ['feldstärke', 'magnetische feldstärke', 'h feld', 'h-feld'],
    # H_Fe description: "Feldstärke im Eisen"
    'H_Fe':  ['feldstärke eisen', 'h im eisen', 'h_fe'],
    # H_L description: "Feldstärke im Luftspalt"
    'H_L':   ['feldstärke luftspalt', 'h im luftspalt', 'h_l'],
    # H_c description: "Koerzitivfeldstärke"
    'H_c':   ['koerzitivfeldstärke', 'koerzitivkraft', 'h_c'],
    # Phi description: "magnetischer Fluss (Weber = Vs)"
    'Phi':   ['fluss', 'magnetischer fluss', 'phi', 'Φ', 'weber', 'vs'],
    # Theta description: "Durchflutung"; notes "magnetische Spannung"
    'Theta': ['durchflutung', 'magnetische spannung', 'theta', 'Θ',
              'mmf', 'magnetomotorische kraft', 'amperewindungen'],
    # I description: "Strom"
    'I':     ['strom', 'stromstärke', 'I', 'ampere'],
    # N description: "Windungszahl"
    'N':     ['windungszahl', 'windungen', 'anzahl windungen', 'N'],
    # N1/N2 in transformer: "Windungszahl primär" / "...sekundär"
    'N1':    ['primärwindungen', 'windungen primär', 'n1', 'N₁'],
    'N2':    ['sekundärwindungen', 'windungen sekundär', 'n2', 'N₂'],
    # L description: "Induktivität (Henry)"
    'L':     ['induktivität', 'spule', 'henry', 'L'],
    # L_total used in coils_series/parallel
    'L_total': ['gesamtinduktivität', 'l_ges', 'l gesamt'],
    'L_ges': ['gesamtinduktivität', 'l ges'],
    'L1':    ['induktivität 1', 'L1', 'L₁', 'primärinduktivität'],
    'L2':    ['induktivität 2', 'L2', 'L₂', 'sekundärinduktivität'],
    # A description: "Querschnittsfläche"
    'A':     ['fläche', 'querschnitt', 'querschnittsfläche', 'area'],
    # A_Fe description: "Eisenkernquerschnitt"
    'A_Fe':  ['eisenkernquerschnitt', 'querschnitt eisen',
              'eisenfläche', 'a_fe'],
    # A_L description: "Kernkonstante (A_L-Wert des Kernmaterials)"
    'A_L':   ['al wert', 'a_l-wert', 'kernkonstante', 'kernfaktor',
              'a_l konstante', 'a_l'],
    # l description: "mittlere Feldlinienlänge" (in inductance/reluctance)
    'l':     ['länge', 'leiterlänge', 'mittlere länge', 'feldlinienlänge'],
    # l_m description: "mittlere Feldlinienlänge"
    'l_m':   ['mittlere feldlinienlänge', 'mittlere länge', 'l mittel',
              'feldlinienlänge', 'l_m'],
    # l_Fe description: "mittlere Feldlinienlänge im Eisen"
    'l_Fe':  ['eisenweg', 'länge eisen', 'feldlinienlänge eisen', 'l_fe'],
    # l_L description: "Luftspaltlänge (δ)"
    'l_L':   ['luftspaltlänge', 'luftspalt', 'delta', 'δ', 'l_l'],
    # l_w description: "wirksame Leiterlänge"
    'l_w':   ['wirksame leiterlänge', 'leiterlänge', 'voice coil länge', 'l_w'],
    # r description: "Abstand vom Leiter" / "Radius"
    'r':     ['radius', 'abstand', 'abstand vom leiter'],
    # d description: "Durchmesser" / "Innendurchmesser des Ringkerns"
    'd':     ['durchmesser', 'innendurchmesser'],
    # d_m description: "mittlerer Durchmesser"
    'd_m':   ['mittlerer durchmesser', 'mittlerer windungsdurchmesser', 'd_m'],
    # D description: "Aussendurchmesser des Ringkerns"
    'D':     ['äusserer durchmesser', 'aussendurchmesser', 'aussen durchmesser'],
    # a description: "Abstand zwischen Leitern"
    'a':     ['leiterabstand', 'abstand leiter', 'abstand zwischen leitern'],
    # R description: "Widerstand"
    'R':     ['widerstand', 'ohmscher widerstand', 'r elektrisch', 'ohm'],
    # R_m description: "magnetischer Widerstand"
    'R_m':   ['magnetischer widerstand', 'reluktanz', 'r_m'],
    'R_mFe': ['magn widerstand eisen', 'reluktanz eisen', 'r_mfe'],
    'R_mL':  ['magn widerstand luftspalt', 'reluktanz luftspalt', 'r_ml'],
    'R_mG':  ['magn gesamtwiderstand', 'reluktanz gesamt', 'r_mg'],
    # R_L description: "Verlust-/Wicklungswiderstand der Spule"
    'R_L':   ['wicklungswiderstand', 'verlustwiderstand spule',
              'kupferwiderstand spule', 'r_l'],
    # R_v description: "Verlust-/Reihenwiderstand"
    'R_v':   ['verlustwiderstand', 'reihenwiderstand schwingkreis', 'r_v'],
    # X_L description: "induktiver Blindwiderstand"
    'X_L':   ['induktiver blindwiderstand', 'reaktanz', 'spulenreaktanz',
              'blindwiderstand spule', 'x_l'],
    # Z description: "Scheinwiderstand (Impedanz)"
    'Z':     ['impedanz', 'scheinwiderstand'],
    'Z_0':   ['resonanzwiderstand', 'wellenwiderstand', 'z_0', 'z0'],
    # C description: "Kapazität"
    'C':     ['kapazität', 'kondensator', 'farad'],
    'C1':    ['primärkapazität', 'c1', 'C₁'],
    'C2':    ['sekundärkapazität', 'c2', 'C₂'],
    # f description: "Frequenz"
    'f':     ['frequenz', 'hertz'],
    # f0 description: "Resonanzfrequenz" (in resonance_freq) /
    # "Resonanzkreisfrequenz" (in schwingkreis_guete)
    'f0':    ['resonanzfrequenz', 'eigenfrequenz', 'f₀', 'f_0'],
    'omega': ['kreisfrequenz', 'winkelfrequenz', 'ω'],
    'omega0':['eigenkreisfrequenz', 'resonanzkreisfrequenz', 'ω₀'],
    # tau description: "Zeitkonstante"
    'tau':   ['zeitkonstante', 'tau', 'τ'],
    # U description: "Quellspannung" / "Spannung (Effektivwert)"
    'U':     ['spannung', 'volt', 'quellspannung'],
    'U1':    ['primärspannung', 'spannung primär', 'u1', 'U₁'],
    'U2':    ['sekundärspannung', 'spannung sekundär', 'u2', 'U₂'],
    # u0 description: "induzierte Spannung"
    'u0':    ['induzierte spannung', 'induktionsspannung',
              'selbstinduktionsspannung', 'u_0', 'u₀'],
    'u_0':   ['induzierte spannung', 'induktionsspannung', 'u₀'],
    # u_L description: "Spulenspannung..."
    'u_L':   ['spulenspannung', 'spannung über spule',
              'spannung an spule', 'u_l'],
    # u_R description: "Spannung am Widerstand"
    'u_R':   ['spannung am widerstand', 'widerstandsspannung', 'u_r'],
    # u_i description: "induzierte Spannung" (motional_emf_turns)
    'u_i':   ['induzierte spannung', 'induktionsspannung'],
    # i_L description: "Strom zum Zeitpunkt t"
    'i_L':   ['spulenstrom', 'strom durch spule', 'i_l',
              'momentaner spulenstrom'],
    'i':     ['strom momentan', 'momentanstrom'],
    # I0 description: "Strom vor dem Abschalten"
    'I0':    ['anfangsstrom', 'startstrom', 'i_0', 'I₀'],
    'I1':    ['primärstrom', 'strom primär', 'i1', 'I₁'],
    'I2':    ['sekundärstrom', 'strom sekundär', 'i2', 'I₂'],
    # t description: "Zeit nach Einschalten/Abschalten"
    't':     ['zeit', 'zeitpunkt'],
    # dt description: "Zeitintervall"
    'dt':    ['zeitintervall', 'delta t', 'Δt', 'zeitspanne'],
    'dPhi':  ['flussänderung', 'delta phi', 'ΔΦ'],
    'dPhi_dt': ['flussänderungsrate', 'ΔΦ/Δt', 'dphi/dt'],
    'dI_dt': ['stromänderungsrate', 'ΔI/Δt', 'di/dt'],
    # F description: "Kraft"
    'F':     ['kraft', 'newton'],
    'F_per_l': ['kraft pro länge', 'f/l', 'kraft je meter'],
    # v description: "Geschwindigkeit (des Leiters/Ladungsträgers)"
    'v':     ['geschwindigkeit'],
    # q (lowercase) — not used in formulas; Q (uppercase) is used
    # for both Ladung (Lorentz) and Gütefaktor.
    'Q':     ['ladung', 'coulomb', 'gütefaktor', 'q faktor',
              'qualitätsfaktor', 'güte'],
    'Q_coil':['spulengüte', 'gütefaktor spule'],
    # W description: "Energie (Joule = Ws)"
    'W':     ['energie', 'arbeit', 'magnetfeldenergie', 'joule'],
    'w_H':   ['hystereseverlustdichte', 'schleifenfläche', 'w_h'],
    'V_Fe':  ['eisenkernvolumen', 'kernvolumen', 'v_fe'],
    # P description: "Leistung"
    'P':     ['leistung', 'watt'],
    'P1':    ['primärleistung', 'eingangsleistung', 'p1', 'P₁'],
    'P2':    ['sekundärleistung', 'ausgangsleistung', 'p2', 'P₂'],
    'P_v':   ['verlustleistung', 'p_v'],
    # eta description: "Wirkungsgrad"
    'eta':   ['wirkungsgrad', 'eta', 'η'],
    # z description: "Anzahl Leiter (dimensionslos)"
    'z':     ['anzahl leiter', 'leiteranzahl'],
    # n description: "Übersetzungsverhältnis" (transformer)
    'n':     ['übersetzungsverhältnis', 'übersetzung', 'transformator faktor'],
    # u (transformer_impedance variants) description: "Übersetzungsverhältnis"
    'u':     ['übersetzungsverhältnis', 'ü'],
    # Hysterese-Messung: U_x, U_N2
    'U_x':   ['x-spannung', 'x-ablenkung spannung', 'shunt spannung'],
    'U_N2':  ['sekundärspannung n2', 'spannung sekundär n2'],
    # Konversionseinheiten
    'H_Am':  ['feldstärke a/m', 'h in a/m'],
    'H_Oe':  ['feldstärke oersted', 'h in oersted'],
    'B_T':   ['flussdichte tesla', 'b in tesla'],
    'B_G':   ['flussdichte gauss', 'b in gauss'],
    'Phi_Wb':['fluss weber', 'phi in weber'],
    'Phi_M': ['fluss maxwell', 'phi in maxwell'],
    # h_field_2d / h_superposition coordinates
    'x':     ['x-koordinate', 'x position'],
    'y':     ['y-koordinate', 'y position'],
    'x_conductor1': ['position leiter 1', 'x leiter 1'],
    'x_conductor2': ['position leiter 2', 'x leiter 2'],
    'x_eval': ['auswertungspunkt', 'x auswertung'],
    # Schwingkreis bandwidth
    'b':     ['bandbreite'],
}


def aliases_for(formula_id, declared_vars):
    """Return all extra search tokens for a formula, deduplicated.

    ``declared_vars`` is the iterable of variable names declared by the
    formula. Variable aliases for those vars get pulled in too so that
    a query like "Permeabilitätszahl" matches every formula that uses
    ``mu_r``.

    Deduplication via ``dict.fromkeys`` preserves insertion order so
    formula-level aliases (highest signal) always appear before variable
    aliases. Without deduplication, overlapping entries between
    FORMULA_ALIASES and VARIABLE_ALIASES (e.g. "durchflutung" appears in
    both mmf's formula aliases and Theta's variable aliases) bloated the
    haystack and skewed rapidfuzz ratio scores.
    """
    out = list(FORMULA_ALIASES.get(formula_id, []))
    for v in declared_vars:
        out.extend(VARIABLE_ALIASES.get(v, []))
    # dict.fromkeys preserves order of first occurrence.
    return list(dict.fromkeys(out))
