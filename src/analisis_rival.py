import numpy as np
import pandas as pd
import plotly.graph_objects as go

FORMACIONES_OPTA = {
    2:"4-4-2", 3:"4-1-2-1-2", 4:"4-3-3", 5:"4-5-1", 6:"4-4-1-1",
    7:"4-1-4-1", 8:"4-2-3-1", 9:"4-3-2-1", 10:"5-3-2",
    11:"5-4-1", 12:"3-5-2", 13:"3-4-3", 14:"3-1-3-1-2",
    15:"4-2-2-2", 16:"3-5-1-1", 17:"3-4-2-1", 18:"3-4-1-2",
    19:"3-1-4-2", 20:"Otra", 21:"4-1-3-2", 22:"Otra",
    23:"4-3-1-2", 24:"4-2-3-1", 25:"4-2-3-1",
}

POSITION_LINES = {
    "GK": 1,
    "RB": 2, "LB": 2, "CB": 2, "RWB": 2, "LWB": 2,
    "CDM": 3, "MC": 3, "CM": 3, "RM": 3, "LM": 3, "CAM": 3,
    "LW": 4, "RW": 4, "CF": 4, "SS": 4,
}

def _format_compact_formation(value):
    if value is None or pd.isna(value):
        return "—"
    text = str(value).strip()
    if not text or text in {"N/A", "nan", "None"}:
        return "—"
    if text.endswith(".0"):
        text = text[:-2]
    if "-" in text:
        return text
    return "-".join(text) if text.isdigit() else text

def _short_player_name(name, fallback=""):
    if name is None or pd.isna(name) or str(name).strip() in {"", "N/A", "nan"}:
        return fallback
    return str(name).strip().split()[-1]

def _formation_name_from_df(df_eq):
    if "formation" in df_eq.columns:
        compact = df_eq["formation"].replace(["", "N/A", "nan"], pd.NA).dropna()
        if len(compact) > 0:
            return _format_compact_formation(compact.mode().iloc[0])
    if "Team Formation" in df_eq.columns:
        codes = pd.to_numeric(df_eq["Team Formation"], errors="coerce").dropna()
        if len(codes) > 0:
            code = int(codes.mode().iloc[0])
            return FORMACIONES_OPTA.get(code, f"Código {code}")
    return "—"

def _formacion_ordenada_desde_df(df_partido, equipo_id):
    required = {"contestant_id", "player_id", "player_name", "Team Player Formation", "position"}
    if df_partido is None or not required.issubset(df_partido.columns):
        return None
    df_eq = df_partido[df_partido["contestant_id"] == equipo_id].copy()
    if len(df_eq) == 0:
        return None
    df_eq["Team Player Formation"] = pd.to_numeric(df_eq["Team Player Formation"], errors="coerce")
    df_eq = df_eq[
        df_eq["Team Player Formation"].between(1, 11, inclusive="both") &
        df_eq["position"].notna() &
        (~df_eq["position"].astype(str).isin(["N/A", "nan", ""]))
    ].copy()
    if len(df_eq) == 0:
        return None
    if "player_id" in df_eq.columns:
        df_eq = df_eq.sort_values("Team Player Formation").drop_duplicates("player_id")
    df_eq = df_eq.drop_duplicates("Team Player Formation").sort_values("Team Player Formation")
    por_linea = {1: [], 2: [], 3: [], 4: []}
    for _, row in df_eq.iterrows():
        line = POSITION_LINES.get(str(row["position"]).strip().upper())
        if not line:
            continue
        fallback = f"#{int(row['Team Player Formation'])}"
        por_linea[line].append(_short_player_name(row["player_name"], fallback))
    return por_linea if any(por_linea.values()) else None
import pickle
import json
import os
import time
from pathlib import Path

# ============================================================
# CONSTANTES
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DATA_BASE = Path(os.getenv("TACTICAL_HUB_RAW_DIR", PROJECT_ROOT / "data" / "raw"))
TIROS = [13, 14, 15, 16]
ARCO_X, ARCO_Y = 105.0, 34.0


def _raw_match_dirs():
    return [
        RAW_DATA_BASE / "UEFA_UEFA_Europa_League" / "2025-2026" / "partidos",
        RAW_DATA_BASE / "Italy_Serie_A" / "2025-2026" / "partidos",
        RAW_DATA_BASE / "UEFA_UEFA_Champions_League" / "2025-2026" / "partidos",
        RAW_DATA_BASE / "Italy_Coppa_Italia" / "2025-2026" / "partidos",
    ]
PALO_IZQ_Y, PALO_DER_Y = 30.34, 37.66
FEATURES_XG = [
    "distancia", "angulo", "es_cabeza", "dentro_area",
    "gran_ocasion", "desde_corner", "juego_abierto"
]
KPIS_COMPARABLES = [
    "xg_p90", "xg_concedido_p90", "ppda", "posesion_pct",
    "altura_rec", "entradas_ultimo_tercio_p90", "xg_trans_p90",
    "pct_pases_largos", "pct_precision_pase", "goles_partido",
    "pct_acelera", "pct_gegenpressing", "vel_castigo_rival",
    "n_trans_def_p90", "xg_conc_post_perd_p90", "xg_conc_por_tiro",
    "pct_tiros_area", "centros_p90", "zona14_p90", "ratio_banda_centro",
]

KPIS_RADAR = [
    ("Producción ofensiva\n(xG /90)",          "xg_p90",                    False),
    ("Solidez defensiva\n(xG conc. /90)",       "xg_concedido_p90",          True),
    ("Protección área\n(xG conc. /tiro)",        "xg_conc_por_tiro",          True),
    ("Pressing\n(PPDA)",                         "ppda",                      True),
    ("Posesión\n(%)",                            "posesion_pct",              False),
    ("Progresión\n(entradas UT)",                "entradas_ultimo_tercio_p90",False),
    ("Transición ofensiva\n(xG transición)",     "xg_trans_p90",              False),
    ("Transición defensiva\n(xG post-pérdida)", "xg_conc_post_perd_p90",     True),
    ("Juego directo\n(% pases largos)",          "pct_pases_largos",          False),
    ("Profundidad ofensiva\n(% tiros área)",     "pct_tiros_area",            False),
]

KPIS_INVERSOS = [
    "xg_concedido_p90", "ppda", "xg_conc_por_tiro",
    "xg_conc_post_perd_p90", "vel_castigo_rival",
]


COLORES = {
    "bologna":   "#2F6F9F",
    "rival":     "#D94B4B",
    "liga":      "#9AA6B2",
    "verde":     "#2EB872",
    "rojo":      "#D94B4B",
    "gris":      "#9AA6B2",
    "fondo":     "#101418",
    "texto":     "#F8FAFC",
}
LABELS_KPIS = {
    "xg_p90":             "xG generado /90'",
    "xg_concedido_p90":   "xG concedido /90'",
    "ppda":               "PPDA (menor = más pressing)",
    "altura_rec":         "Altura media recuperaciones (m)",
    "ratio_banda_centro": "Ratio banda/centro",
    "zona14_p90":         "Pases Zona 14 /90'",
    "centros_p90":        "Centros /90'",
    "pct_centros_area":   "% centros al área",
    "recs_altas_p90":     "Recuperaciones altas /90'",
    "pct_tiros_area":     "% tiros dentro del área",
}

# ============================================================
# HELPERS
# ============================================================

def calcular_distancia(x_m, y_m):
    return np.sqrt((ARCO_X - x_m)**2 + (ARCO_Y - y_m)**2)

def calcular_angulo(x_m, y_m):
    ang_izq = np.arctan2(PALO_IZQ_Y - y_m, ARCO_X - x_m)
    ang_der = np.arctan2(PALO_DER_Y - y_m, ARCO_X - x_m)
    angulo = abs(ang_der - ang_izq)
    if angulo > np.pi:
        angulo = 2 * np.pi - angulo
    return angulo

def per90(valor, minutos):
    return valor * 90 / minutos if minutos > 0 else 0.0

def get_minutos(df):
    max_min = df["time_min"].max()
    return 90.0 if pd.isna(max_min) or max_min < 45 else float(max_min)

def calcular_xg_df(df_tiros, modelo_xg, scaler_xg):
    if len(df_tiros) == 0:
        return pd.Series(dtype=float)
    df = df_tiros.copy()
    df["distancia"]    = df.apply(lambda r: calcular_distancia(r["x_m"], r["y_m"]), axis=1)
    df["angulo"]       = df.apply(lambda r: calcular_angulo(r["x_m"], r["y_m"]), axis=1)
    df["es_cabeza"]    = (df["Head"].astype(str).str.lower()=="si").astype(int) if "Head" in df.columns else 0
    df["dentro_area"]  = ((df["x_m"]>88.5) & (df["y_m"].between(13.6,54.4))).astype(int)
    df["gran_ocasion"] = (df["Big Chance"].astype(str).str.lower()=="si").astype(int) if "Big Chance" in df.columns else 0
    df["desde_corner"] = (df["From corner"].astype(str).str.lower()=="si").astype(int) if "From corner" in df.columns else 0
    df["juego_abierto"]= (df["Regular play"].astype(str).str.lower()=="si").astype(int) if "Regular play" in df.columns else 0
    df = df[df["distancia"] < 60].copy()
    if len(df) == 0:
        return pd.Series(dtype=float)
    X = df[FEATURES_XG].fillna(0).values
    if hasattr(modelo_xg, "named_steps"):
        preds = modelo_xg.predict_proba(X)[:, 1]
    else:
        X_scaled = scaler_xg.transform(X)
        preds = modelo_xg.predict_proba(X_scaled)[:, 1]
    return pd.Series(preds, index=df.index)

# ============================================================
# CAMPO
# ============================================================

def semicirculo(cx, cy, r, ang_inicio, ang_fin, n_puntos=50):
    angulos = np.linspace(np.radians(ang_inicio), np.radians(ang_fin), n_puntos)
    x = cx + r * np.cos(angulos)
    y = cy + r * np.sin(angulos)
    return x.tolist(), y.tolist()

def dibujar_campo_completo(fig, color_lineas="rgba(255,255,255,0.3)"):
    """Campo completo SIN Zona 14 — agregarla solo donde corresponde."""
    def rect(x0, y0, x1, y1):
        fig.add_shape(type="rect", x0=x0, y0=y0, x1=x1, y1=y1,
                     line=dict(color=color_lineas, width=1.5))
    def linea(x0, y0, x1, y1):
        fig.add_shape(type="line", x0=x0, y0=y0, x1=x1, y1=y1,
                     line=dict(color=color_lineas, width=1.5))
    rect(0, 0, 105, 68)
    linea(52.5, 0, 52.5, 68)
    fig.add_trace(go.Scatter(x=[52.5], y=[34], mode="markers",
                            marker=dict(color=color_lineas, size=4),
                            showlegend=False, hoverinfo="skip"))
    x_arc, y_arc = semicirculo(52.5, 34, 9.15, 0, 360)
    fig.add_trace(go.Scatter(x=x_arc, y=y_arc, mode="lines",
                            line=dict(color=color_lineas, width=1.5),
                            showlegend=False, hoverinfo="skip"))
    rect(0, 13.84, 16.5, 54.16)
    rect(0, 24.84, 5.5, 43.16)
    rect(-2, 30.34, 0, 37.66)
    x_arc, y_arc = semicirculo(11, 34, 9.15, -53, 53)
    fig.add_trace(go.Scatter(x=x_arc, y=y_arc, mode="lines",
                            line=dict(color=color_lineas, width=1.5),
                            showlegend=False, hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=[11], y=[34], mode="markers",
                            marker=dict(color=color_lineas, size=4),
                            showlegend=False, hoverinfo="skip"))
    rect(88.5, 13.84, 105, 54.16)
    rect(99.5, 24.84, 105, 43.16)
    rect(105, 30.34, 107, 37.66)
    x_arc, y_arc = semicirculo(94, 34, 9.15, 127, 233)
    fig.add_trace(go.Scatter(x=x_arc, y=y_arc, mode="lines",
                            line=dict(color=color_lineas, width=1.5),
                            showlegend=False, hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=[94], y=[34], mode="markers",
                            marker=dict(color=color_lineas, size=4),
                            showlegend=False, hoverinfo="skip"))
    # Zona 14 eliminada — se agrega solo en heatmap y centros

def agregar_zona14(fig):
    """Agrega Zona 14 al campo — llamar solo en heatmap y centros."""
    fig.add_shape(type="rect", x0=75, y0=20, x1=88.5, y1=48,
                 line=dict(color="rgba(255,200,0,0.35)", width=1.5, dash="dot"))
    fig.add_annotation(x=81.5, y=49, text="Zona 14", showarrow=False,
                      font=dict(size=9, color="rgba(255,200,0,0.5)"))

def get_layout_campo(titulo, height=400):
    return dict(
        title=dict(text=titulo, font=dict(size=14, color=COLORES["texto"])),
        plot_bgcolor=COLORES["fondo"],
        paper_bgcolor=COLORES["fondo"],
        font=dict(color=COLORES["texto"]),
        height=height,
        autosize=True,
        xaxis=dict(range=[-4, 109], showgrid=False,
                  zeroline=False, showticklabels=False,
                  constrain="domain"),
        yaxis=dict(range=[70, -2], showgrid=False,
                  zeroline=False, showticklabels=False,
                  scaleanchor="x", scaleratio=1),
        margin=dict(l=10, r=10, t=50, b=10),
    )

# ============================================================
# CACHE
# ============================================================

def get_cache_path(cache_dir, equipo_id, competicion):
    return Path(cache_dir) / f"kpis_{equipo_id}_{competicion}.json"

def cargar_cache(cache_dir, equipo_id, competicion):
    path = get_cache_path(cache_dir, equipo_id, competicion)
    if path.exists():
        with open(path, "r") as f:
            return json.load(f)
    return None

def guardar_cache(cache_dir, equipo_id, kpis, competicion):
    path = get_cache_path(cache_dir, equipo_id, competicion)
    kpis_s = {k: float(v) if isinstance(v, (np.floating, np.integer)) else v
              for k, v in kpis.items()}
    kpis_s["_timestamp"] = pd.Timestamp.now().isoformat()
    kpis_s["_competicion"] = competicion
    with open(path, "w") as f:
        json.dump(kpis_s, f, indent=2)

# ============================================================
# KPIs
# ============================================================

def get_nombre_corto(equipo_id, df_liga_kpis):
    row = df_liga_kpis[df_liga_kpis["equipo_id"] == equipo_id]
    if len(row) > 0:
        return row["nombre_corto"].iloc[0]
    return equipo_id[:8]

def get_kpis_rival(df_fuente, equipo_id, modelo_xg, scaler_xg, competicion=None):
    df_eq_base = df_fuente[df_fuente["contestant_id"] == equipo_id].copy()
    # Filtrar por competición si se especifica
    if competicion and competicion != "todas" and "competition_name" in df_eq_base.columns:
        COMP_MAP = {
            "serie_a":  "Serie A",
            "uel":      "UEFA Europa League",
            "ucl":      "UEFA Champions League",
            "copa":     "Coppa Italia",
        }
        comp_nombre = COMP_MAP.get(competicion)
        if comp_nombre:
            df_eq_base = df_eq_base[df_eq_base["competition_name"] == comp_nombre].copy()
    partidos = df_eq_base["match_id"].unique()
    if len(partidos) == 0:
        return None
    resultados = []
    for match_id in partidos:
        df_partido = df_fuente[df_fuente["match_id"] == match_id].copy()
        df_eq = df_partido[df_partido["contestant_id"] == equipo_id].copy()
        rival_ids = [r for r in df_partido["contestant_id"].unique() if r != equipo_id]
        df_rival = df_partido[df_partido["contestant_id"].isin(rival_ids)].copy() if rival_ids else pd.DataFrame()
        minutos = get_minutos(df_eq)
        if minutos < 45:
            continue
        tiros = df_eq[df_eq["type_id"].isin(TIROS) & df_eq["x_m"].notna() & (df_eq["x_m"]>35)].copy()
        if len(tiros) > 0:
            tiros["xg"] = calcular_xg_df(tiros, modelo_xg, scaler_xg)
            xg_total = tiros["xg"].sum()
            tiros_area = tiros[(tiros["x_m"]>88.5) & (tiros["y_m"].between(13.6,54.4))]
            pct_tiros_area = len(tiros_area)/len(tiros)*100 if len(tiros)>0 else 0
        else:
            xg_total = 0
            pct_tiros_area = 0
        if "Cross" in df_eq.columns:
            centros = df_eq[(df_eq["type_id"]==1) & (df_eq["Cross"].astype(str).str.lower()=="si")]
            centros_area = centros[(centros["outcome"]==1) &
                                   (centros["x_dest_m"]>88.5) &
                                   (centros["y_dest_m"].between(13.6,54.4))] if len(centros)>0 else pd.DataFrame()
            pct_centros_area = len(centros_area)/len(centros)*100 if len(centros)>0 else 0
            centros_p90 = per90(len(centros), minutos)
        else:
            pct_centros_area = 0
            centros_p90 = 0
        zona14 = df_eq[(df_eq["type_id"]==1) & (df_eq["x_m"]>75) &
                       (df_eq["x_m"]<=88.5) & (df_eq["y_m"].between(20,48)) & (df_eq["outcome"]==1)]
        zona14_p90 = per90(len(zona14), minutos)
        ev_of = df_eq[(df_eq["x_m"]>35) & (df_eq["type_id"].isin([1,43,3]))]
        if len(ev_of) > 0:
            banda = ev_of[(ev_of["y_m"]<20.4) | (ev_of["y_m"]>47.6)]
            centro_ev = ev_of[(ev_of["y_m"]>=20.4) & (ev_of["y_m"]<=47.6)]
            ratio_bc = len(banda)/len(centro_ev) if len(centro_ev)>0 else 0
        else:
            ratio_bc = 0
        recs = df_eq[df_eq["type_id"]==49]
        altura_rec = recs["x_m"].mean() if len(recs)>0 else None
        recs_altas = recs[recs["x_m"]>60]
        recs_altas_p90 = per90(len(recs_altas), minutos)
        if len(df_rival) > 0:
            acc_def = df_eq[(df_eq["type_id"].isin([7,8,4])) & (df_eq["x_m"]>52.5)]
            pases_rival_cp = df_rival[(df_rival["type_id"]==1) &
                                      (df_rival["outcome"]==1) &
                                      (df_rival["x_m"]<52.5)]
            ppda = len(pases_rival_cp)/len(acc_def) if len(acc_def)>0 else None
            tiros_rival = df_rival[df_rival["type_id"].isin(TIROS) &
                                   df_rival["x_m"].notna() &
                                   (df_rival["x_m"]>35)].copy()
            if len(tiros_rival) > 0:
                tiros_rival["xg"] = calcular_xg_df(tiros_rival, modelo_xg, scaler_xg)
                xg_concedido = tiros_rival["xg"].sum()
            else:
                xg_concedido = 0
        else:
            ppda = None
            xg_concedido = None
        resultados.append({
            "match_id": match_id, "minutos": minutos,
            "xg_p90": per90(xg_total, minutos),
            "pct_tiros_area": pct_tiros_area,
            "pct_centros_area": pct_centros_area,
            "centros_p90": centros_p90,
            "zona14_p90": zona14_p90,
            "ratio_banda_centro": ratio_bc,
            "ppda": ppda,
            "altura_rec": altura_rec,
            "recs_altas_p90": recs_altas_p90,
            "xg_concedido_p90": per90(xg_concedido, minutos) if xg_concedido is not None else None,
        })
    if not resultados:
        return None
    df_res = pd.DataFrame(resultados)
    return {
        "equipo_id": equipo_id,
        "n_partidos": len(df_res),
        "xg_p90": df_res["xg_p90"].mean(),
        "pct_tiros_area": df_res["pct_tiros_area"].mean(),
        "pct_centros_area": df_res["pct_centros_area"].mean(),
        "centros_p90": df_res["centros_p90"].mean(),
        "zona14_p90": df_res["zona14_p90"].mean(),
        "ratio_banda_centro": df_res["ratio_banda_centro"].mean(),
        "ppda": df_res["ppda"].dropna().mean() if df_res["ppda"].notna().any() else None,
        "altura_rec": df_res["altura_rec"].dropna().mean(),
        "recs_altas_p90": df_res["recs_altas_p90"].mean(),
        "xg_concedido_p90": df_res["xg_concedido_p90"].dropna().mean() if df_res["xg_concedido_p90"].notna().any() else None,
    }

def get_kpis_equipo(cache_dir, equipo_id, df_fuente, modelo_xg, scaler_xg,
                    competicion="serie_a_2526", forzar_recalculo=False):
    if not forzar_recalculo:
        cached = cargar_cache(cache_dir, equipo_id, competicion)
        if cached:
            return cached
    kpis = get_kpis_rival(df_fuente, equipo_id, modelo_xg, scaler_xg, competicion=competicion)
    if kpis is None:
        return None
    guardar_cache(cache_dir, equipo_id, kpis, competicion)
    return kpis

def get_percentil_equipo(equipo_id, kpi, df_liga_kpis):
    vals = df_liga_kpis[kpi].dropna()
    if len(vals) == 0:
        return None
    val_equipo = df_liga_kpis[df_liga_kpis["equipo_id"]==equipo_id][kpi]
    if len(val_equipo) == 0 or val_equipo.isna().all():
        return None
    val = val_equipo.iloc[0]
    if pd.isna(val):
        return None
    KPIS_INVERSOS = ["xg_concedido_p90", "ppda"]
    pct = (vals < val).sum() / len(vals) * 100
    if kpi in KPIS_INVERSOS:
        pct = 100 - pct
    return round(pct, 1)

def get_etiquetas_estilo(equipo_id, df_liga_kpis):
    etiquetas = []
    config = [
        ("ppda",               70, 30, "Pressing alto",      "Bloque bajo",        "Pressing medio"),
        ("altura_rec",         70, 30, "Bloque alto",        "Bloque bajo",        "Bloque medio"),
        ("xg_p90",             70, 30, "Muy peligroso",      "Poco peligroso",     "Peligrosidad normal"),
        ("xg_concedido_p90",   70, 30, "Muy sólido",         "Defensiva débil",    "Defensa normal"),
        ("ratio_banda_centro", 70, 30, "Ataca por bandas",   "Ataca por el centro","Mixto"),
        ("zona14_p90",         70, 30, "Domina Zona 14",     "Poca Zona 14",       None),
        ("centros_p90",        70, 30, "Centra mucho",       "Centra poco",        None),
        ("pct_centros_area",   70, 30, "Centros precisos",   "Centros imprecisos", None),
        ("recs_altas_p90",     70, 30, "Recupera alto",      "Recupera bajo",      None),
        ("pct_tiros_area",     70, 30, "Tira desde área",    "Tira desde lejos",   None),
    ]
    for kpi, umb_alto, umb_bajo, et_alta, et_baja, et_neutra in config:
        pct = get_percentil_equipo(equipo_id, kpi, df_liga_kpis)
        if pct is None:
            continue
        if pct >= umb_alto:
            etiquetas.append({"texto": et_alta, "color": "verde",
                             "percentil": pct, "tipo": "fortaleza"})
        elif pct <= umb_bajo:
            etiquetas.append({"texto": et_baja, "color": "rojo",
                             "percentil": pct, "tipo": "debilidad"})
        elif et_neutra:
            etiquetas.append({"texto": et_neutra, "color": "gris",
                             "percentil": pct, "tipo": "normal"})
    return etiquetas

def get_perfil_completo(equipo_id, df_liga_kpis, cache_dir,
                        df_fuente, modelo_xg, scaler_xg, competicion="serie_a_2526"):
    kpis = get_kpis_equipo(cache_dir, equipo_id, df_fuente,
                           modelo_xg, scaler_xg, competicion)
    if kpis is None:
        return None
    percentiles = {kpi: get_percentil_equipo(equipo_id, kpi, df_liga_kpis)
                   for kpi in KPIS_COMPARABLES}
    etiquetas = get_etiquetas_estilo(equipo_id, df_liga_kpis)
    viz_condicionales = {
        "centros":          (percentiles.get("centros_p90", 50) or 50) >= 70 or
                           (percentiles.get("centros_p90", 50) or 50) <= 30,
        "zona14":           (percentiles.get("zona14_p90", 50) or 50) >= 70,
        "tiros_concedidos": (percentiles.get("xg_concedido_p90", 50) or 50) <= 30,
        "recuperaciones":   (percentiles.get("altura_rec", 50) or 50) >= 70 or
                           (percentiles.get("ppda", 50) or 50) >= 70,
        "passing_network":  True,
    }
    return {
        "equipo_id":         equipo_id,
        "kpis":              kpis,
        "percentiles":       percentiles,
        "etiquetas":         etiquetas,
        "viz_condicionales": viz_condicionales,
    }

# ============================================================
# VISUALIZACIONES
# ============================================================

ETIQUETAS_CUADRANTES = {
    ("xg_p90", "xg_concedido_p90"): {
        "abajo_izq": "Sólidos\npoco peligrosos",
        "abajo_der": "Dominadores",
        "arriba_izq": "Vulnerables\npoco peligrosos",
        "arriba_der": "Peligrosos\nvulnerables",
    },
    ("ppda", "altura_rec"): {
        "abajo_izq": "Pressing alto\nbloque bajo",
        "abajo_der": "Bloque bajo\npoco pressing",
        "arriba_izq": "Pressing alto\nbloque alto",
        "arriba_der": "Replegados\nrecuperan alto",
    },
}

def plot_cuadrante_liga(equipo_id, df_liga_kpis, bologna_id,
                        kpi_x="xg_p90", kpi_y="xg_concedido_p90",
                        titulo="Posición en la liga"):
    df = df_liga_kpis.dropna(subset=[kpi_x, kpi_y]).copy()
    media_x = df[kpi_x].median()
    media_y = df[kpi_y].median()
    fig = go.Figure()
    fig.add_hline(y=media_y, line_dash="dash",
                  line_color="rgba(255,255,255,0.2)", line_width=1)
    fig.add_vline(x=media_x, line_dash="dash",
                  line_color="rgba(255,255,255,0.2)", line_width=1)
    otros = df[~df["equipo_id"].isin([equipo_id, bologna_id])]
    fig.add_trace(go.Scatter(
        x=otros[kpi_x], y=otros[kpi_y], mode="markers+text",
        marker=dict(color=COLORES["liga"], size=10, opacity=0.6),
        text=otros["nombre_corto"], textposition="top center",
        textfont=dict(size=9, color=COLORES["liga"]),
        name="Otros", hovertemplate="%{text}<br>%{x:.2f} / %{y:.2f}<extra></extra>"
    ))
    if equipo_id != bologna_id:
        bol = df[df["equipo_id"] == bologna_id]
        if len(bol) > 0:
            fig.add_trace(go.Scatter(
                x=bol[kpi_x], y=bol[kpi_y], mode="markers+text",
                marker=dict(color=COLORES["bologna"], size=14,
                           symbol="star", line=dict(color="white", width=1)),
                text=["Bologna"], textposition="top center",
                textfont=dict(size=11, color="#6BAED6", family="Arial Black"),
                name="Bologna",
                hovertemplate="Bologna<br>%{x:.2f} / %{y:.2f}<extra></extra>"
            ))
    rival = df[df["equipo_id"] == equipo_id]
    if len(rival) > 0:
        nc = rival["nombre_corto"].iloc[0]
        fig.add_trace(go.Scatter(
            x=rival[kpi_x], y=rival[kpi_y], mode="markers+text",
            marker=dict(color=COLORES["rival"], size=14,
                       symbol="diamond", line=dict(color="white", width=1)),
            text=[nc], textposition="top center",
            textfont=dict(size=11, color=COLORES["rival"], family="Arial Black"),
            name=nc,
            hovertemplate=f"{nc}<br>%{{x:.2f}} / %{{y:.2f}}<extra></extra>"
        ))
    x_min = df[kpi_x].min() * 0.95
    x_max = df[kpi_x].max() * 1.05
    y_min = df[kpi_y].min() * 0.95
    y_max = df[kpi_y].max() * 1.05
    ets = ETIQUETAS_CUADRANTES.get((kpi_x, kpi_y), {
        "abajo_izq": "Bajo/Bajo", "abajo_der": "Alto/Bajo",
        "arriba_izq": "Bajo/Alto", "arriba_der": "Alto/Alto"
    })
    for x, y, txt, anchor in [
        (x_min, y_min, ets["abajo_izq"],  "left"),
        (x_max, y_min, ets["abajo_der"],  "right"),
        (x_min, y_max, ets["arriba_izq"], "left"),
        (x_max, y_max, ets["arriba_der"], "right"),
    ]:
        fig.add_annotation(x=x, y=y, text=txt, showarrow=False,
                          font=dict(size=9, color="rgba(255,255,255,0.25)"),
                          xanchor=anchor, yanchor="middle")
    fig.update_layout(
        title=dict(text=titulo, font=dict(size=15, color=COLORES["texto"])),
        xaxis_title=LABELS_KPIS.get(kpi_x, kpi_x),
        yaxis_title=LABELS_KPIS.get(kpi_y, kpi_y),
        plot_bgcolor=COLORES["fondo"], paper_bgcolor=COLORES["fondo"],
        font=dict(color=COLORES["texto"], family="Arial"),
        height=450, showlegend=False,
        xaxis=dict(gridcolor="rgba(255,255,255,0.05)"),
        yaxis=dict(gridcolor="rgba(255,255,255,0.05)"),
    )
    return fig

