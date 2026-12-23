#!/usr/bin/env python3
"""Météo vélo Nord : croise plusieurs modèles météo (Open-Meteo) pour trouver
les meilleurs créneaux de sortie vélo autour d'Armentières (Nord) et de Vauxrenard (Beaujolais),
avec les zones voisines de chacun. La page contient les deux régions ; un bouton passe de l'une à l'autre.

Usage : python3 velo_build.py sortie.html [contexte.json] [alertes.json]
  contexte.json (facultatif) : agenda et plan d'entraînement, préparés par la tâche planifiée
     {"occupe": [{"debut": "2026-11-10T09:00", "fin": "2026-11-10T12:00", "titre": "..."},
                 {"jour": "2026-11-12", "titre": "..."}],            # journée entière
      "plan":   [{"date": "2026-11-14", "nom": "...", "type": "Ride", "description": "..."}]}
  alertes.json (facultatif) : jours déjà notifiés {"envoyees": {"2026-11-14": "2026-11-08T17:40"}}
Écrit sortie.html et alertes.json (mis à jour) ; affiche "OK ..." puis une ligne "ALERTE ..." par nouvelle alerte.
"""
import json, math, os, subprocess, sys, time, statistics
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Paris")

# ---------------------------------------------------------------- zones
# groupe : région (voir REGIONS) ; la première zone d'un groupe est son point de départ (heure par heure, distances)
# mois : None = toute l'année, sinon liste des mois où la zone est affichée (journées longues)
ZONES = [
    {"k": "armentieres", "vig": ["Nord"], "pays": "france", "nom": "Armentières", "info": "départ maison", "lat": 50.6878, "lon": 2.8806, "detail": True, "mois": None, "groupe": "Nord"},
    {"k": "lille", "vig": ["Nord"], "pays": "france", "nom": "Lille", "info": "métropole", "lat": 50.6292, "lon": 3.0573, "mois": None, "groupe": "Nord"},
    {"k": "flandres", "vig": ["west-vlaanderen","flandre occidentale","west flanders","westflandern"], "pays": "belgium", "nom": "Monts des Flandres", "info": "Kemmel, Ypres", "lat": 50.7833, "lon": 2.8256, "mois": None, "groupe": "Nord"},
    {"k": "courtrai", "vig": ["west-vlaanderen","flandre occidentale","west flanders","westflandern"], "pays": "belgium", "nom": "Courtrai", "info": "Kortrijk", "lat": 50.8280, "lon": 3.2650, "mois": None, "groupe": "Nord"},
    {"k": "nieppe", "vig": ["Nord"], "pays": "france", "nom": "Forêt de Nieppe", "info": "Morbecque", "lat": 50.6920, "lon": 2.5560, "mois": None, "groupe": "Nord"},
    {"k": "tournai", "vig": ["hainaut","henegouwen"], "pays": "belgium", "nom": "Tournai", "info": "Hainaut belge", "lat": 50.6056, "lon": 3.3878, "mois": None, "groupe": "Nord"},
    {"k": "lens", "vig": ["Pas-de-Calais"], "pays": "france", "nom": "Lens", "info": "bassin minier", "lat": 50.4320, "lon": 2.8330, "mois": None, "groupe": "Nord"},
    {"k": "saintomer", "vig": ["Pas-de-Calais"], "pays": "france", "nom": "Saint-Omer", "info": "Audomarois", "lat": 50.7500, "lon": 2.2520, "mois": None, "groupe": "Nord"},
    {"k": "valenciennes", "vig": ["Nord"], "pays": "france", "nom": "Valenciennes", "info": "Hainaut", "lat": 50.3570, "lon": 3.5230, "mois": None, "groupe": "Nord"},
    {"k": "dunkerque", "vig": ["Nord"], "pays": "france", "nom": "Dunkerque", "info": "littoral", "lat": 51.0344, "lon": 2.3768, "mois": None, "groupe": "Nord"},
    {"k": "audenarde", "vig": ["oost-vlaanderen","flandre orientale","east flanders","ostflandern"], "pays": "belgium", "nom": "Ardennes flamandes", "info": "Audenarde", "lat": 50.8450, "lon": 3.6050, "mois": [4, 5, 6, 7, 8, 9], "groupe": "Nord"},
    {"k": "zelande", "vig": ["zeeland","zélande"], "pays": "netherlands", "nom": "Zélande (NL)", "info": "Middelburg", "lat": 51.4990, "lon": 3.6140, "mois": [4, 5, 6, 7, 8, 9], "groupe": "Nord"},
    {"k": "breda", "vig": ["noord-brabant","north brabant"], "pays": "netherlands", "nom": "Brabant (NL)", "info": "Breda", "lat": 51.5890, "lon": 4.7760, "mois": [4, 5, 6, 7, 8, 9], "groupe": "Nord"},
    {"k": "vauxrenard", "vig": ["Rhône"], "pays": "france", "nom": "Vauxrenard", "info": "Beaujolais", "lat": 46.2103, "lon": 4.645, "detail": True, "mois": None, "groupe": "Vauxrenard"},
    {"k": "monsols", "vig": ["Rhône"], "pays": "france", "nom": "Monsols", "info": "Haut-Beaujolais", "lat": 46.2195, "lon": 4.5201, "mois": None, "groupe": "Vauxrenard"},
    {"k": "belleville", "vig": ["Rhône"], "pays": "france", "nom": "Belleville", "info": "val de Saône", "lat": 46.1087, "lon": 4.7492, "mois": None, "groupe": "Vauxrenard"},
    {"k": "macon", "vig": ["Saône-et-Loire"], "pays": "france", "nom": "Mâcon", "info": "bords de Saône", "lat": 46.3141, "lon": 4.8282, "mois": None, "groupe": "Vauxrenard"},
    {"k": "cluny", "vig": ["Saône-et-Loire"], "pays": "france", "nom": "Cluny", "info": "Voie Verte", "lat": 46.4332, "lon": 4.6585, "mois": None, "groupe": "Vauxrenard"},
    {"k": "villefranche", "vig": ["Rhône"], "pays": "france", "nom": "Villefranche", "info": "Pierres Dorées", "lat": 45.9897, "lon": 4.7196, "mois": None, "groupe": "Vauxrenard"},
    {"k": "chatillon", "vig": ["Ain"], "pays": "france", "nom": "Châtillon-sur-Chalaronne", "info": "Dombes", "lat": 46.1183, "lon": 4.9566, "mois": None, "groupe": "Vauxrenard"},
    {"k": "charolles", "vig": ["Saône-et-Loire"], "pays": "france", "nom": "Charolles", "info": "Charolais", "lat": 46.4345, "lon": 4.2753, "mois": None, "groupe": "Vauxrenard"},
]
REGIONS = [{"k": "nord", "nom": "Nord"}, {"k": "vauxrenard", "nom": "Vauxrenard"}]   # nom = groupe des zones

MODELES = [
    ("meteofrance_seamless", "Météo-France", "AROME / ARPEGE"),
    ("ecmwf_ifs025", "ECMWF", "Centre européen"),
    ("icon_seamless", "DWD ICON", "Allemagne"),
    ("ukmo_seamless", "Met Office", "Royaume-Uni"),
    ("knmi_harmonie_arome_europe", "KNMI Harmonie", "Pays-Bas"),
    ("gfs_seamless", "NOAA GFS", "États-Unis"),
]
ENSEMBLES = [
    ("ecmwf_ifs025", "ECMWF ENS", "51 scénarios"),
    ("icon_seamless", "DWD ICON-EPS", "40 scénarios"),
    ("gfs_seamless", "NOAA GEFS", "31 scénarios"),
]
# sources indépendantes d'Open-Meteo : gratuites, sans clé, sans limite quotidienne publiée
EXTRAS = [
    ("metno", "Yr", "MET Norway"),
    ("brightsky", "DWD MOSMIX", "via Bright Sky"),
]
UA = "MeteoVeloNord/1.0 https://www.photographe-entreprise-nord.fr"
VARS = ["temperature_2m", "apparent_temperature", "precipitation", "cloud_cover", "wind_speed_10m",
        "wind_gusts_10m", "wind_direction_10m", "visibility", "weather_code"]

# ---------------------------------------------------------------- seuils (vélo)
PLUIE_MM = 0.2                      # une source "voit de la pluie" à partir de 0,2 mm/h
PLUIE_ORANGE, PLUIE_ROUGE = 0.25, 0.5
RAFALE_PARFAIT, RAFALE_ORANGE, RAFALE_ROUGE = 20, 25, 30   # km/h : pas au-delà de 30
COUVERT = 90                        # % de nuages médian -> moyen (beau temps prioritaire)
PARFAIT_CL, PARFAIT_CLMAX = 30, 60  # % : médiane <= 30 et aucune source > 60 -> parfait
BROUILLARD_PART, VISI_BROUILLARD = 1 / 3, 1000
VERGLAS_T, VERGLAS_MOUILLE = 1.0, 0.3   # °C ; mm tombés dans les 12 h avant
CHALEUR = 30                        # °C -> moyen
BOUE_HUMIDE, BOUE_GRAS = 2, 8       # mm tombés dans les 48 h avant
LONGUE, COURTE = 4, 2               # heures
TOL_ENS = 0.10   # en mode ensemble (une centaine de scénarios), quelques scénarios isolés ne retirent pas le "Parfait"
MODE = {"tol": 0.0}


def get(url, essais=5, ua=None):
    r = None
    for i in range(essais):
        cmd = ["curl", "-sS", "-m", "90"] + (["-A", ua] if ua else []) + [url]
        r = subprocess.run(cmd, capture_output=True, text=True)
        out = r.stdout.strip()
        if r.returncode == 0 and out[:1] in "{[":
            d = json.loads(out)
            if isinstance(d, dict) and d.get("error"):
                raise RuntimeError(d.get("reason", "erreur"))
            return d
        if i < essais - 1:
            time.sleep(5 + 5 * i)
    raise RuntimeError("injoignable : " + (r.stderr.strip() if r else ""))


def sun_elev(dt, lat, lon):
    u = dt.astimezone(ZoneInfo("UTC"))
    n = u.timetuple().tm_yday
    h = u.hour + u.minute / 60
    g = 2 * math.pi / 365 * (n - 1 + (h - 12) / 24)
    eq = 229.18 * (0.000075 + 0.001868 * math.cos(g) - 0.032077 * math.sin(g)
                   - 0.014615 * math.cos(2 * g) - 0.040849 * math.sin(2 * g))
    de = (0.006918 - 0.399912 * math.cos(g) + 0.070257 * math.sin(g) - 0.006758 * math.cos(2 * g)
          + 0.000907 * math.sin(2 * g) - 0.002697 * math.cos(3 * g) + 0.00148 * math.sin(3 * g))
    tst = h * 60 + eq + 4 * lon
    ha = math.radians(tst / 4 - 180)
    la = math.radians(lat)
    cz = math.sin(la) * math.sin(de) + math.cos(la) * math.cos(de) * math.cos(ha)
    return 90 - math.degrees(math.acos(max(-1, min(1, cz))))


def lever_coucher(ds, lat, lon):
    """Heures de lever et coucher (minutes depuis minuit, heure locale), à la minute près par balayage."""
    d0 = datetime.strptime(ds, "%Y-%m-%d").replace(tzinfo=TZ)
    sr = ss = None
    prev = sun_elev(d0, lat, lon) > -0.833
    for m in range(1, 24 * 60):
        up = sun_elev(d0 + timedelta(minutes=m), lat, lon) > -0.833
        if up and not prev and sr is None:
            sr = m
        if prev and not up:
            ss = m
        prev = up
    return sr or 0, ss or 24 * 60


def med(v):
    return statistics.median(v) if v else None


POINTS = ["N", "NE", "E", "SE", "S", "SO", "O", "NO"]


