from flask import Flask, render_template, request

app = Flask(__name__)

# --- DATENBANKEN (PERI UP Tabellenbuch) ---

# 1. Riegel UH (Seite 13)
DATA_UH = {25: 34.80, 50: 34.80, 75: 16.20, 100: 9.50, 125: 6.20, 150: 4.45, 200: 2.63, 250: 1.74, 300: 1.24}
DATA_UHV = {150: 19.80, 200: 13.60, 250: 8.53, 300: 6.29}

# 2. Stiele S355 (48.3 x 3.6) - Seite 7 (Benötigt für Raumgerüst Check)
DATA_STIEL_S355 = [
    (50, 100.2), (75, 90.0), (100, 77.1), (125, 62.8),
    (150, 49.8), (175, 39.5), (200, 31.8), (225, 26.0),
    (250, 21.5), (275, 18.1), (300, 15.5), (325, 13.3),
    (350, 11.6), (375, 10.2), (400, 9.05)
]

# 3. Zulässige Lasten S235 Raumgerüst (Mapping)
ZUL_F_MAPPING = {1.0: 51.8, 1.5: 38.6, 2.0: 26.6, 2.5: 18.6}

# 4. Balken (Schwerlast)
DATA_BEAMS = {
    'SRU': {'name': 'SRU Stahlwandriegel', 'M_rd': 16.1, 'V_rd': 70.0, 'N_rd': 397.0},
    'RCS': {'name': 'RCS Schiene', 'M_rd': 83.4, 'V_rd': 299.0, 'N_rd': 1213.0}
}

# Konstanten
WEIGHTS_PER_METER = {0.75: 0.18, 1.00: 0.20, 1.25: 0.22, 1.50: 0.24, 2.00: 0.28, 2.50: 0.32, 3.00: 0.36}
STD_LENGTHS = [0.75, 1.00, 1.25, 1.50, 2.00, 2.50, 3.00]
CONST_WEIGHTS = {'stiel': 5.38, 'riegel': 4.39, 'belag': 26.52}

# --- SVG ICONS ---
SVG_BAY = """<svg width="100%" height="100" viewBox="0 0 300 100"><rect width="300" height="100" fill="#f8f9fa"/><rect x="50" y="20" width="200" height="60" fill="#e9ecef" stroke="#343a40" stroke-width="2"/><text x="150" y="55" text-anchor="middle" fill="#dc3545" font-weight="bold">Feld (L x B)</text></svg>"""
SVG_SPATIAL = """<svg width="100%" height="100" viewBox="0 0 300 100"><rect width="300" height="100" fill="#f8f9fa"/><path d="M50 80 L100 20 L250 20 L200 80 Z" fill="none" stroke="#343a40" stroke-width="2"/><text x="150" y="55" text-anchor="middle" fill="#0d6efd" font-weight="bold">Raumgerüst</text></svg>"""
SVG_BEAM_DETAIL = """
<svg width="100%" height="220" viewBox="0 0 500 220" xmlns="http://www.w3.org/2000/svg">
    <rect width="500" height="220" fill="#fff"/>
    <rect x="50" y="80" width="400" height="14" fill="#adb5bd" stroke="#343a40" stroke-width="2"/>
    <text x="70" y="92" font-size="10" fill="white">SRU / RCS</text>
    <line x1="300" y1="10" x2="300" y2="80" stroke="#dc3545" stroke-width="4" marker-end="url(#arrow-red)"/>
    <text x="320" y="40" fill="#dc3545" font-weight="bold" font-size="20">P</text>
    <line x1="50" y1="160" x2="50" y2="100" stroke="#343a40" stroke-width="3" marker-end="url(#arrow-black)"/>
    <text x="50" y="180" text-anchor="middle" font-weight="bold" font-size="16">A</text>
    <line x1="450" y1="160" x2="450" y2="100" stroke="#343a40" stroke-width="3" marker-end="url(#arrow-black)"/>
    <text x="450" y="180" text-anchor="middle" font-weight="bold" font-size="16">B</text>
    <line x1="50" y1="60" x2="300" y2="60" stroke="#0d6efd" stroke-width="1.5"/>
    <line x1="50" y1="55" x2="50" y2="65" stroke="#0d6efd" stroke-width="2"/>
    <line x1="300" y1="55" x2="300" y2="65" stroke="#0d6efd" stroke-width="2"/>
    <text x="175" y="55" text-anchor="middle" fill="#0d6efd" font-weight="bold">a</text>
    <line x1="300" y1="60" x2="450" y2="60" stroke="#0d6efd" stroke-width="1.5"/>
    <line x1="450" y1="55" x2="450" y2="65" stroke="#0d6efd" stroke-width="2"/>
    <text x="375" y="55" text-anchor="middle" fill="#0d6efd" font-weight="bold">b</text>
    <line x1="50" y1="200" x2="450" y2="200" stroke="#343a40" stroke-width="1"/>
    <line x1="50" y1="195" x2="50" y2="205" stroke="#343a40" stroke-width="2"/>
    <line x1="450" y1="195" x2="450" y2="205" stroke="#343a40" stroke-width="2"/>
    <text x="250" y="215" text-anchor="middle">L = a + b</text>
    <defs>
        <marker id="arrow-red" markerWidth="6" markerHeight="6" refX="3" refY="3" orient="auto"><path d="M0,0 L3,3 L0,6 L6,3 Z" fill="#dc3545" /></marker>
        <marker id="arrow-black" markerWidth="6" markerHeight="6" refX="3" refY="3" orient="auto"><path d="M0,0 L3,3 L0,6 L6,3 Z" fill="#343a40" /></marker>
    </defs>
</svg>
"""