def plot_barras_percentil(equipo_id, df_liga_kpis):
    LABELS_BARRAS = {
        "xg_p90":             "xG generado /90'",
        "xg_concedido_p90":   "Solidez defensiva",
        "ppda":               "Pressing (PPDA)",
        "altura_rec":         "Altura del bloque",
        "ratio_banda_centro": "Juego por bandas",
        "centros_p90":        "Centros /90'",
        "pct_centros_area":   "Precisión de centros",
        "zona14_p90":         "Dominio Zona 14",
        "recs_altas_p90":     "Recuperaciones altas",
        "pct_tiros_area":     "Tiros desde área",
    }
    percentiles, labels, colores_b = [], [], []
    for kpi in KPIS_COMPARABLES:
        pct = get_percentil_equipo(equipo_id, kpi, df_liga_kpis)
        if pct is None:
            continue
        percentiles.append(pct)
        labels.append(LABELS_BARRAS.get(kpi, kpi))
        if pct >= 70:
            colores_b.append(COLORES["verde"])
        elif pct <= 30:
            colores_b.append(COLORES["rojo"])
        else:
            colores_b.append(COLORES["gris"])
    nombre_corto = get_nombre_corto(equipo_id, df_liga_kpis)
    fig = go.Figure(go.Bar(
        x=percentiles, y=labels, orientation="h",
        marker_color=colores_b,
        text=[f"P{p:.0f}" for p in percentiles],
        textposition="outside",
        textfont=dict(size=11, color=COLORES["texto"]),
    ))
    fig.add_vline(x=50, line_dash="dash",
                  line_color="rgba(255,255,255,0.3)", line_width=1)
    fig.add_vline(x=70, line_dash="dot",
                  line_color=COLORES["verde"], line_width=1, opacity=0.5)
    fig.add_vline(x=30, line_dash="dot",
                  line_color=COLORES["rojo"], line_width=1, opacity=0.5)
    fig.update_layout(
        title=dict(text=f"Percentil en la liga — {nombre_corto}",
                  font=dict(size=15, color=COLORES["texto"])),
        xaxis=dict(range=[0, 115], gridcolor="rgba(255,255,255,0.05)",
                  title="Percentil respecto a la Serie A"),
        yaxis=dict(gridcolor="rgba(255,255,255,0.05)"),
        plot_bgcolor=COLORES["fondo"], paper_bgcolor=COLORES["fondo"],
        font=dict(color=COLORES["texto"], family="Arial"),
        height=420, margin=dict(l=180),
    )
    return fig

def plot_heatmap_acciones(df_fuente, equipo_id, df_liga_kpis, titulo=None):
    nombre_corto = get_nombre_corto(equipo_id, df_liga_kpis)
    if titulo is None:
        titulo = f"Heatmap ofensivo — {nombre_corto}"
    df_eq = df_fuente[df_fuente["contestant_id"] == equipo_id].copy()
    df_acc = df_eq[
        (df_eq["type_id"].isin([1, 43, 3])) &
        (df_eq["x_m"].notna()) &
        (df_eq["y_m"].notna()) &
        ~((df_eq["x_m"] == 0) & (df_eq["y_m"] == 0))
    ].copy()
    if len(df_acc) == 0:
        return go.Figure()
    COLS, ROWS = 10, 8
    X_MIN, X_MAX = 0, 105
    CELL_W = (X_MAX - X_MIN) / COLS
    CELL_H = 68 / ROWS
    df_acc["grid_x"] = ((df_acc["x_m"] - X_MIN) / CELL_W).clip(0, COLS-1).astype(int)
    df_acc["grid_y"] = (df_acc["y_m"] / CELL_H).clip(0, ROWS-1).astype(int)
    grid = df_acc.groupby(["grid_x","grid_y"]).size().reset_index(name="n")
    z_matrix = np.zeros((ROWS, COLS))
    for _, row in grid.iterrows():
        z_matrix[int(row["grid_y"]), int(row["grid_x"])] = row["n"]
    n_partidos = df_fuente[df_fuente["contestant_id"]==equipo_id]["match_id"].nunique()
    if n_partidos > 0:
        z_matrix = z_matrix / n_partidos
    x_coords = [X_MIN + CELL_W * (i + 0.5) for i in range(COLS)]
    y_coords = [CELL_H * (j + 0.5) for j in range(ROWS)]
    fig = go.Figure()
    fig.add_trace(go.Heatmap(
        z=z_matrix, x=x_coords, y=y_coords,
        colorscale=[
            [0.00, "rgba(20,29,38,0.08)"],
            [0.25, "rgba(47,123,168,0.25)"],
            [0.60, "rgba(53,183,121,0.55)"],
            [1.00, "rgba(248,250,252,0.82)"],
        ],
        opacity=0.86,
        showscale=False,
        hovertemplate="Acciones /partido: %{z:.1f}<extra></extra>"
    ))
    dibujar_campo_completo(fig)
    agregar_zona14(fig)  # ← solo en heatmap
    fig.update_layout(**get_layout_campo(titulo))
    return fig

def plot_centros(df_fuente, equipo_id, df_liga_kpis, titulo=None):
    nombre_corto = get_nombre_corto(equipo_id, df_liga_kpis)
    if titulo is None:
        titulo = f"Centros — {nombre_corto}"
    df_eq = df_fuente[df_fuente["contestant_id"] == equipo_id].copy()
    if "Cross" not in df_eq.columns:
        return go.Figure()
    centros = df_eq[
        (df_eq["type_id"] == 1) &
        (df_eq["Cross"].astype(str).str.lower() == "si") &
        (df_eq["x_m"].notna()) & (df_eq["y_m"].notna())
    ].copy()
    if len(centros) == 0:
        return go.Figure()
    centros["banda"] = centros["y_m"].apply(
        lambda y: "Izquierda" if y > 34 else "Derecha"
    )
    centros["completado"] = (
        (centros["outcome"] == 1) &
        (centros["x_dest_m"] > 88.5) &
        (centros["y_dest_m"].between(13.6, 54.4))
    ).astype(int) if "x_dest_m" in centros.columns else 0
    n_total = len(centros)
    stats = {}
    for banda in ["Izquierda", "Derecha"]:
        df_b = centros[centros["banda"] == banda]
        n_b = len(df_b)
        n_comp = df_b["completado"].sum()
        stats[banda] = {
            "n": n_b,
            "pct_banda": n_b / n_total * 100 if n_total > 0 else 0,
            "pct_efect": n_comp / n_b * 100 if n_b > 0 else 0,
        }
    colores_banda = {"Izquierda": "#3498DB", "Derecha": "#E67E22"}
    fig = go.Figure()
    dibujar_campo_completo(fig)
    fig.add_trace(go.Histogram2dContour(
        x=centros["x_m"], y=centros["y_m"],
        colorscale=[
            [0, "rgba(47,123,168,0.00)"],
            [0.45, "rgba(47,123,168,0.16)"],
            [1, "rgba(215,162,56,0.58)"],
        ],
        contours=dict(coloring="fill", showlines=False),
        showscale=False,
        hoverinfo="skip",
        name="Densidad de centros",
    ))
    for banda in ["Izquierda", "Derecha"]:
        df_banda = centros[centros["banda"] == banda]
        completados = df_banda[df_banda["completado"] == 1]
        fallados = df_banda[df_banda["completado"] == 0]
        if len(fallados) > 0:
            fig.add_trace(go.Scatter(
                x=fallados["x_m"], y=fallados["y_m"], mode="markers",
                marker=dict(size=5, color=colores_banda[banda], opacity=0.22,
                           symbol="x",
                           line=dict(color="rgba(255,255,255,0.25)", width=0.6)),
                name=f"{banda} (fallado)", legendgroup=banda, showlegend=False,
                hovertemplate=f"Centro {banda} fallado<extra></extra>"
            ))
        if len(completados) > 0:
            fig.add_trace(go.Scatter(
                x=completados["x_m"], y=completados["y_m"], mode="markers",
                marker=dict(size=8, color=colores_banda[banda], opacity=0.72,
                           symbol="circle",
                           line=dict(color="white", width=0.8)),
                name=banda, legendgroup=banda,
                hovertemplate=f"Centro {banda} completado<extra></extra>"
            ))
    pct_efect_total = centros["completado"].sum() / n_total * 100 if n_total > 0 else 0
    s_izq = stats["Izquierda"]
    s_der = stats["Derecha"]
    fig.add_annotation(x=52.5, y=-4.5,
        text=f"Total: {n_total} | Efectividad: {pct_efect_total:.0f}% | "
             f"Izq: {s_izq['n']} ({s_izq['pct_efect']:.0f}%) | Der: {s_der['n']} ({s_der['pct_efect']:.0f}%)",
        showarrow=False, font=dict(size=11, color="rgba(248,250,252,0.86)"),
        bgcolor="rgba(15,21,29,0.88)", bordercolor="rgba(128,148,166,0.22)", borderwidth=1)
    layout = get_layout_campo(titulo)
    layout["showlegend"] = False
    fig.update_layout(**layout)
    return fig

def plot_passing_network(df_fuente, equipo_id, df_liga_kpis, titulo=None, incluir_portero=False, ids_porteros=None):
    nombre_corto = get_nombre_corto(equipo_id, df_liga_kpis)
    if titulo is None:
        titulo = f"Passing network — {nombre_corto} (temporada completa)"
    df_eq = df_fuente[df_fuente["contestant_id"] == equipo_id].copy()

    # ── Identificar 11 titulares por Team Player Formation ──
    df_eq["Team Player Formation"] = pd.to_numeric(
        df_eq["Team Player Formation"], errors="coerce"
    )
    df_form = df_eq[
        (df_eq["Team Player Formation"].notna()) &
        (df_eq["Team Player Formation"] > 0) &
        (df_eq["player_name"].notna())
    ].copy()

    if len(df_form) > 0:
        # Jugador más frecuente por posición táctica (1-11)
        top = df_form.groupby(["player_name","Team Player Formation"]).size().reset_index(name="n")
        top = top.sort_values(["Team Player Formation","n"], ascending=[True,False])
        top11_df = top.groupby("Team Player Formation").first().reset_index()
        top11 = top11_df["player_name"].tolist()
    else:
        # Fallback — top 11 por partidos jugados
        pos_fallback = df_eq[df_eq["player_name"].notna()].groupby("player_name").agg(
            n_partidos=("match_id","nunique")
        ).reset_index().nlargest(11,"n_partidos")
        top11 = pos_fallback["player_name"].tolist()

    # Excluir portero si corresponde
    if not incluir_portero and len(df_form) > 0:
        porteros = top11_df[top11_df["Team Player Formation"]==1]["player_name"].tolist()
        top11 = [p for p in top11 if p not in porteros]

    pases = df_eq[
        (df_eq["type_id"] == 1) & (df_eq["outcome"] == 1) &
        (df_eq["player_name"].notna()) &
        (df_eq["x_m"].notna()) & (df_eq["y_m"].notna())
    ].copy()
    if len(pases) == 0:
        return go.Figure()

    sort_cols = ["match_id", "period_id", "time_min"]
    if "time_sec" in pases.columns:
        sort_cols.append("time_sec")
    pases = pases.sort_values(sort_cols).copy()
    pases["receptor_id"]    = pases["player_name"].shift(-1)
    pases["receptor_match"] = pases["match_id"].shift(-1)
    pases = pases[
        (pases["receptor_match"] == pases["match_id"]) &
        (pases["receptor_id"] != pases["player_name"]) &
        (pases["receptor_id"].notna()) &
        (pases["player_name"].isin(top11)) &
        (pases["receptor_id"].isin(top11))
    ].copy()

    if len(pases) == 0:
        return go.Figure()

    # Posición media por jugador
    pos_jugadores = df_eq[
        df_eq["player_name"].isin(top11) &
        df_eq["x_m"].notna() & df_eq["y_m"].notna()
    ].groupby("player_name").agg(
        x_medio=("x_m", "mean"),
        y_medio=("y_m", "mean"),
        n_partidos=("match_id", "nunique"),
    ).reset_index()
    pos_jugadores = pos_jugadores[pos_jugadores["x_medio"] > 10].copy()

    if len(pos_jugadores) == 0:
        return go.Figure()

    # Conexiones
    conn_por_partido = pases.groupby(
        ["match_id","player_name","receptor_id"]
    ).size().reset_index(name="n")
    conexiones = conn_por_partido.groupby(
        ["player_name","receptor_id"]
    ).agg(
        n_pases_avg=("n", "mean"),
        n_partidos=("match_id", "count")
    ).reset_index()
    conexiones = conexiones[
        (conexiones["n_partidos"] >= 3) &
        (conexiones["n_pases_avg"] >= 1.5)
    ].copy()

    # Nombres cortos
    nombres = {}
    for pid in top11:
        partes = str(pid).strip().split()
        nombres[pid] = partes[-1] if partes else str(pid)[:8]

    fig = go.Figure()
    dibujar_campo_completo(fig)

    max_avg = conexiones["n_pases_avg"].max() if len(conexiones) > 0 else 1
    for _, conn in conexiones.iterrows():
        orig = pos_jugadores[pos_jugadores["player_name"]==conn["player_name"]]
        dest = pos_jugadores[pos_jugadores["player_name"]==conn["receptor_id"]]
        if len(orig)==0 or len(dest)==0:
            continue
        grosor   = (conn["n_pases_avg"] / max_avg) * 8 + 0.5
        opacidad = 0.15 + (conn["n_pases_avg"] / max_avg) * 0.7
        fig.add_trace(go.Scatter(
            x=[orig["x_medio"].iloc[0], dest["x_medio"].iloc[0], None],
            y=[orig["y_medio"].iloc[0], dest["y_medio"].iloc[0], None],
            mode="lines",
            line=dict(width=grosor, color=f"rgba(255,255,255,{opacidad:.2f})"),
            showlegend=False, hoverinfo="skip"
        ))

    recepciones = pases.groupby("receptor_id").size().reset_index(name="recepciones")
    recepciones.columns = ["player_name","recepciones"]
    pos_jugadores = pos_jugadores.merge(recepciones, on="player_name", how="left")
    pos_jugadores["recepciones"] = pos_jugadores["recepciones"].fillna(1)

    max_rec = pos_jugadores["recepciones"].max()
    tamanos = ((pos_jugadores["recepciones"] / max_rec) * 30 + 8).tolist()
    labels  = [nombres.get(pid, str(pid)[:8]) for pid in pos_jugadores["player_name"]]

    fig.add_trace(go.Scatter(
        x=pos_jugadores["x_medio"].tolist(),
        y=pos_jugadores["y_medio"].tolist(),
        mode="markers+text",
        marker=dict(size=tamanos, color=COLORES["bologna"],
                   line=dict(color="white", width=2), opacity=0.9),
        text=labels, textposition="top center",
        textfont=dict(size=9, color=COLORES["texto"]),
        showlegend=False,
        hovertemplate="%{text}<extra></extra>"
    ))

    n_partidos_total = df_eq["match_id"].nunique()
    fig.update_layout(
        title=dict(
            text=f"{titulo}<br><sup>{n_partidos_total} partidos</sup>",
            font=dict(size=14, color=COLORES["texto"])
        ),
        plot_bgcolor=COLORES["fondo"], paper_bgcolor=COLORES["fondo"],
        font=dict(color=COLORES["texto"]),
        height=400, autosize=True, showlegend=False,
        xaxis=dict(range=[-4,109], showgrid=False,
                  zeroline=False, showticklabels=False),
        yaxis=dict(range=[-2,70], showgrid=False,
                  zeroline=False, showticklabels=False),
        margin=dict(l=10, r=10, t=60, b=10),
    )
    return fig


def plot_recuperaciones(df_fuente, equipo_id, df_liga_kpis, titulo=None,
                        media_competicion=None, media_label=None):
    nombre_corto = get_nombre_corto(equipo_id, df_liga_kpis)
    if titulo is None:
        titulo = f"Zonas de recuperación — {nombre_corto}"
    df_eq = df_fuente[df_fuente["contestant_id"] == equipo_id].copy()
    recs = df_eq[(df_eq["type_id"] == 49) & df_eq["x_m"].notna() & df_eq["y_m"].notna()].copy()
    if len(recs) == 0:
        return go.Figure()
    COLS, ROWS = 9, 9
    CELL_W = 105 / COLS
    CELL_H = 68  / ROWS
    recs["grid_x"] = (recs["x_m"] / CELL_W).clip(0, COLS-1).astype(int)
    recs["grid_y"] = (recs["y_m"] / CELL_H).clip(0, ROWS-1).astype(int)
    grid = recs.groupby(["grid_x","grid_y"]).size().reset_index(name="n")
    z_matrix = np.zeros((ROWS, COLS))
    for _, row in grid.iterrows():
        z_matrix[int(row["grid_y"]), int(row["grid_x"])] = row["n"]
    n_partidos = df_fuente[df_fuente["contestant_id"]==equipo_id]["match_id"].nunique()
    if n_partidos > 0:
        z_matrix = z_matrix / n_partidos
    x_coords = [CELL_W * (i + 0.5) for i in range(COLS)]
    y_coords = [CELL_H * (j + 0.5) for j in range(ROWS)]
    fig = go.Figure()
    fig.add_trace(go.Heatmap(
        z=z_matrix, x=x_coords, y=y_coords,
        colorscale=[
            [0.00, "rgba(20,29,38,0.06)"],
            [0.25, "rgba(215,162,56,0.18)"],
            [0.62, "rgba(215,109,56,0.46)"],
            [1.00, "rgba(248,250,252,0.78)"],
        ],
        opacity=0.84,
        showscale=False,
        hovertemplate="Recuperaciones /partido: %{z:.1f}<extra></extra>"
    ))
    dibujar_campo_completo(fig)  # sin Zona 14
    for x_zona, label, x_label in [(35,"Z1",17.5),(70,"Z2",52.5),(105,"Z3",87.5)]:
        if x_zona < 105:
            fig.add_shape(type="line", x0=x_zona, y0=0, x1=x_zona, y1=68,
                         line=dict(color="rgba(255,255,255,0.2)", width=1, dash="dot"))
        fig.add_annotation(x=x_label, y=65, text=label, showarrow=False,
                          font=dict(size=10, color="rgba(255,255,255,0.4)"))
    altura_media = recs["x_m"].mean()
    fig.add_shape(type="line", x0=altura_media, y0=0, x1=altura_media, y1=68,
                 line=dict(color="rgba(255,200,0,0.7)", width=2, dash="dash"))
    fig.add_annotation(x=altura_media, y=63,
        text=f"Equipo: {altura_media:.1f}m", showarrow=False,
        font=dict(size=10, color="rgba(255,200,0,0.9)"),
        bgcolor="rgba(0,0,0,0.5)")
    if media_competicion is not None and not pd.isna(media_competicion):
        fig.add_shape(type="line", x0=media_competicion, y0=0, x1=media_competicion, y1=68,
                     line=dict(color="rgba(220,229,238,0.45)", width=1.5, dash="dot"))
        fig.add_annotation(x=media_competicion, y=58,
            text=f"{media_label or 'Liga'}: {media_competicion:.1f}m", showarrow=False,
            font=dict(size=10, color="rgba(220,229,238,0.78)"),
            bgcolor="rgba(0,0,0,0.38)")
    fig.update_layout(**get_layout_campo(titulo))
    return fig

# ============================================================
# KPIs EXTENDIDOS — Versión 2
# ============================================================

def get_kpis_rival_v2(df_fuente, equipo_id, modelo_xg, scaler_xg,
                       n_ultimos=None, solo_condicion=None, competicion=None):
    df_eq_all = df_fuente[df_fuente["contestant_id"] == equipo_id].copy()
    # Filtrar por competición
    if competicion and competicion != "todas" and "competition_name" in df_eq_all.columns:
        COMP_MAP = {
            "serie_a": "Serie A",
            "uel":     "UEFA Europa League",
            "ucl":     "UEFA Champions League",
            "copa":    "Coppa Italia",
        }
        comp_nombre = COMP_MAP.get(competicion)
        if comp_nombre:
            df_eq_all = df_eq_all[df_eq_all["competition_name"] == comp_nombre].copy()
    if len(df_eq_all) == 0:
        return None

    partidos_ids = df_eq_all["match_id"].unique().tolist()

    if solo_condicion and "team_position" in df_eq_all.columns:
        mask = df_eq_all["team_position"] == solo_condicion
        partidos_cond = df_eq_all[mask]["match_id"].unique().tolist()
        partidos_ids  = [p for p in partidos_ids if p in partidos_cond]

    if n_ultimos:
        partidos_ids = partidos_ids[-n_ultimos:]

    if not partidos_ids:
        return None

    VENTANA = 10
    resultados = []

    for match_id in partidos_ids:
        df_partido = df_fuente[df_fuente["match_id"] == match_id].copy()
        df_eq      = df_partido[df_partido["contestant_id"] == equipo_id].copy()
        rival_ids  = [r for r in df_partido["contestant_id"].unique() if r != equipo_id]
        df_rival   = df_partido[df_partido["contestant_id"].isin(rival_ids)].copy() if rival_ids else pd.DataFrame()

        minutos = get_minutos(df_eq)
        if minutos < 45:
            continue

        sort_cols = ["period_id", "time_min"]
        if "time_sec" in df_eq.columns:
            sort_cols.append("time_sec")
        df_eq = df_eq.sort_values(sort_cols).reset_index(drop=True)

        # Tiros
        tiros = df_eq[df_eq["type_id"].isin(TIROS) & df_eq["x_m"].notna() & (df_eq["x_m"] > 35)].copy()
        if len(tiros) > 0:
            tiros["xg"]    = calcular_xg_df(tiros, modelo_xg, scaler_xg)
            xg_total       = tiros["xg"].sum()
            n_tiros        = len(tiros)
            xg_por_tiro    = xg_total / n_tiros if n_tiros > 0 else 0
            tiros_area     = tiros[(tiros["x_m"] > 88.5) & (tiros["y_m"].between(13.6, 54.4))]
            pct_tiros_area = len(tiros_area) / n_tiros * 100 if n_tiros > 0 else 0
            xg_corner = tiros[tiros.get("From corner", pd.Series(dtype=str)).astype(str).str.lower() == "si"]["xg"].sum() if "From corner" in tiros.columns else 0
            xg_fk     = tiros[tiros["Free kick"].astype(str).str.lower() == "si"]["xg"].sum() if "Free kick" in tiros.columns else 0
        else:
            xg_total = xg_por_tiro = pct_tiros_area = xg_corner = xg_fk = 0
            n_tiros = 0

        # xT proxy
        pases_prog = df_eq[
            (df_eq["type_id"] == 1) & (df_eq["outcome"] == 1) &
            df_eq["x_m"].notna() & df_eq["x_dest_m"].notna() &
            (df_eq["x_m"] > 35) & ((df_eq["x_dest_m"] - df_eq["x_m"]) >= 10)
        ]
        xt_proxy_p90 = per90(len(pases_prog), minutos)

        # Posesión
        pases_eq    = df_eq[df_eq["type_id"] == 1]
        pases_rival = df_rival[df_rival["type_id"] == 1] if len(df_rival) > 0 else pd.DataFrame()
        total_pases = len(pases_eq) + len(pases_rival)
        posesion_pct  = len(pases_eq) / total_pases * 100 if total_pases > 0 else 50
        pases_por_min = len(pases_eq) / minutos if minutos > 0 else 0

        # Goles marcados y recibidos
        goles_marcados  = len(df_eq[(df_eq["type_id"]==16) & (df_eq["outcome"]==1)]) if "outcome" in df_eq.columns else 0
        goles_concedidos_p = len(df_rival[(df_rival["type_id"]==16) & (df_rival["outcome"]==1)]) if len(df_rival)>0 and "outcome" in df_rival.columns else 0

        # Precisión pase
        pases_tot_eq  = len(pases_eq)
        pases_comp_eq = len(pases_eq[pases_eq["outcome"]==1])
        pct_precision_pase = pases_comp_eq/pases_tot_eq*100 if pases_tot_eq>0 else 0

        # Longitud media de pase y % pases largos — calculado desde coordenadas
        pases_eq_dest = pases_eq[
            pases_eq["x_dest_m"].notna() & pases_eq["y_dest_m"].notna()
        ].copy()
        if len(pases_eq_dest) > 0:
            pases_eq_dest["dist_pase"] = np.sqrt(
                (pases_eq_dest["x_dest_m"] - pases_eq_dest["x_m"])**2 +
                (pases_eq_dest["y_dest_m"] - pases_eq_dest["y_m"])**2
            )
            longitud_media_pase = pases_eq_dest["dist_pase"].mean()
            pct_pases_largos    = (pases_eq_dest["dist_pase"] > 32).sum() / len(pases_eq_dest) * 100
        else:
            longitud_media_pase = 0
            pct_pases_largos    = 0

        # Entradas al último tercio /90 — pases que CRUZAN x=70 (origen<70, destino>70)
        entradas_ut = pases_eq[
            pases_eq["x_dest_m"].notna() &
            (pases_eq["x_m"] < 70) &
            (pases_eq["x_dest_m"] > 70)
        ]
        entradas_ultimo_tercio_p90 = per90(len(entradas_ut), minutos)

        # Centros
        if "Cross" in df_eq.columns:
            centros      = df_eq[(df_eq["type_id"] == 1) & (df_eq["Cross"].astype(str).str.lower() == "si")]
            centros_area = centros[(centros["outcome"] == 1) & (centros["x_dest_m"] > 88.5) & (centros["y_dest_m"].between(13.6, 54.4))] if len(centros) > 0 else pd.DataFrame()
            centros_p90      = per90(len(centros), minutos)
            pct_centros_area = len(centros_area) / len(centros) * 100 if len(centros) > 0 else 0
        else:
            centros_p90 = pct_centros_area = 0

        # % ataques que terminan en tiro
        recs_all        = df_eq[df_eq["type_id"] == 49]
        n_recs          = len(recs_all)
        pct_ataques_tiro= n_tiros / n_recs * 100 if n_recs > 0 else 0

        # Zona 14 — zona frente al área (x entre 75-88.5, y entre 13.6-54.4)
        zona14     = df_eq[(df_eq["type_id"] == 1) & 
                           (df_eq["x_m"].between(75, 88.5)) & 
                           (df_eq["y_m"].between(20, 48)) & 
                           (df_eq["outcome"] == 1)]
        zona14_p90 = per90(len(zona14), minutos)

        # Ratio banda/centro
        ev_of = df_eq[(df_eq["x_m"] > 35) & (df_eq["type_id"].isin([1, 43, 3]))]
        if len(ev_of) > 0:
            banda     = ev_of[(ev_of["y_m"] < 20.4) | (ev_of["y_m"] > 47.6)]
            centro_ev = ev_of[(ev_of["y_m"] >= 20.4) & (ev_of["y_m"] <= 47.6)]
            ratio_bc  = len(banda) / len(centro_ev) if len(centro_ev) > 0 else 0
        else:
            ratio_bc = 0

        # Defensivos
        altura_rec     = recs_all["x_m"].mean() if len(recs_all) > 0 else None
        recs_altas     = recs_all[recs_all["x_m"] > 60]
        recs_altas_p90 = per90(len(recs_altas), minutos)

        if len(df_rival) > 0:
            acc_def        = df_eq[(df_eq["type_id"].isin([7, 8, 4])) & (df_eq["x_m"] > 52.5)]
            pases_rival_cp = df_rival[(df_rival["type_id"] == 1) & (df_rival["outcome"] == 1) & (df_rival["x_m"] < 52.5)]
            ppda           = len(pases_rival_cp) / len(acc_def) if len(acc_def) > 0 else None
            tiros_rival    = df_rival[df_rival["type_id"].isin(TIROS) & df_rival["x_m"].notna() & (df_rival["x_m"] > 35)].copy()
            if len(tiros_rival) > 0:
                tiros_rival["xg"] = calcular_xg_df(tiros_rival, modelo_xg, scaler_xg)
                xg_concedido      = tiros_rival["xg"].sum()
                xg_conc_por_tiro  = xg_concedido / len(tiros_rival)
            else:
                xg_concedido = xg_conc_por_tiro = 0
        else:
            ppda = xg_concedido = xg_conc_por_tiro = None

        # Faltas tácticas
        faltas          = df_eq[df_eq["type_id"] == 4]
        faltas_tacticas_p90 = per90(len(faltas[faltas["x_m"] > 52.5]), minutos)

        # Timestamp helper
        def add_ts(df):
            df = df.copy()
            if "time_sec" in df.columns:
                df["ts"] = df["time_min"] * 60 + df["time_sec"].fillna(0)
            else:
                df["ts"] = df["time_min"] * 60
            return df

        # Transición ofensiva — iterar sobre tiros para evitar doble conteo
        recs_ts  = add_ts(recs_all)
        tiros_ts = add_ts(tiros) if len(tiros) > 0 else pd.DataFrame()
        if len(recs_ts) > 0 and len(tiros_ts) > 0:
            trans_of = []
            tiempos  = []
            recs_vals = recs_ts["ts"].values
            for _, tiro in tiros_ts.iterrows():
                ts_t = tiro["ts"]
                for ts_r in recs_vals:
                    diff = ts_t - ts_r
                    if 0 < diff <= VENTANA:
                        trans_of.append(tiro)
                        tiempos.append(diff)
                        break  # cada tiro se cuenta una sola vez
            n_trans_of  = len(trans_of)
            if n_trans_of > 0:
                df_trans    = pd.DataFrame(trans_of)
                xg_trans    = calcular_xg_df(df_trans, modelo_xg, scaler_xg).sum()
                xg_trans_p90= per90(xg_trans, minutos)
                xg_por_trans= xg_trans / n_trans_of
                vel_trans   = float(np.mean(tiempos))
            else:
                xg_trans_p90 = xg_por_trans = vel_trans = 0
            trans_of_p90 = per90(n_trans_of, minutos)
        else:
            xg_trans_p90 = xg_por_trans = vel_trans = trans_of_p90 = 0

        # Transición defensiva
        if len(df_rival) > 0 and len(tiros_rival) > 0:
            perdidas = df_eq[(df_eq["type_id"].isin([1, 43, 3])) & (df_eq["outcome"] == 0)].copy()
            perdidas = add_ts(perdidas)
            tiros_r_ts = add_ts(tiros_rival)
            perd_ts_vals = perdidas["ts"].values
            trans_def = []
            for _, tiro in tiros_r_ts.iterrows():
                for ts_p in perd_ts_vals:
                    diff = tiro["ts"] - ts_p
                    if 0 <= diff <= VENTANA:
                        trans_def.append(tiro)
                        break
            if trans_def:
                df_tdef           = pd.DataFrame(trans_def)
                xg_conc_post_perd = per90(calcular_xg_df(df_tdef, modelo_xg, scaler_xg).sum(), minutos)
            else:
                xg_conc_post_perd = 0
        else:
            xg_conc_post_perd = None

        # Corners — usar "Corner taken" qualifier (validado vs Sofascore)
        if "Corner taken" in df_eq.columns:
            corners_tomados = df_eq[df_eq["Corner taken"].astype(str).str.lower() == "si"]
        else:
            corners_tomados = pd.DataFrame()
        n_corners   = len(corners_tomados)
        corners_p90 = per90(n_corners, minutos)
        if "From corner" in df_eq.columns:
            tiros_corner     = tiros[tiros["From corner"].astype(str).str.lower() == "si"] if len(tiros) > 0 else pd.DataFrame()
            pct_corners_tiro = len(tiros_corner) / n_corners * 100 if n_corners > 0 else 0
        else:
            tiros_corner     = pd.DataFrame()
            pct_corners_tiro = 0
        xg_corners_p90 = 0  # eliminado — modelo xG no calibrado para ABP

        # Corners concedidos — corners que saca el rival
        if len(df_rival) > 0 and "Corner taken" in df_rival.columns:
            corners_conc = df_rival[df_rival["Corner taken"].astype(str).str.lower() == "si"]
            n_corners_conc = len(corners_conc)
            corners_conc_p90 = per90(n_corners_conc, minutos)
        else:
            corners_conc_p90 = 0

        # % pérdidas peligrosas — pérdidas seguidas de tiro rival en 10s
        VENTANA_PP = 10
        perdidas = df_eq[
            (df_eq["type_id"].isin([1, 43, 3])) &
            (df_eq["outcome"] == 0) &
            df_eq["x_m"].notna()
        ].copy()
        if "time_sec" in perdidas.columns:
            perdidas["ts"] = perdidas["time_min"] * 60 + perdidas["time_sec"].fillna(0)
        else:
            perdidas["ts"] = perdidas["time_min"] * 60
        tiros_rival_pp = df_rival[df_rival["type_id"].isin(TIROS) & df_rival["x_m"].notna()].copy() if len(df_rival) > 0 else pd.DataFrame()
        if len(tiros_rival_pp) > 0:
            if "time_sec" in tiros_rival_pp.columns:
                tiros_rival_pp["ts"] = tiros_rival_pp["time_min"] * 60 + tiros_rival_pp["time_sec"].fillna(0)
            else:
                tiros_rival_pp["ts"] = tiros_rival_pp["time_min"] * 60
            n_perd_peligrosas = 0
            for _, perd in perdidas.iterrows():
                for _, tiro in tiros_rival_pp.iterrows():
                    diff = tiro["ts"] - perd["ts"]
                    if 0 <= diff <= VENTANA_PP:
                        n_perd_peligrosas += 1
                        break
            pct_perd_peligrosas = n_perd_peligrosas / len(perdidas) * 100 if len(perdidas) > 0 else 0
        else:
            pct_perd_peligrosas = 0

        resultados.append({
            "match_id": match_id, "minutos": minutos,
            "xg_p90": per90(xg_total, minutos), "xg_por_tiro": xg_por_tiro,
            "tiros_p90": per90(n_tiros, minutos), "pct_tiros_area": pct_tiros_area,
            "pct_ataques_tiro": pct_ataques_tiro, "xt_proxy_p90": xt_proxy_p90,
            "posesion_pct": posesion_pct, "pases_por_min": pases_por_min,
            "goles_partido": goles_marcados, "goles_conc_partido": goles_concedidos_p,
            "pct_precision_pase": pct_precision_pase,
            "longitud_media_pase": longitud_media_pase,
            "pct_pases_largos": pct_pases_largos,
            "entradas_ultimo_tercio_p90": entradas_ultimo_tercio_p90,
            "centros_p90": centros_p90, "pct_centros_area": pct_centros_area,
            "zona14_p90": zona14_p90, "ratio_banda_centro": ratio_bc,
            "corners_p90": corners_p90, "xg_fk_p90": per90(xg_fk, minutos),
            "pct_corners_tiro": pct_corners_tiro,
            "ppda": ppda, "altura_rec": altura_rec, "recs_altas_p90": recs_altas_p90,
            "faltas_tacticas_p90": faltas_tacticas_p90,
            "xg_concedido_p90": per90(xg_concedido, minutos) if xg_concedido is not None else None,
            "xg_conc_por_tiro": xg_conc_por_tiro,
            "xg_conc_post_perd_p90": xg_conc_post_perd,
            "xg_trans_p90": xg_trans_p90, "xg_por_trans": xg_por_trans,
            "trans_of_p90": trans_of_p90, "vel_transicion": vel_trans,
            "pct_perd_peligrosas": pct_perd_peligrosas,
            "corners_conc_p90": corners_conc_p90,
        })

    if not resultados:
        return None

    df_res = pd.DataFrame(resultados)

    def ms(s):
        v = s.dropna()
        return v.mean() if len(v) > 0 else None

    return {
        "equipo_id": equipo_id, "n_partidos": len(df_res),
        "xg_p90": ms(df_res["xg_p90"]), "xg_por_tiro": ms(df_res["xg_por_tiro"]),
        "tiros_p90": ms(df_res["tiros_p90"]), "pct_tiros_area": ms(df_res["pct_tiros_area"]),
        "pct_ataques_tiro": ms(df_res["pct_ataques_tiro"]), "xt_proxy_p90": ms(df_res["xt_proxy_p90"]),
        "posesion_pct": ms(df_res["posesion_pct"]), "pases_por_min": ms(df_res["pases_por_min"]),
        "goles_partido": ms(df_res["goles_partido"]), "goles_conc_partido": ms(df_res["goles_conc_partido"]),
        "pct_precision_pase": ms(df_res["pct_precision_pase"]),
        "longitud_media_pase": ms(df_res["longitud_media_pase"]),
        "pct_pases_largos": ms(df_res["pct_pases_largos"]),
        "entradas_ultimo_tercio_p90": ms(df_res["entradas_ultimo_tercio_p90"]),
        "centros_p90": ms(df_res["centros_p90"]), "pct_centros_area": ms(df_res["pct_centros_area"]),
        "zona14_p90": ms(df_res["zona14_p90"]), "ratio_banda_centro": ms(df_res["ratio_banda_centro"]),
        "corners_p90": ms(df_res["corners_p90"]), "xg_fk_p90": ms(df_res["xg_fk_p90"]),
        "pct_corners_tiro": ms(df_res["pct_corners_tiro"]),
        "ppda": ms(df_res["ppda"]), "altura_rec": ms(df_res["altura_rec"]),
        "recs_altas_p90": ms(df_res["recs_altas_p90"]), "faltas_tacticas_p90": ms(df_res["faltas_tacticas_p90"]),
        "xg_concedido_p90": ms(df_res["xg_concedido_p90"]), "xg_conc_por_tiro": ms(df_res["xg_conc_por_tiro"]),
        "xg_conc_post_perd_p90": ms(df_res["xg_conc_post_perd_p90"]),
        "xg_trans_p90": ms(df_res["xg_trans_p90"]), "xg_por_trans": ms(df_res["xg_por_trans"]),
        "trans_of_p90": ms(df_res["trans_of_p90"]), "vel_transicion": ms(df_res["vel_transicion"]),
        "pct_perd_peligrosas": ms(df_res["pct_perd_peligrosas"]),
        "corners_conc_p90": ms(df_res["corners_conc_p90"]),
    }