def cap_dir(deg):
    return POINTS[int(((deg % 360) + 22.5) // 45) % 8]


def dir_moy(dirs, vits):
    """Direction moyenne (d'où vient le vent), pondérée par la vitesse."""
    x = sum(math.sin(math.radians(d)) * (v or 1) for d, v in zip(dirs, vits))
    y = sum(math.cos(math.radians(d)) * (v or 1) for d, v in zip(dirs, vits))
    if abs(x) < 1e-6 and abs(y) < 1e-6:
        return None
    return math.degrees(math.atan2(x, y)) % 360


BEAU = ("parfait", "vert")
ORDRE_CONF = ["faible", "moyenne", "bonne"]


def statut(h):
    g = h["gu"] or 0
    if h["ice"] or h["rf"] >= PLUIE_ROUGE or g > RAFALE_ROUGE:
        return "rouge"
    if (h["rf"] >= PLUIE_ORANGE or g > RAFALE_ORANGE or h["fg"] >= BROUILLARD_PART
            or h["cl"] >= COUVERT or (h["t"] is not None and h["t"] >= CHALEUR)):
        return "orange"
    tol = MODE["tol"]
    if h["rf"] <= tol and h["fg"] <= tol and g <= RAFALE_PARFAIT and h["cl"] <= PARFAIT_CL and h["cmax"] <= PARFAIT_CLMAX:
        return "parfait"
    return "vert"


def causes(h, unite):
    out = []
    g, cl = h["gu"] or 0, h["cl"]
    pl = part(h["rf"], h["n"], unite)
    if h["ice"]:
        out.append(("verglas", 2, f"verglas possible : {h['t']:.0f} °C sur route mouillée".replace(".", ",")))
    if h["rf"] >= PLUIE_ROUGE:
        out.append(("pluie", 2, f"pluie prévue par {pl} (mauvais dès la moitié)"))
    elif h["rf"] >= PLUIE_ORANGE:
        out.append(("pluie", 1, f"pluie possible : {pl}"))
    if g > RAFALE_ROUGE:
        out.append(("vent", 2, f"rafales à {g} km/h (mauvais au-delà de {RAFALE_ROUGE})"))
    elif g > RAFALE_ORANGE:
        out.append(("vent", 1, f"rafales à {g} km/h (moyen au-delà de {RAFALE_ORANGE})"))
    if h["fg"] >= BROUILLARD_PART:
        out.append(("brouillard", 1, f"brouillard prévu par {part(h['fg'], h['n'], unite)}"))
    if cl >= COUVERT:
        out.append(("couvert", 1, f"ciel couvert à {cl} % (moyen à partir de {COUVERT} %)"))
    if h["t"] is not None and h["t"] >= CHALEUR:
        out.append(("chaleur", 1, f"{h['t']:.0f} °C (moyen à partir de {CHALEUR} °C)"))
    if not out and h["st"] == "vert":
        if h["rf"] > 0:
            out.append(("pluie", 0, f"un peu de pluie chez {pl}"))
        if g > RAFALE_PARFAIT:
            out.append(("vent", 0, f"rafales à {g} km/h (parfait jusqu'à {RAFALE_PARFAIT})"))
        if h["fg"] > 0:
            out.append(("brouillard", 0, f"brouillard chez {part(h['fg'], h['n'], unite)}"))
        if cl > PARFAIT_CL:
            out.append(("nuages", 0, f"nuages à {cl} % (parfait jusqu'à {PARFAIT_CL} %)"))
        elif h["cmax"] > PARFAIT_CLMAX:
            out.append(("incertain", 0, f"une source prévoit {h['cmax']} % de nuages"))
    return out


def part(frac, n, unite):
    if unite == "modeles":
        k = round(frac * n)
        return f"{k} modèle{'s' if k > 1 else ''} sur {n}"
    return f"{round(frac * 100)} % des scénarios"


def ciel(el, cl, fg):
    if fg >= BROUILLARD_PART:
        return "brouillard"
    if cl >= COUVERT:
        return "couvert"
    if cl < 40:
        return "soleil"
    if cl < 70:
        return "nuageux"
    return "voile"


def boue(mm):
    if mm is None:
        return ""
    return "gras" if mm > BOUE_GRAS else "humide" if mm >= BOUE_HUMIDE else "sec"


def plages(hs):
    hs = sorted(set(hs))
    res, a = [], None
    for i, x in enumerate(hs):
        if a is None:
            a = x
        if i == len(hs) - 1 or hs[i + 1] != x + 1:
            res.append(f"{a} h – {x + 1} h")
            a = None
    return ", ".join(res)


def cap(t):
    return t[:1].upper() + t[1:]


def resume_causes(hs, st, tout="toute la journée"):
    nb = {k: sum(h["st"] == k for h in hs) for k in ("parfait", "vert", "orange", "rouge")}
    toutes = {h["h"] for h in hs}

    def quand(lst):
        x = {h["h"] for h in lst}
        return tout if x == toutes else plages(x)

    par = {}
    for h in hs:
        for code, gv, _ in h.get("why", []):
            par.setdefault(code, []).append((gv, h))
    pb = st in ("rouge", "orange")
    items = []
    for code in ("verglas", "pluie", "vent", "brouillard", "couvert", "chaleur", "nuages", "incertain"):
        lst = [(gv, h) for gv, h in par.get(code, []) if gv >= 1 or not pb]
        if not lst:
            continue
        hrs = [h for _, h in lst]
        g2 = [h for gv, h in lst if gv == 2]
        if code == "vent":
            lo, hi = min(h["gu"] for h in hrs), max(h["gu"] for h in hrs)
            txt = (f"rafales de {lo} à {hi} km/h" if lo != hi else f"rafales à {hi} km/h") + f" ({quand(hrs)})"
        elif code == "pluie":
            txt = (("pluie probable" if g2 else "pluie possible") if pb else "un peu de pluie possible") + f" ({quand(hrs)})"
        elif code == "verglas":
            txt = f"verglas possible ({quand(hrs)})"
        elif code == "brouillard":
            txt = f"brouillard possible ({quand(hrs)})"
        elif code == "couvert":
            txt = f"ciel couvert ({quand(hrs)})"
        elif code == "chaleur":
            txt = f"chaleur ({quand(hrs)})"
        elif code == "nuages":
            txt = f"nuages au-delà de {PARFAIT_CL} % ({quand(hrs)})"
        else:
            txt = f"couverture nuageuse incertaine ({quand(hrs)})"
        items.append((max(gv for gv, _ in lst), len(hrs), txt))
    items.sort(key=lambda x: (-x[0], -x[1]))
    compte = ", ".join(f"{nb[k]} h {lab if nb[k] > 1 else lab[:-1]}" for k, lab in
                       (("rouge", "mauvaises"), ("orange", "moyennes"), ("vert", "bonnes"), ("parfait", "parfaites")) if nb[k])
    if not items:
        return ("Aucun souci prévu (" + compte + ").") if st == "parfait" else cap(compte) + "."
    return f"{cap(compte)}. " + ("En cause : " if pb else "Points faibles : ") + " ; ".join(t for _, _, t in items) + "."


CIEL = [(20, "☀️", "Dégagé"), (40, "🌤️", "Peu nuageux"), (65, "⛅", "Nuageux"), (85, "🌥️", "Très nuageux"), (101, "☁️", "Couvert")]


def indice_ciel(cl):
    for lim, ico, lab in CIEL:
        if cl < lim:
            return ico, lab


def ciel_demi(hs):
    """[(moment, icône, libellé, %)] pour le matin et l'après-midi ; fusionnés si identiques."""
    out = []
    for nom, part in (("matin", [h for h in hs if h["h"] < 13]), ("après-midi", [h for h in hs if h["h"] >= 13])):
        if part:
            c = round(sum(h["cl"] for h in part) / len(part))
            ico, lab = indice_ciel(c)
            out.append((nom, ico, lab, c))
    if len(out) == 2 and out[0][2] == out[1][2]:
        c = round((out[0][3] + out[1][3]) / 2)
        return [("toute la journée", out[0][1], out[0][2], c)]
    return out


def ciel_txt(hs):
    return ", ".join(f"{ico} {lab.lower() if i else lab} {('le ' + m) if m == 'matin' else ('l' + chr(39) + m) if m == 'après-midi' else m} ({c} %)"
                     for i, (m, ico, lab, c) in enumerate(ciel_demi(hs)))


def resume_jour(hs):
    """Résumé clair de la journée : nuages, température, pluie, vent."""
    ciel = ciel_txt(hs)

    temps = [h["t"] for h in hs if h["t"] is not None]
    res = [h["at"] for h in hs if h["at"] is not None]
    if temps:
        tx = max(temps)
        mot = ("Froid" if tx < 5 else "Frais" if tx < 12 else "Doux" if tx < 18 else
               "Agréable" if tx < 25 else "Chaud" if tx < 30 else "Très chaud")
        temp = f"{mot} : {round(min(temps))} à {round(tx)} °C" + (f", ressenti jusqu'à {round(min(res))} °C" if res and min(res) < min(temps) - 1 else "")
        if any(h["ice"] for h in hs):
            temp += " ; verglas possible"
    else:
        temp = "Températures non disponibles"
    prob = [h["h"] for h in hs if h["rf"] >= PLUIE_ROUGE]
    poss = [h["h"] for h in hs if PLUIE_ORANGE <= h["rf"] < PLUIE_ROUGE]
    if prob:
        pluie = "Pluie probable (" + plages(prob) + ")" + (", averses possibles (" + plages(poss) + ")" if poss else "")
    elif poss:
        pluie = "Averses possibles (" + plages(poss) + ")"
    elif any(h["rf"] > MODE["tol"] for h in hs):
        pluie = "Sec, petit risque de gouttes"
    else:
        pluie = "Sec toute la journée"
    gx = max(h["gu"] for h in hs)
    ws = round(sum(h["ws"] or 0 for h in hs) / len(hs))
    dirs = [h["wd"] for h in hs if h["wd"] is not None]
    dm = dir_moy(dirs, [h["ws"] or 1 for h in hs if h["wd"] is not None]) if dirs else None
    force = ("Faible" if gx <= RAFALE_PARFAIT else "Modéré" if gx <= RAFALE_ROUGE else "Fort" if gx <= 45 else "Très fort")
    vent = f"{force} : {ws} km/h en moyenne, rafales jusqu'à {gx} km/h" + (f", {vent_de(cap_dir(dm))}" if dm is not None and ws >= 5 else "")
    return [["Nuages", ciel], ["Brouillard", brouillard_txt(hs)], ["Température", temp], ["Pluie", pluie], ["Vent", vent]]


def brouillard_txt(hs, court=False):
    """Brouillard : probable (au moins la moitié des sources), possible (un tiers), faible risque (quelques sources), non."""
    prob = [h["h"] for h in hs if h["fg"] >= 0.5]
    poss = [h["h"] for h in hs if BROUILLARD_PART <= h["fg"] < 0.5]
    faib = [h["h"] for h in hs if 0 < h["fg"] < BROUILLARD_PART and h["fg"] > MODE["tol"]]
    vis = [h["vi"] for h in hs if h["fg"] >= BROUILLARD_PART and h.get("vi") is not None]
    if prob or poss:
        t = []
        if prob:
            t.append("probable (" + plages(prob) + ")")
        if poss:
            t.append("possible (" + plages(poss) + ")")
        txt = "Oui, " + ", ".join(t)
        if vis:
            v = min(vis)
            txt += f" ; visibilité jusqu'à {'moins de 100 m' if v < 0.1 else str(round(v * 1000)) + ' m'}"
        return txt
    if faib:
        mx = max((h for h in hs if h["h"] in faib), key=lambda h: h["fg"])
        qui = (f"{round(mx['fg'] * mx['n'])} source{'s' if round(mx['fg'] * mx['n']) > 1 else ''} sur {mx['n']}" if MODE["tol"] == 0
               else f"{round(mx['fg'] * 100)} % des scénarios")
        return f"Peu probable : {qui} en voi{'ent' if MODE['tol'] or round(mx['fg'] * mx['n']) > 1 else 't'} ({plages(faib)})"
    return "Non"


def vent_de(c):
    n = NOMS_DIR[c]
    return ("vent d'" if n[0] in "eo" else "vent du ") + n


NOMS_DIR = {"N": "nord", "NE": "nord-est", "E": "est", "SE": "sud-est", "S": "sud", "SO": "sud-ouest", "O": "ouest", "NO": "nord-ouest"}


def agrege(heures, tout="toute la journée"):
    hs = [h for h in heures if h["st"] != "na"]
    if not hs:
        return None
    nb = {s: sum(h["st"] == s for h in hs) for s in ("parfait", "vert", "orange", "rouge")}
    beau = nb["parfait"] + nb["vert"]
    if nb["parfait"] >= len(hs) / 2:
        st = "parfait"
    elif beau >= len(hs) / 2:
        st = "vert"
    elif nb["rouge"] >= len(hs) / 2:
        st = "rouge"
    else:
        st = "orange"
    run, best = [], None
    for h in hs + [{"st": "fin"}]:
        if h["st"] in BEAU:
            run.append(h)
        else:
            if run and (best is None or len(run) > len(best)):
                best = run
            run = []
    temps = [h["t"] for h in hs if h["t"] is not None]
    return {
        "st": st, "np": nb["parfait"], "nv": beau, "n": len(hs),
        "rf": round(sum(h["rf"] for h in hs) / len(hs), 2),
        "fg": round(max(h["fg"] for h in hs), 2),
        "cl": round(sum(h["cl"] for h in hs) / len(hs)),
        "gu": round(max(h["gu"] for h in hs)),
        "tmin": round(min(temps)) if temps else None, "tmax": round(max(temps)) if temps else None,
        "ice": any(h["ice"] for h in hs),
        "best": [best[0]["h"], best[-1]["h"] + 1] if best else None,
        "bo": hs[len(hs) // 2]["bo"],
        "conf": min((h["conf"] for h in hs), key=ORDRE_CONF.index),
        "why": resume_causes(hs, st, tout),
        "res": resume_jour(hs),
    }


# ---------------------------------------------------------------- lecture des sources
def fmt_duree(d):
    h, m = int(d), round((d - int(d)) * 60)
    return f"{h} h {m:02d}" if m else f"{h} h"


def vers_zones(cap_vent, zones):
    """Zones situées dans la direction d'où vient le vent (à 50° près), de la plus proche à la plus lointaine."""
    out = []
    for z in zones[1:]:
        ecart = abs((z["_cap"] - cap_vent + 180) % 360 - 180)
        if ecart <= 50:
            out.append((z["_km"], z["nom"]))
    return [n for _, n in sorted(out)][:2]


def tenue(ref, pluie_possible, ecart):
    """Tenue pour un cycliste frileux, d'après la température ressentie la plus basse de la sortie."""
    if ref is None:
        return None
    if ref >= 22:
        t = "cuissard court, maillot manches courtes"
    elif ref >= 17:
        t = "cuissard court, maillot manches courtes avec manchettes, gilet coupe-vent dans la poche"
    elif ref >= 12:
        t = "jambières ou corsaire, maillot manches longues, gilet coupe-vent"
    elif ref >= 7:
        t = "cuissard long, sous-couche manches longues, maillot thermique, veste coupe-vent, gants longs, tour de cou"
    elif ref >= 2:
        t = "collant d'hiver, sous-couche chaude, veste d'hiver, gants d'hiver, couvre-chaussures, tour de cou, bonnet fin sous le casque"
    else:
        t = ("collant d'hiver, sous-couche chaude, veste d'hiver, tes gants les plus chauds (ou sous-gants), chaussettes en laine, "
             "couvre-chaussures néoprène, bonnet et tour de cou ; chaufferettes si tu en as")
    if pluie_possible:
        t += " ; veste imperméable compacte dans la poche"
    if ecart >= 6:
        t += f" ; habille-toi en couches, il fera nettement plus doux en milieu de journée (+{ecart} °C)"
    return f"🧥 Tenue (ressenti le plus froid {ref} °C, réglée pour un frileux) : {t}."


def ravito(dur, tmax):
    """Glucides et boisson d'après la revue de littérature du projet (Burke 2011, Smith 2013, ACSM)."""
    if dur <= 1.5:
        g = (0, 30); gtxt = "pas indispensables (0 à 30 g/h)"
    elif dur <= 2.5:
        g = (30, 40); gtxt = "30 à 40 g/h"
    elif dur <= 3.5:
        g = (40, 60); gtxt = "40 à 60 g/h dès la 1re heure"
    else:
        g = (60, 90); gtxt = "60 à 90 g/h dès la 1re heure (ton mélange maltodextrine/fructose 2:1)"
    l = (0.5, 0.5) if (tmax or 0) < 10 else (0.6, 0.75) if (tmax or 0) < 20 else (0.75, 1.0)
    tot_g = f"{round(g[0] * dur)} à {round(g[1] * dur)} g" if g[1] else ""
    tot_l = l[0] * dur, l[1] * dur
    litres = f"{tot_l[0]:.1f}".replace(".", ",") + (f" à {tot_l[1]:.1f}".replace(".", ",") if tot_l[1] != tot_l[0] else "") + " L"
    bidons = math.ceil(tot_l[1] / 0.75)
    txt = f"🍌 Ravitaillement pour {fmt_duree(dur)} : glucides {gtxt}"
    if tot_g and g[0]:
        txt += f", soit {tot_g} au total"
    txt += f" ; boisson {str(l[0]).replace('.', ',')}" + (f" à {str(l[1]).replace('.', ',')}" if l[1] != l[0] else "") + f" L/h, environ {litres} ({bidons} bidon{'s' if bidons > 1 else ''} de 750 ml"
    txt += ", prévois des points d'eau)" if bidons > 2 else ")"
    if dur > 2:
        txt += " ; ajoute tes pastilles d'électrolytes"
    return txt + "."


def propositions(res, zones, ctx, maintenant, vigs=None):
    """Une carte par jour (7 jours) : quoi faire, combien de temps, dans quelle direction."""
    arm = res[0]
    out = []
    for j in arm["jours"][:7]:
        a = j["day"]
        if not a:
            continue
        mb, ms = a.get("mb"), a.get("ms")
        fen, cat = None, "non"
        if mb and mb["dur"] >= 1:
            fen, cat = mb, "go"
        elif ms and ms["dur"] >= 1:
            fen, cat = ms, "sec"
        # meilleure zone ailleurs ce jour-là
        autre = None
        for z in res[1:]:
            jz = next((x for x in z["jours"] if x["d"] == j["d"]), None)
            if jz and jz["day"] and jz["day"].get("mb"):
                d = jz["day"]["mb"]["dur"]
                if d >= 2 and d >= (mb["dur"] if mb else 0) + 2 and (autre is None or d > autre[1]["dur"]):
                    autre = (z, jz["day"]["mb"])
        lignes = []
        vj = vig_jour(vig_zone(zones[0], vigs or []), j["d"])
        for v in vj:
            h1 = v["debut"][11:13].lstrip("0") or "0"
            h2 = v["fin"][11:13].lstrip("0") or "0"
            per = (f"du {int(v['debut'][8:10])} à {h1} h au {int(v['fin'][8:10])} à {h2} h" if v["debut"][:10] != v["fin"][:10]
                   else f"de {h1} h à {h2} h")
            conseil = {1: "sois prudent", 2: "sortie déconseillée pendant la vigilance", 3: "reste à l'abri"}[v["rang"]]
            lignes.append(f"⚠️ Vigilance {v['niv']} {v['ev']} ({v['area']}) {per} : {conseil}.")
        if cat == "go" and ms and ms["dur"] >= mb["dur"] + 2:
            fen = ms
            titre = f"Vas-y : jusqu'à {fmt_duree(ms['dur'])} au sec, dont {fmt_duree(mb['dur'])} de beau temps ({mb['al']} – {mb['bl']})"
        elif cat == "go":
            titre = "Vas-y : jusqu'à " + fmt_duree(fen["dur"]) + " de vélo"
            if fen["dur"] >= 4:
                titre += " (sortie longue possible)"
        elif cat == "sec":
            titre = "Possible sous un ciel gris : jusqu'à " + fmt_duree(fen["dur"])
        elif autre:
            titre = f"Mauvais ici, mieux vers {autre[0]['nom']}"
        else:
            titre = "Home trainer"
        if fen:
            hm = lambda x: f"{int(x[:2])} h {x[3:]}"
            lignes.append(f"🕒 De {fen['al']} à {fen['bl']} (lever du soleil {hm(j['sr'])}, coucher {hm(j['ss'])}).")
            meteo = []
            ico, lab = indice_ciel(fen["cl"])
            meteo.append(f"pendant la sortie : {ico} {lab.lower()} ({fen['cl']} % de nuages), sec")
            if fen["tmin"] is not None:
                meteo.append((f"{fen['tmin']} à {fen['tmax']} °C" if fen["tmin"] != fen["tmax"] else f"{fen['tmin']} °C") + (f" (ressenti {fen['at']} °C)" if fen["at"] is not None and fen["at"] < fen["tmin"] - 1 else ""))
            lignes.append("🌤️ " + cap(", ".join(meteo)) + ".")
            # vent et direction de la sortie
            if fen["wd"] is not None and fen["ws"] >= 10:
                c = cap_dir(fen["wd"])
                cible = vers_zones(fen["wd"], zones)
                txt = f"🧭 Vent {('d' + chr(39)) if NOMS_DIR[c][0] in 'eo' else 'du '}{NOMS_DIR[c]} ({fen['ws']} km/h, rafales {fen['gu']}) : pars vers {('l' + chr(39)) if NOMS_DIR[c][0] in 'eo' else 'le '}{NOMS_DIR[c]}"
                txt += (" (direction " + " ou ".join(cible) + ")" if cible else "") + ", face au vent tant que tu es frais, et rentre vent dans le dos."
                lignes.append(txt)
            else:
                lignes.append("🧭 Vent faible : la direction n'a pas d'importance, choisis ton parcours.")
            hs_jour = j.get("_hb") or []
            b = brouillard_txt(hs_jour) if hs_jour else "Non"
            if b.startswith("Oui"):
                lignes.append("🌫️ Brouillard " + b[5:] + " : roule éclairé avant et arrière, avec un haut voyant, ou attends qu'il se lève.")
            elif b.startswith("Peu"):
                lignes.append("🌫️ Brouillard peu probable, mais emporte tes lumières le matin.")
            else:
                lignes.append("🌫️ Pas de brouillard prévu.")
            # lumières près du lever ou du coucher du soleil
            srm = int(j["sr"][:2]) * 60 + int(j["sr"][3:])
            ssm = int(j["ss"][:2]) * 60 + int(j["ss"][3:])
            if ssm - fen["bm"] <= 30 or b.startswith("Oui"):
                if b.startswith("Oui"):
                    lignes.append("💡 Lumières avant et arrière allumées : obligatoires par brouillard (visibilité insuffisante).")
                if ssm - fen["bm"] <= 30:
                    lignes.append(f"💡 Lumières avant et arrière : la sortie peut finir à moins de 30 min du coucher du soleil ({hm(j['ss'])}) ; "
                                  "elles deviennent obligatoires dès la nuit tombée.")
            rr = dict(a.get("res", []))
            t = tenue(fen["at"] if fen["at"] is not None else fen["tmin"], not rr.get("Pluie", "").startswith("Sec toute"),
                      (fen["tmax"] or 0) - (fen["tmin"] or 0))
            if t:
                lignes.append(t)
            lignes.append(ravito(fen["dur"], fen["tmax"]))
            bo = fen["bo"]
            if bo == "gras":
                lignes.append("🚵 Chemins gras après la pluie des 2 derniers jours : privilégie la route.")
            elif bo == "humide":
                lignes.append("🚵 Chemins humides : gravel roulant oui, singles boueux probables.")
            elif bo == "sec":
                lignes.append("🚵 Chemins secs : bon jour pour le gravel et les singles.")
            if a.get("ice"):
                lignes.append("🧊 Attention : verglas possible tôt le matin, attends que ça se réchauffe.")
        else:
            fin = int(j["ss"][:2]) * 60 + int(j["ss"][3:])
            if j["d"] == maintenant.strftime("%Y-%m-%d") and maintenant.hour * 60 + maintenant.minute > fin - 60:
                lignes.append("Plus assez de jour aujourd'hui.")
                titre = "Journée terminée"
            else:
                r = dict(a.get("res", []))
                lignes.append(r.get("Pluie", "") + ". Vent " + r.get("Vent", "")[:1].lower() + r.get("Vent", "")[1:] + ".")
        if autre:
            z, w = autre
            lignes.append(f"📍 Mieux ailleurs : {fmt_duree(w['dur'])} de beau temps vers {z['nom']} ({z['sit']}), de {w['al']} à {w['bl']}.")
        # séance prévue dans intervals
        for pl in j.get("plan", []):
            if pl["ext"]:
                if fen and (fen["tmin"] or 0) >= 5:
                    lignes.append(f"📅 Ta séance prévue « {pl['nom']} » peut se faire dehors.")
                elif fen:
                    lignes.append(f"📅 Séance prévue « {pl['nom']} » : sec mais moins de 5 °C au départ, à toi de voir (ton plan dit dehors si sec et plus de 5 °C).")
                else:
                    lignes.append(f"📅 Séance prévue « {pl['nom']} » : plutôt sur Rouvy.")
            else:
                lignes.append(f"📅 Prévu dans intervals : « {pl['nom']} ».")
        if j.get("occj"):
            lignes.append(f"📷 Journée prise dans ton agenda : {j['occj']}.")
        if vj and vj[0]["rang"] >= 3:
            titre, cat = f"Vigilance rouge {vj[0]['ev']} : reste à l'abri", "non"
        elif vj and vj[0]["rang"] == 2:
            titre = f"Vigilance orange {vj[0]['ev']} — " + titre[:1].lower() + titre[1:]
        hb = j.get("_hb") or []
        chips = []
        for v in vj:
            chips.append(["⚠️", f"Vigilance {v['niv']} {v['ev']}"])
        if hb:
            for m, ico, lab, c in ciel_demi(hb):
                chips.append([ico, (lab if m == "toute la journée" else f"{m.capitalize()} : {lab.lower()}") + f" {c} %"])
        if a["tmin"] is not None:
            chips.append(["🌡️", f"{a['tmin']} à {a['tmax']} °C"])
        r = dict(a.get("res", []))
        pl = r.get("Pluie", "")
        chips.append(["💧", "Sec" if pl.startswith("Sec toute") else "Quelques gouttes possibles" if pl.startswith("Sec,") else "Pluie" if pl.startswith("Pluie") else "Averses"])
        chips.append(["💨", f"Rafales {a['gu']} km/h"])
        b = brouillard_txt(hb) if hb else "Non"
        chips.append(["🌫️", "Brouillard" if b.startswith("Oui") else "Brouillard peu probable" if b.startswith("Peu") else "Pas de brouillard"])
        out.append({"d": j["d"], "cat": cat, "st": a["st"], "titre": titre, "lignes": lignes, "chips": chips,
                    "conf": a["conf"], "res": a.get("res", [])})
    return out


def bilan_semaine(sem, maintenant):
    jours_fr = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
    nom = lambda ds: "aujourd'hui" if ds == maintenant.strftime("%Y-%m-%d") else jours_fr[datetime.strptime(ds, "%Y-%m-%d").weekday()] + " " + str(int(ds[8:]))
    go = [p for p in sem if p["cat"] == "go"]
    sec = [p for p in sem if p["cat"] == "sec"]
    if go:
        txt = "Jours de beau temps : " + ", ".join(nom(p["d"]) for p in go) + "."
    else:
        txt = "Pas de vrai beau temps dans les 7 jours."
    if sec:
        txt += " Au sec sous un ciel gris : " + ", ".join(nom(p["d"]) for p in sec) + "."
    return txt


def lire_sources(zones):
    """Renvoie (mode, sources, liste de blocs hourly par zone). mode = 'modeles' ou 'ensemble'."""
    lats = ",".join(str(z["lat"]) for z in zones)
    lons = ",".join(str(z["lon"]) for z in zones)
    commun = f"latitude={lats}&longitude={lons}&timezone=Europe%2FParis&past_days=2&hourly=" + ",".join(VARS)
    erreur = None
    try:
        d = get("https://api.open-meteo.com/v1/forecast?" + commun + "&forecast_days=16&models=" + ",".join(m[0] for m in MODELES))
        blocs = d if isinstance(d, list) else [d]
        return "modeles", MODELES, [b["hourly"] for b in blocs], None
    except RuntimeError as e:
        erreur = str(e)
    d = get("https://ensemble-api.open-meteo.com/v1/ensemble?" + commun + "&forecast_days=15&models=" + ",".join(m[0] for m in ENSEMBLES))
    blocs = d if isinstance(d, list) else [d]
    return "ensemble", ENSEMBLES, [b["hourly"] for b in blocs], erreur


EVENEMENTS = [("wind", "vent"), ("thunderstorm", "orages"), ("rain", "pluie-inondation"), ("flood", "crues"),
              ("snow", "neige-verglas"), ("ice", "neige-verglas"), ("fog", "brouillard"), ("high-temperature", "canicule"),
              ("heat", "canicule"), ("low-temperature", "grand froid"), ("cold", "grand froid"), ("coastal", "vagues-submersion"),
              ("avalanche", "avalanches"), ("forest", "feux de forêt")]
NIVEAUX = {"Minor": ("verte", 0), "Moderate": ("jaune", 1), "Severe": ("orange", 2), "Extreme": ("rouge", 3)}


def lire_vigilances(zones, maintenant):
    """Vigilances officielles en cours ou à venir (Météo-France, IRM, KNMI) via les flux MeteoAlarm (EUMETNET)."""
    import xml.etree.ElementTree as ET
    ns = {"a": "http://www.w3.org/2005/Atom", "cap": "urn:oasis:names:tc:emergency:cap:1.2"}
    out, err = [], []
    for pays in sorted({z.get("pays", "france") for z in zones}):
        try:
            r = subprocess.run(["curl", "-sS", "-m", "60", f"https://feeds.meteoalarm.org/feeds/meteoalarm-legacy-atom-{pays}"],
                               capture_output=True, text=True)
            root = ET.fromstring(r.stdout)
        except Exception as e:
            err.append(f"vigilances {pays} : {str(e)[:60]}")
            continue
        for e in root.findall("a:entry", ns):
            g = lambda t: (e.find("cap:" + t, ns).text if e.find("cap:" + t, ns) is not None else "") or ""
            try:
                fin = datetime.fromisoformat(g("expires")).astimezone(TZ)
                debut = datetime.fromisoformat(g("onset") or g("effective")).astimezone(TZ)
            except Exception:
                continue
            if fin < maintenant or g("severity") not in NIVEAUX or NIVEAUX[g("severity")][1] < 1 or g("status") != "Actual":
                continue
            ev = g("event").lower()
            nom = next((fr for en, fr in EVENEMENTS if en in ev), g("event"))
            out.append({"area": g("areaDesc"), "ev": nom, "niv": NIVEAUX[g("severity")][0], "rang": NIVEAUX[g("severity")][1],
                        "debut": debut.strftime("%Y-%m-%dT%H:%M"), "fin": fin.strftime("%Y-%m-%dT%H:%M")})
    return out, err


def vig_zone(z, vigs):
    cles = [c.lower() for c in z.get("vig", [])]
    return [v for v in vigs if any(c == v["area"].lower() or (len(c) > 6 and c in v["area"].lower()) for c in cles)]


def vig_jour(vs, ds):
    """Vigilances qui touchent la journée ds (7 h – 19 h), sans doublon d'événement : le niveau le plus haut."""
    a, b = ds + "T07:00", ds + "T19:00"
    garde = {}
    for v in vs:
        if v["debut"] < b and v["fin"] > a:
            if v["ev"] not in garde or v["rang"] > garde[v["ev"]]["rang"]:
                garde[v["ev"]] = v
    return sorted(garde.values(), key=lambda v: -v["rang"])


def lire_extras(z, times):
    """Yr (MET Norway) et DWD MOSMIX (Bright Sky), alignés sur les heures locales d'Open-Meteo.
    Renvoie ({source: {var: liste}}, [erreurs])."""
    idx = {t: i for i, t in enumerate(times)}
    N = len(times)
    out, err = {}, []

    def vide():
        return {v: [None] * N for v in VARS}

    def loc(iso):
        return datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(TZ).strftime("%Y-%m-%dT%H:00")

    try:
        d = get(f"https://api.met.no/weatherapi/locationforecast/2.0/complete?lat={z['lat']:.4f}&lon={z['lon']:.4f}", 2, UA)
        s = vide()
        for e in d["properties"]["timeseries"]:
            nh = e["data"].get("next_1_hours")
            i = idx.get(loc(e["time"]))
            if nh is None or i is None:
                continue          # au-delà de ~2,5 jours Yr passe au pas de 6 h : ignoré
            x = e["data"]["instant"]["details"]
            s["temperature_2m"][i] = x.get("air_temperature")
            s["apparent_temperature"][i] = x.get("apparent_air_temperature")
            s["precipitation"][i] = nh["details"].get("precipitation_amount")
            s["cloud_cover"][i] = x.get("cloud_area_fraction")
            if x.get("wind_speed") is not None:
                s["wind_speed_10m"][i] = x["wind_speed"] * 3.6
            if x.get("wind_speed_of_gust") is not None:
                s["wind_gusts_10m"][i] = x["wind_speed_of_gust"] * 3.6
            s["wind_direction_10m"][i] = x.get("wind_from_direction")
            s["weather_code"][i] = 45 if (x.get("fog_area_fraction") or 0) >= 50 else 0
        out["metno"] = s
    except Exception as e:
        err.append("Yr : " + str(e)[:80])
    try:
        a, b = times[0][:10], (datetime.strptime(times[-1][:10], "%Y-%m-%d") + timedelta(days=1)).strftime("%Y-%m-%d")
        d = get(f"https://api.brightsky.dev/weather?lat={z['lat']:.4f}&lon={z['lon']:.4f}&date={a}&last_date={b}&tz=Europe/Paris", 2)
        s = vide()
        for e in d.get("weather", []):
            i = idx.get(loc(e["timestamp"]))
            if i is None:
                continue
            s["temperature_2m"][i] = e.get("temperature")
            s["precipitation"][i] = e.get("precipitation")
            s["cloud_cover"][i] = e.get("cloud_cover")
            s["wind_speed_10m"][i] = e.get("wind_speed")
            s["wind_gusts_10m"][i] = e.get("wind_gust_speed")
            s["wind_direction_10m"][i] = e.get("wind_direction")
            s["visibility"][i] = e.get("visibility")
            s["weather_code"][i] = 45 if e.get("condition") == "fog" else 0
        out["brightsky"] = s
    except Exception as e:
        err.append("Bright Sky : " + str(e)[:80])
    return out, err


def series_par_source(H, mode):
    """{source: {var: liste}} : en mode ensemble, chaque scénario est une source."""
    src = {}
    for key, vals in H.items():
        if key == "time":
            continue
        for v in VARS:
            if key.startswith(v + "_") or key == v:
                reste = key[len(v):].lstrip("_")
                # éviter que "temperature_2m" capte "apparent_temperature" (impossible ici) ou "wind_speed" capte "wind_gusts"
                if v == "temperature_2m" and key.startswith("apparent"):
                    continue
                src.setdefault(reste or "_", {})[v] = vals
                break
    # ne garder que les sources qui ont précipitation, nuages et rafales
    return {k: s for k, s in src.items() if all(x in s for x in ("precipitation", "cloud_cover"))}


# ---------------------------------------------------------------- calcul par zone
def situation(z, base):
    """Direction et distance à vol d'oiseau depuis la zone de base (la première de la région)."""
    if z is base:
        return ""
    la1, lo1, la2, lo2 = map(math.radians, (base["lat"], base["lon"], z["lat"], z["lon"]))
    dist = 2 * 6371 * math.asin(math.sqrt(math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2))
    y = math.sin(lo2 - lo1) * math.cos(la2)
    x = math.cos(la1) * math.sin(la2) - math.sin(la1) * math.cos(la2) * math.cos(lo2 - lo1)
    z["_cap"], z["_km"] = math.degrees(math.atan2(y, x)) % 360, dist
    return f"{cap_dir(z['_cap'])} · {round(dist)} km"


def calcule_zone(z, H, mode, ctx, maintenant, detail, extras=None):
    times = H["time"]
    src = series_par_source(H, mode)
    src.update(extras or {})
    N = len(times)
    # pluie moyenne de toutes les sources pour chaque heure (pour la boue et la route mouillée)
    pmoy = []
    for i in range(N):
        v = [s["precipitation"][i] for s in src.values() if s["precipitation"][i] is not None]
        pmoy.append(sum(v) / len(v) if v else 0.0)
    occ_h, occ_j = occupations(ctx)
    jours_dates = sorted({t[:10] for t in times if t[:10] >= maintenant.strftime("%Y-%m-%d")})
    days = []
    for di, ds in enumerate(jours_dates):
        srm, ssm = lever_coucher(ds, z["lat"], z["lon"])
        hours = []
        for i, t in enumerate(times):
            if t[:10] != ds:
                continue
            hh = int(t[11:13])
            if not (hh * 60 < ssm and (hh + 1) * 60 > srm):
                continue
            per = {k: {v: s.get(v, [None] * N)[i] for v in VARS} for k, s in src.items()}
            per = {k: p for k, p in per.items() if p["precipitation"] is not None and p["cloud_cover"] is not None}
            n = len(per)
            if n == 0:
                hours.append({"h": hh, "st": "na", "n": 0})
                continue
            P = list(per.values())
            pr = [p["precipitation"] for p in P]
            cl = [p["cloud_cover"] for p in P]
            gu = [p["wind_gusts_10m"] for p in P if p["wind_gusts_10m"] is not None] or [0]
            ws = [p["wind_speed_10m"] for p in P if p["wind_speed_10m"] is not None]
            wd = [(p["wind_direction_10m"], p["wind_speed_10m"]) for p in P if p["wind_direction_10m"] is not None]
            te = [p["temperature_2m"] for p in P if p["temperature_2m"] is not None]
            at = [p["apparent_temperature"] for p in P if p["apparent_temperature"] is not None]
            vis = [p["visibility"] for p in P if p["visibility"] is not None]
            fog = [(p["weather_code"] in (45, 48)) or (p["visibility"] is not None and p["visibility"] < VISI_BROUILLARD) for p in P]
            frz = [p["weather_code"] in (56, 57, 66, 67) for p in P]
            rf = sum(x >= PLUIE_MM for x in pr) / n
            fg = sum(fog) / n
            mouille12 = sum(pmoy[max(0, i - 12):i + 1])
            boue48 = sum(pmoy[max(0, i - 48):i])
            t_med = med(te)
            ice = (t_med is not None and t_med <= VERGLAS_T and (mouille12 >= VERGLAS_MOUILLE or rf >= PLUIE_ORANGE)) \
                or sum(frz) / n >= BROUILLARD_PART
            dt = datetime.strptime(t, "%Y-%m-%dT%H:%M").replace(tzinfo=TZ) + timedelta(minutes=30)
            el = sun_elev(dt, z["lat"], z["lon"])
            c_med = med(cl)
            ecart_pl = 0.25 <= rf <= 0.75
            if mode == "modeles":
                if n < 3 or di >= 7:
                    conf = "faible"
                elif di >= 4 or ecart_pl or (max(cl) - min(cl) > 60) or (max(gu) - min(gu) > 20):
                    conf = "moyenne"
                else:
                    conf = "bonne"
            else:
                q = statistics.quantiles(gu, n=10) if n >= 10 else [min(gu)] * 9
                if di >= 7:
                    conf = "faible"
                elif di >= 4 or ecart_pl or (q[8] - q[0] > 20):
                    conf = "moyenne"
                else:
                    conf = "bonne"
            dmoy = dir_moy([a for a, _ in wd], [b for _, b in wd]) if wd else None
            h = {
                "h": hh, "n": n, "rf": round(rf, 2), "pr": round(med(pr), 1),
                "fg": round(fg, 2), "vi": round(min(vis) / 1000, 2) if vis else None, "cl": round(c_med), "cmin": round(min(cl)), "cmax": round(max(cl) if mode == "modeles" else statistics.quantiles(cl, n=10)[7]),
                "gu": round(med(gu)), "ws": round(med(ws)) if ws else None,
                "wd": round(dmoy) if dmoy is not None else None, "wdc": cap_dir(dmoy) if dmoy is not None else "",
                "t": round(t_med, 1) if t_med is not None else None, "at": round(med(at), 1) if at else None,
                "el": round(el, 1), "ice": bool(ice), "mo": round(mouille12, 1),
                "bm": round(boue48, 1), "bo": boue(boue48), "conf": conf,
            }
            h["ci"] = ciel(el, h["cl"], fg)
            h["st"] = statut(h)
            h["why"] = causes(h, mode)
            # agenda
            occ = occ_j.get(ds) or occ_h.get((ds, hh))
            if occ:
                h["occ"] = occ
            if detail and di < 3 and mode == "modeles":
                h["m"] = {k: [round(p["cloud_cover"]), round(p["precipitation"], 1),
                              round(p["wind_gusts_10m"]) if p["wind_gusts_10m"] is not None else None,
                              round(p["temperature_2m"], 1) if p["temperature_2m"] is not None else None,
                              cap_dir(p["wind_direction_10m"]) if p["wind_direction_10m"] is not None else ""]
                          for k, p in per.items()}
            hours.append(h)
        valid = [h for h in hours if h["st"] != "na"]
        day = {"d": ds, "sr": f"{srm // 60:02d}:{srm % 60:02d}", "ss": f"{ssm // 60:02d}:{ssm % 60:02d}",
               "day": agrege(valid), "_h": valid}
        if day["day"]:
            libres = [h for h in valid if not h.get("occ") and not (di == 0 and h["h"] < maintenant.hour)]
            mb = plus_longue(libres, lambda h: h["st"] in BEAU, srm, ssm)
            ms = plus_longue(libres, au_sec, srm, ssm)
            day["day"]["mb"], day["day"]["ms"] = mb, ms
            lj = ssm - srm
            ligne = (f"{duree_txt(mb)} de beau temps" if mb else "aucune heure de beau temps")
            if ms and (not mb or ms["dur"] > mb["dur"]):
                ligne += f" ; {duree_txt(ms)} au sec, même sous un ciel gris"
            elif not ms:
                ligne += " ; aucune heure sèche avec un vent raisonnable"
            if any(h.get("occ") for h in valid) or day["d"] in occ_j:
                ligne += " (heures d'agenda retirées)"
            if di == 0:
                ligne += " (à partir de maintenant)"
            day["day"]["res"] = [["Sortie max", cap(ligne)],
                                 ["Jour", f"lever {srm // 60} h {srm % 60:02d}, coucher {ssm // 60} h {ssm % 60:02d} ({lj // 60} h {lj % 60:02d} de jour)"]] + day["day"]["res"]
        if detail:
            day["hours"] = hours if di < 3 else []
            if 3 <= di < 7:
                day["am"] = agrege([h for h in valid if h["h"] < 13], "toute la matinée")
                day["pm"] = agrege([h for h in valid if h["h"] >= 13], "tout l'après-midi")
            plan = [p for p in ctx.get("plan", []) if p.get("date") == ds]
            if plan:
                day["plan"] = [{"nom": p.get("nom", ""), "ext": est_exterieur(p)} for p in plan]
            if ds in occ_j:
                day["occj"] = occ_j[ds]
        days.append(day)
    creneaux = []
    for di, day in enumerate(days[:7]):
        run = []
        for h in day["_h"] + [{"st": "fin", "h": 99}]:
            libre = h["st"] in BEAU and not h.get("occ")
            if di == 0 and h["h"] != 99 and h["h"] < maintenant.hour:
                libre = False
            if libre and (not run or h["h"] == run[-1]["h"] + 1):
                run.append(h)
                continue
            if len(run) >= COURTE:
                c = creneau(day["d"], run, day["sr"], day["ss"])
                if c["dur"] >= COURTE:
                    creneaux.append(c)
            run = [h] if libre else []
    for day in days:
        day["_hb"] = [{"h": h["h"], "fg": h["fg"], "vi": h.get("vi"), "n": h["n"], "cl": h["cl"]} for h in day["_h"]]
        day.pop("_h", None)
    return days, creneaux


def plus_longue(hs, cond, srm, ssm):
    """Plus longue plage continue d'heures qui remplissent cond, rognée au lever/coucher du soleil."""
    best, run = None, []
    for h in hs + [None]:
        if h is not None and cond(h) and (not run or h["h"] == run[-1]["h"] + 1):
            run.append(h)
            continue
        if run:
            am, bm = max(run[0]["h"] * 60, srm), min((run[-1]["h"] + 1) * 60, ssm)
            if bm - am >= 30 and (best is None or bm - am > best[1] - best[0]):
                best = (am, bm, list(run))
        run = [h] if h is not None and cond(h) else []
    if not best:
        return None
    am, bm, r = best
    lab = lambda m: f"{m // 60} h" + (f" {m % 60:02d}" if m % 60 else "")
    dirs = [x["wd"] for x in r if x["wd"] is not None]
    dm = dir_moy(dirs, [x["ws"] or 1 for x in r if x["wd"] is not None]) if dirs else None
    temps = [x["t"] for x in r if x["t"] is not None]
    ress = [x["at"] for x in r if x["at"] is not None]
    return {"dur": round((bm - am) / 60, 1), "al": lab(am), "bl": lab(bm), "am": am, "bm": bm,
            "wd": round(dm) if dm is not None else None, "ws": round(sum(x["ws"] or 0 for x in r) / len(r)),
            "gu": max(x["gu"] or 0 for x in r), "cl": round(sum(x["cl"] for x in r) / len(r)),
            "tmin": round(min(temps)) if temps else None, "tmax": round(max(temps)) if temps else None,
            "at": round(min(ress)) if ress else None, "bo": r[0]["bo"]}


def au_sec(h):
    """Roulable même sous un ciel gris : pas de pluie, rafales <= 30 km/h, pas de verglas ni de brouillard."""
    return h["rf"] < PLUIE_ORANGE and (h["gu"] or 0) <= RAFALE_ROUGE and not h["ice"] and h["fg"] < BROUILLARD_PART


def duree_txt(x):
    if not x:
        return None
    d = x["dur"]
    h, m = int(d), round((d - int(d)) * 60)
    return (f"{h} h {m:02d}" if m else f"{h} h") + f" ({x['al']} – {x['bl']})"


def creneau(ds, run, sr, ss):
    npf = sum(x["st"] == "parfait" for x in run)
    dirs = [x["wd"] for x in run if x["wd"] is not None]
    vits = [x["ws"] or 1 for x in run if x["wd"] is not None]
    dm = dir_moy(dirs, vits) if dirs else None
    ws = round(sum(x["ws"] or 0 for x in run) / len(run))
    temps = [x["t"] for x in run if x["t"] is not None]
    a, b = run[0]["h"], run[-1]["h"] + 1
    srm, ssm = int(sr[:2]) * 60 + int(sr[3:]), int(ss[:2]) * 60 + int(ss[3:])
    am, bm = max(a * 60, srm), min(b * 60, ssm)
    lab = lambda m: f"{m // 60} h" + (f" {m % 60:02d}" if m % 60 else "")
    return {"d": ds, "a": a, "b": b, "al": lab(am), "bl": lab(bm), "dur": round((bm - am) / 60, 1),
            "type": "longue" if (bm - am) >= LONGUE * 60 else "courte",
            "st": "parfait" if npf >= len(run) / 2 else "vert", "np": npf,
            "cl": round(sum(x["cl"] for x in run) / len(run)),
            "gu": max(x["gu"] for x in run), "ws": ws,
            "vent": cap_dir(dm) if dm is not None else "",
            "tmin": round(min(temps)) if temps else None, "tmax": round(max(temps)) if temps else None,
            "bo": run[0]["bo"],
            "conf": min((x["conf"] for x in run), key=ORDRE_CONF.index)}


def est_exterieur(p):
    txt = (p.get("nom", "") + " " + p.get("description", "")).lower()
    return p.get("type") in ("Ride", "GravelRide", "MountainBikeRide") or any(
        m in txt for m in ("dehors", "extérieur", "exterieur", "route", "gravel"))


def occupations(ctx):
    occ_h, occ_j = {}, {}
    for o in ctx.get("occupe", []):
        titre = o.get("titre", "occupé")
        if o.get("jour"):
            occ_j[o["jour"]] = titre
            continue
        try:
            a = datetime.fromisoformat(o["debut"][:16])
            b = datetime.fromisoformat(o["fin"][:16])
        except Exception:
            continue
        t = a.replace(minute=0)
        while t < b:
            occ_h[(t.strftime("%Y-%m-%d"), t.hour)] = titre
            t += timedelta(hours=1)
    return occ_h, occ_j


# ---------------------------------------------------------------- programme
def calcule_region(region, ctx, maintenant, envoyees):
    """Données de la page pour une région. envoyees = jours déjà notifiés {date: heure}, complété sur place."""
    zones = [z for z in ZONES if z["groupe"] == region["nom"] and (z["mois"] is None or maintenant.month in z["mois"])]
    mode, sources, blocs, erreur = lire_sources(zones)
    MODE["tol"] = 0.0 if mode == "modeles" else TOL_ENS
    vigs, err_vig = lire_vigilances(zones, maintenant)
    res, erreurs_extras = [], list(err_vig)
    for z, H in zip(zones, blocs):
        ex, er = lire_extras(z, H["time"])
        erreurs_extras += [f"{z['nom']} – {e}" for e in er]
        days, cr = calcule_zone(z, H, mode, ctx, maintenant, z.get("detail", False), ex)
        for jj in days:
            vz = vig_jour(vig_zone(z, vigs), jj["d"])
            if vz and jj["day"]:
                jj["day"]["vig"] = [f"{v['niv']} {v['ev']}" for v in vz]
        res.append({"k": z["k"], "nom": z["nom"], "info": z["info"], "sit": situation(z, zones[0]), "detail": bool(z.get("detail")),
                    "jours": days, "creneaux": cr})
    # alertes : nouveau créneau long, Bon ou Parfait, confiance bonne, dans les 3 jours, au point de départ
    limite = (maintenant + timedelta(days=2)).strftime("%Y-%m-%d")
    nouvelles = []
    for c in res[0]["creneaux"]:
        if c["type"] == "longue" and c["d"] <= limite and c["conf"] == "bonne" and c["d"] not in envoyees:
            if c["d"] not in [n["d"] for n in nouvelles]:
                nouvelles.append(c)
    for c in nouvelles:
        envoyees[c["d"]] = maintenant.strftime("%Y-%m-%dT%H:%M")
    hier = (maintenant - timedelta(days=1)).strftime("%Y-%m-%d")
    for d in [d for d in envoyees if d < hier]:
        del envoyees[d]
    data = {
        "k": region["k"], "nom": region["nom"], "base": zones[0]["nom"],
        "maj": maintenant.strftime("%Y-%m-%dT%H:%M"), "mode": mode, "erreur_principale": erreur,
        "sources": [{"k": k, "nom": n, "info": i} for k, n, i in list(sources) + EXTRAS],
        "erreurs_extras": erreurs_extras[:6],
        "seuils": {"pluie_mm": PLUIE_MM, "pluie_o": PLUIE_ORANGE, "pluie_r": PLUIE_ROUGE,
                   "rafale_p": RAFALE_PARFAIT, "rafale_o": RAFALE_ORANGE, "rafale_r": RAFALE_ROUGE,
                   "couvert": COUVERT, "parfait_cl": PARFAIT_CL, "parfait_clmax": PARFAIT_CLMAX,
                   "verglas_t": VERGLAS_T, "chaleur": CHALEUR, "boue_h": BOUE_HUMIDE, "boue_g": BOUE_GRAS,
                   "longue": LONGUE, "courte": COURTE},
        "semaine": (sem := propositions(res, zones, ctx, maintenant, vigs)),
        "bilan": bilan_semaine(sem, maintenant),
        "_": [jj.pop("_hb", None) for z in res for jj in z["jours"]] and None,
        "zones": res, "alertes": [c["d"] for c in nouvelles], "notifies": sorted(envoyees),
        "agenda_lu": bool(ctx), "plan_lu": bool(ctx.get("plan")),
    }
    return data, nouvelles


def main(out, ctx_path=None, al_path=None):
    maintenant = datetime.now(TZ)
    ctx = {}
    if ctx_path and os.path.exists(ctx_path):
        ctx = json.load(open(ctx_path, encoding="utf-8"))
    alertes = {"envoyees": {}}
    if al_path and os.path.exists(al_path):
        try:
            alertes = json.load(open(al_path, encoding="utf-8"))
        except Exception:
            pass
    regions, nouvelles = [], []
    for region in REGIONS:
        cle = "envoyees" if region is REGIONS[0] else "envoyees_" + region["k"]
        # une région en panne ne doit pas empêcher de publier l'autre
        for essai in range(3):
            try:
                data, nv = calcule_region(region, ctx, maintenant, alertes.setdefault(cle, {}))
                regions.append(data)
                nouvelles += [(data["base"], c) for c in nv]
                print("OK", data["base"], data["mode"], f"({data['erreur_principale']})" if data["erreur_principale"] else "",
                      sum(len(z["creneaux"]) for z in data["zones"]), "créneaux",
                      "; ".join(data["erreurs_extras"]))
                break
            except Exception as e:
                print(f"ÉCHEC {region['nom']}, essai {essai + 1} : {e!r}", file=sys.stderr)
                if essai < 2:
                    time.sleep(20)
        else:
            regions.append({"k": region["k"], "nom": region["nom"], "panne": True, "maj": maintenant.strftime("%Y-%m-%dT%H:%M"),
                            "base": next(z["nom"] for z in ZONES if z["groupe"] == region["nom"])})
    if all(d.get("panne") for d in regions):
        raise SystemExit("Aucune région disponible")
    tpl = globals().get("TEMPLATE") or open("template.html", encoding="utf-8").read()
    html = tpl.replace("/*__DATA__*/null", json.dumps(regions, ensure_ascii=False, separators=(",", ":")))
    open(out, "w", encoding="utf-8").write(html)
    json.dump(alertes, open(al_path or "alertes.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("OK", out, len(html), "octets")
    jours_fr = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
    for lieu, c in nouvelles:
        d = datetime.strptime(c["d"], "%Y-%m-%d")
        print(f"ALERTE {lieu} {jours_fr[d.weekday()]} {d.day} : {c['al']} – {c['bl']}, {'Parfait' if c['st'] == 'parfait' else 'Bon'}, "
              f"rafales max {c['gu']} km/h, {c['tmin']}-{c['tmax']} °C, vent de {c['vent'] or '—'}, chemins {c['bo']}")


TEMPLATE = r'''<!DOCTYPE html>
<html lang="fr">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Météo vélo</title>
<!-- Appli installable (écran d'accueil du téléphone) : fichiers du dossier pwa/ -->
<link rel="manifest" href="manifest.webmanifest">
<meta name="theme-color" content="#F2F4F3" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#0E1412" media="(prefers-color-scheme: dark)">
<link rel="icon" type="image/png" sizes="192x192" href="icon-192.png">
<link rel="apple-touch-icon" href="apple-touch-icon.png">
<script>if("serviceWorker" in navigator)navigator.serviceWorker.register("sw.js")</script>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,600;12..96,700&family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Mono:wght@400;500&display=swap">
<style>
:root{
  --ground:#F2F4F3;--surface:#FFFFFF;--ink:#17211E;--muted:#5B6964;--line:#DCE2DF;
  --gold:#C98A1E;--gold-bg:#F7E9CC;--good:#2E8B57;--good-bg:#DDF0E4;--warn:#C9701A;--warn-bg:#FBE6D2;
  --bad:#C4413A;--bad-bg:#F8DCDA;--na-bg:#E9EDEB;--sel:#17211E;--top:#1E66C8;--top-bg:#D8E6FA;--occ:#8A8F8D;
  --f-disp:"Bricolage Grotesque",ui-sans-serif,system-ui,sans-serif;
  --f-body:"IBM Plex Sans",ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif;
  --f-mono:"IBM Plex Mono",ui-monospace,SFMono-Regular,Menlo,monospace;
}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){color-scheme:dark;
  --ground:#0E1412;--surface:#17201D;--ink:#E4ECE8;--muted:#93A39D;--line:#2A3531;
  --gold:#E2A640;--gold-bg:#3A2E17;--good:#4FB67C;--good-bg:#173226;--warn:#E8963F;--warn-bg:#3A2716;
  --bad:#E0625A;--bad-bg:#3B1C1A;--na-bg:#1E2825;--sel:#E4ECE8;--top:#6FAAF5;--top-bg:#152C4A;--occ:#5E6663;}}
:root[data-theme="dark"]{color-scheme:dark;
  --ground:#0E1412;--surface:#17201D;--ink:#E4ECE8;--muted:#93A39D;--line:#2A3531;
  --gold:#E2A640;--gold-bg:#3A2E17;--good:#4FB67C;--good-bg:#173226;--warn:#E8963F;--warn-bg:#3A2716;
  --bad:#E0625A;--bad-bg:#3B1C1A;--na-bg:#1E2825;--sel:#E4ECE8;--top:#6FAAF5;--top-bg:#152C4A;--occ:#5E6663;}
[hidden]{display:none!important}
body{background:var(--ground);color:var(--ink);font:15px/1.5 var(--f-body);margin:0}
.wrap{max-width:980px;margin:0 auto;padding-inline:16px;padding-block:20px 48px;display:flex;flex-direction:column;gap:28px}
h1,h2,h3{font-family:var(--f-disp);margin:0;text-wrap:balance;letter-spacing:-.01em}
h1{font-size:30px;line-height:1.1}h2{font-size:20px}h3{font-size:16px}
.muted{color:var(--muted)}.mono{font-family:var(--f-mono);font-variant-numeric:tabular-nums}
header{display:flex;flex-direction:column;gap:6px}
.lieux{display:flex;gap:4px;padding:4px;margin-block:6px 4px;background:var(--na-bg);border-radius:12px;max-width:420px}
.lieux button{flex:1;min-height:44px;border:0;border-radius:9px;background:transparent;color:var(--muted);font:600 16px var(--f-body);cursor:pointer}
.lieux button[aria-pressed="true"]{background:var(--sel);color:var(--ground)}
.eyebrow{font-size:12px;text-transform:uppercase;letter-spacing:.08em;color:var(--muted)}
.stale{background:var(--warn-bg);color:var(--ink);border-radius:8px;padding:8px 12px;font-size:14px}
.note{background:var(--top-bg);color:var(--ink);border-radius:8px;padding:8px 12px;font-size:14px}
section{display:flex;flex-direction:column;gap:12px}
.sec-head{display:flex;flex-direction:column;gap:2px}
.pill{display:inline-flex;align-items:center;gap:6px;border-radius:999px;padding:2px 10px;font-size:13px;font-weight:600;white-space:nowrap}
.pill::before{content:"";width:8px;height:8px;border-radius:50%;background:currentColor}
.parfait{background:var(--top-bg);color:var(--top)}.vert{background:var(--good-bg);color:var(--good)}
.orange{background:var(--warn-bg);color:var(--warn)}.rouge{background:var(--bad-bg);color:var(--bad)}
.na{background:var(--na-bg);color:var(--muted)}
.best{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:10px}
.slot{background:var(--surface);border:1px solid var(--line);border-radius:10px;padding:12px 14px;display:flex;flex-direction:column;gap:5px}
.slot.alerte{border-color:var(--top);box-shadow:0 0 0 1px var(--top)}
.slot .when{font-family:var(--f-disp);font-weight:700;font-size:17px}
.slot .tags{display:flex;flex-wrap:wrap;gap:6px;font-size:13px}
.slot .wind{font-size:13px}
.tag{border-radius:6px;padding:1px 8px;background:var(--na-bg);color:var(--ink)}
.tag.long{background:var(--top-bg);color:var(--top);font-weight:600}
.tag.plan{background:var(--gold-bg);color:var(--gold);font-weight:600}
.tag.b-sec{background:var(--good-bg);color:var(--good)}.tag.b-humide{background:var(--warn-bg);color:var(--warn)}.tag.b-gras{background:var(--bad-bg);color:var(--bad)}
.empty{background:var(--surface);border:1px dashed var(--line);border-radius:10px;padding:14px}
.day{background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:14px 0 12px;display:flex;flex-direction:column;gap:10px}
.day-head{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:baseline;gap:4px 12px;padding-inline:14px}
.scroll{overflow-x:auto;-webkit-overflow-scrolling:touch}
table.hr{border-collapse:separate;border-spacing:0;font-size:13px}
table.hr th,table.hr td{padding:5px 0;text-align:center;min-width:48px;border-bottom:1px solid var(--line)}
table.hr tr:last-child td{border-bottom:0}
table.hr th.lab{position:sticky;left:0;z-index:1;background:var(--surface);text-align:left;font-weight:500;color:var(--muted);min-width:84px;padding-inline:14px 8px;font-size:12px}
table.hr thead td{font-family:var(--f-mono);font-weight:500}
table.hr td.col{cursor:pointer}table.hr td.past{opacity:.38}
table.hr td.sel{box-shadow:inset 1px 0 0 var(--sel),inset -1px 0 0 var(--sel)}
.cell{display:block;height:22px;margin:0 3px;border-radius:5px}
.cell.parfait{background:var(--top)}.cell.vert{background:var(--good)}.cell.orange{background:var(--warn)}.cell.rouge{background:var(--bad)}.cell.na{background:var(--na-bg)}
.cell.occ{background-image:repeating-linear-gradient(135deg,transparent 0 5px,rgba(0,0,0,.35) 5px 8px)}
.cell::before{display:none}
.li{font-size:11px;font-weight:600}.li.soleil{color:var(--top)}.li.nuageux,.li.voile{color:var(--muted)}.li.couvert{color:var(--warn)}.li.brouillard{color:var(--bad)}
.arrow{display:inline-block;font-size:13px;line-height:1}
.b-sec{color:var(--good)}.b-humide{color:var(--warn)}.b-gras{color:var(--bad)}
.conf-b{color:var(--good)}.conf-m{color:var(--warn)}.conf-f{color:var(--bad)}
.detail{padding-inline:14px;font-size:13px}
.detail table{border-collapse:collapse;width:100%;max-width:600px}
.detail th,.detail td{text-align:right;padding:4px 8px;border-bottom:1px solid var(--line)}
.detail th:first-child,.detail td:first-child{text-align:left}
.detail th{font-weight:500;color:var(--muted)}
.hint{padding-inline:14px;font-size:12.5px}
.planline{padding-inline:14px;font-size:13.5px}
.halves{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:10px}
.hcard{background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:12px 14px;display:flex;flex-direction:column;gap:8px}
.half{display:grid;grid-template-columns:92px 1fr;gap:8px;align-items:start;font-size:13.5px}
.half .nm{font-weight:600}
.trend,.zones{background:var(--surface);border:1px solid var(--line);border-radius:12px;overflow:hidden}
.trow{display:grid;grid-template-columns:118px 110px 1fr;gap:10px;align-items:center;padding:9px 14px;border-bottom:1px solid var(--line);font-size:13.5px}
.trow:last-child{border-bottom:0}
@media (max-width:520px){.trow{grid-template-columns:1fr auto}.trow .txt{grid-column:1/-1}}
table.zt{border-collapse:separate;border-spacing:0;font-size:12.5px;min-width:100%}
table.zt th,table.zt td{padding:7px 6px;border-bottom:1px solid var(--line);text-align:center;vertical-align:top}
table.zt tr:last-child td{border-bottom:0}
table.zt th.zn{position:sticky;left:0;background:var(--surface);text-align:left;min-width:120px;padding-left:14px;font-weight:600}
table.zt thead th{font-weight:500;color:var(--muted);white-space:nowrap}
.zc{display:flex;flex-direction:column;align-items:center;gap:2px;min-width:74px}
.dot{width:14px;height:14px;border-radius:50%}
.dot.parfait{background:var(--top)}.dot.vert{background:var(--good)}.dot.orange{background:var(--warn)}.dot.rouge{background:var(--bad)}
.why{font-size:13px;line-height:1.45;color:var(--ink)}.why b{font-weight:600}
.day > .why{padding-inline:14px}
.cause{font-size:11px;font-weight:600;font-family:var(--f-body)}.cause.g2{color:var(--bad)}.cause.g1{color:var(--warn)}.cause.g0{color:var(--muted)}
.resume{display:grid;grid-template-columns:auto 1fr;gap:3px 10px;font-size:13.5px;background:var(--ground);border-radius:8px;padding:8px 12px}
.resume b{font-weight:600}
.day > .resume{margin-inline:14px}
.pcard{background:var(--surface);border:1px solid var(--line);border-left:6px solid var(--line);border-radius:12px;padding:12px 14px;display:flex;flex-direction:column;gap:6px}
.pcard.go{border-left-color:var(--good)}.pcard.go.parf{border-left-color:var(--top)}.pcard.sec{border-left-color:var(--warn)}.pcard.non{border-left-color:var(--bad)}
.pcard .pday{font-size:13px;color:var(--muted);display:flex;justify-content:space-between;gap:8px}
.pcard .ptit{font-family:var(--f-disp);font-weight:700;font-size:18px;line-height:1.2}
.pcard.go .ptit{color:var(--good)}.pcard.go.parf .ptit{color:var(--top)}.pcard.sec .ptit{color:var(--warn)}.pcard.non .ptit{color:var(--bad)}
.chips{display:flex;flex-wrap:wrap;gap:6px}.chip{border-radius:999px;padding:2px 10px;font-size:13px;background:var(--ground);border:1px solid var(--line);white-space:nowrap}
.pcard ul{margin:0;padding-left:18px;display:flex;flex-direction:column;gap:3px;font-size:14px}
.pcard details summary{font-size:13px;color:var(--muted);cursor:pointer}
details.more{background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:10px 14px}
details.more > summary{font-family:var(--f-disp);font-weight:700;font-size:17px;cursor:pointer}
details.more[open]{display:flex;flex-direction:column;gap:22px;background:transparent;border-color:transparent;padding-inline:0}
.legend{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:14px;font-size:13.5px}
.legend div{display:flex;flex-direction:column;gap:4px}
footer{font-size:12.5px}
:focus-visible{outline:2px solid var(--gold);outline-offset:2px}
</style>

<div class="wrap">
  <header>
    <span class="eyebrow">Sorties vélo</span>
    <h1>Météo vélo · <span data-base></span></h1>
    <div class="lieux" id="lieux" role="group" aria-label="Choisir la région"></div>
    <span class="muted" id="maj"></span>
    <div class="stale" id="stale" hidden></div>
    <div class="note" id="modenote" hidden></div>
  </header>

  <div class="empty" id="panne" hidden></div>

  <section data-prev>
    <div class="sec-head">
      <h2>Ta semaine vélo</h2>
      <span class="muted">Pour chaque jour : ce que je te propose, combien de temps tu peux rouler, dans quelle direction partir. Le détail est plus bas.</span>
    </div>
    <div id="bilan" style="font-size:15px;font-weight:600"></div>
    <div id="semaine" style="display:flex;flex-direction:column;gap:10px"></div>
  </section>

  <details class="more" data-prev><summary>Créneaux de beau temps et comparaison des zones</summary>
  <section>
    <div class="sec-head">
      <h2>Créneaux de beau temps, 7 prochains jours</h2>
      <span class="muted">Toutes les plages Bonnes ou Parfaites d'au moins 2 heures de suite, de jour, hors heures prises dans ton agenda. Chaque carte dit si elle permet une sortie longue (4 h et plus) ou seulement une sortie courte. Le cadre bleu signale une nouvelle alerte.</span>
    </div>
    <div class="best" id="creneaux"></div>
  </section>

  <section>
    <div class="sec-head">
      <h2>Comparer les zones</h2>
      <span class="muted">Verdict de la journée et durée de sortie maximale au beau temps (avec ses horaires), avec la direction et la distance à vol d'oiseau depuis <span data-base></span>. « sec 3 h » : pas de beau temps, mais 3 h roulables au sec sous un ciel gris. Ciel : ☀️ dégagé, 🌤️ peu nuageux, ⛅ nuageux, 🌥️ très nuageux, ☁️ couvert. 🌫 : brouillard possible dans la journée. ⚠️ : vigilance météo officielle. Faites glisser le tableau vers la gauche pour voir les jours suivants.</span>
    </div>
    <div class="zones scroll" id="zones"></div>
  </section>
  </details>

  <details class="more" data-prev><summary><span data-base></span> heure par heure et tendance à 15 jours</summary>

  <section>
    <div class="sec-head">
      <h2><span data-base></span>, 3 prochains jours heure par heure</h2>
      <span class="muted">Du lever au coucher du soleil. Les heures hachurées sont prises dans ton agenda. Touchez une heure pour le détail.</span>
    </div>
    <div id="hourly" style="display:flex;flex-direction:column;gap:12px"></div>
  </section>

  <section>
    <div class="sec-head">
      <h2><span data-base></span>, jours 4 à 7</h2>
      <span class="muted">Matin : du lever à 13 h. Après-midi : de 13 h au coucher.</span>
    </div>
    <div class="halves" id="halves"></div>
  </section>

  <section>
    <div class="sec-head">
      <h2><span data-base></span>, jours 8 à 15, tendance</h2>
      <span class="muted">Indicatif seulement : à cette distance, les modèles se trompent souvent.</span>
    </div>
    <div class="trend" id="trend"></div>
  </section>
  </details>

  <details class="more" data-prev><summary>Comment lire la page</summary>

  <section>
    
    <div class="legend">
      <div><h3>Verdict</h3>
        <span><span class="pill parfait">Parfait</span> beau temps : pas de pluie, nuages ≤ <span id="s-pc"></span> % (aucune source au-dessus de <span id="s-pcm"></span> %), rafales ≤ <span id="s-rp"></span> km/h</span>
        <span><span class="pill vert">Bon</span> sec, ciel pas couvert, rafales ≤ <span id="s-ro"></span> km/h</span>
        <span><span class="pill orange">Moyen</span> pluie possible, rafales de <span id="s-ro2"></span> à <span id="s-rr"></span> km/h, ciel couvert (≥ <span id="s-cv"></span> %), brouillard ou plus de <span id="s-ch"></span> °C</span>
        <span><span class="pill rouge">Mauvais</span> pluie probable, rafales au-delà de <span id="s-rr2"></span> km/h, ou verglas possible (≤ <span id="s-vt"></span> °C sur route mouillée)</span>
        <span>Une journée prend le verdict de la majorité de ses heures. La phrase « Pourquoi » sous chaque jour dit ce qui a joué.</span>
      </div>
      <div><h3>Vent et chemins</h3>
        <span><b>Vent de NO</b> = il vient du nord-ouest. Conseil : partir face au vent (vers le nord-ouest), rentrer vent dans le dos quand tu es fatigué. La flèche du tableau montre où le vent pousse.</span>
        <span><b>Chemins</b> : pluie tombée dans les 48 h avant. <span class="b-sec">Secs</span> moins de <span id="s-bh"></span> mm, <span class="b-humide">humides</span> jusqu'à <span id="s-bg"></span> mm, <span class="b-gras">gras</span> au-delà : singles et chemins boueux, mieux vaut la route. Ça ne change pas le verdict.</span>
        <span><b>Ressenti</b> : température perçue avec le vent, affichée seulement.</span>
      </div>
      <div><h3>Croisement des sources</h3>
        <span id="src-txt"></span>
        <span><b>Confiance</b> : <span class="conf-b">bonne</span> si les sources sont d'accord, <span class="conf-m">moyenne</span> si elles divergent ou au-delà de 3 jours, <span class="conf-f">faible</span> au-delà de 7 jours.</span>
        <span><b>Vigilances</b> : vigilances officielles jaune, orange et rouge de Météo-France (par département), de l'IRM belge (par province) et du KNMI, lues dans les flux <a href="https://meteoalarm.org" target="_blank" rel="noopener">MeteoAlarm</a>. <b>Tenue</b> : réglée pour un cycliste frileux, d'après le ressenti le plus froid de la sortie. <b>Ravitaillement</b> : doses de la revue de littérature du projet (30-60 g/h jusqu'à 2 h 30, jusqu'à 90 g/h au-delà).</span>
      </div>
    </div>
  </section>
  </details>

  <footer class="muted" id="foot"></footer>
</div>

<script>
const REGIONS = /*__DATA__*/null;
// Choix de la région : mémorisé sur le téléphone, changé sans recharger la page (marche aussi sans réseau).
(function(){
  if(!REGIONS){document.getElementById('maj').textContent='Données absentes.';return;}
  const CLE='velo.region',box=document.getElementById('lieux');
  let choix=null;try{choix=localStorage.getItem(CLE)}catch(e){}
  function montre(k){
    const D=REGIONS.find(r=>r.k===k)||REGIONS[0];
    box.querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',b.dataset.k===D.k));
    document.querySelectorAll('[data-base]').forEach(e=>{e.textContent=D.base});
    ['semaine','creneaux','zones','hourly','halves','trend','bilan','foot','maj'].forEach(i=>document.getElementById(i).replaceChildren());
    ['stale','modenote'].forEach(i=>{document.getElementById(i).hidden=true});
    document.querySelectorAll('[data-prev]').forEach(e=>{e.hidden=!!D.panne});
    const p=document.getElementById('panne');p.hidden=!D.panne;
    if(D.panne)p.textContent='Les prévisions pour '+D.base+' n\'ont pas pu être lues à la dernière mise à jour. Elles reviendront à la prochaine.';
    else affiche(D);
  }
  REGIONS.forEach(r=>{
    const b=document.createElement('button');b.type='button';b.dataset.k=r.k;b.textContent=r.nom;
    b.addEventListener('click',()=>{try{localStorage.setItem(CLE,r.k)}catch(e){}montre(r.k)});
    box.append(b);
  });
  montre(choix);
})();

function affiche(DATA){
  const $=id=>document.getElementById(id);
  const fmtDay=new Intl.DateTimeFormat('fr-FR',{weekday:'long',day:'numeric',month:'long'});
  const fmtShort=new Intl.DateTimeFormat('fr-FR',{weekday:'short',day:'numeric'});
  const d=s=>{const [y,m,dd]=s.split('-').map(Number);return new Date(y,m-1,dd,12)};
  const cap=s=>s.charAt(0).toUpperCase()+s.slice(1);
  const ST={parfait:'Parfait',vert:'Bon',orange:'Moyen',rouge:'Mauvais',na:'—'};
  const LI={soleil:'Soleil',nuageux:'Nuageux',voile:'Voilé',couvert:'Couvert',brouillard:'Brouill.','':''};
  const CF={bonne:['conf-b','Bonne'],moyenne:['conf-m','Moyenne'],faible:['conf-f','Faible']};
  const BO={sec:'secs',humide:'humides',gras:'gras'};
  const CA={pluie:'Pluie',vent:'Vent',brouillard:'Brouill.',couvert:'Couvert',nuages:'Nuages',incertain:'Incert.',verglas:'Verglas',chaleur:'Chaleur'};
  const el=(t,c,h)=>{const e=document.createElement(t);if(c)e.className=c;if(h!=null)e.innerHTML=h;return e};
  const esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
  const num=x=>String(x).replace('.',',');
  const de=c=>{const n=DIRN[c];return /^[eo]/.test(n)?"d'"+n:'du '+n};
  const vers=c=>{const n=DIRN[c];return /^[eo]/.test(n)?"l'"+n:'le '+n};
  const DIRN={N:'nord',NE:'nord-est',E:'est',SE:'sud-est',S:'sud',SO:'sud-ouest',O:'ouest',NO:'nord-ouest'};
  const resItems=a=>a.res.map(r=>`<b>${esc(r[0])}</b><span>${esc(r[1])}</span>`).join('');
  const why=h=>(h&&h.why)||[];
  const worst=h=>why(h).slice().sort((a,b)=>b[1]-a[1])[0];
  const whyTxt=h=>{const w=why(h);if(!h||h.st==='na')return '';if(!w.length)return h.st==='parfait'?'Sec, ensoleillé, vent faible.':'';return cap(w.map(x=>x[2]).join(' ; '))+'.';};
  const S=DATA.seuils;
  const setT=(id,v)=>{const e=$(id);if(e)e.textContent=num(v)};
  setT('s-pc',S.parfait_cl);setT('s-pcm',S.parfait_clmax);setT('s-rp',S.rafale_p);setT('s-ro',S.rafale_o);setT('s-ro2',S.rafale_o);setT('s-rr',S.rafale_r);setT('s-rr2',S.rafale_r);setT('s-cv',S.couvert);setT('s-ch',S.chaleur);setT('s-vt',S.verglas_t);setT('s-bh',S.boue_h);setT('s-bg',S.boue_g);
  const ens=DATA.mode==='ensemble';
  $('src-txt').innerHTML=ens
    ?`Mode secours : prévisions d'ensemble ECMWF, ICON et GEFS (une centaine de scénarios), plus Yr et DWD MOSMIX. « Pluie 30 % » = 30 % des scénarios prévoient au moins ${num(S.pluie_mm)} mm dans l'heure. Nuages, rafales et température : valeur médiane.`
    :`Chaque heure compare jusqu'à ${DATA.sources.length} sources : ${DATA.sources.map(s=>esc(s.nom)).join(', ')}. Yr ne donne l'heure par heure que sur 2 à 3 jours. « Pluie 2/8 » = 2 sources sur 8 prévoient au moins ${num(S.pluie_mm)} mm dans l'heure. Nuages, rafales et température : valeur médiane.`;

  const maj=new Date(DATA.maj);
  $('maj').textContent='Mise à jour le '+cap(fmtDay.format(maj))+' à '+DATA.maj.slice(11,16).replace(':','h')+' · actualisée automatiquement plusieurs fois par jour';
  const now=new Date();const ageH=(now-maj)/36e5;
  if(ageH>18){$('stale').hidden=false;$('stale').textContent='Attention : ces prévisions datent de plus de '+Math.floor(ageH)+' heures. La mise à jour automatique n\'a peut-être pas tourné.';}
  if(ens){$('modenote').hidden=false;const er=DATA.erreur_principale||'';$('modenote').textContent='Open-Meteo a refusé la requête habituelle ('+(/limit/i.test(er)?'limite quotidienne de requêtes atteinte':er||'erreur')+'). Cette mise à jour utilise les prévisions d\'ensemble : même fiabilité globale, mais pas de détail par modèle.';}
  const todayStr=now.getFullYear()+'-'+String(now.getMonth()+1).padStart(2,'0')+'-'+String(now.getDate()).padStart(2,'0');
  const arm=DATA.zones[0];
  const J=arm.jours.filter(j=>j.d>=todayStr);
  const offset=arm.jours.length-J.length;
  const planOf=ds=>{const j=arm.jours.find(x=>x.d===ds);return j&&j.plan?j.plan:[]};
  const arrow=deg=>deg==null?'—':`<span class="arrow" style="transform:rotate(${(deg+180)%360}deg)" title="vent de ${deg}°">↑</span>`;

  // ta semaine
  const sw=$('semaine');if(DATA.bilan)$('bilan').textContent=DATA.bilan;
  (DATA.semaine||[]).filter(p=>p.d>=todayStr).forEach(p=>{
    const c=el('div','pcard '+p.cat+(p.st==='parfait'&&p.cat==='go'?' parf':''));
    const lab=p.d===todayStr?"Aujourd'hui":cap(fmtDay.format(d(p.d)));
    c.append(el('div','pday',`<span>${lab}</span><span class="${CF[p.conf][0]}">Confiance ${CF[p.conf][1].toLowerCase()}</span>`));
    c.append(el('div','ptit',esc(p.titre)));
    if(p.chips&&p.chips.length)c.append(el('div','chips',p.chips.map(x=>`<span class="chip">${x[0]} ${esc(x[1])}</span>`).join('')));
    c.append(el('ul','',p.lignes.map(x=>'<li>'+esc(x)+'</li>').join('')));
    if(p.res&&p.res.length){const dd=el('details');dd.append(el('summary','','Résumé météo de la journée'));dd.append(el('div','resume',p.res.map(r=>`<b>${esc(r[0])}</b><span>${esc(r[1])}</span>`).join('')));c.append(dd);}
    sw.append(c);
  });

  // créneaux
  const slots=arm.creneaux.filter(b=>b.d>todayStr||(b.d===todayStr&&b.b>now.getHours()));
  const slotCard=b=>{
    const c=el('div','slot'+(DATA.alertes.includes(b.d)&&b.type==='longue'?' alerte':''));
    c.append(el('span','muted',cap(fmtDay.format(d(b.d)))));
    c.append(el('span','when',b.al+' – '+b.bl+' <span class="muted" style="font-size:13px;font-weight:500">('+num(b.dur)+' h de jour)</span>'));
    const t=el('div','tags');
    t.append(el('span','pill '+b.st,ST[b.st]+(b.st!=='parfait'&&b.np?' · '+b.np+' h parfaites':'')));
    t.append(el('span','tag '+(b.type==='longue'?'long':''),b.type==='longue'?'Sortie longue possible':'Sortie courte (moins de 4 h)'));
    if(b.bo)t.append(el('span','tag b-'+b.bo,'Chemins '+BO[b.bo]));
    t.append(el('span','tag',(b.tmin!=null?b.tmin+'° à '+b.tmax+'°':'')));
    t.append(el('span','tag','Rafales max '+b.gu+' km/h'));
    t.append(el('span','tag '+CF[b.conf][0],'Confiance '+CF[b.conf][1].toLowerCase()));
    planOf(b.d).forEach(p=>t.append(el('span','tag plan',(p.ext?'Sortie prévue : ':'Prévu : ')+esc(p.nom))));
    c.append(t);
    if(b.vent&&b.ws>=8)c.append(el('span','wind muted',`Vent ${de(b.vent)} (${b.ws} km/h) : pars vers ${vers(b.vent)}, rentre vent dans le dos.`));
    else c.append(el('span','wind muted','Vent faible : sens du parcours indifférent.'));
    return c;
  };
  if(!slots.length)$('creneaux').append(el('div','empty','Aucune plage de 2 heures de beau temps libre dans les 7 jours. Regarde le comparatif des zones, ou les heures orange du tableau (souvent un ciel couvert sans pluie).'));
  slots.forEach(b=>$('creneaux').append(slotCard(b)));

  // comparatif zones
  const days7=J.slice(0,7).map(j=>j.d);
  const zt=el('table','zt');const th=el('thead');const hr=el('tr');hr.append(el('th','zn',''));
  days7.forEach(ds=>{const j=arm.jours.find(x=>x.d===ds);hr.append(el('th','',cap(fmtShort.format(d(ds)))+(j?`<br><span style="font-size:10.5px;font-weight:400">☀ ${j.sr.replace(':','h')}–${j.ss.replace(':','h')}</span>`:'')))});th.append(hr);zt.append(th);
  const tb0=el('tbody');
  DATA.zones.forEach(z=>{
    const tr=el('tr');tr.append(el('th','zn',esc(z.nom)+'<br><span class="muted" style="font-weight:400">'+esc(z.info)+(z.sit?' · '+esc(z.sit):'')+'</span>'));
    days7.forEach(ds=>{
      const j=z.jours.find(x=>x.d===ds);const a=j&&j.day;
      const lgz=z.creneaux.filter(c=>c.d===ds&&c.type==='longue');
      const mx=a&&a.mb?a.mb:null;
      tr.append(el('td','',a?`<div class="zc" title="${esc(a.why)}"><span class="dot ${a.st}"></span><span>${ST[a.st]}</span>${a.vig?`<span title="Vigilance ${esc(a.vig.join(', '))}">⚠️</span>`:''}<span title="nuages ${a.cl} %">${a.cl<20?'☀️':a.cl<40?'🌤️':a.cl<65?'⛅':a.cl<85?'🌥️':'☁️'}${a.fg>=0.34?' 🌫':''}</span><span class="mono" style="font-weight:600">${mx?'max '+num(mx.dur)+' h':'0 h'}</span><span class="muted mono" style="font-size:11px">${mx?mx.al.replace(' h ','h').replace(' h','h')+'–'+mx.bl.replace(' h ','h').replace(' h','h'):(a.ms?'sec '+num(a.ms.dur)+' h':'')}</span></div>`:'—'));
    });
    tb0.append(tr);
  });
  zt.append(tb0);$('zones').append(zt);

  // heure par heure
  const hw=$('hourly');
  J.slice(0,Math.max(0,3-offset)).forEach(j=>{
    const box=el('div','day');const hd=el('div','day-head');
    hd.append(el('h3','',cap(fmtDay.format(d(j.d)))));
    const sum=j.day?`<span class="pill ${j.day.st}">${ST[j.day.st]}</span> `:'';
    hd.append(el('span','muted',sum+'Lever '+j.sr.replace(':','h')+' · coucher '+j.ss.replace(':','h')));
    box.append(hd);
    if(j.day&&j.day.why)box.append(el('div','why','<b>Pourquoi '+ST[j.day.st].toLowerCase()+' :</b> '+esc(j.day.why)));
    const pl=[];if(j.plan)j.plan.forEach(p=>pl.push((p.ext?'🚴 Sortie prévue dans intervals : ':'Prévu dans intervals : ')+esc(p.nom)));
    if(j.occj)pl.push('📷 Journée prise : '+esc(j.occj));
    if(pl.length)box.append(el('div','planline',pl.join('<br>')));
    const sc=el('div','scroll');const tb=el('table','hr');
    const rows=[['Heure',h=>h.h+'h'],
      ['Verdict',h=>`<span class="cell ${h.st}${h.occ?' occ':''}" title="${ST[h.st]}. ${esc(whyTxt(h))}${h.occ?' Agenda : '+esc(h.occ):''}"></span>`],
      ['Cause',h=>{const w=worst(h);return w?`<span class="cause g${w[1]}">${CA[w[0]]}</span>`:(h.st==='parfait'?'<span class="cause g0">—</span>':'')}],
      ['Ciel',h=>`<span class="li ${h.ci||''}">${LI[h.ci||'']}</span>`],
      ['Pluie',h=>h.n?(ens?Math.round(h.rf*100)+'%':Math.round(h.rf*h.n)+'/'+h.n):'—'],
      ['Rafales',h=>h.gu!=null?h.gu:'—'],
      ['Vent',h=>h.wd!=null?arrow(h.wd)+' '+h.wdc:'—'],
      ['Temp.',h=>h.t!=null?Math.round(h.t)+'°':'—'],
      ['Ressenti',h=>h.at!=null?Math.round(h.at)+'°':'—'],
      ['Chemins',h=>h.bo?`<span class="b-${h.bo}" style="font-size:11px;font-weight:600">${cap(BO[h.bo])}</span>`:'—'],
      ['Confiance',h=>h.conf?`<span class="${CF[h.conf][0]}">${CF[h.conf][1].slice(0,3)}.</span>`:'—']];
    const thead=el('thead'),tbody=el('tbody');
    rows.forEach((r,ri)=>{
      const tr=el('tr');tr.append(el('th','lab',r[0]+(r[0]==='Rafales'?' <span class="mono">km/h</span>':'')));
      j.hours.forEach((h,hi)=>{const past=j.d===todayStr&&h.h<now.getHours();const td=el('td','col mono'+(past?' past':''),r[1](h));td.dataset.i=hi;tr.append(td);});
      (ri===0?thead:tbody).append(tr);
    });
    tb.append(thead,tbody);sc.append(tb);box.append(sc);
    const det=el('div','detail');det.hidden=true;
    const hint=el('div','hint muted','Touchez une heure pour voir pourquoi elle est classée ainsi'+(ens?'.':' et ce que prévoit chaque modèle.'));
    box.append(hint,det);
    if(j.day&&j.day.res){const t=el('h3','','Résumé de la journée');t.style.cssText='padding-inline:14px;font-size:14px';box.append(t,el('div','resume',resItems(j.day)));}
    tb.addEventListener('click',e=>{
      const td=e.target.closest('td.col');if(!td)return;
      const i=+td.dataset.i;const h=j.hours[i];
      tb.querySelectorAll('td.sel').forEach(x=>x.classList.remove('sel'));
      tb.querySelectorAll(`td[data-i="${i}"]`).forEach(x=>x.classList.add('sel'));
      if(!h||h.st==='na'){det.hidden=false;det.innerHTML='<span class="muted">Pas de données pour cette heure.</span>';return;}
      let html=`<p class="why" style="margin:4px 0 6px"><b>${h.h} h – ${h.h+1} h : ${ST[h.st]}.</b> ${esc(whyTxt(h))}</p><p style="margin:0 0 8px" class="muted">Vent moyen ${h.ws??'—'} km/h ${h.wdc?de(h.wdc):''} · nuages de ${h.cmin} à ${h.cmax} % selon les sources · pluie des 48 h avant : ${num(h.bm)} mm${h.occ?' · agenda : '+esc(h.occ):''}</p>`;
      if(h.m){
        html+=`<div class="scroll"><table><thead><tr><th>Modèle</th><th>Nuages</th><th>Pluie mm</th><th>Rafales</th><th>Temp.</th><th>Vent de</th></tr></thead><tbody>`;
        DATA.sources.forEach(m=>{const v=h.m[m.k];if(!v)return;html+=`<tr><td>${esc(m.nom)} <span class="muted">${esc(m.info)}</span></td><td class="mono">${v[0]} %</td><td class="mono">${num(v[1])}</td><td class="mono">${v[2]??'—'}</td><td class="mono">${v[3]!=null?Math.round(v[3])+'°':'—'}</td><td>${v[4]}</td></tr>`;});
        const abs=DATA.sources.filter(m=>!h.m[m.k]).map(m=>m.nom);
        html+='</tbody></table></div>'+(abs.length?`<p class="muted" style="margin:6px 0 0">Ne prévoient pas si loin : ${abs.map(esc).join(', ')}.</p>`:'');
      }
      det.innerHTML=html;det.hidden=false;hint.hidden=true;
    });
    hw.append(box);
  });
  if(!hw.children.length)hw.append(el('div','empty','Prévisions horaires indisponibles : la page n\'a pas été actualisée récemment.'));

  // demi-journées
  const halfTxt=a=>{
    if(!a)return '<span class="muted">Pas de données</span>';
    const bits=[];
    if(a.best)bits.push('Meilleur : '+a.best[0]+' h – '+a.best[1]+' h');
    if(a.np)bits.push(a.np+' h parfaites');
    if(a.ice)bits.push('Verglas possible');
    if(a.bo)bits.push('Chemins '+BO[a.bo]);
    bits.push('Nuages '+a.cl+' %');bits.push('Rafales max '+a.gu+' km/h');
    if(a.tmin!=null)bits.push(a.tmin+'° à '+a.tmax+'°');
    return `<span class="pill ${a.st}">${ST[a.st]}</span>`+(a.why?`<div class="why">${esc(a.why)}</div>`:'')+`<div class="muted">${bits.join(' · ')}</div>`;
  };
  J.slice(Math.max(0,3-offset),Math.max(0,7-offset)).forEach(j=>{
    const c=el('div','hcard');const hd=el('div','day-head');hd.style.paddingInline='0';
    hd.append(el('h3','',cap(fmtDay.format(d(j.d)))));
    const cf=j.day?CF[j.day.conf]:null;if(cf)hd.append(el('span',cf[0],'Confiance '+cf[1].toLowerCase()));
    c.append(hd);
    if(j.plan)j.plan.forEach(p=>c.append(el('span','tag plan',(p.ext?'Sortie prévue : ':'Prévu : ')+esc(p.nom))));
    if(j.occj)c.append(el('span','tag','Journée prise : '+esc(j.occj)));
    [['Matin',j.am],['Après-midi',j.pm]].forEach(([n,a])=>{const r=el('div','half');r.append(el('span','nm',n));r.append(el('div','',halfTxt(a)));c.append(r);});
    if(j.day&&j.day.res){c.append(el('span','',"<b style='font-size:14px'>Résumé de la journée</b>"));c.append(el('div','resume',resItems(j.day)));}
    c.append(el('span','muted',`<span style="font-size:12.5px">Lever ${j.sr.replace(':','h')} · coucher ${j.ss.replace(':','h')}</span>`));
    $('halves').append(c);
  });

  // tendance
  J.slice(Math.max(0,7-offset)).forEach(j=>{
    const r=el('div','trow');const a=j.day;
    r.append(el('span','',cap(fmtShort.format(d(j.d)))));
    r.append(el('span','',a?`<span class="pill ${a.st}">${ST[a.st]}</span>`:'—'));
    r.append(el('span','txt muted',a?`${a.nv} h de beau temps sur ${a.n}${a.np?' dont '+a.np+' parfaites':''} · nuages ${a.cl} % · rafales max ${a.gu} km/h · ${a.tmin}° à ${a.tmax}°`+(a.why?'<br><span class="why">'+esc(a.why)+'</span>':'')+(a.res?'<div class="resume" style="margin-top:6px">'+resItems(a)+'</div>':''):'Pas de données'));
    $('trend').append(r);
  });

  const ag=DATA.agenda_lu?'Agenda Travail et calendrier intervals.icu lus à la mise à jour.':'';
  const exErr=(DATA.erreurs_extras||[]).length?' Sources indisponibles à cette mise à jour : '+DATA.erreurs_extras.map(esc).join(' ; ')+'.':'';
  $('foot').innerHTML='Données : <a href="https://open-meteo.com/" target="_blank" rel="noopener">Open-Meteo</a>, <a href="https://www.yr.no/" target="_blank" rel="noopener">Yr / MET Norway</a> (licence CC BY 4.0), <a href="https://brightsky.dev/" target="_blank" rel="noopener">Bright Sky</a> (données DWD) — '+DATA.sources.map(m=>esc(m.nom)+' ('+esc(m.info)+')').join(', ')+'.'+exErr+' Certains modèles ne prévoient que 2 à 7 jours : au-delà, le croisement repose sur moins de sources. '+ag;
}
</script>
'''

if __name__ == "__main__":
    a = sys.argv[1:]
    main(a[0] if a else "meteo_velo.html", a[1] if len(a) > 1 else None, a[2] if len(a) > 2 else None)