SYSTEMS = {
    'bay_check': {
        'name': '1. Riegel Prüfung (Feld)',
        'svg': SVG_BAY,
        'desc': 'Prüfung auf Biegung (Lastklasse 3)',
        'mode': 'bay'
    },
    'spatial_check': {
        'name': '2. Raumgerüst Berechnung',
        'svg': SVG_SPATIAL,
        'desc': 'Ermittlung Feldgrößen (S355/S235)',
        'mode': 'spatial'
    },
    'beam_check': {
        'name': '3. Träger Nachweis (SRU/RCS)',
        'svg': SVG_BEAM_DETAIL,
        'desc': 'Einfeldträger mit Einzellast (P, a, b)',
        'mode': 'beam'
    }
}

# --- FUNKTIONEN ---

def check_ledger_capacity(length_mm, load_width_mm):
    length_cm = int(length_mm / 10)
    # Lastklasse 3 = 2.00 kN/m²
    q_actual = 2.00 * ((load_width_mm / 1000.0) / 2.0)
    allowable_uh = DATA_UH.get(length_cm)
    allowable_uhv = DATA_UHV.get(length_cm)
    res = {'len': length_mm, 'width': load_width_mm, 'q_act': round(q_actual, 2), 'status': 'FAIL', 'type': 'Keiner', 'msg': 'Last zu hoch!', 'color': 'danger'}
    if not allowable_uh and not allowable_uhv: res['msg'] = 'Keine Daten'; return res
    if allowable_uh and allowable_uh >= q_actual: res.update({'status':'OK','type':'UH','msg':'OK','color':'success'})
    elif allowable_uhv and allowable_uhv >= q_actual: res.update({'status':'WARN','type':'UHV','msg':'UHV nötig','color':'warning'})
    return res

def calculate_beam_mechanics(P_kn, a_m, b_m):
    L = a_m + b_m
    if L == 0: return None
    A = (P_kn * b_m) / L
    B = (P_kn * a_m) / L
    M_max = (P_kn * a_m * b_m) / L
    max_Q = max(A, B)
    profile_results = []
    for key, prof in DATA_BEAMS.items():
        m_check = "OK" if M_max <= prof['M_rd'] else "FAIL"
        v_check = "OK" if max_Q <= prof['V_rd'] else "FAIL"
        status = "OK" if (m_check == "OK" and v_check == "OK") else "FAIL"
        color = "success" if status == "OK" else "danger"
        profile_results.append({
            'name': prof['name'], 'M_rd': prof['M_rd'], 'V_rd': prof['V_rd'],
            'status': status, 'color': color, 'm_check': m_check, 'v_check': v_check
        })
    return {'L': round(L, 2), 'A': round(A, 2), 'B': round(B, 2), 'M_max': round(M_max, 2), 'Q_max': round(max_Q, 2), 'profiles': profile_results}

@app.route('/')
def index():
    return render_template('index.html', systems=SYSTEMS)

@app.route('/calc/<sys_id>', methods=['GET', 'POST'])
def calc(sys_id):
    sys_data = SYSTEMS.get(sys_id)
    results = None
    step = 'input'
    
    if request.method == 'POST':
        # 1. RIEGEL PRÜFUNG (Nur eine Prüfung)
        if sys_data['mode'] == 'bay':
            try:
                l = float(request.form.get('length'))
                w = float(request.form.get('width'))
                res = check_ledger_capacity(l, w)
                results = {'bay': True, 'check': res}
            except: pass
            
        # 2. RAUMGERÜST
        elif sys_data['mode'] == 'spatial':
            try:
                q_load = float(request.form.get('q_load'))
                rx = float(request.form.get('rx'))
                ry = float(request.form.get('ry'))
                h = float(request.form.get('height'))
                lk = float(request.form.get('knick_len'))
                density = float(request.form.get('density'))

                mass_kg = (CONST_WEIGHTS['stiel'] * h) + \
                          (CONST_WEIGHTS['riegel'] * rx + CONST_WEIGHTS['riegel'] * ry) * (h / 2.0) + \
                          (CONST_WEIGHTS['belag'] * rx * ry) * (h / 2.0) * (density / 100.0)
                f_dead = mass_kg * 0.01 
                f_live = rx * ry * q_load * 1.5
                f_total = f_dead + f_live

                zul_f_ref = ZUL_F_MAPPING.get(q_load, 0)
                status_ref = "OK" if zul_f_ref >= f_total else "FAIL"

                s355_checks = []
                for length, n_max in DATA_STIEL_S355:
                    st = "OK" if n_max >= f_total else "FAIL"
                    cl = "success" if st == "OK" else "danger"
                    s355_checks.append({'l': length, 'n': n_max, 'status': st, 'color': cl})

                results = {
                    'spatial': True, 'f_dead': round(f_dead, 2), 'f_live': round(f_live, 2), 'f_total': round(f_total, 2),
                    'ref_check': {'q': q_load, 'zul': zul_f_ref, 'status': status_ref},
                    's355_table': s355_checks
                }
            except ValueError: pass
            
        # 3. BALKEN
        elif sys_data['mode'] == 'beam':
            try:
                P = float(request.form.get('P'))
                a = float(request.form.get('a'))
                b = float(request.form.get('b'))
                res = calculate_beam_mechanics(P, a, b)
                results = {'beam': True, 'res': res, 'P': P, 'a': a, 'b': b}
            except: pass

    return render_template('calculate.html', system=sys_data, sys_id=sys_id, results=results, step=step)

if __name__ == '__main__':
    app.run(debug=True)