# ============================================================
# INSIGHTS AUTOMÁTICOS
# ============================================================

# ============================================================
# VISUALIZACIONES NUEVAS
# ============================================================

def plot_shot_map(df_fuente, equipo_id, df_liga_kpis, modelo_xg, scaler_xg, titulo=None):
    nombre_corto = get_nombre_corto(equipo_id, df_liga_kpis)
    if titulo is None:
        titulo = f"Shot map — {nombre_corto}"
    df_eq = df_fuente[df_fuente["contestant_id"] == equipo_id].copy()
    tiros = df_eq[df_eq["type_id"].isin(TIROS) & df_eq["x_m"].notna() & df_eq["y_m"].notna() & (df_eq["x_m"] > 35)].copy()
    if len(tiros) == 0:
        return go.Figure()
    tiros["xg"]  = calcular_xg_df(tiros, modelo_xg, scaler_xg)
    tiros["xg"]  = tiros["xg"].fillna(0)
    tiros["gol"] = (tiros["type_id"] == 16).astype(int)
    fig = go.Figure()
    dibujar_campo_completo(fig)
    no_gol = tiros[tiros["gol"] == 0]
    if len(no_gol) > 0:
        fig.add_trace(go.Scatter(
            x=no_gol["x_m"], y=no_gol["y_m"], mode="markers",
            marker=dict(size=(no_gol["xg"] * 30 + 5).clip(4, 30),
                       color=no_gol["xg"], colorscale="Blues",
                       cmin=0, cmax=0.5, opacity=0.7,
                       line=dict(color="white", width=0.5)),
            name="Tiro",
            hovertemplate="xG: %{marker.color:.3f}<br>(%{x:.1f}, %{y:.1f})<extra></extra>"
        ))
    gol = tiros[tiros["gol"] == 1]
    if len(gol) > 0:
        fig.add_trace(go.Scatter(
            x=gol["x_m"], y=gol["y_m"], mode="markers",
            marker=dict(size=15, color="#F1C40F", symbol="star",
                       line=dict(color="white", width=1)),
            name="Gol",
            hovertemplate="GOL — xG: %{text:.3f}<extra></extra>",
            text=gol["xg"]
        ))
    xg_total = tiros["xg"].sum()
    n_goles  = tiros["gol"].sum()
    fig.add_annotation(x=60, y=5,
        text=f"Tiros: {len(tiros)} | xG total: {xg_total:.1f} | Goles: {n_goles} | xG/tiro: {tiros['xg'].mean():.3f}",
        showarrow=False, font=dict(size=10, color="rgba(255,255,255,0.7)"),
        bgcolor="rgba(0,0,0,0.5)")
    layout = get_layout_campo(titulo)
    layout["showlegend"] = True
    layout["legend"] = dict(x=0.01, y=0.99, bgcolor="rgba(0,0,0,0.4)", font=dict(size=10))
    fig.update_layout(**layout)
    return fig


def plot_perdidas_peligrosas(df_fuente, equipo_id, df_liga_kpis, modelo_xg, scaler_xg, titulo=None):
    """Heatmap de todas las pérdidas — peligrosas resaltadas en rojo."""
    nombre_corto = get_nombre_corto(equipo_id, df_liga_kpis)
    if titulo is None:
        titulo = f"Pérdidas — {nombre_corto}"
    VENTANA = 10

    df_eq_all = df_fuente[df_fuente["contestant_id"] == equipo_id].copy()
    partidos  = df_eq_all["match_id"].unique()

    todas_perdidas     = []
    perdidas_peligrosas = []

    for match_id in partidos:
        df_partido = df_fuente[df_fuente["match_id"] == match_id].copy()
        df_eq      = df_partido[df_partido["contestant_id"] == equipo_id].copy()
        rival_ids  = [r for r in df_partido["contestant_id"].unique() if r != equipo_id]
        df_rival   = df_partido[df_partido["contestant_id"].isin(rival_ids)].copy() if rival_ids else pd.DataFrame()

        perdidas = df_eq[
            (df_eq["type_id"].isin([1, 43, 3])) &
            (df_eq["outcome"] == 0) &
            df_eq["x_m"].notna()
        ].copy()

        if "time_sec" in perdidas.columns:
            perdidas["ts"] = perdidas["time_min"] * 60 + perdidas["time_sec"].fillna(0)
        else:
            perdidas["ts"] = perdidas["time_min"] * 60

        # Registrar todas las pérdidas
        for _, p in perdidas.iterrows():
            todas_perdidas.append({"x_m": p["x_m"], "y_m": p["y_m"]})

        if len(df_rival) == 0:
            continue

        tiros_rival = df_rival[df_rival["type_id"].isin(TIROS) & df_rival["x_m"].notna()].copy()
        if len(tiros_rival) == 0:
            continue

        if "time_sec" in tiros_rival.columns:
            tiros_rival["ts"] = tiros_rival["time_min"] * 60 + tiros_rival["time_sec"].fillna(0)
        else:
            tiros_rival["ts"] = tiros_rival["time_min"] * 60

        for _, perd in perdidas.iterrows():
            for _, tiro in tiros_rival.iterrows():
                diff = tiro["ts"] - perd["ts"]
                if 0 <= diff <= VENTANA:
                    perdidas_peligrosas.append({"x_m": perd["x_m"], "y_m": perd["y_m"]})
                    break

    if not todas_perdidas:
        return go.Figure()

    # ── Heatmap de todas las pérdidas ──
    df_todas = pd.DataFrame(todas_perdidas)
    COLS, ROWS = 9, 9
    CELL_W = 105 / COLS
    CELL_H = 68  / ROWS
    df_todas["grid_x"] = (df_todas["x_m"] / CELL_W).clip(0, COLS-1).astype(int)
    df_todas["grid_y"] = (df_todas["y_m"] / CELL_H).clip(0, ROWS-1).astype(int)
    grid_todas = df_todas.groupby(["grid_x","grid_y"]).size().reset_index(name="n")
    z_todas = np.zeros((ROWS, COLS))
    for _, row in grid_todas.iterrows():
        z_todas[int(row["grid_y"]), int(row["grid_x"])] = row["n"]

    n_partidos = len(partidos)
    if n_partidos > 0:
        z_todas = z_todas / n_partidos

    x_coords = [CELL_W * (i + 0.5) for i in range(COLS)]
    y_coords = [CELL_H * (j + 0.5) for j in range(ROWS)]

    fig = go.Figure()

    # Heatmap base — todas las pérdidas (azul)
    fig.add_trace(go.Heatmap(
        z=z_todas, x=x_coords, y=y_coords,
        colorscale="Blues", opacity=0.6,
        showscale=False,
        hovertemplate="Pérdidas /partido: %{z:.1f}<extra></extra>"
    ))

    dibujar_campo_completo(fig)

    # ── Scatter de pérdidas peligrosas (rojo) ──
    if perdidas_peligrosas:
        df_pp = pd.DataFrame(perdidas_peligrosas)
        fig.add_trace(go.Scatter(
            x=df_pp["x_m"], y=df_pp["y_m"],
            mode="markers",
            marker=dict(size=10, color=COLORES["rojo"], opacity=0.8,
                       symbol="x", line=dict(color="white", width=1)),
            name="Pérdida peligrosa",
            hovertemplate="Pérdida peligrosa<br>(%{x:.1f}m, %{y:.1f}m)<extra></extra>"
        ))

    # Stats
    n_pp = len(perdidas_peligrosas)
    n_tot = len(todas_perdidas)
    pct_pp = n_pp / n_tot * 100 if n_tot > 0 else 0
    fig.add_annotation(
        x=52, y=5,
        text=f"Total pérdidas: {n_tot} | Peligrosas: {n_pp} ({pct_pp:.0f}%) en {n_partidos} partidos",
        showarrow=False, font=dict(size=10, color="rgba(255,255,255,0.7)"),
        bgcolor="rgba(0,0,0,0.5)", bordercolor="rgba(255,255,255,0.2)", borderwidth=1
    )

    layout = get_layout_campo(titulo)
    layout["showlegend"] = True
    layout["legend"] = dict(x=0.01, y=0.99, bgcolor="rgba(0,0,0,0.4)", font=dict(size=10))
    fig.update_layout(**layout)
    return fig


def plot_jugadores_clave(df_fuente, equipo_id, df_liga_kpis, modelo_xg, scaler_xg, titulo=None):
    nombre_corto = get_nombre_corto(equipo_id, df_liga_kpis)
    if titulo is None:
        titulo = f"Jugadores clave — {nombre_corto}"
    df_eq = df_fuente[df_fuente["contestant_id"] == equipo_id].copy()
    if "player_id" not in df_eq.columns:
        return go.Figure()
    nombre_col = "player_name" if "player_name" in df_eq.columns else "player_id"
    minutos_j  = df_eq.groupby("player_id").agg(
        n_partidos=(   "match_id", "nunique"),
        nombre=(nombre_col, "first")
    ).reset_index()
    minutos_j["min_est"] = minutos_j["n_partidos"] * 70
    tiros = df_eq[df_eq["type_id"].isin(TIROS) & df_eq["x_m"].notna() & (df_eq["x_m"] > 35) & df_eq["player_id"].notna()].copy()
    if len(tiros) > 0:
        tiros["xg"]  = calcular_xg_df(tiros, modelo_xg, scaler_xg)
        xg_jugador   = tiros.groupby("player_id")["xg"].sum().reset_index()
        xg_jugador.columns = ["player_id", "xg_total"]
    else:
        xg_jugador = pd.DataFrame(columns=["player_id", "xg_total"])
    prog = df_eq[(df_eq["type_id"] == 1) & (df_eq["outcome"] == 1) &
                 df_eq["x_m"].notna() & df_eq["x_dest_m"].notna() &
                 ((df_eq["x_dest_m"] - df_eq["x_m"]) >= 10) & df_eq["player_id"].notna()]
    prog_j = prog.groupby("player_id").size().reset_index(name="prog_total")
    perd   = df_eq[(df_eq["type_id"].isin([1, 43, 3])) & (df_eq["outcome"] == 0) & df_eq["player_id"].notna()]
    perd_j = perd.groupby("player_id").size().reset_index(name="perd_total")
    df_j   = minutos_j.merge(xg_jugador, on="player_id", how="left")
    df_j   = df_j.merge(prog_j, on="player_id", how="left")
    df_j   = df_j.merge(perd_j, on="player_id", how="left").fillna(0)
    df_j["xg_p90_j"]  = df_j["xg_total"]  / df_j["n_partidos"]
    df_j["prog_p90_j"] = df_j["prog_total"] / df_j["n_partidos"]
    df_j["perd_p90_j"] = df_j["perd_total"] / df_j["n_partidos"]
    min_p  = max(3, df_j["n_partidos"].max() * 0.2)
    df_j   = df_j[df_j["n_partidos"] >= min_p].copy()
    if len(df_j) == 0:
        return go.Figure()
    top_xg   = df_j.nlargest(3, "xg_p90_j")[["nombre","xg_p90_j","min_est"]]
    top_prog = df_j.nlargest(3, "prog_p90_j")[["nombre","prog_p90_j","min_est"]]
    top_perd = df_j.nlargest(3, "perd_p90_j")[["nombre","perd_p90_j","min_est"]]
    def fmt(n):
        partes = str(n).strip().split()
        return partes[-1] if partes else str(n)[:12]
    fig = go.Figure()
    cats = [
        ("Finalizador (xG)", top_xg,   "xg_p90_j",   "#F1C40F", 0.15),
        ("Creador (prog)",   top_prog,  "prog_p90_j", "#3498DB", 0.48),
        ("Punto débil",      top_perd,  "perd_p90_j", "#E74C3C", 0.81),
    ]
    for titulo_cat, df_top, col_val, color, x_pos in cats:
        fig.add_annotation(x=x_pos, y=1.05, xref="paper", yref="paper",
                          text=f"<b>{titulo_cat}</b>", showarrow=False,
                          font=dict(size=11, color=color), xanchor="center")
        for i, (_, row) in enumerate(df_top.iterrows()):
            fig.add_annotation(
                x=x_pos, y=0.85 - i * 0.28, xref="paper", yref="paper",
                text=f"<b>{fmt(row['nombre'])}</b><br>{row[col_val]:.2f}/partido | ~{int(row['min_est'])} min",
                showarrow=False, font=dict(size=10, color=COLORES["texto"]),
                bgcolor="rgba(255,255,255,0.05)",
                bordercolor=color, borderwidth=1,
                xanchor="center", align="center"
            )
    fig.update_layout(
        title=dict(text=titulo, font=dict(size=14, color=COLORES["texto"])),
        plot_bgcolor=COLORES["fondo"], paper_bgcolor=COLORES["fondo"],
        font=dict(color=COLORES["texto"]),
        height=300, autosize=True,
        xaxis=dict(visible=False), yaxis=dict(visible=False),
        margin=dict(l=20, r=20, t=60, b=20),
    )
    return fig



# ============================================================
# ANÁLISIS DE CORNERS — Zonas + Ejecutantes + Receptores
# ============================================================

def plot_corners_mapa(df_fuente, equipo_id, df_liga_kpis, titulo=None):
    """Mapa de corners ofensivos — dos campos lado a lado (der e izq)."""
    from plotly.subplots import make_subplots
    nombre_corto = get_nombre_corto(equipo_id, df_liga_kpis)
    if titulo is None:
        titulo = f"Corners ofensivos — {nombre_corto}"

    df_eq = df_fuente[df_fuente["contestant_id"] == equipo_id].copy()

    # Identificar corners
    col_corner = None
    for c in ["Corner taken", "Corner", "corner"]:
        if c in df_eq.columns:
            col_corner = c
            break

    if col_corner is None:
        fig = go.Figure()
        fig.update_layout(
            title=dict(text=f"{titulo} — Sin datos",
                      font=dict(size=13, color=COLORES["texto"])),
            paper_bgcolor=COLORES["fondo"], height=350
        )
        return fig

    corners = df_eq[
        (df_eq["type_id"] == 1) &
        (df_eq[col_corner].astype(str).str.lower() == "si") &
        (df_eq["x_m"].notna()) & (df_eq["y_m"].notna()) &
        (df_eq["x_dest_m"].notna()) & (df_eq["y_dest_m"].notna())
    ].copy()

    if len(corners) == 0:
        fig = go.Figure()
        fig.update_layout(
            title=dict(text=f"{titulo} — Sin datos",
                      font=dict(size=13, color=COLORES["texto"])),
            paper_bgcolor=COLORES["fondo"], height=350
        )
        return fig

    # Clasificar por banda origen
    # y_m cerca de 0 = banda derecha, y_m cerca de 68 = banda izquierda
    corners_der = corners[corners["y_m"] < 5].copy()
    corners_izq = corners[corners["y_m"] > 63].copy()

    fig = make_subplots(
        rows=1, cols=2,
        subplot_titles=(
            f"Desde banda derecha (n={len(corners_der)})",
            f"Desde banda izquierda (n={len(corners_izq)})"
        ),
        horizontal_spacing=0.05
    )

    def campo_subplot(fig, col):
        cl = "rgba(255,255,255,0.35)"
        # Campo mitad ofensiva
        fig.add_shape(type="rect", x0=52.5, y0=0, x1=105, y1=68,
                     line=dict(color=cl, width=1.5), row=1, col=col)
        # Área grande
        fig.add_shape(type="rect", x0=88.5, y0=13.84, x1=105, y1=54.16,
                     line=dict(color=cl, width=1.5), row=1, col=col)
        # Área chica
        fig.add_shape(type="rect", x0=99.5, y0=24.84, x1=105, y1=43.16,
                     line=dict(color=cl, width=1.5), row=1, col=col)
        # Portería
        fig.add_shape(type="rect", x0=105, y0=30.34, x1=107, y1=37.66,
                     line=dict(color=cl, width=2), row=1, col=col)
        # Línea media
        fig.add_shape(type="line", x0=52.5, y0=0, x1=52.5, y1=68,
                     line=dict(color=cl, width=1, dash="dot"), row=1, col=col)

    def agregar_zonas(fig, df_c, col, total, desde_derecha):
        if desde_derecha:
            zonas = [
                ("Saque corto",  88.5, 105,  0,    20.4),
                ("Centro area",  88.5, 105,  20.4, 47.6),
                ("Palo lejano",  88.5, 105,  47.6, 68),
                ("Frontal area", 78,   88.5, 13.6, 54.4),
                ("Fuera area",   52.5, 78,   0,    68),
            ]
        else:
            zonas = [
                ("Palo lejano",  88.5, 105,  0,    20.4),
                ("Centro area",  88.5, 105,  20.4, 47.6),
                ("Saque corto",  88.5, 105,  47.6, 68),
                ("Frontal area", 78,   88.5, 13.6, 54.4),
                ("Fuera area",   52.5, 78,   0,    68),
            ]
        for nombre, x0, x1, y0, y1 in zonas:
            n = len(df_c[
                (df_c["x_dest_m"] >= x0) & (df_c["x_dest_m"] < x1) &
                (df_c["y_dest_m"] >= y0) & (df_c["y_dest_m"] < y1)
            ])
            pct = n / total * 100 if total > 0 else 0
            fig.add_annotation(
                x=(x0+x1)/2, y=(y0+y1)/2,
                text=f"<b>{nombre}</b><br>{n} ({pct:.0f}%)",
                showarrow=False,
                font=dict(size=10, color="white"),
                bgcolor="rgba(0,0,0,0.55)",
                bordercolor="rgba(255,255,255,0.2)",
                borderwidth=1,
                row=1, col=col
            )

    # Dibujar campos
    campo_subplot(fig, 1)
    campo_subplot(fig, 2)

    # Puntos banda derecha
    if len(corners_der) > 0:
        fig.add_trace(go.Scatter(
            x=corners_der["x_dest_m"], y=corners_der["y_dest_m"],
            mode="markers",
            marker=dict(size=8, color="#F39C12", opacity=0.7,
                       line=dict(color="white", width=0.5)),
            name="Desde der",
            hovertemplate="x=%{x:.1f}m, y=%{y:.1f}m<extra></extra>"
        ), row=1, col=1)
        agregar_zonas(fig, corners_der, 1, len(corners_der), True)

    # Puntos banda izquierda
    if len(corners_izq) > 0:
        fig.add_trace(go.Scatter(
            x=corners_izq["x_dest_m"], y=corners_izq["y_dest_m"],
            mode="markers",
            marker=dict(size=8, color="#6BAED6", opacity=0.7,
                       line=dict(color="white", width=0.5)),
            name="Desde izq",
            hovertemplate="x=%{x:.1f}m, y=%{y:.1f}m<extra></extra>"
        ), row=1, col=2)
        agregar_zonas(fig, corners_izq, 2, len(corners_izq), False)

    fig.update_layout(
        title=dict(text=titulo, font=dict(size=13, color=COLORES["texto"])),
        plot_bgcolor=COLORES["fondo"],
        paper_bgcolor=COLORES["fondo"],
        font=dict(color=COLORES["texto"], family="Arial"),
        height=450,
        showlegend=False,
        margin=dict(l=10, r=10, t=70, b=20),
    )

    for col in [1, 2]:
        fig.update_xaxes(range=[50, 109], showgrid=False,
                        showticklabels=False, zeroline=False, row=1, col=col)
        fig.update_yaxes(range=[-2, 70], showgrid=False,
                        showticklabels=False, zeroline=False, row=1, col=col)

    return fig

# ============================================================
# FUNCIONES TAB ANÁLISIS DE PARTIDO
# ============================================================

def get_match_overview(match_id, df_liga, modelo_xg, scaler_xg):
    df_partido = df_liga[df_liga['match_id']==match_id].copy()
    if len(df_partido) == 0:
        return None

    # Buscar JSON
    json_path = None
    for directorio in _raw_match_dirs():
        if not directorio.exists():
            continue
        matches = list(directorio.glob(f"*{match_id}*"))
        if matches:
            json_path = matches[0]
            break

    meta = {}
    home_id, away_id = None, None
    score_ft, score_ht = {}, {}
    equipos_meta = {}

    if json_path:
        with open(json_path, 'r') as f:
            data = json.load(f)
        match_info = data.get('matchInfo', {})
        live_data  = data.get('liveData', {})
        match_det  = live_data.get('matchDetails', {})
        scores     = match_det.get('scores', {})
        score_ft   = scores.get('ft', {})
        score_ht   = scores.get('ht', {})
        for c in match_info.get('contestant', []):
            equipos_meta[c['id']] = {
                'name':     c.get('name',''),
                'short':    c.get('shortName', c.get('name','')),
                'position': c.get('position','')
            }
            if c.get('position')=='home': home_id = c['id']
            elif c.get('position')=='away': away_id = c['id']
        meta = {
            'descripcion': match_info.get('description',''),
            'fecha':       match_info.get('localDate', match_info.get('date',''))[:10],
            'competicion': match_info.get('competition',{}).get('name',''),
            'stage':       match_info.get('stage',{}).get('name',''),
            'jornada':     match_info.get('week',''),
        }
    else:
        row = df_partido.iloc[0]
        meta = {
            'descripcion': str(row.get('description','')),
            'fecha':       str(row.get('local_date',''))[:10],
            'competicion': str(row.get('competition_name','')),
            'stage':       '',
            'jornada':     str(row.get('week','')),
        }
        for eq_id in df_partido['contestant_id'].unique():
            nombre = df_partido[df_partido['contestant_id']==eq_id]['team_short'].iloc[0]
            equipos_meta[eq_id] = {'name': nombre, 'short': nombre, 'position': ''}

    # KPIs por equipo
    kpis_equipos = {}
    for eq_id, eq_info in equipos_meta.items():
        df_eq  = df_partido[df_partido['contestant_id']==eq_id].copy()
        df_riv = df_partido[df_partido['contestant_id']!=eq_id].copy()
        if len(df_eq) == 0:
            continue

        # Pases
        pases     = df_eq[df_eq['type_id']==1]
        pases_ok  = pases[pases['outcome']==1]
        precision = round(len(pases_ok)/len(pases)*100, 1) if len(pases)>0 else 0

        # Posesión
        pases_tot = len(df_partido[df_partido['type_id']==1])
        posesion  = round(len(pases)/pases_tot*100, 1) if pases_tot>0 else 50

        # Tiros y xG
        tiros = df_eq[df_eq['type_id'].isin([13,14,15,16]) & df_eq['x_m'].notna()].copy()
        xg = 0
        if len(tiros) > 0:
            xg_s = calcular_xg_df(tiros, modelo_xg, scaler_xg)
            xg = round(float(xg_s.sum()), 2) if len(xg_s)>0 else 0
        tiros_puerta = df_eq[df_eq['type_id'].isin([15,16]) & df_eq['x_m'].notna()]

        # Goles
        goles = len(df_eq[(df_eq['type_id']==16) & (df_eq['outcome']==1)])

        # PPDA
        acc_def      = df_eq[(df_eq['type_id'].isin([7,8,4])) & (df_eq['x_m']>52.5)]
        pases_riv_cp = df_riv[(df_riv['type_id']==1) & (df_riv['outcome']==1) & (df_riv['x_m']<52.5)]
        ppda = round(len(pases_riv_cp)/len(acc_def), 1) if len(acc_def)>0 else None

        # Duelos aéreos
        aereos    = df_eq[df_eq['type_id']==44]
        aereos_ok = aereos[aereos['outcome']==1]
        pct_aereos = round(len(aereos_ok)/len(aereos)*100, 1) if len(aereos)>0 else 0

        # Dribbles (Take On)
        takeons    = df_eq[df_eq['type_id']==3]
        takeons_ok = takeons[takeons['outcome']==1]
        pct_takeons = round(len(takeons_ok)/len(takeons)*100, 1) if len(takeons)>0 else 0

        # Recuperaciones
        recs       = df_eq[df_eq['type_id']==49]
        recs_altas = recs[recs['x_m']>60] if 'x_m' in recs.columns else pd.DataFrame()
        altura_rec = round(recs['x_m'].mean(), 1) if len(recs)>0 else 0

        formacion = _formation_name_from_df(df_eq)

        kpis_equipos[eq_id] = {
            'nombre':       eq_info['short'],
            'posicion':     eq_info.get('position',''),
            'goles':        goles,
            'xg':           xg,
            'tiros':        len(tiros),
            'tiros_puerta': len(tiros_puerta),
            'posesion':     posesion,
            'pases':        len(pases),
            'pases_ok':     len(pases_ok),
            'precision':    precision,
            'ppda':         ppda,
            'aereos':       len(aereos),
            'aereos_ok':    len(aereos_ok),
            'pct_aereos':   pct_aereos,
            'takeons':      len(takeons),
            'takeons_ok':   len(takeons_ok),
            'pct_takeons':  pct_takeons,
            'recs_altas':   len(recs_altas),
            'altura_rec':   altura_rec,
            'formacion':    formacion,
        }

    return {
        'match_id':  match_id,
        'home_id':   home_id,
        'away_id':   away_id,
        'score_ft':  score_ft,
        'score_ht':  score_ht,
        'meta':      meta,
        'equipos':   kpis_equipos,
    }



def get_formacion_ordenada(json_path, equipo_id, df_partido=None):
    """
    Extrae la alineación ordenada por línea usando typeId 34.
    Devuelve dict con listas por línea: {1: [nombres], 2: [...], 3: [...], 4: [...]}
    """
    desde_df = _formacion_ordenada_desde_df(df_partido, equipo_id)
    if desde_df is not None:
        return desde_df

    import json as json_mod
    with open(json_path, 'r') as f:
        data = json_mod.load(f)

    eventos = data['liveData']['event']

    for ev in eventos:
        if ev.get('typeId') != 34 or ev.get('contestantId') != equipo_id:
            continue

        quals = {q['qualifierId']: q.get('value', '') for q in ev.get('qualifier', [])}

        ids      = [x.strip() for x in quals.get(30, '').split(',')]
        dorsales = [x.strip() for x in quals.get(59, '').split(',')]
        lineas   = [x.strip() for x in quals.get(44, '').split(',')]
        pos_form = [x.strip() for x in quals.get(131, '').split(',')]

        # Cruzar IDs con nombres si tenemos df_partido
        nombres_map = {}
        if df_partido is not None:
            nombres_map = (df_partido[df_partido['contestant_id'] == equipo_id]
                          [['player_id', 'player_name']]
                          .drop_duplicates()
                          .set_index('player_id')['player_name']
                          .to_dict())

        # Solo titulares (pos_form != 0)
        por_linea = {1: [], 2: [], 3: [], 4: []}
        for pid, dor, lin, pos in zip(ids, dorsales, lineas, pos_form):
            if pos == '0':
                continue
            try:
                l = int(lin)
            except:
                continue
            if l not in por_linea:
                continue
            nombre = nombres_map.get(pid, f'#{dor}')
            # Nombre corto: apellido solamente
            nombre_corto = nombre.split()[-1] if nombre and nombre != f'#{dor}' else f'#{dor}'
            por_linea[l].append(nombre_corto)

        return por_linea

    return {1: [], 2: [], 3: [], 4: []}


def get_kpis_buildup_v2(df_partido, equipo_id):
    df_eq = df_partido[df_partido['contestant_id']==equipo_id].copy()
    if len(df_eq) == 0:
        return {}

    pases = df_eq[df_eq['type_id']==1].copy()
    pases_dest = pases[pases['x_dest_m'].notna() & pases['y_dest_m'].notna()].copy()
    pases_ok   = pases[pases['outcome']==1]

    # Posesión
    pases_tot = len(df_partido[df_partido['type_id']==1])
    posesion  = round(len(pases)/pases_tot*100, 1) if pases_tot>0 else 50

    # Longitud media y % largos
    if len(pases_dest) > 0:
        pases_dest['dist'] = np.sqrt(
            (pases_dest['x_dest_m']-pases_dest['x_m'])**2 +
            (pases_dest['y_dest_m']-pases_dest['y_m'])**2
        )
        long_media = round(pases_dest['dist'].mean(), 1)
        pct_largos = round((pases_dest['dist']>32).sum()/len(pases_dest)*100, 1)
    else:
        long_media = 0
        pct_largos = 0

    # Metros progresados — pases + carries con Δx > 0
    pases_prog_dest = pases_dest[pases_dest['outcome']==1].copy()
    if len(pases_prog_dest) > 0:
        pases_prog_dest['delta_x'] = pases_prog_dest['x_dest_m'] - pases_prog_dest['x_m']
        metros_pases = pases_prog_dest[pases_prog_dest['delta_x']>0]['delta_x'].sum()
    else:
        metros_pases = 0

    carries = df_eq[
        (df_eq['type_id']==43) &
        (df_eq['x_m'].notna()) &
        (df_eq['x_dest_m'].notna()) &
        (df_eq['outcome']==1)
    ].copy()
    if len(carries) > 0:
        carries['delta_x'] = carries['x_dest_m'] - carries['x_m']
        metros_carries = carries[carries['delta_x']>0]['delta_x'].sum()
    else:
        metros_carries = 0

    metros_prog = round(metros_pases + metros_carries, 0)

    # Velocidad progresión
    if len(pases_prog_dest) > 0:
        prog_fwd = pases_prog_dest[pases_prog_dest['delta_x']>0]
        vel_prog = round(prog_fwd['delta_x'].mean(), 1) if len(prog_fwd)>0 else 0
    else:
        vel_prog = 0

    # Secuencias largas
    pases_sorted = pases.sort_values(['period_id','time_min']).copy()
    secuencias = []
    sec_actual = 0
    for _, p in pases_sorted.iterrows():
        if p['outcome']==1:
            sec_actual += 1
        else:
            if sec_actual > 0:
                secuencias.append(sec_actual)
            sec_actual = 0
    if sec_actual > 0:
        secuencias.append(sec_actual)

    sec_largas = len([s for s in secuencias if s>=10])
    sec_media  = round(np.mean(secuencias), 1) if secuencias else 0

    return {
        'posesion':        posesion,
        'pct_precision':   round(len(pases_ok)/len(pases)*100,1) if len(pases)>0 else 0,
        'long_media_pase': long_media,
        'pct_largos':      pct_largos,
        'metros_prog':     int(metros_prog),
        'vel_progresion':  vel_prog,
        'sec_largas':      sec_largas,
        'sec_media':       sec_media,
        'n_pases':         len(pases),
    }


def get_kpis_creacion_v2(df_partido, equipo_id):
    df_eq  = df_partido[df_partido['contestant_id']==equipo_id].copy()
    df_riv = df_partido[df_partido['contestant_id']!=equipo_id].copy()
    if len(df_eq) == 0:
        return {}

    pases      = df_eq[df_eq['type_id']==1].copy()
    pases_dest = pases[pases['x_dest_m'].notna() & pases['y_dest_m'].notna()].copy()

    # Pases progresivos
    if len(pases_dest) > 0:
        pases_dest['delta_x'] = pases_dest['x_dest_m'] - pases_dest['x_m']
        prog     = pases_dest[pases_dest['delta_x']>=10]
        prog_ok  = prog[prog['outcome']==1]
        pct_prog = round(len(prog_ok)/len(prog)*100,1) if len(prog)>0 else 0
    else:
        prog = prog_ok = pd.DataFrame()
        pct_prog = 0

    # Centros
    if 'Cross' in df_eq.columns:
        centros    = df_eq[(df_eq['type_id']==1) &
                          (df_eq['Cross'].astype(str).str.lower()=='si')]
        centros_ok = centros[centros['outcome']==1]
    else:
        centros = centros_ok = pd.DataFrame()

    # Zona 14
    zona14 = df_eq[
        (df_eq['type_id']==1) &
        (df_eq['x_m']>75) & (df_eq['x_m']<=88.5) &
        (df_eq['y_m'].between(20,48)) &
        (df_eq['outcome']==1)
    ]

    # Entradas último tercio
    entradas_ut = pases_dest[
        (pases_dest['x_m']<70) & (pases_dest['x_dest_m']>=70)
    ] if len(pases_dest)>0 else pd.DataFrame()
    entradas_ut_ok = entradas_ut[entradas_ut['outcome']==1] if len(entradas_ut)>0 else pd.DataFrame()

    # Entradas área
    entradas_area = pases_dest[
        (pases_dest['x_dest_m']>88.5) &
        (pases_dest['y_dest_m'].between(13.6,54.4))
    ] if len(pases_dest)>0 else pd.DataFrame()

    # Ratio banda/centro
    ev_of = df_eq[(df_eq['x_m']>35) & df_eq['type_id'].isin([1,43,3])]
    if len(ev_of)>0:
        banda  = ev_of[(ev_of['y_m']<20.4)|(ev_of['y_m']>47.6)]
        centro = ev_of[(ev_of['y_m']>=20.4)&(ev_of['y_m']<=47.6)]
        ratio_bc = round(len(banda)/len(centro),2) if len(centro)>0 else 0
    else:
        ratio_bc = 0

    # Origen ocasiones — simplificado
    tiros = df_eq[df_eq['type_id'].isin([13,14,15,16]) & df_eq['x_m'].notna()].copy()
    if 'time_sec' in tiros.columns:
        tiros['ts'] = tiros['time_min']*60 + tiros['time_sec'].fillna(0)
    else:
        tiros['ts'] = tiros['time_min']*60

    recs = df_eq[df_eq['type_id']==49].copy()
    if 'time_sec' in recs.columns:
        recs['ts'] = recs['time_min']*60 + recs['time_sec'].fillna(0)
    else:
        recs['ts'] = recs['time_min']*60

    origen = {'transicion':0, 'abp':0, 'posicional':0}
    for _, tiro in tiros.iterrows():
        t = tiro['ts']
        # Transición — recuperación en 10s previos
        recs_prev = recs[(recs['ts']>=t-10) & (recs['ts']<=t)]
        # ABP — free kick tomado
        es_abp = False
        if 'Free kick taken' in tiro.index:
            es_abp = str(tiro.get('Free kick taken','')).lower()=='si'

        if es_abp:
            origen['abp'] += 1
        elif len(recs_prev) > 0:
            origen['transicion'] += 1
        else:
            origen['posicional'] += 1

    n_t = len(tiros)

    return {
        'pases_prog':      len(prog),
        'pases_prog_ok':   len(prog_ok),
        'pct_prog':        pct_prog,
        'centros':         len(centros),
        'centros_ok':      len(centros_ok),
        'zona14':          len(zona14),
        'entradas_ut':     len(entradas_ut),
        'entradas_ut_ok':  len(entradas_ut_ok),
        'entradas_area':   len(entradas_area),
        'ratio_bc':        ratio_bc,
        'origen_trans':    round(origen['transicion']/n_t*100,1) if n_t>0 else 0,
        'origen_abp':      round(origen['abp']/n_t*100,1) if n_t>0 else 0,
        'origen_posic':    round(origen['posicional']/n_t*100,1) if n_t>0 else 0,
    }


def get_kpis_finalizacion_v2(df_partido, equipo_id, modelo_xg, scaler_xg):
    df_eq = df_partido[df_partido['contestant_id']==equipo_id].copy()
    if len(df_eq) == 0:
        return {}

    tiros        = df_eq[df_eq['type_id'].isin([13,14,15,16]) & df_eq['x_m'].notna()].copy()
    tiros_puerta = df_eq[df_eq['type_id'].isin([15,16]) & df_eq['x_m'].notna()]
    goles        = df_eq[(df_eq['type_id']==16) & (df_eq['outcome']==1)]

    xg = 0
    if len(tiros) > 0:
        xg_s = calcular_xg_df(tiros, modelo_xg, scaler_xg)
        xg   = round(float(xg_s.sum()), 2) if len(xg_s)>0 else 0

    xg_por_tiro = round(xg/len(tiros), 3) if len(tiros)>0 else 0

    tiros_area = tiros[
        (tiros['x_m']>88.5) & (tiros['y_m'].between(13.6,54.4))
    ]
    pct_tiros_area = round(len(tiros_area)/len(tiros)*100,1) if len(tiros)>0 else 0

    tiros['dist'] = np.sqrt((105-tiros['x_m'])**2 + (34-tiros['y_m'])**2)
    dist_media = round(tiros['dist'].mean(), 1) if len(tiros)>0 else 0

    # Cabezazos
    tiros_cabeza = tiros[tiros['Head'].astype(str).str.lower()=='si'] if 'Head' in tiros.columns else pd.DataFrame()

    # Big chances
    big_chances = tiros[tiros['Big Chance'].astype(str).str.lower()=='si'] if 'Big Chance' in tiros.columns else pd.DataFrame()
    bc_convertidas = big_chances[big_chances['type_id']==16] if len(big_chances)>0 else pd.DataFrame()

    return {
        'goles':           len(goles),
        'xg':              xg,
        'tiros':           len(tiros),
        'tiros_puerta':    len(tiros_puerta),
        'xg_por_tiro':     xg_por_tiro,
        'pct_tiros_area':  pct_tiros_area,
        'dist_media':      dist_media,
        'tiros_cabeza':    len(tiros_cabeza),
        'big_chances':     len(big_chances),
        'bc_convertidas':  len(bc_convertidas),
    }


def get_kpis_defensiva(df_partido, equipo_id, modelo_xg, scaler_xg):
    """KPIs defensivos para un partido específico."""
    df_eq  = df_partido[df_partido['contestant_id']==equipo_id].copy()
    df_riv = df_partido[df_partido['contestant_id']!=equipo_id].copy()

    if len(df_eq) == 0:
        return {}

    # PPDA
    acc_def      = df_eq[(df_eq['type_id'].isin([7,8,4])) & (df_eq['x_m']>52.5)]
    pases_riv_cp = df_riv[(df_riv['type_id']==1) & (df_riv['outcome']==1) & (df_riv['x_m']<52.5)]
    ppda = round(len(pases_riv_cp)/len(acc_def), 1) if len(acc_def)>0 else None

    # Recuperaciones
    recs       = df_eq[df_eq['type_id']==49]
    recs_altas = recs[recs['x_m']>60] if 'x_m' in recs.columns else pd.DataFrame()
    altura_rec = round(recs['x_m'].mean(), 1) if len(recs)>0 else 0

    # xG concedido
    tiros_riv = df_riv[df_riv['type_id'].isin([13,14,15,16]) & df_riv['x_m'].notna()].copy()
    xg_conc = 0
    if len(tiros_riv) > 0:
        xg_s = calcular_xg_df(tiros_riv, modelo_xg, scaler_xg)
        xg_conc = round(float(xg_s.sum()), 2) if len(xg_s)>0 else 0

    xg_conc_por_tiro = round(xg_conc/len(tiros_riv), 3) if len(tiros_riv)>0 else 0

    # Toques rival en área
    toques_riv_area = df_riv[
        (df_riv['x_m']>88.5) &
        (df_riv['y_m'].between(13.6,54.4)) &
        (df_riv['type_id'].isin([1,43,3]))
    ]

    # Intercepciones y tackles
    intercepciones = df_eq[df_eq['type_id']==8]
    tackles        = df_eq[df_eq['type_id']==7]
    tackles_ok     = tackles[tackles['outcome']==1]

    # Despejes
    despejes = df_eq[df_eq['type_id']==12]

    return {
        'ppda':             ppda,
        'recs_totales':     len(recs),
        'recs_altas':       len(recs_altas),
        'altura_rec':       altura_rec,
        'xg_concedido':     xg_conc,
        'xg_conc_por_tiro': xg_conc_por_tiro,
        'toques_riv_area':  len(toques_riv_area),
        'intercepciones':   len(intercepciones),
        'tackles':          len(tackles),
        'tackles_ok':       len(tackles_ok),
        'despejes':         len(despejes),
    }


def get_kpis_transiciones(df_partido, equipo_id, modelo_xg, scaler_xg):
    """KPIs de transiciones para un partido específico."""
    df_eq  = df_partido[df_partido['contestant_id']==equipo_id].copy()
    df_riv = df_partido[df_partido['contestant_id']!=equipo_id].copy()

    if len(df_eq) == 0:
        return {}

    VENTANA = 15  # segundos

    # Preparar timestamps
    for df in [df_eq, df_riv]:
        if 'time_sec' in df.columns:
            df['ts'] = df['time_min'] * 60 + df['time_sec'].fillna(0)
        else:
            df['ts'] = df['time_min'] * 60

    def _nearest_previous_action(shot_ts, actions):
        if actions.empty:
            return None
        diffs = shot_ts - actions['ts']
        candidates = actions[(diffs > 0) & (diffs <= VENTANA)].copy()
        if candidates.empty:
            return None
        candidates['_diff'] = shot_ts - candidates['ts']
        return candidates.sort_values('_diff').iloc[0]

    def _nearest_previous_action(shot_ts, actions):
        if actions.empty:
            return None
        diffs = shot_ts - actions['ts']
        candidates = actions[(diffs > 0) & (diffs <= VENTANA)].copy()
        if candidates.empty:
            return None
        candidates['_diff'] = shot_ts - candidates['ts']
        return candidates.sort_values('_diff').iloc[0]

    # ── Transición OFENSIVA — xG generado tras recuperación ──
    recs_eq    = df_eq[df_eq['type_id']==49].copy()
    tiros_eq   = df_eq[df_eq['type_id'].isin([13,14,15,16]) & df_eq['x_m'].notna()].copy()

    xg_trans = 0
    tiros_trans = []
    vel_trans_list = []

    if len(tiros_eq) > 0:
        xg_s = calcular_xg_df(tiros_eq, modelo_xg, scaler_xg)
        tiros_eq['xg'] = xg_s.reindex(tiros_eq.index).fillna(0)

    for _, tiro in tiros_eq.sort_values('ts').iterrows():
        rec = _nearest_previous_action(tiro['ts'], recs_eq)
        if rec is None:
            continue
        xg_trans += tiro.get('xg', 0)
        tiros_trans.append(tiro)
        vel_trans_list.append(tiro['ts'] - rec['ts'])

    vel_media = round(np.mean(vel_trans_list), 1) if vel_trans_list else np.nan

    # Recoveries → tiro: tiros únicos asociados a una recuperación previa cercana.
    recs_con_tiro = len(tiros_trans)
    pct_recs_tiro = round(recs_con_tiro/len(recs_eq)*100, 1) if len(recs_eq)>0 else 0

    # ── Transición DEFENSIVA — xG concedido post-pérdida ─────
    perdidas_eq = df_eq[
        (df_eq['type_id'].isin([1,43,3])) &
        (df_eq['outcome']==0)
    ].copy()
    tiros_riv   = df_riv[df_riv['type_id'].isin([13,14,15,16]) & df_riv['x_m'].notna()].copy()

    if len(tiros_riv) > 0:
        xg_s_riv = calcular_xg_df(tiros_riv, modelo_xg, scaler_xg)
        tiros_riv['xg'] = xg_s_riv.reindex(tiros_riv.index).fillna(0)

    xg_post_perd = 0
    n_perd_pelig = 0
    tiros_post_perd = []
    perdidas_asociadas = set()

    for _, tiro in tiros_riv.sort_values('ts').iterrows():
        perd = _nearest_previous_action(tiro['ts'], perdidas_eq)
        if perd is None:
            continue
        xg_post_perd += tiro.get('xg', 0)
        tiros_post_perd.append(tiro)
        perdidas_asociadas.add(perd.name)

    n_perd_pelig = len(perdidas_asociadas)
    pct_perd_pelig = round(n_perd_pelig/len(perdidas_eq)*100, 1) if len(perdidas_eq)>0 else 0

    # Faltas tácticas — faltas en campo rival
    faltas_tac = df_eq[
        (df_eq['type_id']==4) &
        (df_eq['x_m']>52.5)
    ]

    return {
        'xg_trans':        round(xg_trans, 3),
        'tiros_trans':     len(tiros_trans),
        'vel_trans':       vel_media,
        'recs_con_tiro':   recs_con_tiro,
        'pct_recs_tiro':   pct_recs_tiro,
        'xg_post_perd':    round(xg_post_perd, 3),
        'tiros_post_perd': len(tiros_post_perd),
        'n_perd_pelig':    n_perd_pelig,
        'pct_perd_pelig':  pct_perd_pelig,
        'faltas_tacticas': len(faltas_tac),
    }


def get_game_state_timeline(overview, eventos_home, eventos_away):
    """Línea de tiempo de eventos clave del partido."""
    home_id     = overview['home_id']
    away_id     = overview['away_id']
    equipos     = overview['equipos']
    nombre_home = equipos.get(home_id,{}).get('nombre','Local')
    nombre_away = equipos.get(away_id,{}).get('nombre','Visitante')

    eventos_timeline = []

    # Goles — desde eventos_home que tiene todos
    for g in sorted(eventos_home['goles'], key=lambda x: x['minuto']):
        eq_nombre = nombre_home if g['equipo_id']==home_id else nombre_away
        eventos_timeline.append({
            'minuto':  g['minuto'],
            'tipo':    'gol',
            'texto':   f"⚽ {g['minuto']}' {g['jugador'].split()[-1]} ({eq_nombre})",
            'equipo':  'home' if g['equipo_id']==home_id else 'away',
        })

    # Sustituciones home
    subs_dict_home = {}
    for s in eventos_home['sustituciones']:
        m = s['minuto']
        if m not in subs_dict_home:
            subs_dict_home[m] = {}
        subs_dict_home[m][s['tipo']] = s['jugador'].split()[-1]
    for m, d in subs_dict_home.items():
        eventos_timeline.append({
            'minuto': m,
            'tipo':   'sub',
            'texto':  f"🔄 {m}' {nombre_home}: ⬇{d.get('sale','?')} ⬆{d.get('entra','?')}",
            'equipo': 'home',
        })

    # Sustituciones away
    subs_dict_away = {}
    for s in eventos_away['sustituciones']:
        m = s['minuto']
        if m not in subs_dict_away:
            subs_dict_away[m] = {}
        subs_dict_away[m][s['tipo']] = s['jugador'].split()[-1]
    for m, d in subs_dict_away.items():
        eventos_timeline.append({
            'minuto': m,
            'tipo':   'sub',
            'texto':  f"🔄 {m}' {nombre_away}: ⬇{d.get('sale','?')} ⬆{d.get('entra','?')}",
            'equipo': 'away',
        })

    return sorted(eventos_timeline, key=lambda x: x['minuto'])


def plot_match_header(overview, eventos_home, eventos_away, form_home=None, form_away=None):
    FONDO = "#0F172A"
    TEXTO = "#F8FAFC"

    home_id  = overview['home_id']
    away_id  = overview['away_id']
    equipos  = overview['equipos']
    meta     = overview['meta']
    score    = overview['score_ft']
    score_ht = overview['score_ht']

    home = equipos.get(home_id, {})
    away = equipos.get(away_id, {})
    nombre_home = home.get('nombre', 'Local')
    nombre_away = away.get('nombre', 'Visitante')
    goles_home  = score.get('home', 0)
    goles_away  = score.get('away', 0)

    todos_goles = eventos_home['goles']
    gol_home = [f"⚽ {g['jugador'].split()[-1]} {g['minuto']}'"
                for g in todos_goles if g['equipo_id']==home_id]
    gol_away = [f"⚽ {g['jugador'].split()[-1]} {g['minuto']}'"
                for g in todos_goles if g['equipo_id']==away_id]

    def get_subs(eventos):
        subs_dict = {}
        for s in sorted(eventos['sustituciones'], key=lambda x: x['minuto']):
            m = s['minuto']
            if m not in subs_dict:
                subs_dict[m] = {}
            subs_dict[m][s['tipo']] = s['jugador'].split()[-1]
        return [f"{m}' ⬇{d.get('sale','?')} ⬆{d.get('entra','?')}"
                for m, d in sorted(subs_dict.items())]

    subs_home = get_subs(eventos_home)
    subs_away = get_subs(eventos_away)
    tit_home  = sorted(eventos_home['titulares'])
    tit_away  = sorted(eventos_away['titulares'])

    from plotly.subplots import make_subplots
    fig = make_subplots(
        rows=1, cols=3,
        column_widths=[0.35, 0.30, 0.35],
        specs=[[{"type":"table"},{"type":"table"},{"type":"table"}]]
    )

    # Columna izquierda — Local
    fig.add_trace(go.Table(
        header=dict(
            values=[f'<b>{nombre_home}</b>'],
            fill_color='#1E3A5F',
            font=dict(color=TEXTO, size=14),
            height=36, line_color='rgba(255,255,255,0.1)',
        ),
        cells=dict(
            values=[[
                f"<b>Formación: {home.get('formacion','?')}</b>",
                "─── Titulares ───",
                *[f"  {t}" for t in tit_home],
                "─── Goles ───",
                *([f"  {g}" for g in gol_home] if gol_home else ["  —"]),
                "─── Sustituciones ───",
                *([f"  {s}" for s in subs_home] if subs_home else ["  —"]),
            ]],
            fill_color='rgba(30,58,95,0.3)',
            font=dict(color=TEXTO, size=11),
            line_color='rgba(255,255,255,0.05)',
            height=24, align='left',
        )
    ), row=1, col=1)

    # Columna central — Estadísticas
    def fmt(v_home, v_away, mejor='mayor'):
        try:
            vh = float(str(v_home).replace('%','').replace('m','').replace('s','').replace('—','0'))
            va = float(str(v_away).replace('%','').replace('m','').replace('s','').replace('—','0'))
            sh = " ✓" if (vh>va if mejor=='mayor' else vh<va) else ""
            sa = " ✓" if (va>vh if mejor=='mayor' else va<vh) else ""
        except:
            sh = sa = ""
        return f"{v_home}{sh}", f"{v_away}{sa}"

    stats = [
        ("xG",              fmt(f"{home.get('xg',0):.2f}",         f"{away.get('xg',0):.2f}")),
        ("Tiros",           fmt(home.get('tiros',0),                 away.get('tiros',0))),
        ("Tiros a puerta",  fmt(home.get('tiros_puerta',0),          away.get('tiros_puerta',0))),
        ("Posesión",        fmt(f"{home.get('posesion',0):.0f}%",   f"{away.get('posesion',0):.0f}%")),
        ("Pases",           fmt(home.get('pases',0),                 away.get('pases',0))),
        ("Precisión pase",  fmt(f"{home.get('precision',0):.0f}%",  f"{away.get('precision',0):.0f}%")),
        ("PPDA",            fmt(f"{home.get('ppda',0):.1f}" if home.get('ppda') else '—',
                                f"{away.get('ppda',0):.1f}" if away.get('ppda') else '—',
                                mejor='menor')),
        ("Duelos aéreos %", fmt(f"{home.get('pct_aereos',0):.0f}%", f"{away.get('pct_aereos',0):.0f}%")),
        ("Dribbles compl.", fmt(f"{home.get('takeons_ok',0)}/{home.get('takeons',0)}",
                                f"{away.get('takeons_ok',0)}/{away.get('takeons',0)}")),
        ("Rec. altas",      fmt(home.get('recs_altas',0),            away.get('recs_altas',0))),
        ("Altura rec. (m)", fmt(f"{home.get('altura_rec',0):.1f}",  f"{away.get('altura_rec',0):.1f}")),
    ]

    ht_str = f"HT: {score_ht.get('home',0)}-{score_ht.get('away',0)}"

    stats_rows = [
        meta.get('competicion',''),
        meta.get('stage',''),
        meta.get('fecha',''),
        f"<b>{nombre_home}</b>",
        f"<b>{goles_home} — {goles_away}</b>",
        f"<b>{nombre_away}</b>",
        ht_str,
        "──────────",
        *[f"{vh}  {lbl}  {va}" for lbl,(vh,va) in stats],
    ]

    fig.add_trace(go.Table(
        header=dict(
            values=['<b>Estadísticas</b>'],
            fill_color='#0F172A',
            font=dict(color=TEXTO, size=13),
            height=36, line_color='rgba(255,255,255,0.1)',
        ),
        cells=dict(
            values=[stats_rows],
            fill_color='rgba(0,0,0,0.2)',
            font=dict(color=TEXTO, size=12),
            line_color='rgba(255,255,255,0.05)',
            height=28, align='center',
        )
    ), row=1, col=2)

    # Columna derecha — Visitante
    fig.add_trace(go.Table(
        header=dict(
            values=[f'<b>{nombre_away}</b>'],
            fill_color='#8B1A1A',
            font=dict(color=TEXTO, size=14),
            height=36, line_color='rgba(255,255,255,0.1)',
        ),
        cells=dict(
            values=[[
                f"<b>Formación: {away.get('formacion','?')}</b>",
                "─── Titulares ───",
                *[f"  {t}" for t in tit_away],
                "─── Goles ───",
                *([f"  {g}" for g in gol_away] if gol_away else ["  —"]),
                "─── Sustituciones ───",
                *([f"  {s}" for s in subs_away] if subs_away else ["  —"]),
            ]],
            fill_color='rgba(139,26,26,0.2)',
            font=dict(color=TEXTO, size=11),
            line_color='rgba(255,255,255,0.05)',
            height=24, align='left',
        )
    ), row=1, col=3)

    fig.update_layout(
        paper_bgcolor=FONDO,
        font=dict(color=TEXTO, family='Arial'),
        height=650,
        margin=dict(l=10, r=10, t=10, b=10),
    )
    return fig


def plot_pn_partido(df_fuente, equipo_id, match_id, titulo=None):
    """Passing network para un partido individual — umbrales bajos."""
    df_eq = df_fuente[
        (df_fuente['contestant_id']==equipo_id) &
        (df_fuente['match_id']==match_id)
    ].copy()

    if len(df_eq) == 0:
        return go.Figure()

    # Titulares — top 11 por eventos en primer tiempo
    df_p1 = df_eq[df_eq['period_id']==1]
    top11 = df_p1.groupby('player_name')['type_id'].count().nlargest(11).index.tolist()

    # Pases entre titulares
    pases = df_eq[
        (df_eq['type_id']==1) & (df_eq['outcome']==1) &
        (df_eq['player_name'].isin(top11)) &
        (df_eq['x_m'].notna()) & (df_eq['y_m'].notna())
    ].copy()

    if len(pases) == 0:
        return go.Figure()

    sort_cols = ['period_id','time_min']
    if 'time_sec' in pases.columns:
        sort_cols.append('time_sec')
    pases = pases.sort_values(sort_cols).copy()
    pases['receptor'] = pases['player_name'].shift(-1)
    pases['receptor_match'] = pases['match_id'].shift(-1)
    pases = pases[
        (pases['receptor_match']==pases['match_id']) &
        (pases['receptor'].isin(top11)) &
        (pases['receptor']!=pases['player_name']) &
        (pases['receptor'].notna())
    ].copy()

    # Posición media
    pos = df_eq[df_eq['player_name'].isin(top11)].groupby('player_name').agg(
        x_medio=('x_m','mean'),
        y_medio=('y_m','mean'),
        n=('type_id','count')
    ).reset_index()
    pos = pos[pos['x_medio']>5].copy()

    # Conexiones — umbral mínimo 3 pases
    conn = pases.groupby(['player_name','receptor']).size().reset_index(name='n_pases')
    conn = conn[conn['n_pases'] >= 3].copy()

    # Nombres cortos
    nombres = {pid: str(pid).strip().split()[-1] for pid in top11}

    FONDO = "#0F172A"
    TEXTO = "#F8FAFC"

    fig = go.Figure()
    dibujar_campo_completo(fig)

    # Conexiones
    max_n = conn['n_pases'].max() if len(conn)>0 else 1
    for _, c in conn.iterrows():
        orig = pos[pos['player_name']==c['player_name']]
        dest = pos[pos['player_name']==c['receptor']]
        if len(orig)==0 or len(dest)==0:
            continue
        grosor   = (c['n_pases']/max_n)*8 + 0.5
        opacidad = 0.2 + (c['n_pases']/max_n)*0.7
        fig.add_trace(go.Scatter(
            x=[orig['x_medio'].iloc[0], dest['x_medio'].iloc[0], None],
            y=[orig['y_medio'].iloc[0], dest['y_medio'].iloc[0], None],
            mode='lines',
            line=dict(width=grosor, color=f"rgba(255,255,255,{opacidad:.2f})"),
            showlegend=False, hoverinfo='skip'
        ))

    # Nodos
    recepciones = pases.groupby('receptor').size().reset_index(name='rec')
    recepciones.columns = ['player_name','rec']
    pos = pos.merge(recepciones, on='player_name', how='left')
    pos['rec'] = pos['rec'].fillna(1)
    max_rec = pos['rec'].max()
    tamanos = ((pos['rec']/max_rec)*30+8).tolist()
    labels  = [nombres.get(p, str(p)[:8]) for p in pos['player_name']]

    fig.add_trace(go.Scatter(
        x=pos['x_medio'].tolist(),
        y=pos['y_medio'].tolist(),
        mode='markers+text',
        marker=dict(size=tamanos, color=COLORES.get('rival','#E74C3C'),
                   line=dict(color='white',width=2), opacity=0.9),
        text=labels, textposition='top center',
        textfont=dict(size=9, color=TEXTO),
        showlegend=False,
        hovertemplate='%{text}<extra></extra>'
    ))

    fig.update_layout(
        title=dict(text=titulo or 'Passing network',
                  font=dict(size=14, color=TEXTO)),
        plot_bgcolor=FONDO, paper_bgcolor=FONDO,
        font=dict(color=TEXTO),
        height=400, autosize=True, showlegend=False,
        xaxis=dict(range=[-4,109], showgrid=False,
                  zeroline=False, showticklabels=False),
        yaxis=dict(range=[-2,70], showgrid=False,
                  zeroline=False, showticklabels=False),
        margin=dict(l=10,r=10,t=60,b=10),
    )
    return fig


def plot_pases_buildup(df_partido, equipo_id, titulo=None):
    """
    Mapa de pases desde campo propio (x<52.5).
    Muestra origen y destino — cómo progresa el equipo.
    Verde = completado, Rojo = fallado.
    """
    FONDO = "#0F172A"
    TEXTO = "#F8FAFC"

    nombre = df_partido[df_partido['contestant_id']==equipo_id]['team_short'].iloc[0]
    if titulo is None:
        titulo = f"Progresión desde campo propio — {nombre}"

    df_eq = df_partido[
        (df_partido['contestant_id']==equipo_id) &
        (df_partido['type_id']==1) &
        (df_partido['x_m'].notna()) &
        (df_partido['x_m'] < 52.5) &
        (df_partido['x_dest_m'].notna()) &
        (df_partido['y_dest_m'].notna())
    ].copy()

    if len(df_eq) == 0:
        return go.Figure()

    n_total = len(df_eq)
    n_ok    = (df_eq['outcome']==1).sum()

    # Separar pases cortos (<20m) y largos (>20m) para claridad visual
    df_eq['dist'] = np.sqrt(
        (df_eq['x_dest_m']-df_eq['x_m'])**2 +
        (df_eq['y_dest_m']-df_eq['y_m'])**2
    )
    df_cortos = df_eq[df_eq['dist'] <= 20]
    df_largos = df_eq[df_eq['dist'] > 20]

    fig = go.Figure()

    # Campo completo
    cl = "rgba(255,255,255,0.3)"
    fig.add_shape(type="rect", x0=0, y0=0, x1=105, y1=68,
                 line=dict(color=cl, width=1.5))
    fig.add_shape(type="line", x0=52.5, y0=0, x1=52.5, y1=68,
                 line=dict(color=cl, width=1.5))
    fig.add_shape(type="rect", x0=0, y0=13.84, x1=16.5, y1=54.16,
                 line=dict(color=cl, width=1.5))
    fig.add_shape(type="rect", x0=0, y0=24.84, x1=5.5, y1=43.16,
                 line=dict(color=cl, width=1.5))
    fig.add_shape(type="rect", x0=-2, y0=30.34, x1=0, y1=37.66,
                 line=dict(color=cl, width=2))
    fig.add_shape(type="rect", x0=88.5, y0=13.84, x1=105, y1=54.16,
                 line=dict(color=cl, width=1.5))
    fig.add_shape(type="rect", x0=105, y0=30.34, x1=107, y1=37.66,
                 line=dict(color=cl, width=2))

    # Línea de campo propio
    fig.add_shape(type="line", x0=52.5, y0=0, x1=52.5, y1=68,
                 line=dict(color="rgba(255,255,0,0.3)", width=1, dash="dot"))

    # Pases cortos — más transparentes
    for _, pase in df_cortos.iterrows():
        completado = pase['outcome'] == 1
        color = "rgba(39,174,96,0.25)" if completado else "rgba(231,76,60,0.25)"
        fig.add_trace(go.Scatter(
            x=[pase['x_m'], pase['x_dest_m'], None],
            y=[pase['y_m'], pase['y_dest_m'], None],
            mode='lines',
            line=dict(color=color, width=1),
            showlegend=False, hoverinfo='skip'
        ))

    # Pases largos — más visibles
    for _, pase in df_largos.iterrows():
        completado = pase['outcome'] == 1
        color = "rgba(39,174,96,0.7)" if completado else "rgba(231,76,60,0.7)"
        fig.add_trace(go.Scatter(
            x=[pase['x_m'], pase['x_dest_m'], None],
            y=[pase['y_m'], pase['y_dest_m'], None],
            mode='lines',
            line=dict(color=color, width=2),
            showlegend=False, hoverinfo='skip'
        ))
        # Punto destino
        fig.add_trace(go.Scatter(
            x=[pase['x_dest_m']], y=[pase['y_dest_m']],
            mode='markers',
            marker=dict(size=6, color=color,
                       line=dict(color='white', width=0.5)),
            showlegend=False,
            hovertemplate=(
                f"{'✓' if completado else '✗'} "
                f"Dist: {pase['dist']:.0f}m<extra></extra>"
            )
        ))

    # Leyenda
    for color, label in [
        ("rgba(39,174,96,0.9)", f"Completado ({n_ok})"),
        ("rgba(231,76,60,0.9)", f"Fallado ({n_total-n_ok})"),
    ]:
        fig.add_trace(go.Scatter(
            x=[None], y=[None], mode='markers',
            marker=dict(size=10, color=color), name=label
        ))

    # Stats
    dist_media = df_eq['dist'].mean()
    pct_largos = len(df_largos)/n_total*100

    fig.add_annotation(
        x=80, y=5,
        text=f"Total: {n_total} | Precisión: {n_ok/n_total*100:.0f}% | "
             f"Dist. media: {dist_media:.0f}m | Largos: {pct_largos:.0f}%",
        showarrow=False,
        font=dict(size=10, color=TEXTO),
        bgcolor="rgba(0,0,0,0.5)",
        bordercolor="rgba(255,255,255,0.2)",
        borderwidth=1
    )

    fig.update_layout(
        title=dict(text=titulo, font=dict(size=13, color=TEXTO)),
        plot_bgcolor=FONDO, paper_bgcolor=FONDO,
        font=dict(color=TEXTO, family='Arial'),
        height=420, width=750,
        showlegend=True,
        legend=dict(x=0.65, y=0.02,
                   bgcolor='rgba(0,0,0,0.4)',
                   font=dict(size=10, color=TEXTO)),
        xaxis=dict(range=[-4,109], showgrid=False,
                  zeroline=False, showticklabels=False),
        yaxis=dict(range=[-2,70], showgrid=False,
                  zeroline=False, showticklabels=False),
        margin=dict(l=10, r=10, t=50, b=10),
    )
    return fig


def plot_distribucion_portero_json(json_path, equipo_id, df_partido, titulo=None):
    """
    Mapa de distribución del portero — saques de puerta desde JSON.
    Incluye qualifiers 124 (Goal Kick), 198 (GK hoof), 199 (Gk kick from hands).
    """
    FONDO = "#0F172A"
    TEXTO = "#F8FAFC"

    with open(json_path, 'r') as f:
        data = json.load(f)

    eventos = data['liveData']['event']

    # Identificar portero del equipo: priorizar formación/posición antes que
    # posición media, porque un lateral con pocos eventos muy bajos puede quedar
    # por detrás del arquero en partidos concretos.
    df_eq = df_partido[df_partido['contestant_id']==equipo_id].copy()
    portero_nombre = None
    portero_id_hint = None
    if {"Team Player Formation", "player_name"}.issubset(df_eq.columns):
        slot = pd.to_numeric(df_eq["Team Player Formation"], errors="coerce")
        keepers = df_eq[(slot == 1) & df_eq["player_name"].notna()].copy()
        sort_cols = [c for c in ["time_min", "time_sec"] if c in keepers.columns]
        if sort_cols:
            keepers = keepers.sort_values(sort_cols)
        if not keepers.empty:
            portero_nombre = keepers.iloc[0]["player_name"]
            portero_id_hint = keepers.iloc[0].get("player_id")
    if not portero_nombre and {"Player Position", "player_name"}.issubset(df_eq.columns):
        pos_col = pd.to_numeric(df_eq["Player Position"], errors="coerce")
        keepers = df_eq[(pos_col == 1) & df_eq["player_name"].notna()].copy()
        sort_cols = [c for c in ["time_min", "time_sec"] if c in keepers.columns]
        if sort_cols:
            keepers = keepers.sort_values(sort_cols)
        if not keepers.empty:
            portero_nombre = keepers.iloc[0]["player_name"]
            portero_id_hint = keepers.iloc[0].get("player_id")
    if not portero_nombre:
        pos = df_eq[df_eq['player_name'].notna() & df_eq['x_m'].notna()].groupby('player_name').agg(
            x_medio=('x_m','mean')
        ).reset_index().sort_values('x_medio')
        if len(pos) == 0:
            return go.Figure()
        portero_nombre = pos.iloc[0]['player_name']

    # Buscar player_id del portero
    portero_id = None
    for e in eventos:
        if e.get('contestantId') != equipo_id:
            continue
        if portero_id_hint is not None and str(e.get('playerId')) == str(portero_id_hint):
            portero_id = e.get('playerId')
            break
        if e.get('playerName') == portero_nombre:
            portero_id = e.get('playerId')
            break

    if not portero_id:
        return go.Figure()

    # Saques de puerta + distribuciones GK
    GK_QUALS = {
        124: "Saque de puerta",
        198: "GK hoof",
        199: "GK kick (manos)",
        123: "Lanzamiento portero",
    }

    pases_gk = []
    for e in eventos:
        if str(e.get('playerId')) != str(portero_id):
            continue
        if e.get('typeId') != 1:
            continue
        if e.get('periodId') not in [1, 2]:
            continue

        quals = {q['qualifierId']: q.get('value','Si') for q in e.get('qualifier',[])}

        # Verificar si es distribución del portero
        tipo_dist = None
        for qid, qnombre in GK_QUALS.items():
            if qid in quals:
                tipo_dist = qnombre
                break

        if not tipo_dist:
            continue

        # Coordenadas
        x_orig = float(e.get('x', 0)) * 105/100
        y_orig = float(e.get('y', 0)) * 68/100
        x_dest = float(quals[140]) * 105/100 if 140 in quals else None
        y_dest = float(quals[141]) * 68/100 if 141 in quals else None

        if x_dest is None or y_dest is None:
            continue

        pases_gk.append({
            'x_orig':     x_orig,
            'y_orig':     y_orig,
            'x_dest':     x_dest,
            'y_dest':     y_dest,
            'completado': e.get('outcome') == 1,
            'tipo':       tipo_dist,
            'minuto':     e.get('timeMin', 0),
        })

    if not pases_gk:
        return go.Figure()

    df_gk = pd.DataFrame(pases_gk)
    n_total = len(df_gk)
    n_ok    = df_gk['completado'].sum()

    if titulo is None:
        titulo = f"Distribución del portero — {portero_nombre}"

    fig = go.Figure()
    dibujar_campo_completo(fig)
    ok_color = "rgba(88, 204, 139, 0.82)"
    fail_color = "rgba(238, 93, 93, 0.84)"
    origin_color = "#F4C95D"

    df_gk["dist"] = np.sqrt(
        (df_gk["x_dest"] - df_gk["x_orig"]) ** 2 +
        (df_gk["y_dest"] - df_gk["y_orig"]) ** 2
    )

    # Leyenda limpia; las flechas reales van como annotations para poder tener punta.
    fig.add_trace(go.Scatter(
        x=[None], y=[None], mode="lines",
        line=dict(color=ok_color, width=3),
        name="Completado",
        hoverinfo="skip",
    ))
    fig.add_trace(go.Scatter(
        x=[None], y=[None], mode="lines",
        line=dict(color=fail_color, width=3),
        name="Fallado",
        hoverinfo="skip",
    ))

    for idx, pase in df_gk.reset_index(drop=True).iterrows():
        completado = bool(pase["completado"])
        color = ok_color if completado else fail_color
        width = 2.3 if completado else 2.0
        # Pequeño desplazamiento alternado para distinguir flechas repetidas sin alterar el patrón.
        jitter = ((idx % 5) - 2) * 0.28
        x_orig = float(pase["x_orig"])
        y_orig = float(pase["y_orig"]) + jitter
        x_dest = float(pase["x_dest"])
        y_dest = float(pase["y_dest"]) + jitter
        fig.add_annotation(
            x=x_dest, y=y_dest,
            ax=x_orig, ay=y_orig,
            xref="x", yref="y", axref="x", ayref="y",
            showarrow=True,
            arrowhead=3,
            arrowsize=1.15,
            arrowwidth=width,
            arrowcolor=color,
            opacity=0.88,
        )
        fig.add_trace(go.Scatter(
            x=[x_dest], y=[y_dest],
            mode="markers",
            marker=dict(
                size=7 if completado else 8,
                color=color,
                symbol="circle" if completado else "x",
                line=dict(color="rgba(255,255,255,0.85)", width=0.8),
            ),
            showlegend=False,
            customdata=[[pase["tipo"], pase["minuto"], pase["dist"], "Sí" if completado else "No"]],
            hovertemplate=(
                "<b>%{customdata[0]}</b><br>"
                "Minuto: %{customdata[1]}<br>"
                "Distancia: %{customdata[2]:.0f} m<br>"
                "Completado: %{customdata[3]}<extra></extra>"
            ),
        ))

    fig.add_trace(go.Scatter(
        x=[df_gk['x_orig'].mean()],
        y=[df_gk['y_orig'].mean()],
        mode='markers+text',
        marker=dict(size=18, color=origin_color, symbol='star',
                   line=dict(color='white', width=2)),
        text=[portero_nombre.split()[-1]],
        textposition='top center',
        textfont=dict(size=10, color=TEXTO),
        showlegend=False,
        hovertemplate=f"{portero_nombre}<extra></extra>"
    ))

    # Stats
    dist_media = df_gk["dist"].mean()

    fig.add_annotation(
        x=52.5, y=-4.5,
        text=f"Total: {n_total} | Precisión: {n_ok/n_total*100:.0f}% | Dist. media: {dist_media:.0f}m | Verde=completado · Rojo=fallado",
        showarrow=False,
        font=dict(size=11, color=TEXTO),
        bgcolor="rgba(8,12,18,0.76)",
        bordercolor="rgba(255,255,255,0.18)",
        borderwidth=1
    )

    fig.update_layout(
        title=dict(text=titulo, font=dict(size=13, color=TEXTO)),
        plot_bgcolor=FONDO, paper_bgcolor=FONDO,
        font=dict(color=TEXTO, family='Inter, Arial, sans-serif'),
        height=420, width=700,
        showlegend=True,
        legend=dict(
            orientation="h",
            x=0.02, y=0.02,
            bgcolor="rgba(8,12,18,0.68)",
            bordercolor="rgba(255,255,255,0.12)",
            borderwidth=1,
            font=dict(size=10, color=TEXTO),
        ),
        hoverlabel=dict(
            bgcolor="rgba(12,18,25,0.96)",
            bordercolor="rgba(226,232,240,0.20)",
            font=dict(size=12, color=TEXTO),
        ),
        xaxis=dict(range=[-4,109], showgrid=False,
                  zeroline=False, showticklabels=False, fixedrange=True),
        yaxis=dict(range=[-7,70], showgrid=False,
                  zeroline=False, showticklabels=False, fixedrange=True),
        margin=dict(l=10, r=10, t=50, b=10),
    )
    return fig


def plot_kpis_fase(kpis_home, kpis_away, nombre_home, nombre_away, 
                   titulo, metricas_config):
    """
    Tabla comparativa de KPIs por fase para ambos equipos.
    metricas_config: lista de (key, label, formato, mejor)
    """
    FONDO = "#0F172A"
    TEXTO = "#F8FAFC"

    def fmt_val(kpis, key, formato):
        val = kpis.get(key, '—')
        if val == '—' or val is None:
            return '—'
        try:
            if pd.isna(val):
                return '—'
        except (TypeError, ValueError):
            return '—'
        try:
            return formato.format(val)
        except:
            return str(val)

    def get_color(v_home, v_away, mejor):
        try:
            vh = float(str(v_home).replace('%','').replace('m','').replace('s',''))
            va = float(str(v_away).replace('%','').replace('m','').replace('s',''))
            if mejor == 'mayor':
                return ('rgba(53,183,121,0.22)' if vh>va else 'rgba(217,75,75,0.12)',
                        'rgba(53,183,121,0.22)' if va>vh else 'rgba(217,75,75,0.12)')
            else:
                return ('rgba(53,183,121,0.22)' if vh<va else 'rgba(217,75,75,0.12)',
                        'rgba(53,183,121,0.22)' if va<vh else 'rgba(217,75,75,0.12)')
        except:
            return '#101720', '#101720'

    labels   = []
    vals_h   = []
    vals_a   = []
    cols_h   = []
    cols_a   = []

    for key, label, formato, mejor in metricas_config:
        vh = fmt_val(kpis_home, key, formato)
        va = fmt_val(kpis_away, key, formato)
        ch, ca = get_color(vh, va, mejor)
        labels.append(label)
        vals_h.append(vh)
        vals_a.append(va)
        cols_h.append(ch)
        cols_a.append(ca)

    rows = []
    for key, label, formato, mejor in metricas_config:
        vh_raw = kpis_home.get(key)
        va_raw = kpis_away.get(key)
        if vh_raw is None or va_raw is None:
            continue
        try:
            if pd.isna(vh_raw) or pd.isna(va_raw):
                continue
        except (TypeError, ValueError):
            continue
        try:
            vh = float(vh_raw)
            va = float(va_raw)
        except (TypeError, ValueError):
            continue
        if mejor == "menor":
            good_home = vh <= va
        elif mejor == "mayor":
            good_home = vh >= va
        else:
            good_home = None
        rows.append({
            "label": label,
            "home": vh,
            "away": va,
            "home_txt": fmt_val(kpis_home, key, formato),
            "away_txt": fmt_val(kpis_away, key, formato),
            "good_home": good_home,
        })

    if not rows:
        fig = go.Figure()
        fig.update_layout(
            title=dict(text=titulo, font=dict(size=14, color=TEXTO)),
            paper_bgcolor="#0f151d", plot_bgcolor="#0f151d",
            annotations=[dict(text="Sin datos suficientes", x=0.5, y=0.5, showarrow=False,
                              font=dict(color="#9aa6b2"))],
            height=260,
        )
        return fig

    labels_y = [r["label"] for r in rows]
    for r in rows:
        denom = max(abs(r["home"]), abs(r["away"]), 1e-9)
        r["home_norm"] = abs(r["home"]) / denom * 74
        r["away_norm"] = abs(r["away"]) / denom * 74

    fig = go.Figure()
    for i, _ in enumerate(rows):
        fill = "rgba(148,163,184,0.050)" if i % 2 == 0 else "rgba(148,163,184,0.026)"
        fig.add_shape(
            type="rect", x0=-84, x1=84, y0=i - 0.40, y1=i + 0.40,
            fillcolor=fill,
            line=dict(color="rgba(128,148,166,0.08)", width=1),
            layer="below",
        )
    fig.add_trace(go.Bar(
        x=[-r["home_norm"] for r in rows], y=labels_y, orientation="h",
        marker=dict(color="rgba(79,155,209,0.78)", line=dict(color="rgba(190,220,245,0.42)", width=1)),
        text=[r["home_txt"] for r in rows], textposition="inside",
        insidetextanchor="middle", name=nombre_home,
        hovertemplate=f"{nombre_home}<br>%{{y}}: %{{text}}<extra></extra>",
    ))
    fig.add_trace(go.Bar(
        x=[r["away_norm"] for r in rows], y=labels_y, orientation="h",
        marker=dict(color="rgba(215,162,56,0.80)", line=dict(color="rgba(250,222,165,0.42)", width=1)),
        text=[r["away_txt"] for r in rows], textposition="inside",
        insidetextanchor="middle", name=nombre_away,
        hovertemplate=f"{nombre_away}<br>%{{y}}: %{{text}}<extra></extra>",
    ))
    for idx, r in enumerate(rows):
        if r["good_home"] is None:
            badge = "neutral"
            color = "rgba(154,166,178,0.86)"
        else:
            badge = f"mejor {nombre_home}" if r["good_home"] else f"mejor {nombre_away}"
            color = "rgba(53,183,121,0.95)" if r["good_home"] else "rgba(217,75,75,0.92)"
        fig.add_annotation(
            x=0, y=idx, text=badge, showarrow=False,
            font=dict(size=9, color=color), yshift=-18,
        )
    fig.update_layout(
        title=dict(text=titulo, font=dict(size=14, color=TEXTO)),
        paper_bgcolor="#0f151d",
        plot_bgcolor="#0f151d",
        font=dict(color=TEXTO, family='Inter, Arial'),
        height=max(290, 82 + len(rows) * 36),
        barmode="relative",
        bargap=0.50,
        margin=dict(l=210, r=42, t=58, b=36),
        legend=dict(orientation="h", x=0, y=1.06, bgcolor="rgba(15,21,29,0.0)"),
        xaxis=dict(
            range=[-88, 88],
            zeroline=True, zerolinecolor="rgba(248,250,252,0.35)",
            gridcolor="rgba(128,148,166,0.06)",
            ticksuffix="%",
            tickvals=[-74, 0, 74],
            ticktext=[nombre_home, "", nombre_away],
        ),
        yaxis=dict(autorange="reversed", gridcolor="rgba(128,148,166,0.08)"),
    )
    return fig




# ============================================================
# FUNCIONES TAB ANÁLISIS DE PARTIDO
# ============================================================

def get_match_overview(match_id, df_liga, modelo_xg, scaler_xg):
    df_partido = df_liga[df_liga['match_id']==match_id].copy()
    if len(df_partido) == 0:
        return None

    # Buscar JSON
    json_path = None
    for directorio in _raw_match_dirs():
        if not directorio.exists():
            continue
        matches = list(directorio.glob(f"*{match_id}*"))
        if matches:
            json_path = matches[0]
            break

    meta = {}
    home_id, away_id = None, None
    score_ft, score_ht = {}, {}
    equipos_meta = {}

    if json_path:
        with open(json_path, 'r') as f:
            data = json.load(f)
        match_info = data.get('matchInfo', {})
        live_data  = data.get('liveData', {})
        match_det  = live_data.get('matchDetails', {})
        scores     = match_det.get('scores', {})
        score_ft   = scores.get('ft', {})
        score_ht   = scores.get('ht', {})
        for c in match_info.get('contestant', []):
            equipos_meta[c['id']] = {
                'name':     c.get('name',''),
                'short':    c.get('shortName', c.get('name','')),
                'position': c.get('position','')
            }
            if c.get('position')=='home': home_id = c['id']
            elif c.get('position')=='away': away_id = c['id']
        meta = {
            'descripcion': match_info.get('description',''),
            'fecha':       match_info.get('localDate', match_info.get('date',''))[:10],
            'competicion': match_info.get('competition',{}).get('name',''),
            'stage':       match_info.get('stage',{}).get('name',''),
            'jornada':     match_info.get('week',''),
        }
    else:
        row = df_partido.iloc[0]
        meta = {
            'descripcion': str(row.get('description','')),
            'fecha':       str(row.get('local_date',''))[:10],
            'competicion': str(row.get('competition_name','')),
            'stage':       '',
            'jornada':     str(row.get('week','')),
        }
        for eq_id in df_partido['contestant_id'].unique():
            nombre = df_partido[df_partido['contestant_id']==eq_id]['team_short'].iloc[0]
            equipos_meta[eq_id] = {'name': nombre, 'short': nombre, 'position': ''}

    # KPIs por equipo
    kpis_equipos = {}
    for eq_id, eq_info in equipos_meta.items():
        df_eq  = df_partido[df_partido['contestant_id']==eq_id].copy()
        df_riv = df_partido[df_partido['contestant_id']!=eq_id].copy()
        if len(df_eq) == 0:
            continue

        # Pases
        pases     = df_eq[df_eq['type_id']==1]
        pases_ok  = pases[pases['outcome']==1]
        precision = round(len(pases_ok)/len(pases)*100, 1) if len(pases)>0 else 0

        # Posesión
        pases_tot = len(df_partido[df_partido['type_id']==1])
        posesion  = round(len(pases)/pases_tot*100, 1) if pases_tot>0 else 50

        # Tiros y xG
        tiros = df_eq[df_eq['type_id'].isin([13,14,15,16]) & df_eq['x_m'].notna()].copy()
        xg = 0
        if len(tiros) > 0:
            xg_s = calcular_xg_df(tiros, modelo_xg, scaler_xg)
            xg = round(float(xg_s.sum()), 2) if len(xg_s)>0 else 0
        tiros_puerta = df_eq[df_eq['type_id'].isin([15,16]) & df_eq['x_m'].notna()]

        # Goles
        goles = len(df_eq[(df_eq['type_id']==16) & (df_eq['outcome']==1)])

        # PPDA
        acc_def      = df_eq[(df_eq['type_id'].isin([7,8,4])) & (df_eq['x_m']>52.5)]
        pases_riv_cp = df_riv[(df_riv['type_id']==1) & (df_riv['outcome']==1) & (df_riv['x_m']<52.5)]
        ppda = round(len(pases_riv_cp)/len(acc_def), 1) if len(acc_def)>0 else None

        # Duelos aéreos
        aereos    = df_eq[df_eq['type_id']==44]
        aereos_ok = aereos[aereos['outcome']==1]
        pct_aereos = round(len(aereos_ok)/len(aereos)*100, 1) if len(aereos)>0 else 0

        # Dribbles (Take On)
        takeons    = df_eq[df_eq['type_id']==3]
        takeons_ok = takeons[takeons['outcome']==1]
        pct_takeons = round(len(takeons_ok)/len(takeons)*100, 1) if len(takeons)>0 else 0

        # Recuperaciones
        recs       = df_eq[df_eq['type_id']==49]
        recs_altas = recs[recs['x_m']>60] if 'x_m' in recs.columns else pd.DataFrame()
        altura_rec = round(recs['x_m'].mean(), 1) if len(recs)>0 else 0

        formacion = _formation_name_from_df(df_eq)

        kpis_equipos[eq_id] = {
            'nombre':       eq_info['short'],
            'posicion':     eq_info.get('position',''),
            'goles':        goles,
            'xg':           xg,
            'tiros':        len(tiros),
            'tiros_puerta': len(tiros_puerta),
            'posesion':     posesion,
            'pases':        len(pases),
            'pases_ok':     len(pases_ok),
            'precision':    precision,
            'ppda':         ppda,
            'aereos':       len(aereos),
            'aereos_ok':    len(aereos_ok),
            'pct_aereos':   pct_aereos,
            'takeons':      len(takeons),
            'takeons_ok':   len(takeons_ok),
            'pct_takeons':  pct_takeons,
            'recs_altas':   len(recs_altas),
            'altura_rec':   altura_rec,
            'formacion':    formacion,
        }

    return {
        'match_id':  match_id,
        'home_id':   home_id,
        'away_id':   away_id,
        'score_ft':  score_ft,
        'score_ht':  score_ht,
        'meta':      meta,
        'equipos':   kpis_equipos,
    }



def plot_heatmap_buildup(df_partido, equipo_id, titulo=None, espejado=False):
    """
    Heatmap de build-up — origen y destino de pases lado a lado.
    espejado=True: invierte la grilla para mostrar equipo atacando hacia la izquierda.
    """
    from plotly.subplots import make_subplots

    df_eq = df_partido[
        (df_partido['contestant_id'] == equipo_id) &
        (df_partido['type_id'] == 1) &
        (df_partido['x_m'].notna()) &
        (df_partido['y_m'].notna())
    ].copy()

    nombre = df_partido[df_partido['contestant_id']==equipo_id]['team_short'].iloc[0] if len(df_partido[df_partido['contestant_id']==equipo_id]) > 0 else equipo_id[:8]
    if titulo is None:
        titulo = f"Build-up — {nombre}"

    if len(df_eq) == 0:
        return go.Figure()

    COLS, ROWS = 6, 4
    CELL_W = 105 / COLS
    CELL_H = 68  / ROWS

    def hacer_grid(df, col_x, col_y):
        df = df[df[col_x].notna() & df[col_y].notna()].copy()
        if len(df) == 0:
            return np.zeros((ROWS, COLS))
        df['gx'] = (df[col_x] / CELL_W).clip(0, COLS-1).astype(int)
        df['gy'] = (df[col_y] / CELL_H).clip(0, ROWS-1).astype(int)
        grid = df.groupby(['gx','gy']).size().reset_index(name='n')
        z = np.zeros((ROWS, COLS))
        for _, row in grid.iterrows():
            z[int(row['gy']), int(row['gx'])] = row['n']
        return z

    z_orig = hacer_grid(df_eq, 'x_m', 'y_m')
    df_dest = df_eq[df_eq['x_dest_m'].notna() & df_eq['y_dest_m'].notna()]
    z_dest = hacer_grid(df_dest, 'x_dest_m', 'y_dest_m')
    if espejado:
        z_orig = np.fliplr(z_orig)
        z_dest = np.fliplr(z_dest)

    x_coords = [CELL_W * (i + 0.5) for i in range(COLS)]
    y_coords = [CELL_H * (j + 0.5) for j in range(ROWS)]

    fig = make_subplots(
        rows=2, cols=1,
        subplot_titles=("Origen de pases", "Destino de pases"),
        vertical_spacing=0.10
    )

    FONDO = "#0d131a"
    CAMPO = "#111a20"
    TEXTO = "#f3f6fa"
    TEXTO_MUTED = "#9aa6b2"
    CL = "rgba(226,232,240,0.34)"
    CL_SOFT = "rgba(226,232,240,0.18)"
    GRID_LINE = "rgba(226,232,240,0.08)"
    ORIG_SCALE = [
        [0.00, "rgba(21,30,38,0.34)"],
        [0.22, "#25384a"],
        [0.52, "#2f6389"],
        [0.78, "#4c93b5"],
        [1.00, "#8bd3ea"],
    ]
    DEST_SCALE = [
        [0.00, "rgba(30,25,28,0.34)"],
        [0.22, "#573039"],
        [0.52, "#9f5146"],
        [0.78, "#d77a55"],
        [1.00, "#f4bd76"],
    ]

    def agregar_campo(fig, row):
        # Base del campo y líneas principales. Mantenerlo liviano porque el dato
        # debe ser protagonista y no competir con la grilla.
        fig.add_shape(
            type="rect", x0=0, y0=0, x1=105, y1=68,
            fillcolor=CAMPO, line=dict(color=CL, width=1.4),
            layer="below", row=row, col=1
        )
        for gx in range(1, COLS):
            x = gx * CELL_W
            fig.add_shape(
                type="line", x0=x, y0=0, x1=x, y1=68,
                line=dict(color=GRID_LINE, width=1), layer="above",
                row=row, col=1
            )
        for gy in range(1, ROWS):
            y = gy * CELL_H
            fig.add_shape(
                type="line", x0=0, y0=y, x1=105, y1=y,
                line=dict(color=GRID_LINE, width=1), layer="above",
                row=row, col=1
            )
        shapes = [
            dict(type="line", x0=52.5, y0=0,     x1=52.5, y1=68),
            dict(type="rect", x0=0,    y0=13.84, x1=16.5, y1=54.16),
            dict(type="rect", x0=0,    y0=24.84, x1=5.5,  y1=43.16),
            dict(type="rect", x0=-2,   y0=30.34, x1=0,    y1=37.66),
            dict(type="rect", x0=88.5, y0=13.84, x1=105,  y1=54.16),
            dict(type="rect", x0=99.5, y0=24.84, x1=105,  y1=43.16),
            dict(type="rect", x0=105,  y0=30.34, x1=107,  y1=37.66),
        ]
        for s in shapes:
            fig.add_shape(**s, line=dict(color=CL, width=1.35), layer="above", row=row, col=1)
        theta = np.linspace(0, 2*np.pi, 60)
        fig.add_trace(go.Scatter(
            x=52.5 + 9.15*np.cos(theta), y=34 + 9.15*np.sin(theta),
            mode="lines", line=dict(color=CL, width=1.35),
            showlegend=False, hoverinfo="skip"
        ), row=row, col=1)
        fig.add_trace(go.Scatter(
            x=[52.5], y=[34], mode="markers",
            marker=dict(color=CL, size=4),
            showlegend=False, hoverinfo="skip"
        ), row=row, col=1)
        fig.add_trace(go.Scatter(
            x=[94], y=[34], mode="markers",
            marker=dict(color=CL_SOFT, size=4),
            showlegend=False, hoverinfo="skip"
        ), row=row, col=1)
        theta_med = np.linspace(np.radians(127), np.radians(233), 40)
        fig.add_trace(go.Scatter(
            x=94 + 9.15*np.cos(theta_med), y=34 + 9.15*np.sin(theta_med),
            mode="lines", line=dict(color=CL_SOFT, width=1.25),
            showlegend=False, hoverinfo="skip"
        ), row=row, col=1)
        fig.add_trace(go.Scatter(
            x=[11], y=[34], mode="markers",
            marker=dict(color=CL_SOFT, size=4),
            showlegend=False, hoverinfo="skip"
        ), row=row, col=1)
        theta_med_izq = np.linspace(np.radians(-53), np.radians(53), 40)
        fig.add_trace(go.Scatter(
            x=11 + 9.15*np.cos(theta_med_izq), y=34 + 9.15*np.sin(theta_med_izq),
            mode="lines", line=dict(color=CL_SOFT, width=1.25),
            showlegend=False, hoverinfo="skip"
        ), row=row, col=1)
        fig.add_annotation(
            x=94 if espejado else 11,
            y=64,
            text="Dirección de ataque ←" if espejado else "Dirección de ataque →",
            showarrow=False,
            font=dict(size=10, color="rgba(226,232,240,0.72)"),
            bgcolor="rgba(8,12,18,0.35)",
            row=row,
            col=1,
        )

    def custom_grid(z):
        total = float(z.sum()) if z.sum() > 0 else 1.0
        pct = z / total * 100
        return np.dstack([pct])

    def agregar_etiquetas(z, row):
        nonzero = z[z > 0]
        if len(nonzero) == 0:
            return
        total = float(z.sum())
        threshold = max(np.quantile(nonzero, 0.72), nonzero.max() * 0.42)
        for j in range(ROWS):
            for i in range(COLS):
                n = z[j, i]
                if n <= 0 or n < threshold:
                    continue
                pct = n / total * 100 if total else 0
                fig.add_annotation(
                    x=x_coords[i], y=y_coords[j],
                    text=f"<b>{int(n)}</b><br><span style='font-size:9px'>{pct:.0f}%</span>",
                    showarrow=False,
                    font=dict(size=10, color="#eef4f8"),
                    align="center",
                    bgcolor="rgba(7,11,15,0.58)",
                    bordercolor="rgba(255,255,255,0.10)",
                    borderpad=3,
                    row=row, col=1,
                )

    fig.add_trace(go.Heatmap(
        z=z_orig, x=x_coords, y=y_coords,
        customdata=custom_grid(z_orig),
        colorscale=ORIG_SCALE,
        zmin=0,
        zmax=max(1, float(np.nanmax(z_orig))),
        opacity=0.94,
        showscale=False,
        xgap=3,
        ygap=3,
        hovertemplate="<b>Origen de pases</b><br>Pases: %{z:.0f}<br>% del mapa: %{customdata[0]:.1f}%<extra></extra>"
    ), row=1, col=1)

    fig.add_trace(go.Heatmap(
        z=z_dest, x=x_coords, y=y_coords,
        customdata=custom_grid(z_dest),
        colorscale=DEST_SCALE,
        zmin=0,
        zmax=max(1, float(np.nanmax(z_dest))),
        opacity=0.94,
        showscale=False,
        xgap=3,
        ygap=3,
        hovertemplate="<b>Destino de pases</b><br>Pases recibidos: %{z:.0f}<br>% del mapa: %{customdata[0]:.1f}%<extra></extra>"
    ), row=2, col=1)

    agregar_campo(fig, 1)
    agregar_campo(fig, 2)
    agregar_etiquetas(z_orig, 1)
    agregar_etiquetas(z_dest, 2)

    fig.update_layout(
        title=dict(text=titulo, font=dict(size=15, color=TEXTO), x=0.02, y=0.98),
        paper_bgcolor=FONDO, plot_bgcolor=FONDO,
        font=dict(color=TEXTO, family="Inter, Arial, sans-serif"),
        height=700,
        margin=dict(l=18, r=18, t=66, b=20),
        hoverlabel=dict(
            bgcolor="rgba(12,18,25,0.96)",
            bordercolor="rgba(226,232,240,0.20)",
            font=dict(size=12, color=TEXTO)
        ),
    )
    fig.update_annotations(font=dict(size=14, color=TEXTO), yshift=2)
    for row in [1, 2]:
        fig.update_xaxes(range=[-4, 109], showgrid=False,
                        showticklabels=False, zeroline=False,
                        fixedrange=True, row=row, col=1)
        fig.update_yaxes(range=[-2, 70], showgrid=False,
                        showticklabels=False, zeroline=False,
                        fixedrange=True, row=row, col=1)

    return fig



def plot_entradas_ultimo_tercio(df_partido, equipo_id, titulo=None, espejado=False):
    """
    Visualización de entradas al último tercio:
    - Campo completo con carriles (izq/centro/der) en x>70m
    - % de acciones (pases+carries+dribbles) por carril
    - Flechas de pases con origen en Zona 14 (verde=ok, rojo=fallado)
    """
    df_eq = df_partido[df_partido['contestant_id']==equipo_id].copy()
    nombre = df_eq['team_short'].iloc[0] if len(df_eq)>0 else equipo_id[:8]
    if titulo is None:
        titulo = f"Entradas último tercio — {nombre}"

    if len(df_eq) == 0:
        return go.Figure()

    FONDO = "#0F172A"
    TEXTO = "#F8FAFC"
    CL    = "rgba(255,255,255,0.3)"

    # ── Carriles último tercio (x>70m) ───────────────────────
    Y_IZQ  = 22.7   # 0 - 22.7
    Y_DER  = 45.3   # 45.3 - 68
    X_UT   = 70.0

    acciones = df_eq[
        (df_eq['type_id'].isin([1, 43, 3])) &
        (df_eq['x_m'] > X_UT) &
        (df_eq['x_m'].notna()) &
        (df_eq['y_m'].notna())
    ].copy()

    n_total = len(acciones)
    n_izq   = len(acciones[acciones['y_m'] < Y_IZQ])
    n_cen   = len(acciones[(acciones['y_m'] >= Y_IZQ) & (acciones['y_m'] <= Y_DER)])
    n_der   = len(acciones[acciones['y_m'] > Y_DER])

    pct_izq = n_izq / n_total * 100 if n_total > 0 else 0
    pct_cen = n_cen / n_total * 100 if n_total > 0 else 0
    pct_der = n_der / n_total * 100 if n_total > 0 else 0

    # ── Pases desde Zona 14 ───────────────────────────────────
    zona14_pases = df_eq[
        (df_eq['type_id'] == 1) &
        (df_eq['x_m'] >= 75) & (df_eq['x_m'] <= 88.5) &
        (df_eq['y_m'] >= 20) & (df_eq['y_m'] <= 48) &
        (df_eq['x_dest_m'].notna()) & (df_eq['y_dest_m'].notna())
    ].copy()

    fig = go.Figure()

    # Campo completo
    for shape in [
        dict(type="rect", x0=0, y0=0, x1=105, y1=68),
        dict(type="line", x0=52.5, y0=0, x1=52.5, y1=68),
        dict(type="rect", x0=0, y0=13.84, x1=16.5, y1=54.16),
        dict(type="rect", x0=0, y0=24.84, x1=5.5, y1=43.16),
        dict(type="rect", x0=-2, y0=30.34, x1=0, y1=37.66),
        dict(type="rect", x0=88.5, y0=13.84, x1=105, y1=54.16),
        dict(type="rect", x0=99.5, y0=24.84, x1=105, y1=43.16),
        dict(type="rect", x0=105, y0=30.34, x1=107, y1=37.66),
    ]:
        fig.add_shape(**shape, line=dict(color=CL, width=1.5))

    # Círculo central
    theta = np.linspace(0, 2*np.pi, 60)
    fig.add_trace(go.Scatter(
        x=52.5+9.15*np.cos(theta), y=34+9.15*np.sin(theta),
        mode="lines", line=dict(color=CL, width=1.5),
        showlegend=False, hoverinfo="skip"
    ))

    # Línea de último tercio
    fig.add_shape(type="line", x0=X_UT, y0=0, x1=X_UT, y1=68,
                 line=dict(color="rgba(255,255,0,0.4)", width=1.5, dash="dot"))

    # Carriles en último tercio
    for y_lim, color in [(Y_IZQ, "rgba(100,180,255,0.08)"), (Y_DER, "rgba(100,180,255,0.08)")]:
        fig.add_shape(type="line", x0=X_UT, y0=y_lim, x1=105, y1=y_lim,
                     line=dict(color="rgba(255,255,255,0.2)", width=1, dash="dot"))

    # Fondos de carriles
    for y0, y1, color in [
        (0,     Y_IZQ, "rgba(52,152,219,0.06)"),
        (Y_IZQ, Y_DER, "rgba(46,204,113,0.06)"),
        (Y_DER, 68,    "rgba(231,76,60,0.06)"),
    ]:
        fig.add_shape(type="rect", x0=X_UT, y0=y0, x1=105, y1=y1,
                     fillcolor=color, line=dict(width=0))

    # Zona 14
    fig.add_shape(type="rect", x0=75, y0=20, x1=88.5, y1=48,
                 line=dict(color="rgba(255,200,0,0.6)", width=2, dash="dot"),
                 fillcolor="rgba(255,200,0,0.05)")
    fig.add_annotation(x=81.5, y=19, text="Zona 14", showarrow=False,
                      font=dict(size=10, color="rgba(255,200,0,0.8)"))

    # Flechas pases Zona 14
    for _, pase in zona14_pases.iterrows():
        completado = pase['outcome'] == 1
        color = "rgba(39,174,96,0.8)" if completado else "rgba(231,76,60,0.8)"
        fig.add_trace(go.Scatter(
            x=[pase['x_m'], pase['x_dest_m'], None],
            y=[pase['y_m'], pase['y_dest_m'], None],
            mode="lines",
            line=dict(color=color, width=2),
            showlegend=False, hoverinfo="skip"
        ))
        fig.add_trace(go.Scatter(
            x=[pase['x_dest_m']], y=[pase['y_dest_m']],
            mode="markers",
            marker=dict(size=7, color=color, line=dict(color="white", width=0.5)),
            showlegend=False,
            hovertemplate=f"{'✓' if completado else '✗'} ({pase['x_dest_m']:.0f}m, {pase['y_dest_m']:.0f}m)<extra></extra>"
        ))

    # Etiquetas carriles
    lbl_arriba = "IZQ" if espejado else "DER"
    lbl_abajo  = "DER" if espejado else "IZQ"
    fig.add_annotation(x=87.5, y=11, text=f"{lbl_arriba}<br>{pct_izq:.0f}%",
                      showarrow=False, font=dict(size=11, color="#3498DB"),
                      bgcolor="rgba(0,0,0,0.5)")
    fig.add_annotation(x=87.5, y=34, text=f"CEN<br>{pct_cen:.0f}%",
                      showarrow=False, font=dict(size=11, color="#2ECC71"),
                      bgcolor="rgba(0,0,0,0.5)")
    fig.add_annotation(x=87.5, y=57, text=f"{lbl_abajo}<br>{pct_der:.0f}%",
                      showarrow=False, font=dict(size=11, color="#E74C3C"),
                      bgcolor="rgba(0,0,0,0.5)")
    fig.add_annotation(x=87.5, y=2,
                      text=f"Total acciones UT: {n_total} | Pases Z14: {len(zona14_pases)}",
                      showarrow=False, font=dict(size=9, color="rgba(255,255,255,0.5)"),
                      bgcolor="rgba(0,0,0,0.4)")

    fig.update_layout(
        title=dict(text=titulo, font=dict(size=13, color=TEXTO)),
        plot_bgcolor=FONDO, paper_bgcolor=FONDO,
        font=dict(color=TEXTO, family="Arial"),
        height=420,
        xaxis=dict(range=[-4, 109], showgrid=False, zeroline=False, showticklabels=False),
        yaxis=dict(range=[-2, 70], showgrid=False, zeroline=False, showticklabels=False),
        margin=dict(l=10, r=10, t=50, b=10),
        showlegend=False,
    )
    return fig



def plot_centros_partido(df_partido, equipo_id, titulo=None):
    """
    Mapa de centros para un partido específico.
    Verde = completado al área, Naranja = completado fuera, Rojo = fallado.
    """
    df_eq = df_partido[df_partido['contestant_id']==equipo_id].copy()
    nombre = df_eq['team_short'].iloc[0] if len(df_eq)>0 else equipo_id[:8]
    if titulo is None:
        titulo = f"Centros — {nombre}"

    if 'Cross' not in df_eq.columns:
        return go.Figure()

    centros = df_eq[
        (df_eq['type_id']==1) &
        (df_eq['Cross'].astype(str).str.lower()=='si') &
        (df_eq['x_m'].notna()) & (df_eq['y_m'].notna()) &
        (df_eq['x_dest_m'].notna()) & (df_eq['y_dest_m'].notna())
    ].copy()

    if len(centros) == 0:
        fig = go.Figure()
        fig.update_layout(
            title=dict(text=f"{titulo} — Sin centros",
                      font=dict(size=13, color="#F8FAFC")),
            paper_bgcolor="#0F172A", height=420
        )
        return fig

    FONDO = "#0F172A"
    TEXTO = "#F8FAFC"
    CL    = "rgba(255,255,255,0.3)"

    def clasificar(row):
        if row['outcome'] != 1:
            return 'fallado', 'rgba(231,76,60,0.8)'
        if row['x_dest_m'] > 88.5 and 13.6 <= row['y_dest_m'] <= 54.4:
            return 'completado_area', 'rgba(39,174,96,0.85)'
        return 'completado_fuera', 'rgba(243,156,18,0.85)'

    centros['tipo'], centros['color'] = zip(*centros.apply(clasificar, axis=1))

    n_total  = len(centros)
    n_ok     = (centros['outcome']==1).sum()
    n_area   = (centros['tipo']=='completado_area').sum()
    pct_ok   = n_ok/n_total*100 if n_total>0 else 0
    pct_area = n_area/n_total*100 if n_total>0 else 0

    fig = go.Figure()

    # Campo
    for shape in [
        dict(type="rect", x0=0, y0=0, x1=105, y1=68),
        dict(type="line", x0=52.5, y0=0, x1=52.5, y1=68),
        dict(type="rect", x0=0, y0=13.84, x1=16.5, y1=54.16),
        dict(type="rect", x0=0, y0=24.84, x1=5.5, y1=43.16),
        dict(type="rect", x0=-2, y0=30.34, x1=0, y1=37.66),
        dict(type="rect", x0=88.5, y0=13.84, x1=105, y1=54.16),
        dict(type="rect", x0=99.5, y0=24.84, x1=105, y1=43.16),
        dict(type="rect", x0=105, y0=30.34, x1=107, y1=37.66),
    ]:
        fig.add_shape(**shape, line=dict(color=CL, width=1.5))

    # Flechas
    for _, c in centros.iterrows():
        fig.add_trace(go.Scatter(
            x=[c['x_m'], c['x_dest_m'], None],
            y=[c['y_m'], c['y_dest_m'], None],
            mode='lines',
            line=dict(color=c['color'], width=2),
            showlegend=False, hoverinfo='skip'
        ))
        fig.add_trace(go.Scatter(
            x=[c['x_dest_m']], y=[c['y_dest_m']],
            mode='markers',
            marker=dict(size=8, color=c['color'],
                       line=dict(color='white', width=0.5)),
            showlegend=False,
            hovertemplate=f"{'✓' if c['outcome']==1 else '✗'} ({c['x_dest_m']:.0f}m, {c['y_dest_m']:.0f}m)<extra></extra>"
        ))

    # Leyenda manual
    for color, label in [
        ("rgba(39,174,96,0.85)",  f"Al área ({n_area})"),
        ("rgba(243,156,18,0.85)", f"Fuera área ({(centros['tipo']=='completado_fuera').sum()})"),
        ("rgba(231,76,60,0.85)",  f"Fallado ({n_total-n_ok})"),
    ]:
        fig.add_trace(go.Scatter(
            x=[None], y=[None], mode='markers',
            marker=dict(size=10, color=color), name=label
        ))

    # Stats por banda
    c_izq = centros[centros['y_m'] > 34]
    c_der = centros[centros['y_m'] <= 34]
    n_izq = len(c_izq)
    n_der = len(c_der)
    pct_ok_izq = (c_izq['outcome']==1).sum()/n_izq*100 if n_izq>0 else 0
    pct_ok_der = (c_der['outcome']==1).sum()/n_der*100 if n_der>0 else 0
    area_izq = (c_izq['tipo']=='completado_area').sum()
    area_der = (c_der['tipo']=='completado_area').sum()

    fig.add_annotation(x=75, y=5,
        text=f"◀ IZQ: {n_izq} centros | {pct_ok_izq:.0f}% completados | {area_izq} al área",
        showarrow=False, font=dict(size=10, color="#3498DB"),
        bgcolor="rgba(0,0,0,0.5)", xanchor="center")
    fig.add_annotation(x=75, y=63,
        text=f"▶ DER: {n_der} centros | {pct_ok_der:.0f}% completados | {area_der} al área",
        showarrow=False, font=dict(size=10, color="#E67E22"),
        bgcolor="rgba(0,0,0,0.5)", xanchor="center")
    fig.add_annotation(x=52, y=2,
        text=f"Total: {n_total} | Completados: {pct_ok:.0f}% | Al área: {pct_area:.0f}%",
        showarrow=False, font=dict(size=10, color=TEXTO),
        bgcolor="rgba(0,0,0,0.5)")

    fig.update_layout(
        title=dict(text=titulo, font=dict(size=13, color=TEXTO)),
        plot_bgcolor=FONDO, paper_bgcolor=FONDO,
        font=dict(color=TEXTO, family="Arial"),
        height=420,
        xaxis=dict(range=[-4,109], showgrid=False, zeroline=False, showticklabels=False),
        yaxis=dict(range=[-2,70], showgrid=False, zeroline=False, showticklabels=False),
        margin=dict(l=10, r=10, t=50, b=10),
        showlegend=True,
        legend=dict(x=0.01, y=0.99, bgcolor="rgba(0,0,0,0.4)", font=dict(size=10)),
    )
    return fig



def plot_transiciones_partido(df_partido, equipo_id, modelo_xg, scaler_xg, titulo=None, mirror=False):
    """
    Recuperación = typeId 49, 8, 7(ok) del equipo
    Pérdida      = typeId 49, 8, 7(ok) del rival (misma acción, otra cara)
    Éxito ofensivo  = acción propia con x_m>=70 en ≤15s post-recuperación
    Éxito defensivo = acción rival con x_m>=70 en ≤15s post-pérdida
    """
    from plotly.subplots import make_subplots

    df_eq  = df_partido[df_partido['contestant_id']==equipo_id].copy()
    df_riv = df_partido[df_partido['contestant_id']!=equipo_id].copy()
    nombre = df_eq['team_short'].iloc[0] if len(df_eq)>0 else equipo_id[:8]
    if titulo is None:
        titulo = f"Transiciones — {nombre}"

    VENTANA = 15
    X_UT    = 70.0
    X_UT_VISUAL = 105 - X_UT if mirror else X_UT
    FONDO = "#0F172A"
    TEXTO = "#F8FAFC"
    CL    = "rgba(255,255,255,0.3)"
    TIPOS_REC = [49, 8]

    def agregar_ts(df):
        df = df.copy()
        if 'time_sec' in df.columns:
            df['ts'] = df['time_min']*60 + df['time_sec'].fillna(0)
        else:
            df['ts'] = df['time_min']*60
        return df

    df_eq  = agregar_ts(df_eq)
    df_riv = agregar_ts(df_riv)

    # Recuperaciones de Bologna
    recs = df_eq[
        (df_eq['type_id'].isin(TIPOS_REC) |
        ((df_eq['type_id']==7) & (df_eq['outcome']==1))) &
        df_eq['x_m'].notna()
    ].copy()

    # Pérdidas de Bologna = recuperaciones del rival
    perd = df_riv[
        (df_riv['type_id'].isin(TIPOS_REC) |
        ((df_riv['type_id']==7) & (df_riv['outcome']==1))) &
        df_riv['x_m'].notna()
    ].copy()

    # Acciones en último tercio
    acc_eq_ut = df_eq[
        (df_eq['type_id'].isin([1,43,3])) &
        (df_eq['x_m'] >= X_UT)
    ].copy()

    acc_riv_ut = df_riv[
        (df_riv['type_id'].isin([1,43,3])) &
        (df_riv['x_m'] >= X_UT)
    ].copy()

    # Clasificar recuperaciones
    recs_peligro, recs_normal = [], []
    for _, rec in recs.iterrows():
        acc_post = acc_eq_ut[
            (acc_eq_ut['ts'] >= rec['ts']) &
            (acc_eq_ut['ts'] <= rec['ts'] + VENTANA)
        ]
        (recs_peligro if len(acc_post)>0 else recs_normal).append(rec)

    # Clasificar pérdidas
    perd_peligro, perd_normal = [], []
    for _, p in perd.iterrows():
        acc_post = acc_riv_ut[
            (acc_riv_ut['ts'] >= p['ts']) &
            (acc_riv_ut['ts'] <= p['ts'] + VENTANA)
        ]
        (perd_peligro if len(acc_post)>0 else perd_normal).append(p)

    n_recs = len(recs_peligro) + len(recs_normal)
    n_perd = len(perd_peligro) + len(perd_normal)

    fig = make_subplots(
        rows=2, cols=1,
        subplot_titles=(
            f"Trans. ofensiva — {len(recs_peligro)} recuperaciones → amenaza ≤15s (de {n_recs})",
            f"Trans. defensiva — {len(perd_peligro)} pérdidas → rival ≤15s (de {n_perd})"
        ),
        vertical_spacing=0.08,
    )

    def _x_plot(series):
        vals = pd.to_numeric(series, errors="coerce")
        return 105 - vals if mirror else vals

    def agregar_campo(fig, row):
        for shape in [
            dict(type="rect", x0=0,    y0=0,     x1=105,  y1=68),
            dict(type="line", x0=52.5, y0=0,     x1=52.5, y1=68),
            dict(type="rect", x0=0,    y0=13.84, x1=16.5, y1=54.16),
            dict(type="rect", x0=0,    y0=24.84, x1=5.5,  y1=43.16),
            dict(type="rect", x0=-2,   y0=30.34, x1=0,    y1=37.66),
            dict(type="rect", x0=88.5, y0=13.84, x1=105,  y1=54.16),
            dict(type="rect", x0=99.5, y0=24.84, x1=105,  y1=43.16),
            dict(type="rect", x0=105,  y0=30.34, x1=107,  y1=37.66),
        ]:
            fig.add_shape(**shape, line=dict(color=CL, width=1.5), row=row, col=1)
        fig.add_shape(type="line", x0=X_UT_VISUAL, y0=0, x1=X_UT_VISUAL, y1=68,
                     line=dict(color="rgba(255,255,0,0.3)", width=1.5, dash="dot"),
                     row=row, col=1)
        arrow_text = "Dirección de ataque ←" if mirror else "Dirección de ataque →"
        fig.add_annotation(
            x=94 if mirror else 11, y=64, text=arrow_text,
            showarrow=False,
            font=dict(size=10, color="rgba(226,232,240,0.72)"),
            bgcolor="rgba(8,12,18,0.35)",
            row=row, col=1,
        )
        theta = np.linspace(0, 2*np.pi, 60)
        fig.add_trace(go.Scatter(
            x=52.5+9.15*np.cos(theta), y=34+9.15*np.sin(theta),
            mode="lines", line=dict(color=CL, width=1.5),
            showlegend=False, hoverinfo="skip"
        ), row=row, col=1)
        for cx, t0, t1 in [(94, 127, 233), (11, -53, 53)]:
            th = np.linspace(np.radians(t0), np.radians(t1), 40)
            fig.add_trace(go.Scatter(
                x=cx+9.15*np.cos(th), y=34+9.15*np.sin(th),
                mode="lines", line=dict(color=CL, width=1.5),
                showlegend=False, hoverinfo="skip"
            ), row=row, col=1)

    agregar_campo(fig, 1)
    agregar_campo(fig, 2)

    # Trazar recuperaciones
    if recs_normal:
        df_rn = pd.DataFrame(recs_normal)
        fig.add_trace(go.Scatter(
            x=_x_plot(df_rn['x_m']), y=df_rn['y_m'], mode='markers',
            marker=dict(size=7, color='rgba(127,140,141,0.5)',
                       line=dict(color='white', width=0.3)),
            name='Recuperación', legendgroup='rec',
            hovertemplate="Rec. (%{x:.0f}m, %{y:.0f}m)<extra></extra>"
        ), row=1, col=1)
    if recs_peligro:
        df_rp = pd.DataFrame(recs_peligro)
        fig.add_trace(go.Scatter(
            x=_x_plot(df_rp['x_m']), y=df_rp['y_m'], mode='markers',
            marker=dict(size=12, color='rgba(39,174,96,0.9)',
                       symbol='star', line=dict(color='white', width=1)),
            name='Rec. → amenaza ≤15s', legendgroup='rec_pel',
            hovertemplate="⚡ (%{x:.0f}m, %{y:.0f}m)<extra></extra>"
        ), row=1, col=1)

    # Trazar pérdidas
    if perd_normal:
        df_pn = pd.DataFrame(perd_normal)
        fig.add_trace(go.Scatter(
            x=_x_plot(df_pn['x_m']), y=df_pn['y_m'], mode='markers',
            marker=dict(size=7, color='rgba(127,140,141,0.5)',
                       line=dict(color='white', width=0.3)),
            name='Pérdida', legendgroup='perd',
            hovertemplate="Pérdida (%{x:.0f}m, %{y:.0f}m)<extra></extra>"
        ), row=2, col=1)
    if perd_peligro:
        df_pp = pd.DataFrame(perd_peligro)
        fig.add_trace(go.Scatter(
            x=_x_plot(df_pp['x_m']), y=df_pp['y_m'], mode='markers',
            marker=dict(size=12, color='rgba(231,76,60,0.9)',
                       symbol='x', line=dict(color='white', width=1)),
            name='Pérd. → rival ≤15s', legendgroup='perd_pel',
            hovertemplate="⚠️ (%{x:.0f}m, %{y:.0f}m)<extra></extra>"
        ), row=2, col=1)

    fig.update_layout(
        title=dict(text=titulo, font=dict(size=13, color=TEXTO)),
        paper_bgcolor=FONDO, plot_bgcolor=FONDO,
        font=dict(color=TEXTO, family="Arial"),
        height=750,
        legend=dict(orientation='h', x=0.01, y=-0.04,
                   bgcolor="rgba(0,0,0,0.3)", font=dict(size=10)),
        margin=dict(l=10, r=10, t=60, b=60),
    )
    for row in [1, 2]:
        fig.update_xaxes(range=[-4, 109], showgrid=False,
                        showticklabels=False, zeroline=False, row=row, col=1)
        fig.update_yaxes(range=[-2, 70], showgrid=False,
                        showticklabels=False, zeroline=False, row=row, col=1)

    return fig

def get_titulares_y_eventos(json_path, equipo_id):
    """Obtiene titulares, goles, sustituciones y tarjetas desde el JSON."""
    with open(json_path, 'r') as f:
        data = json.load(f)
    eventos = data['liveData']['event']
    
    entrantes = set()
    sustituciones = []
    tarjetas = []
    
    for e in eventos:
        if e.get('contestantId') != equipo_id:
            continue
        if e.get('typeId') == 19:
            entrantes.add(e.get('playerName',''))
            sustituciones.append({'tipo': 'entra', 'jugador': e.get('playerName',''), 'minuto': e.get('timeMin',0)})
        elif e.get('typeId') == 18:
            sustituciones.append({'tipo': 'sale', 'jugador': e.get('playerName',''), 'minuto': e.get('timeMin',0)})
        elif e.get('typeId') == 17:
            quals = {q['qualifierId']: q.get('value','Si') for q in e.get('qualifier',[])}
            if 33 in quals or 45 in quals:
                tipo = '🔴'
            elif 32 in quals:
                tipo = '🟨🟥'
            else:
                tipo = '🟨'
            tarjetas.append({'jugador': e.get('playerName',''), 'minuto': e.get('timeMin',0), 'tipo': tipo})
    
    goles = []
    for e in eventos:
        if e.get('typeId') == 16 and e.get('outcome') == 1:
            goles.append({'jugador': e.get('playerName',''), 'minuto': e.get('timeMin',0), 'equipo_id': e.get('contestantId','')})
    
    jugadores_eq = set()
    for e in eventos:
        if e.get('contestantId')==equipo_id and e.get('playerName'):
            jugadores_eq.add(e.get('playerName'))
    titulares = jugadores_eq - entrantes
    
    return {
        'titulares':     titulares,
        'entrantes':     entrantes,
        'sustituciones': sustituciones,
        'goles':         goles,
        'tarjetas':      tarjetas,
    }



def get_kpis_buildup_v2(df_partido, equipo_id):
    df_eq = df_partido[df_partido['contestant_id']==equipo_id].copy()
    if len(df_eq) == 0:
        return {}

    pases = df_eq[df_eq['type_id']==1].copy()
    pases_dest = pases[pases['x_dest_m'].notna() & pases['y_dest_m'].notna()].copy()
    pases_ok   = pases[pases['outcome']==1]

    # Posesión
    pases_tot = len(df_partido[df_partido['type_id']==1])
    posesion  = round(len(pases)/pases_tot*100, 1) if pases_tot>0 else 50

    # Longitud media y % largos
    if len(pases_dest) > 0:
        pases_dest['dist'] = np.sqrt(
            (pases_dest['x_dest_m']-pases_dest['x_m'])**2 +
            (pases_dest['y_dest_m']-pases_dest['y_m'])**2
        )
        long_media = round(pases_dest['dist'].mean(), 1)
        pct_largos = round((pases_dest['dist']>32).sum()/len(pases_dest)*100, 1)
    else:
        long_media = 0
        pct_largos = 0

    # Metros progresados — pases + carries con Δx > 0
    pases_prog_dest = pases_dest[pases_dest['outcome']==1].copy()
    if len(pases_prog_dest) > 0:
        pases_prog_dest['delta_x'] = pases_prog_dest['x_dest_m'] - pases_prog_dest['x_m']
        metros_pases = pases_prog_dest[pases_prog_dest['delta_x']>0]['delta_x'].sum()
    else:
        metros_pases = 0

    carries = df_eq[
        (df_eq['type_id']==43) &
        (df_eq['x_m'].notna()) &
        (df_eq['x_dest_m'].notna()) &
        (df_eq['outcome']==1)
    ].copy()
    if len(carries) > 0:
        carries['delta_x'] = carries['x_dest_m'] - carries['x_m']
        metros_carries = carries[carries['delta_x']>0]['delta_x'].sum()
    else:
        metros_carries = 0

    metros_prog = round(metros_pases + metros_carries, 0)

    # Velocidad progresión
    if len(pases_prog_dest) > 0:
        prog_fwd = pases_prog_dest[pases_prog_dest['delta_x']>0]
        vel_prog = round(prog_fwd['delta_x'].mean(), 1) if len(prog_fwd)>0 else 0
    else:
        vel_prog = 0

    # Secuencias largas
    pases_sorted = pases.sort_values(['period_id','time_min']).copy()
    secuencias = []
    sec_actual = 0
    for _, p in pases_sorted.iterrows():
        if p['outcome']==1:
            sec_actual += 1
        else:
            if sec_actual > 0:
                secuencias.append(sec_actual)
            sec_actual = 0
    if sec_actual > 0:
        secuencias.append(sec_actual)

    sec_largas = len([s for s in secuencias if s>=10])
    sec_media  = round(np.mean(secuencias), 1) if secuencias else 0

    return {
        'posesion':        posesion,
        'pct_precision':   round(len(pases_ok)/len(pases)*100,1) if len(pases)>0 else 0,
        'long_media_pase': long_media,
        'pct_largos':      pct_largos,
        'metros_prog':     int(metros_prog),
        'vel_progresion':  vel_prog,
        'sec_largas':      sec_largas,
        'sec_media':       sec_media,
        'n_pases':         len(pases),
    }


def get_kpis_creacion_v2(df_partido, equipo_id):
    df_eq  = df_partido[df_partido['contestant_id']==equipo_id].copy()
    df_riv = df_partido[df_partido['contestant_id']!=equipo_id].copy()
    if len(df_eq) == 0:
        return {}

    pases      = df_eq[df_eq['type_id']==1].copy()
    pases_dest = pases[pases['x_dest_m'].notna() & pases['y_dest_m'].notna()].copy()

    # Pases progresivos
    if len(pases_dest) > 0:
        pases_dest['delta_x'] = pases_dest['x_dest_m'] - pases_dest['x_m']
        prog     = pases_dest[pases_dest['delta_x']>=10]
        prog_ok  = prog[prog['outcome']==1]
        pct_prog = round(len(prog_ok)/len(prog)*100,1) if len(prog)>0 else 0
    else:
        prog = prog_ok = pd.DataFrame()
        pct_prog = 0

    # Centros
    if 'Cross' in df_eq.columns:
        centros    = df_eq[(df_eq['type_id']==1) &
                          (df_eq['Cross'].astype(str).str.lower()=='si')]
        centros_ok = centros[centros['outcome']==1]
    else:
        centros = centros_ok = pd.DataFrame()

    # Zona 14
    zona14 = df_eq[
        (df_eq['type_id']==1) &
        (df_eq['x_m']>75) & (df_eq['x_m']<=88.5) &
        (df_eq['y_m'].between(20,48)) &
        (df_eq['outcome']==1)
    ]

    # Entradas último tercio
    entradas_ut = pases_dest[
        (pases_dest['x_m']<70) & (pases_dest['x_dest_m']>=70)
    ] if len(pases_dest)>0 else pd.DataFrame()
    entradas_ut_ok = entradas_ut[entradas_ut['outcome']==1] if len(entradas_ut)>0 else pd.DataFrame()

    # Entradas área
    entradas_area = pases_dest[
        (pases_dest['x_dest_m']>88.5) &
        (pases_dest['y_dest_m'].between(13.6,54.4))
    ] if len(pases_dest)>0 else pd.DataFrame()

    # Ratio banda/centro
    ev_of = df_eq[(df_eq['x_m']>35) & df_eq['type_id'].isin([1,43,3])]
    if len(ev_of)>0:
        banda  = ev_of[(ev_of['y_m']<20.4)|(ev_of['y_m']>47.6)]
        centro = ev_of[(ev_of['y_m']>=20.4)&(ev_of['y_m']<=47.6)]
        ratio_bc = round(len(banda)/len(centro),2) if len(centro)>0 else 0
    else:
        ratio_bc = 0

    # Origen ocasiones — simplificado
    tiros = df_eq[df_eq['type_id'].isin([13,14,15,16]) & df_eq['x_m'].notna()].copy()
    if 'time_sec' in tiros.columns:
        tiros['ts'] = tiros['time_min']*60 + tiros['time_sec'].fillna(0)
    else:
        tiros['ts'] = tiros['time_min']*60

    recs = df_eq[df_eq['type_id']==49].copy()
    if 'time_sec' in recs.columns:
        recs['ts'] = recs['time_min']*60 + recs['time_sec'].fillna(0)
    else:
        recs['ts'] = recs['time_min']*60

    origen = {'transicion':0, 'abp':0, 'posicional':0}
    for _, tiro in tiros.iterrows():
        t = tiro['ts']
        # Transición — recuperación en 10s previos
        recs_prev = recs[(recs['ts']>=t-10) & (recs['ts']<=t)]
        # ABP — free kick tomado
        es_abp = False
        if 'Free kick taken' in tiro.index:
            es_abp = str(tiro.get('Free kick taken','')).lower()=='si'

        if es_abp:
            origen['abp'] += 1
        elif len(recs_prev) > 0:
            origen['transicion'] += 1
        else:
            origen['posicional'] += 1

    n_t = len(tiros)

    return {
        'pases_prog':      len(prog),
        'pases_prog_ok':   len(prog_ok),
        'pct_prog':        pct_prog,
        'centros':         len(centros),
        'centros_ok':      len(centros_ok),
        'zona14':          len(zona14),
        'entradas_ut':     len(entradas_ut),
        'entradas_ut_ok':  len(entradas_ut_ok),
        'entradas_area':   len(entradas_area),
        'ratio_bc':        ratio_bc,
        'origen_trans':    round(origen['transicion']/n_t*100,1) if n_t>0 else 0,
        'origen_abp':      round(origen['abp']/n_t*100,1) if n_t>0 else 0,
        'origen_posic':    round(origen['posicional']/n_t*100,1) if n_t>0 else 0,
    }


def get_kpis_finalizacion_v2(df_partido, equipo_id, modelo_xg, scaler_xg):
    df_eq = df_partido[df_partido['contestant_id']==equipo_id].copy()
    if len(df_eq) == 0:
        return {}

    tiros        = df_eq[df_eq['type_id'].isin([13,14,15,16]) & df_eq['x_m'].notna()].copy()
    tiros_puerta = df_eq[df_eq['type_id'].isin([15,16]) & df_eq['x_m'].notna()]
    goles        = df_eq[(df_eq['type_id']==16) & (df_eq['outcome']==1)]

    xg = 0
    if len(tiros) > 0:
        xg_s = calcular_xg_df(tiros, modelo_xg, scaler_xg)
        xg   = round(float(xg_s.sum()), 2) if len(xg_s)>0 else 0

    xg_por_tiro = round(xg/len(tiros), 3) if len(tiros)>0 else 0

    tiros_area = tiros[
        (tiros['x_m']>88.5) & (tiros['y_m'].between(13.6,54.4))
    ]
    pct_tiros_area = round(len(tiros_area)/len(tiros)*100,1) if len(tiros)>0 else 0

    tiros['dist'] = np.sqrt((105-tiros['x_m'])**2 + (34-tiros['y_m'])**2)
    dist_media = round(tiros['dist'].mean(), 1) if len(tiros)>0 else 0

    # Cabezazos
    tiros_cabeza = tiros[tiros['Head'].astype(str).str.lower()=='si'] if 'Head' in tiros.columns else pd.DataFrame()

    # Big chances
    big_chances = tiros[tiros['Big Chance'].astype(str).str.lower()=='si'] if 'Big Chance' in tiros.columns else pd.DataFrame()
    bc_convertidas = big_chances[big_chances['type_id']==16] if len(big_chances)>0 else pd.DataFrame()

    return {
        'goles':           len(goles),
        'xg':              xg,
        'tiros':           len(tiros),
        'tiros_puerta':    len(tiros_puerta),
        'xg_por_tiro':     xg_por_tiro,
        'pct_tiros_area':  pct_tiros_area,
        'dist_media':      dist_media,
        'tiros_cabeza':    len(tiros_cabeza),
        'big_chances':     len(big_chances),
        'bc_convertidas':  len(bc_convertidas),
    }


def get_kpis_defensiva(df_partido, equipo_id, modelo_xg, scaler_xg):
    """KPIs defensivos para un partido específico."""
    df_eq  = df_partido[df_partido['contestant_id']==equipo_id].copy()
    df_riv = df_partido[df_partido['contestant_id']!=equipo_id].copy()

    if len(df_eq) == 0:
        return {}

    # PPDA
    acc_def      = df_eq[(df_eq['type_id'].isin([7,8,4])) & (df_eq['x_m']>52.5)]
    pases_riv_cp = df_riv[(df_riv['type_id']==1) & (df_riv['outcome']==1) & (df_riv['x_m']<52.5)]
    ppda = round(len(pases_riv_cp)/len(acc_def), 1) if len(acc_def)>0 else None

    # Recuperaciones
    recs       = df_eq[df_eq['type_id']==49]
    recs_altas = recs[recs['x_m']>60] if 'x_m' in recs.columns else pd.DataFrame()
    altura_rec = round(recs['x_m'].mean(), 1) if len(recs)>0 else 0

    # xG concedido
    tiros_riv = df_riv[df_riv['type_id'].isin([13,14,15,16]) & df_riv['x_m'].notna()].copy()
    xg_conc = 0
    if len(tiros_riv) > 0:
        xg_s = calcular_xg_df(tiros_riv, modelo_xg, scaler_xg)
        xg_conc = round(float(xg_s.sum()), 2) if len(xg_s)>0 else 0

    xg_conc_por_tiro = round(xg_conc/len(tiros_riv), 3) if len(tiros_riv)>0 else 0

    # Toques rival en área
    toques_riv_area = df_riv[
        (df_riv['x_m']>88.5) &
        (df_riv['y_m'].between(13.6,54.4)) &
        (df_riv['type_id'].isin([1,43,3]))
    ]

    # Intercepciones y tackles
    intercepciones = df_eq[df_eq['type_id']==8]
    tackles        = df_eq[df_eq['type_id']==7]
    tackles_ok     = tackles[tackles['outcome']==1]

    # Despejes
    despejes = df_eq[df_eq['type_id']==12]

    return {
        'ppda':             ppda,
        'recs_totales':     len(recs),
        'recs_altas':       len(recs_altas),
        'altura_rec':       altura_rec,
        'xg_concedido':     xg_conc,
        'xg_conc_por_tiro': xg_conc_por_tiro,
        'toques_riv_area':  len(toques_riv_area),
        'intercepciones':   len(intercepciones),
        'tackles':          len(tackles),
        'tackles_ok':       len(tackles_ok),
        'despejes':         len(despejes),
    }


def get_kpis_transiciones(df_partido, equipo_id, modelo_xg, scaler_xg):
    """KPIs de transiciones para un partido específico."""
    df_eq  = df_partido[df_partido['contestant_id']==equipo_id].copy()
    df_riv = df_partido[df_partido['contestant_id']!=equipo_id].copy()

    if len(df_eq) == 0:
        return {}

    VENTANA = 15  # segundos

    # Preparar timestamps
    for df in [df_eq, df_riv]:
        if 'time_sec' in df.columns:
            df['ts'] = df['time_min'] * 60 + df['time_sec'].fillna(0)
        else:
            df['ts'] = df['time_min'] * 60

    def _nearest_previous_action(shot_ts, actions):
        if actions.empty:
            return None
        diffs = shot_ts - actions['ts']
        candidates = actions[(diffs > 0) & (diffs <= VENTANA)].copy()
        if candidates.empty:
            return None
        candidates['_diff'] = shot_ts - candidates['ts']
        return candidates.sort_values('_diff').iloc[0]

    # ── Transición OFENSIVA — xG generado tras recuperación ──
    recs_eq    = df_eq[df_eq['type_id']==49].copy()
    tiros_eq   = df_eq[df_eq['type_id'].isin([13,14,15,16]) & df_eq['x_m'].notna()].copy()

    xg_trans = 0
    tiros_trans = []
    vel_trans_list = []

    if len(tiros_eq) > 0:
        xg_s = calcular_xg_df(tiros_eq, modelo_xg, scaler_xg)
        tiros_eq['xg'] = xg_s.reindex(tiros_eq.index).fillna(0)

    for _, tiro in tiros_eq.sort_values('ts').iterrows():
        rec = _nearest_previous_action(tiro['ts'], recs_eq)
        if rec is None:
            continue
        xg_trans += tiro.get('xg', 0)
        tiros_trans.append(tiro)
        vel_trans_list.append(tiro['ts'] - rec['ts'])

    vel_media = round(np.mean(vel_trans_list), 1) if vel_trans_list else np.nan

    # Recoveries → tiro: tiros únicos asociados a una recuperación previa cercana.
    recs_con_tiro = len(tiros_trans)
    pct_recs_tiro = round(recs_con_tiro/len(recs_eq)*100, 1) if len(recs_eq)>0 else 0

    # ── Transición DEFENSIVA — xG concedido post-pérdida ─────
    perdidas_eq = df_eq[
        (df_eq['type_id'].isin([1,43,3])) &
        (df_eq['outcome']==0)
    ].copy()
    tiros_riv   = df_riv[df_riv['type_id'].isin([13,14,15,16]) & df_riv['x_m'].notna()].copy()

    if len(tiros_riv) > 0:
        xg_s_riv = calcular_xg_df(tiros_riv, modelo_xg, scaler_xg)
        tiros_riv['xg'] = xg_s_riv.reindex(tiros_riv.index).fillna(0)

    xg_post_perd = 0
    tiros_post_perd = []
    perdidas_asociadas = set()

    for _, tiro in tiros_riv.sort_values('ts').iterrows():
        perd = _nearest_previous_action(tiro['ts'], perdidas_eq)
        if perd is None:
            continue
        xg_post_perd += tiro.get('xg', 0)
        tiros_post_perd.append(tiro)
        perdidas_asociadas.add(perd.name)

    n_perd_pelig = len(perdidas_asociadas)

    pct_perd_pelig = round(n_perd_pelig/len(perdidas_eq)*100, 1) if len(perdidas_eq)>0 else 0

    # Faltas tácticas — faltas en campo rival
    faltas_tac = df_eq[
        (df_eq['type_id']==4) &
        (df_eq['x_m']>52.5)
    ]

    return {
        'xg_trans':        round(xg_trans, 3),
        'tiros_trans':     len(tiros_trans),
        'vel_trans':       vel_media,
        'recs_con_tiro':   recs_con_tiro,
        'pct_recs_tiro':   pct_recs_tiro,
        'xg_post_perd':    round(xg_post_perd, 3),
        'tiros_post_perd': len(tiros_post_perd),
        'n_perd_pelig':    n_perd_pelig,
        'pct_perd_pelig':  pct_perd_pelig,
        'faltas_tacticas': len(faltas_tac),
    }


def get_game_state_timeline(overview, eventos_home, eventos_away):
    """Línea de tiempo de eventos clave del partido."""
    home_id     = overview['home_id']
    away_id     = overview['away_id']
    equipos     = overview['equipos']
    nombre_home = equipos.get(home_id,{}).get('nombre','Local')
    nombre_away = equipos.get(away_id,{}).get('nombre','Visitante')

    eventos_timeline = []

    # Goles — desde eventos_home que tiene todos
    for g in sorted(eventos_home['goles'], key=lambda x: x['minuto']):
        eq_nombre = nombre_home if g['equipo_id']==home_id else nombre_away
        eventos_timeline.append({
            'minuto':  g['minuto'],
            'tipo':    'gol',
            'texto':   f"⚽ {g['minuto']}' {g['jugador'].split()[-1]} ({eq_nombre})",
            'equipo':  'home' if g['equipo_id']==home_id else 'away',
        })

    # Sustituciones home
    subs_dict_home = {}
    for s in eventos_home['sustituciones']:
        m = s['minuto']
        if m not in subs_dict_home:
            subs_dict_home[m] = {}
        subs_dict_home[m][s['tipo']] = s['jugador'].split()[-1]
    for m, d in subs_dict_home.items():
        eventos_timeline.append({
            'minuto': m,
            'tipo':   'sub',
            'texto':  f"🔄 {m}' {nombre_home}: ⬇{d.get('sale','?')} ⬆{d.get('entra','?')}",
            'equipo': 'home',
        })

    # Sustituciones away
    subs_dict_away = {}
    for s in eventos_away['sustituciones']:
        m = s['minuto']
        if m not in subs_dict_away:
            subs_dict_away[m] = {}
        subs_dict_away[m][s['tipo']] = s['jugador'].split()[-1]
    for m, d in subs_dict_away.items():
        eventos_timeline.append({
            'minuto': m,
            'tipo':   'sub',
            'texto':  f"🔄 {m}' {nombre_away}: ⬇{d.get('sale','?')} ⬆{d.get('entra','?')}",
            'equipo': 'away',
        })

    return sorted(eventos_timeline, key=lambda x: x['minuto'])


def plot_match_header(overview, eventos_home, eventos_away, form_home=None, form_away=None):
    FONDO = "#0F172A"
    TEXTO = "#F8FAFC"
    
    home_id  = overview['home_id']
    away_id  = overview['away_id']
    equipos  = overview['equipos']
    meta     = overview['meta']
    score    = overview['score_ft']
    score_ht = overview['score_ht']
    
    home = equipos.get(home_id, {})
    away = equipos.get(away_id, {})
    nombre_home = home.get('nombre', 'Local')
    nombre_away = away.get('nombre', 'Visitante')
    goles_home  = score.get('home', 0)
    goles_away  = score.get('away', 0)
    
    todos_goles = eventos_home['goles']
    gol_home = [f"⚽ {g['jugador'].split()[-1]} {g['minuto']}'"
                for g in todos_goles if g['equipo_id']==home_id]
    gol_away = [f"⚽ {g['jugador'].split()[-1]} {g['minuto']}'"
                for g in todos_goles if g['equipo_id']==away_id]
    
    def get_subs(eventos):
        subs_dict = {}
        for s in sorted(eventos['sustituciones'], key=lambda x: x['minuto']):
            m = s['minuto']
            if m not in subs_dict:
                subs_dict[m] = {}
            subs_dict[m][s['tipo']] = s['jugador'].split()[-1]
        return [f"{m}' ⬇{d.get('sale','?')} ⬆{d.get('entra','?')}"
                for m, d in sorted(subs_dict.items())]
    
    def get_tarjetas(eventos):
        result = []
        for t in sorted(eventos.get('tarjetas',[]), key=lambda x: x['minuto']):
            partes = str(t.get('jugador','')).strip().split()
            nombre = partes[-1] if partes else '?'
            result.append(f"{t['tipo']} {t['minuto']}' {nombre}")
        return result
    
    subs_home    = get_subs(eventos_home)
    subs_away    = get_subs(eventos_away)
    tarj_home    = get_tarjetas(eventos_home)
    tarj_away    = get_tarjetas(eventos_away)
    # Titulares ordenados por línea si tenemos formación
    ETIQ = {1: "GK", 2: "DEF", 3: "MED", 4: "DEL"}
    if form_home:
        tit_home = []
        for linea in [1, 2, 3, 4]:
            jug = form_home.get(linea, [])
            if jug:
                tit_home.append(f"{ETIQ[linea]}: {' · '.join(jug)}")
    else:
        tit_home = sorted(eventos_home.get('titulares', []))
    if form_away:
        tit_away = []
        for linea in [1, 2, 3, 4]:
            jug = form_away.get(linea, [])
            if jug:
                tit_away.append(f"{ETIQ[linea]}: {' · '.join(jug)}")
    else:
        tit_away = sorted(eventos_away.get('titulares', []))

    from plotly.subplots import make_subplots
    fig = make_subplots(
        rows=1, cols=3,
        column_widths=[0.35, 0.30, 0.35],
        specs=[[{"type":"table"},{"type":"table"},{"type":"table"}]]
    )
    
    def build_col(tit, goles, subs, tarjetas, formacion):
        rows = [
            f"<b>Formación: {formacion}</b>",
            "─── Titulares ───",
            *[f"  {t}" for t in tit],
        ]
        if goles:
            rows += ["─── Goles ───", *[f"  {g}" for g in goles]]
        else:
            rows += ["─── Goles ───", "  —"]
        if tarjetas:
            rows += ["─── Tarjetas ───", *[f"  {t}" for t in tarjetas]]
        if subs:
            rows += ["─── Sustituciones ───", *[f"  {s}" for s in subs]]
        else:
            rows += ["─── Sustituciones ───", "  —"]
        return rows

    # Columna izquierda — Local
    fig.add_trace(go.Table(
        header=dict(values=[f'<b>{nombre_home}</b>'],
                   fill_color='#1E3A5F', font=dict(color=TEXTO, size=14),
                   height=36, line_color='rgba(255,255,255,0.1)'),
        cells=dict(
            values=[build_col(tit_home, gol_home, subs_home, tarj_home,
                             home.get('formacion','?'))],
            fill_color='rgba(30,58,95,0.3)',
            font=dict(color=TEXTO, size=11),
            line_color='rgba(255,255,255,0.05)',
            height=24, align='left',
        )
    ), row=1, col=1)
    
    # Columna central
    def fmt(v_home, v_away, mejor='mayor'):
        try:
            vh = float(str(v_home).replace('%','').replace('m','').replace('s','').replace('—','0'))
            va = float(str(v_away).replace('%','').replace('m','').replace('s','').replace('—','0'))
            sh = " ✓" if (vh>va if mejor=='mayor' else vh<va) else ""
            sa = " ✓" if (va>vh if mejor=='mayor' else va<vh) else ""
        except:
            sh = sa = ""
        return f"{v_home}{sh}", f"{v_away}{sa}"
    
    stats = [
        ("xG",              fmt(f"{home.get('xg',0):.2f}",         f"{away.get('xg',0):.2f}")),
        ("Tiros",           fmt(home.get('tiros',0),                 away.get('tiros',0))),
        ("Tiros a puerta",  fmt(home.get('tiros_puerta',0),          away.get('tiros_puerta',0))),
        ("Posesión",        fmt(f"{home.get('posesion',0):.0f}%",   f"{away.get('posesion',0):.0f}%")),
        ("Pases",           fmt(home.get('pases',0),                 away.get('pases',0))),
        ("Precisión pase",  fmt(f"{home.get('precision',0):.0f}%",  f"{away.get('precision',0):.0f}%")),
        ("PPDA",            fmt(f"{home.get('ppda',0):.1f}" if home.get('ppda') else '—',
                                f"{away.get('ppda',0):.1f}" if away.get('ppda') else '—',
                                mejor='menor')),
        ("Duelos aéreos %", fmt(f"{home.get('pct_aereos',0):.0f}%", f"{away.get('pct_aereos',0):.0f}%")),
        ("Dribbles compl.", fmt(f"{home.get('takeons_ok',0)}/{home.get('takeons',0)}",
                                f"{away.get('takeons_ok',0)}/{away.get('takeons',0)}")),
        ("Rec. altas",      fmt(home.get('recs_altas',0),            away.get('recs_altas',0))),
        ("Altura rec. (m)", fmt(f"{home.get('altura_rec',0):.1f}",  f"{away.get('altura_rec',0):.1f}")),
    ]
    
    ht_str = f"HT: {score_ht.get('home',0)}-{score_ht.get('away',0)}"
    stats_rows = [
        meta.get('competicion',''),
        meta.get('stage',''),
        meta.get('fecha',''),
        f"<b>{nombre_home}</b>",
        f"<b>{goles_home} — {goles_away}</b>",
        f"<b>{nombre_away}</b>",
        ht_str,
        "──────────",
        *[f"{vh}  {lbl}  {va}" for lbl,(vh,va) in stats],
    ]
    
    fig.add_trace(go.Table(
        header=dict(values=['<b>Estadísticas</b>'],
                   fill_color='#0F172A', font=dict(color=TEXTO, size=13),
                   height=36, line_color='rgba(255,255,255,0.1)'),
        cells=dict(values=[stats_rows],
                  fill_color='rgba(0,0,0,0.2)',
                  font=dict(color=TEXTO, size=12),
                  line_color='rgba(255,255,255,0.05)',
                  height=28, align='center')
    ), row=1, col=2)
    
    # Columna derecha — Visitante
    fig.add_trace(go.Table(
        header=dict(values=[f'<b>{nombre_away}</b>'],
                   fill_color='#8B1A1A', font=dict(color=TEXTO, size=14),
                   height=36, line_color='rgba(255,255,255,0.1)'),
        cells=dict(
            values=[build_col(tit_away, gol_away, subs_away, tarj_away,
                             away.get('formacion','?'))],
            fill_color='rgba(139,26,26,0.2)',
            font=dict(color=TEXTO, size=11),
            line_color='rgba(255,255,255,0.05)',
            height=24, align='left',
        )
    ), row=1, col=3)
    
    fig.update_layout(
        paper_bgcolor=FONDO,
        font=dict(color=TEXTO, family='Arial'),
        height=650,
        margin=dict(l=10, r=10, t=10, b=10),
    )
    return fig


def plot_pn_partido(df_fuente, equipo_id, match_id, titulo=None):
    """Passing network para un partido individual — umbrales bajos."""
    df_eq = df_fuente[
        (df_fuente['contestant_id']==equipo_id) &
        (df_fuente['match_id']==match_id)
    ].copy()

    if len(df_eq) == 0:
        return go.Figure()

    # Titulares — top 11 por eventos en primer tiempo
    df_p1 = df_eq[df_eq['period_id']==1]
    top11 = df_p1.groupby('player_name')['type_id'].count().nlargest(11).index.tolist()

    # Pases entre titulares
    pases = df_eq[
        (df_eq['type_id']==1) & (df_eq['outcome']==1) &
        (df_eq['player_name'].isin(top11)) &
        (df_eq['x_m'].notna()) & (df_eq['y_m'].notna())
    ].copy()

    if len(pases) == 0:
        return go.Figure()

    sort_cols = ['period_id','time_min']
    if 'time_sec' in pases.columns:
        sort_cols.append('time_sec')
    pases = pases.sort_values(sort_cols).copy()
    pases['receptor'] = pases['player_name'].shift(-1)
    pases['receptor_match'] = pases['match_id'].shift(-1)
    pases = pases[
        (pases['receptor_match']==pases['match_id']) &
        (pases['receptor'].isin(top11)) &
        (pases['receptor']!=pases['player_name']) &
        (pases['receptor'].notna())
    ].copy()

    # Posición media
    pos = df_eq[df_eq['player_name'].isin(top11)].groupby('player_name').agg(
        x_medio=('x_m','mean'),
        y_medio=('y_m','mean'),
        n=('type_id','count')
    ).reset_index()
    pos = pos[pos['x_medio']>5].copy()

    # Conexiones — umbral mínimo 3 pases
    conn = pases.groupby(['player_name','receptor']).size().reset_index(name='n_pases')
    conn = conn[conn['n_pases'] >= 3].copy()

    # Nombres cortos
    nombres = {pid: str(pid).strip().split()[-1] for pid in top11}

    FONDO = "#0F172A"
    TEXTO = "#F8FAFC"

    fig = go.Figure()
    dibujar_campo_completo(fig)

    # Conexiones
    max_n = conn['n_pases'].max() if len(conn)>0 else 1
    for _, c in conn.iterrows():
        orig = pos[pos['player_name']==c['player_name']]
        dest = pos[pos['player_name']==c['receptor']]
        if len(orig)==0 or len(dest)==0:
            continue
        grosor   = (c['n_pases']/max_n)*8 + 0.5
        opacidad = 0.2 + (c['n_pases']/max_n)*0.7
        fig.add_trace(go.Scatter(
            x=[orig['x_medio'].iloc[0], dest['x_medio'].iloc[0], None],
            y=[orig['y_medio'].iloc[0], dest['y_medio'].iloc[0], None],
            mode='lines',
            line=dict(width=grosor, color=f"rgba(255,255,255,{opacidad:.2f})"),
            showlegend=False, hoverinfo='skip'
        ))

    # Nodos
    recepciones = pases.groupby('receptor').size().reset_index(name='rec')
    recepciones.columns = ['player_name','rec']
    pos = pos.merge(recepciones, on='player_name', how='left')
    pos['rec'] = pos['rec'].fillna(1)
    max_rec = pos['rec'].max()
    tamanos = ((pos['rec']/max_rec)*30+8).tolist()
    labels  = [nombres.get(p, str(p)[:8]) for p in pos['player_name']]

    fig.add_trace(go.Scatter(
        x=pos['x_medio'].tolist(),
        y=pos['y_medio'].tolist(),
        mode='markers+text',
        marker=dict(size=tamanos, color=COLORES.get('rival','#E74C3C'),
                   line=dict(color='white',width=2), opacity=0.9),
        text=labels, textposition='top center',
        textfont=dict(size=9, color=TEXTO),
        showlegend=False,
        hovertemplate='%{text}<extra></extra>'
    ))

    fig.update_layout(
        title=dict(text=titulo or 'Passing network',
                  font=dict(size=14, color=TEXTO)),
        plot_bgcolor=FONDO, paper_bgcolor=FONDO,
        font=dict(color=TEXTO),
        height=400, autosize=True, showlegend=False,
        xaxis=dict(range=[-4,109], showgrid=False,
                  zeroline=False, showticklabels=False),
        yaxis=dict(range=[-2,70], showgrid=False,
                  zeroline=False, showticklabels=False),
        margin=dict(l=10,r=10,t=60,b=10),
    )
    return fig


def plot_pases_buildup(df_partido, equipo_id, titulo=None):
    """
    Mapa de pases desde campo propio (x<52.5).
    Muestra origen y destino — cómo progresa el equipo.
    Verde = completado, Rojo = fallado.
    """
    FONDO = "#0F172A"
    TEXTO = "#F8FAFC"

    nombre = df_partido[df_partido['contestant_id']==equipo_id]['team_short'].iloc[0]
    if titulo is None:
        titulo = f"Progresión desde campo propio — {nombre}"

    df_eq = df_partido[
        (df_partido['contestant_id']==equipo_id) &
        (df_partido['type_id']==1) &
        (df_partido['x_m'].notna()) &
        (df_partido['x_m'] < 52.5) &
        (df_partido['x_dest_m'].notna()) &
        (df_partido['y_dest_m'].notna())
    ].copy()

    if len(df_eq) == 0:
        return go.Figure()

    n_total = len(df_eq)
    n_ok    = (df_eq['outcome']==1).sum()

    # Separar pases cortos (<20m) y largos (>20m) para claridad visual
    df_eq['dist'] = np.sqrt(
        (df_eq['x_dest_m']-df_eq['x_m'])**2 +
        (df_eq['y_dest_m']-df_eq['y_m'])**2
    )
    df_cortos = df_eq[df_eq['dist'] <= 20]
    df_largos = df_eq[df_eq['dist'] > 20]

    fig = go.Figure()

    # Campo completo
    cl = "rgba(255,255,255,0.3)"
    fig.add_shape(type="rect", x0=0, y0=0, x1=105, y1=68,
                 line=dict(color=cl, width=1.5))
    fig.add_shape(type="line", x0=52.5, y0=0, x1=52.5, y1=68,
                 line=dict(color=cl, width=1.5))
    fig.add_shape(type="rect", x0=0, y0=13.84, x1=16.5, y1=54.16,
                 line=dict(color=cl, width=1.5))
    fig.add_shape(type="rect", x0=0, y0=24.84, x1=5.5, y1=43.16,
                 line=dict(color=cl, width=1.5))
    fig.add_shape(type="rect", x0=-2, y0=30.34, x1=0, y1=37.66,
                 line=dict(color=cl, width=2))
    fig.add_shape(type="rect", x0=88.5, y0=13.84, x1=105, y1=54.16,
                 line=dict(color=cl, width=1.5))
    fig.add_shape(type="rect", x0=105, y0=30.34, x1=107, y1=37.66,
                 line=dict(color=cl, width=2))

    # Línea de campo propio
    fig.add_shape(type="line", x0=52.5, y0=0, x1=52.5, y1=68,
                 line=dict(color="rgba(255,255,0,0.3)", width=1, dash="dot"))

    # Pases cortos — más transparentes
    for _, pase in df_cortos.iterrows():
        completado = pase['outcome'] == 1
        color = "rgba(39,174,96,0.25)" if completado else "rgba(231,76,60,0.25)"
        fig.add_trace(go.Scatter(
            x=[pase['x_m'], pase['x_dest_m'], None],
            y=[pase['y_m'], pase['y_dest_m'], None],
            mode='lines',
            line=dict(color=color, width=1),
            showlegend=False, hoverinfo='skip'
        ))

    # Pases largos — más visibles
    for _, pase in df_largos.iterrows():
        completado = pase['outcome'] == 1
        color = "rgba(39,174,96,0.7)" if completado else "rgba(231,76,60,0.7)"
        fig.add_trace(go.Scatter(
            x=[pase['x_m'], pase['x_dest_m'], None],
            y=[pase['y_m'], pase['y_dest_m'], None],
            mode='lines',
            line=dict(color=color, width=2),
            showlegend=False, hoverinfo='skip'
        ))
        # Punto destino
        fig.add_trace(go.Scatter(
            x=[pase['x_dest_m']], y=[pase['y_dest_m']],
            mode='markers',
            marker=dict(size=6, color=color,
                       line=dict(color='white', width=0.5)),
            showlegend=False,
            hovertemplate=(
                f"{'✓' if completado else '✗'} "
                f"Dist: {pase['dist']:.0f}m<extra></extra>"
            )
        ))

    # Leyenda
    for color, label in [
        ("rgba(39,174,96,0.9)", f"Completado ({n_ok})"),
        ("rgba(231,76,60,0.9)", f"Fallado ({n_total-n_ok})"),
    ]:
        fig.add_trace(go.Scatter(
            x=[None], y=[None], mode='markers',
            marker=dict(size=10, color=color), name=label
        ))

    # Stats
    dist_media = df_eq['dist'].mean()
    pct_largos = len(df_largos)/n_total*100

    fig.add_annotation(
        x=80, y=5,
        text=f"Total: {n_total} | Precisión: {n_ok/n_total*100:.0f}% | "
             f"Dist. media: {dist_media:.0f}m | Largos: {pct_largos:.0f}%",
        showarrow=False,
        font=dict(size=10, color=TEXTO),
        bgcolor="rgba(0,0,0,0.5)",
        bordercolor="rgba(255,255,255,0.2)",
        borderwidth=1
    )

    fig.update_layout(
        title=dict(text=titulo, font=dict(size=13, color=TEXTO)),
        plot_bgcolor=FONDO, paper_bgcolor=FONDO,
        font=dict(color=TEXTO, family='Arial'),
        height=420, width=750,
        showlegend=True,
        legend=dict(x=0.65, y=0.02,
                   bgcolor='rgba(0,0,0,0.4)',
                   font=dict(size=10, color=TEXTO)),
        xaxis=dict(range=[-4,109], showgrid=False,
                  zeroline=False, showticklabels=False),
        yaxis=dict(range=[-2,70], showgrid=False,
                  zeroline=False, showticklabels=False),
        margin=dict(l=10, r=10, t=50, b=10),
    )
    return fig


def plot_distribucion_portero_json(json_path, equipo_id, df_partido, titulo=None):
    """
    Mapa de distribución del portero — saques de puerta desde JSON.
    Incluye qualifiers 124 (Goal Kick), 198 (GK hoof), 199 (Gk kick from hands).
    """
    FONDO = "#0F172A"
    TEXTO = "#F8FAFC"

    with open(json_path, 'r') as f:
        data = json.load(f)

    eventos = data['liveData']['event']

    # Identificar portero del equipo: priorizar formación/posición antes que
    # posición media, porque un lateral con pocos eventos muy bajos puede quedar
    # por detrás del arquero en partidos concretos.
    df_eq = df_partido[df_partido['contestant_id']==equipo_id].copy()
    portero_nombre = None
    portero_id_hint = None
    if {"Team Player Formation", "player_name"}.issubset(df_eq.columns):
        slot = pd.to_numeric(df_eq["Team Player Formation"], errors="coerce")
        keepers = df_eq[(slot == 1) & df_eq["player_name"].notna()].copy()
        sort_cols = [c for c in ["time_min", "time_sec"] if c in keepers.columns]
        if sort_cols:
            keepers = keepers.sort_values(sort_cols)
        if not keepers.empty:
            portero_nombre = keepers.iloc[0]["player_name"]
            portero_id_hint = keepers.iloc[0].get("player_id")
    if not portero_nombre and {"Player Position", "player_name"}.issubset(df_eq.columns):
        pos_col = pd.to_numeric(df_eq["Player Position"], errors="coerce")
        keepers = df_eq[(pos_col == 1) & df_eq["player_name"].notna()].copy()
        sort_cols = [c for c in ["time_min", "time_sec"] if c in keepers.columns]
        if sort_cols:
            keepers = keepers.sort_values(sort_cols)
        if not keepers.empty:
            portero_nombre = keepers.iloc[0]["player_name"]
            portero_id_hint = keepers.iloc[0].get("player_id")
    if not portero_nombre:
        pos = df_eq[df_eq['player_name'].notna() & df_eq['x_m'].notna()].groupby('player_name').agg(
            x_medio=('x_m','mean')
        ).reset_index().sort_values('x_medio')
        if len(pos) == 0:
            return go.Figure()
        portero_nombre = pos.iloc[0]['player_name']

    # Buscar player_id del portero
    portero_id = None
    for e in eventos:
        if e.get('contestantId') != equipo_id:
            continue
        if portero_id_hint is not None and str(e.get('playerId')) == str(portero_id_hint):
            portero_id = e.get('playerId')
            break
        if e.get('playerName') == portero_nombre:
            portero_id = e.get('playerId')
            break

    if not portero_id:
        return go.Figure()

    # Saques de puerta + distribuciones GK
    GK_QUALS = {
        124: "Saque de puerta",
        198: "GK hoof",
        199: "GK kick (manos)",
        123: "Lanzamiento portero",
    }

    pases_gk = []
    for e in eventos:
        if str(e.get('playerId')) != str(portero_id):
            continue
        if e.get('typeId') != 1:
            continue
        if e.get('periodId') not in [1, 2]:
            continue

        quals = {q['qualifierId']: q.get('value','Si') for q in e.get('qualifier',[])}

        # Verificar si es distribución del portero
        tipo_dist = None
        for qid, qnombre in GK_QUALS.items():
            if qid in quals:
                tipo_dist = qnombre
                break

        if not tipo_dist:
            continue

        # Coordenadas
        x_orig = float(e.get('x', 0)) * 105/100
        y_orig = float(e.get('y', 0)) * 68/100
        x_dest = float(quals[140]) * 105/100 if 140 in quals else None
        y_dest = float(quals[141]) * 68/100 if 141 in quals else None

        if x_dest is None or y_dest is None:
            continue

        pases_gk.append({
            'x_orig':     x_orig,
            'y_orig':     y_orig,
            'x_dest':     x_dest,
            'y_dest':     y_dest,
            'completado': e.get('outcome') == 1,
            'tipo':       tipo_dist,
            'minuto':     e.get('timeMin', 0),
        })

    if not pases_gk:
        return go.Figure()

    df_gk = pd.DataFrame(pases_gk)
    n_total = len(df_gk)
    n_ok    = df_gk['completado'].sum()

    if titulo is None:
        titulo = f"Distribución del portero — {portero_nombre}"

    df_gk["dist"] = np.sqrt(
        (df_gk["x_dest"] - df_gk["x_orig"]) ** 2 +
        (df_gk["y_dest"] - df_gk["y_orig"]) ** 2
    )
    df_gk["x_dest"] = df_gk["x_dest"].clip(0, 105)
    df_gk["y_dest"] = df_gk["y_dest"].clip(0, 68)
    df_gk["x_orig"] = df_gk["x_orig"].clip(0, 105)
    df_gk["y_orig"] = df_gk["y_orig"].clip(0, 68)

    fig = go.Figure()
    dibujar_campo_completo(fig)
    ok_color = "rgba(88, 204, 139, 0.76)"
    fail_color = "rgba(238, 93, 93, 0.62)"
    origin_color = "#F4C95D"

    def zona_destino(x, y):
        largo = "Corto" if x < 35 else "Medio" if x < 70 else "Largo"
        lado = "derecha" if y < 22.67 else "centro" if y < 45.33 else "izquierda"
        return f"{largo} {lado}"

    fig.add_trace(go.Scatter(
        x=[None], y=[None], mode="lines",
        line=dict(color=ok_color, width=2.2),
        name="Completado",
        hoverinfo="skip",
    ))
    fig.add_trace(go.Scatter(
        x=[None], y=[None], mode="lines",
        line=dict(color=fail_color, width=2.0),
        name="Fallado",
        hoverinfo="skip",
    ))

    for idx, pase in df_gk.reset_index(drop=True).iterrows():
        completado = bool(pase["completado"])
        color = ok_color if completado else fail_color
        jitter = ((idx % 5) - 2) * 0.22
        x_orig = float(pase["x_orig"])
        y_orig = float(pase["y_orig"]) + jitter
        x_dest = float(pase["x_dest"])
        y_dest = float(pase["y_dest"]) + jitter
        tipo_largo = "Largo" if pase["dist"] > 32 else "Corto/medio"
        zona = zona_destino(x_dest, y_dest)
        fig.add_annotation(
            x=x_dest, y=y_dest,
            ax=x_orig, ay=y_orig,
            xref="x", yref="y", axref="x", ayref="y",
            showarrow=True,
            arrowhead=3,
            arrowsize=1.0,
            arrowwidth=1.7 if completado else 1.45,
            arrowcolor=color,
            opacity=0.78 if completado else 0.55,
        )
        fig.add_trace(go.Scatter(
            x=[x_dest], y=[y_dest],
            mode="markers",
            marker=dict(
                size=6,
                color=color,
                symbol="circle" if completado else "x",
                line=dict(color="rgba(255,255,255,0.75)", width=0.7),
            ),
            showlegend=False,
            customdata=[[portero_nombre, pase["minuto"], pase["dist"], "Completado" if completado else "Fallado", zona, tipo_largo]],
            hovertemplate=(
                "<b>%{customdata[0]}</b><br>"
                "Minuto: %{customdata[1]}<br>"
                "Distancia: %{customdata[2]:.0f} m<br>"
                "Resultado: %{customdata[3]}<br>"
                "Destino: %{customdata[4]}<br>"
                "Tipo: %{customdata[5]}<extra></extra>"
            ),
        ))

    fig.add_trace(go.Scatter(
        x=[df_gk['x_orig'].mean()],
        y=[df_gk['y_orig'].mean()],
        mode='markers',
        marker=dict(size=8, color=origin_color, symbol='circle',
                   line=dict(color='white', width=1.5)),
        showlegend=False,
        hovertemplate=f"{portero_nombre}<extra></extra>"
    ))

    # Stats
    dist_media = df_gk["dist"].mean()
    pct_largos = (df_gk["dist"] > 32).mean() * 100
    title_text = (
        f"{titulo}<br><sup>{portero_nombre} · Total {n_total} · "
        f"Precisión {n_ok/n_total*100:.0f}% · Dist. media {dist_media:.0f}m · "
        f"Pases largos {pct_largos:.0f}%</sup>"
    )

    if n_total < 5:
        fig.add_annotation(
            x=52.5, y=-4.5,
            text="Muestra pequeña de pases del portero",
            showarrow=False,
            font=dict(size=11, color="#cbd5e1"),
            bgcolor="rgba(8,12,18,0.72)",
            bordercolor="rgba(255,255,255,0.16)",
            borderwidth=1,
        )

    fig.update_layout(
        title=dict(text=title_text, font=dict(size=13, color=TEXTO)),
        plot_bgcolor=FONDO, paper_bgcolor=FONDO,
        font=dict(color=TEXTO, family='Inter, Arial, sans-serif'),
        height=420, width=700,
        showlegend=True,
        legend=dict(
            orientation="h",
            x=0.02, y=0.01,
            bgcolor="rgba(8,12,18,0.58)",
            bordercolor="rgba(255,255,255,0.12)",
            borderwidth=1,
            font=dict(size=10, color=TEXTO),
        ),
        hoverlabel=dict(
            bgcolor="rgba(12,18,25,0.96)",
            bordercolor="rgba(226,232,240,0.20)",
            font=dict(size=12, color=TEXTO),
        ),
        xaxis=dict(range=[-4,109], showgrid=False,
                  zeroline=False, showticklabels=False, fixedrange=True),
        yaxis=dict(range=[-6,72], showgrid=False,
                  zeroline=False, showticklabels=False, fixedrange=True),
        margin=dict(l=12, r=12, t=72, b=16),
    )
    return fig


def plot_kpis_fase(kpis_home, kpis_away, nombre_home, nombre_away, 
                   titulo, metricas_config):
    """
    Tabla comparativa de KPIs por fase para ambos equipos.
    metricas_config: lista de (key, label, formato, mejor)
    """
    FONDO = "#0F172A"
    TEXTO = "#F8FAFC"

    def fmt_val(kpis, key, formato):
        val = kpis.get(key, '—')
        if val == '—' or val is None:
            return '—'
        try:
            return formato.format(val)
        except:
            return str(val)

    def get_color(v_home, v_away, mejor):
        try:
            vh = float(str(v_home).replace('%','').replace('m','').replace('s',''))
            va = float(str(v_away).replace('%','').replace('m','').replace('s',''))
            if mejor == 'mayor':
                return ('rgba(53,183,121,0.22)' if vh>va else 'rgba(217,75,75,0.12)',
                        'rgba(53,183,121,0.22)' if va>vh else 'rgba(217,75,75,0.12)')
            else:
                return ('rgba(53,183,121,0.22)' if vh<va else 'rgba(217,75,75,0.12)',
                        'rgba(53,183,121,0.22)' if va<vh else 'rgba(217,75,75,0.12)')
        except:
            return '#101720', '#101720'

    labels   = []
    vals_h   = []
    vals_a   = []
    cols_h   = []
    cols_a   = []

    for key, label, formato, mejor in metricas_config:
        vh = fmt_val(kpis_home, key, formato)
        va = fmt_val(kpis_away, key, formato)
        ch, ca = get_color(vh, va, mejor)
        labels.append(label)
        vals_h.append(vh)
        vals_a.append(va)
        cols_h.append(ch)
        cols_a.append(ca)

    rows = []
    for key, label, formato, mejor in metricas_config:
        vh_raw = kpis_home.get(key)
        va_raw = kpis_away.get(key)
        if vh_raw is None or va_raw is None:
            continue
        try:
            vh = float(vh_raw)
            va = float(va_raw)
        except (TypeError, ValueError):
            continue
        if mejor == "menor":
            good_home = vh <= va
        elif mejor == "mayor":
            good_home = vh >= va
        else:
            good_home = None
        rows.append({
            "label": label,
            "home": vh,
            "away": va,
            "home_txt": fmt_val(kpis_home, key, formato),
            "away_txt": fmt_val(kpis_away, key, formato),
            "good_home": good_home,
        })

    if not rows:
        fig = go.Figure()
        fig.update_layout(
            title=dict(text=titulo, font=dict(size=14, color=TEXTO)),
            paper_bgcolor="#0f151d", plot_bgcolor="#0f151d",
            annotations=[dict(text="Sin datos suficientes", x=0.5, y=0.5, showarrow=False,
                              font=dict(color="#9aa6b2"))],
            height=260,
        )
        return fig

    for r in rows:
        denom = max(abs(r["home"]), abs(r["away"]), 1e-9)
        r["home_norm"] = abs(r["home"]) / denom
        r["away_norm"] = abs(r["away"]) / denom

    fig = go.Figure()
    n_rows = len(rows)
    for idx, r in enumerate(rows):
        y = n_rows - 1 - idx
        fill = "rgba(148,163,184,0.060)" if idx % 2 == 0 else "rgba(148,163,184,0.030)"
        home_w = 20 * r["home_norm"]
        away_w = 20 * r["away_norm"]
        fig.add_shape(
            type="rect", x0=0, x1=100, y0=y - 0.42, y1=y + 0.42,
            fillcolor=fill,
            line=dict(color="rgba(128,148,166,0.08)", width=1),
            layer="below",
        )
        fig.add_shape(
            type="rect", x0=16, x1=16 + home_w, y0=y - 0.22, y1=y + 0.22,
            fillcolor="rgba(79,155,209,0.82)",
            line=dict(color="rgba(190,220,245,0.42)", width=1),
        )
        fig.add_shape(
            type="rect", x0=64, x1=64 + away_w, y0=y - 0.22, y1=y + 0.22,
            fillcolor="rgba(215,162,56,0.84)",
            line=dict(color="rgba(250,222,165,0.42)", width=1),
        )
        fig.add_annotation(x=4, y=y, text=r["home_txt"], showarrow=False, xanchor="left",
                           font=dict(size=12, color=TEXTO))
        fig.add_annotation(x=50, y=y, text=r["label"], showarrow=False, xanchor="center",
                           font=dict(size=12, color="#aeb8c3"))
        fig.add_annotation(x=96, y=y, text=r["away_txt"], showarrow=False, xanchor="right",
                           font=dict(size=12, color="#fff7df"))
        if r["good_home"] is None:
            badge = "neutral"
            color = "rgba(154,166,178,0.86)"
        else:
            badge = f"mejor {nombre_home}" if r["good_home"] else f"mejor {nombre_away}"
            color = "rgba(53,183,121,0.95)" if r["good_home"] else "rgba(217,75,75,0.92)"
        fig.add_annotation(x=50, y=y, text=badge, showarrow=False,
                           font=dict(size=9, color=color), yshift=-18)
        fig.add_trace(go.Scatter(
            x=[50], y=[y], mode="markers",
            marker=dict(size=36, color="rgba(0,0,0,0)"),
            customdata=[[r["label"], r["home_txt"], r["away_txt"], badge]],
            hovertemplate=(
                "<b>%{customdata[0]}</b><br>"
                f"{nombre_home}: %{{customdata[1]}}<br>"
                f"{nombre_away}: %{{customdata[2]}}<br>"
                "%{customdata[3]}<extra></extra>"
            ),
            showlegend=False,
        ))
    fig.add_trace(go.Scatter(x=[None], y=[None], mode="markers",
                             marker=dict(size=10, color="rgba(79,155,209,0.82)"),
                             name=nombre_home))
    fig.add_trace(go.Scatter(x=[None], y=[None], mode="markers",
                             marker=dict(size=10, color="rgba(215,162,56,0.84)"),
                             name=nombre_away))
    fig.update_layout(
        title=dict(text=titulo, font=dict(size=14, color=TEXTO)),
        paper_bgcolor="#0f151d",
        plot_bgcolor="#0f151d",
        font=dict(color=TEXTO, family='Inter, Arial'),
        height=max(300, 86 + len(rows) * 38),
        margin=dict(l=26, r=26, t=62, b=30),
        legend=dict(orientation="h", x=0, y=1.08, bgcolor="rgba(15,21,29,0.0)"),
        xaxis=dict(
            range=[0, 100],
            showgrid=False,
            zeroline=False,
            showticklabels=False,
            fixedrange=True,
        ),
        yaxis=dict(
            range=[-0.6, n_rows - 0.4],
            showgrid=False,
            showticklabels=False,
            zeroline=False,
            fixedrange=True,
        ),
    )
    return fig
