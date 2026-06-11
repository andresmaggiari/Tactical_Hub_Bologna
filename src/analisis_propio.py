
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import pickle
from pathlib import Path

# Importar helpers compartidos desde analisis_rival
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))
from src.analisis_rival import (
    COLORES, TIROS, calcular_xg_df, calcular_distancia, calcular_angulo,
    dibujar_campo_completo, agregar_zona14, get_layout_campo,
    per90, get_minutos
)

MEI_V2_PHASES = [
    ("Inicio", "MEI_Inicio", "salida y consolidación", 0.10),
    ("Creación", "MEI_Creacion", "progresión y generación", 0.20),
    ("Finalización", "MEI_Finalizacion", "volumen y calidad de remate", 0.15),
    ("Defensiva", "MEI_Defensiva", "organización sin balón", 0.20),
    ("Trans. Def.", "MEI_TransDef", "protección tras pérdida", 0.25),
    ("Trans. Of.", "MEI_TransOf", "amenaza tras recuperación", 0.10),
]

# ============================================================
# HELPERS
# ============================================================

def get_color_mei(valor):
    if valor >= 75:
        return COLORES["verde"]
    elif valor >= 60:
        return "#9ACD32"
    elif valor >= 40:
        return "#F39C12"
    else:
        return COLORES["rojo"]

def get_competicion_simbolo(comp):
    comp = str(comp).lower()
    if "serie" in comp:
        return "SA"
    elif "champions" in comp or "ucl" in comp:
        return "UCL"
    elif "europa" in comp or "uel" in comp:
        return "UEL"
    elif "coppa" in comp:
        return "COP"
    return "OTR"

# ============================================================
# EVOLUCIÓN MEI
# ============================================================

def plot_mei_evolucion(df_mei, rolling=5, titulo=None):
    if titulo is None:
        titulo = f"Evolución MEI — Bologna FC (últimos {len(df_mei)} partidos)"

    df = df_mei.sort_values("local_date").copy()
    df["local_date"] = pd.to_datetime(df["local_date"])
    df["n"] = range(1, len(df) + 1)
    df["mei_rolling"] = df["MEI"].rolling(rolling, min_periods=1).mean()
    df["comp_sym"] = df["competition_name"].apply(get_competicion_simbolo)

    fig = go.Figure()

    fig.add_hrect(y0=60, y1=100, fillcolor="rgba(39,174,96,0.05)", line_width=0,
                  annotation_text="Buena ejecución", annotation_position="top right",
                  annotation_font=dict(size=9, color="rgba(39,174,96,0.5)"))
    fig.add_hrect(y0=45, y1=60, fillcolor="rgba(243,156,18,0.05)", line_width=0)
    fig.add_hrect(y0=0, y1=45, fillcolor="rgba(231,76,60,0.05)", line_width=0)

    for y, color in [(60, "rgba(39,174,96,0.3)"), (45, "rgba(243,156,18,0.3)")]:
        fig.add_hline(y=y, line_dash="dot", line_color=color, line_width=1)

    for res, nombre, color in [("W", "Victoria", COLORES["verde"]),
                                ("D", "Empate",   "#F39C12"),
                                ("L", "Derrota",  COLORES["rojo"])]:
        df_res = df[df["resultado"] == res]
        if len(df_res) == 0:
            continue
        fig.add_trace(go.Scatter(
            x=df_res["n"], y=df_res["MEI"], mode="markers",
            marker=dict(size=10, color=color, line=dict(color="white", width=1.5)),
            name=nombre,
            customdata=df_res[["description","resultado","competition_name","MEI"]].values,
            hovertemplate=(
                "<b>%{customdata[0]}</b><br>"
                "Resultado: %{customdata[1]}<br>"
                "Competición: %{customdata[2]}<br>"
                "MEI: %{customdata[3]:.1f}<extra></extra>"
            )
        ))

    fig.add_trace(go.Scatter(
        x=df["n"], y=df["MEI"], mode="lines",
        line=dict(color="rgba(255,255,255,0.15)", width=1),
        showlegend=False, hoverinfo="skip"
    ))
    fig.add_trace(go.Scatter(
        x=df["n"], y=df["mei_rolling"], mode="lines",
        line=dict(color="#6BAED6", width=2.5),
        name=f"Media móvil ({rolling} partidos)",
        hovertemplate=f"Media {rolling} partidos: %{{y:.1f}}<extra></extra>"
    ))

    fig.update_layout(
        title=dict(text=titulo, font=dict(size=14, color=COLORES["texto"])),
        plot_bgcolor=COLORES["fondo"], paper_bgcolor=COLORES["fondo"],
        font=dict(color=COLORES["texto"], family="Arial"),
        height=380,
        xaxis=dict(
            gridcolor="rgba(255,255,255,0.05)",
            title="Número de partido",
            tickfont=dict(size=10),
        ),
        yaxis=dict(range=[0, 100], gridcolor="rgba(255,255,255,0.05)", title="MEI"),
        legend=dict(orientation="h", x=0, y=-0.2, bgcolor="rgba(0,0,0,0.3)"),
        margin=dict(l=60, r=20, t=50, b=60),
    )
    return fig

# ============================================================
# RADAR MEI
# ============================================================

def plot_radar_mei(df_mei, match_id=None, titulo=None):
    subindices = [phase[1] for phase in MEI_V2_PHASES]
    labels_radar = [phase[0] for phase in MEI_V2_PHASES]

    if titulo is None:
        titulo = "Radar MEI — Bologna FC"

    fig = go.Figure()

    df_w = df_mei[df_mei["resultado"] == "W"]
    if len(df_w) > 0:
        vals_w = [df_w[s].mean() for s in subindices]
        fig.add_trace(go.Scatterpolar(
            r=vals_w + [vals_w[0]], theta=labels_radar + [labels_radar[0]],
            fill="toself", fillcolor="rgba(39,174,96,0.15)",
            line=dict(color=COLORES["verde"], width=2, dash="dot"),
            name=f"Victorias (n={len(df_w)})",
            hovertemplate="%{theta}: %{r:.1f}<extra>Victorias</extra>"
        ))

    df_l = df_mei[df_mei["resultado"] == "L"]
    if len(df_l) > 0:
        vals_l = [df_l[s].mean() for s in subindices]
        fig.add_trace(go.Scatterpolar(
            r=vals_l + [vals_l[0]], theta=labels_radar + [labels_radar[0]],
            fill="toself", fillcolor="rgba(231,76,60,0.15)",
            line=dict(color=COLORES["rojo"], width=2, dash="dot"),
            name=f"Derrotas (n={len(df_l)})",
            hovertemplate="%{theta}: %{r:.1f}<extra>Derrotas</extra>"
        ))

    if match_id is not None:
        df_m = df_mei[df_mei["match_id"] == match_id]
        if len(df_m) > 0:
            vals_m  = [df_m[s].iloc[0] for s in subindices]
            desc    = df_m["description"].iloc[0]
            res     = df_m["resultado"].iloc[0]
            mei_val = df_m["MEI"].iloc[0]
            color_p = (COLORES["verde"] if res == "W"
                       else "#F39C12" if res == "D"
                       else COLORES["rojo"])
            fig.add_trace(go.Scatterpolar(
                r=vals_m + [vals_m[0]], theta=labels_radar + [labels_radar[0]],
                fill="toself",
                fillcolor=f"rgba({int(color_p[1:3],16)},{int(color_p[3:5],16)},{int(color_p[5:7],16)},0.25)",
                line=dict(color=color_p, width=3),
                name=f"{desc[:25]} (MEI={mei_val:.0f})",
                hovertemplate="%{theta}: %{r:.1f}<extra>" + desc[:20] + "</extra>"
            ))

    fig.update_layout(
        polar=dict(
            radialaxis=dict(visible=True, range=[0, 100],
                           gridcolor="rgba(255,255,255,0.15)",
                           tickfont=dict(size=9, color=COLORES["texto"]),
                           tickvals=[25, 50, 75, 100]),
            angularaxis=dict(gridcolor="rgba(255,255,255,0.15)",
                            tickfont=dict(size=11, color=COLORES["texto"])),
            bgcolor=COLORES["fondo"]
        ),
        title=dict(text=titulo, font=dict(size=14, color=COLORES["texto"])),
        paper_bgcolor=COLORES["fondo"],
        font=dict(color=COLORES["texto"], family="Arial"),
        height=420, showlegend=True,
        legend=dict(x=0.82, y=0.95, bgcolor="rgba(0,0,0,0.4)", font=dict(size=10)),
        margin=dict(l=60, r=160, t=60, b=60),
    )
    return fig

# ============================================================
# BARRAS SUBÍNDICES POR PARTIDO
# ============================================================

def plot_subindices_partido(df_mei, match_id, titulo=None):
    subindices = [phase[1] for phase in MEI_V2_PHASES]
    labels_sub = [f"{phase[0]} ({phase[3]:.0%})" for phase in MEI_V2_PHASES]

    df_m = df_mei[df_mei["match_id"] == match_id]
    if len(df_m) == 0:
        return go.Figure()

    if titulo is None:
        titulo = f"Subíndices MEI v2 — partido vs promedio histórico"

    vals_partido  = [df_m[s].iloc[0] for s in subindices]
    vals_promedio = [df_mei[s].mean() for s in subindices]
    colores_barras = [get_color_mei(v) for v in vals_partido]

    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=vals_promedio, y=labels_sub, orientation="h",
        marker=dict(color="rgba(255,255,255,0.1)",
                   line=dict(color="rgba(255,255,255,0.3)", width=1)),
        name="Promedio temporada",
        hovertemplate="%{y}<br>Promedio histórico: %{x:.1f}<extra></extra>"
    ))
    fig.add_trace(go.Bar(
        x=vals_partido, y=labels_sub, orientation="h",
        marker_color=colores_barras, name="Este partido",
        text=[f"{v:.0f}" for v in vals_partido],
        textposition="outside",
        textfont=dict(size=11, color=COLORES["texto"]),
        hovertemplate="%{y}<br>Subíndice partido: %{x:.1f}<br>El peso entre paréntesis aporta al MEI global.<extra></extra>"
    ))

    fig.add_vline(x=60, line_dash="dot", line_color="rgba(39,174,96,0.4)", line_width=1)
    fig.add_vline(x=45, line_dash="dot", line_color="rgba(243,156,18,0.4)", line_width=1)

    fig.update_layout(
        title=dict(text=titulo, font=dict(size=14, color=COLORES["texto"])),
        barmode="overlay",
        plot_bgcolor=COLORES["fondo"], paper_bgcolor=COLORES["fondo"],
        font=dict(color=COLORES["texto"], family="Arial"),
        height=380,
        xaxis=dict(range=[0, 115], gridcolor="rgba(255,255,255,0.05)",
                  title="MEI subíndice"),
        yaxis=dict(gridcolor="rgba(255,255,255,0.05)"),
        legend=dict(x=0.65, y=0.05, bgcolor="rgba(0,0,0,0.3)", font=dict(size=10)),
        margin=dict(l=140, r=40, t=50, b=40),
    )
    return fig

# ============================================================
# PITCH MAPS POR PARTIDO
# ============================================================

def plot_bologna_tiros(df_fuente, match_id, bologna_id, df_mei, modelo_xg, scaler_xg, titulo=None):
    df_partido = df_fuente[
        (df_fuente["match_id"] == match_id) &
        (df_fuente["contestant_id"] == bologna_id)
    ].copy()

    if titulo is None:
        desc = df_mei[df_mei["match_id"]==match_id]["description"]
        titulo = f"Tiros Bologna — {desc.iloc[0] if len(desc)>0 else match_id}"

    tiros = df_partido[
        df_partido["type_id"].isin(TIROS) &
        df_partido["x_m"].notna() &
        df_partido["y_m"].notna() &
        (df_partido["x_m"] > 35)
    ].copy()

    fig = go.Figure()
    dibujar_campo_completo(fig)
    agregar_zona14(fig)

    if len(tiros) > 0:
        tiros["xg"]     = calcular_xg_df(tiros, modelo_xg, scaler_xg)
        tiros["es_gol"] = (tiros["type_id"] == 16).astype(int)

        no_gol = tiros[tiros["es_gol"] == 0]
        if len(no_gol) > 0:
            fig.add_trace(go.Scatter(
                x=no_gol["x_m"], y=no_gol["y_m"], mode="markers",
                marker=dict(size=no_gol["xg"].fillna(0.05)*50+7,
                           color="rgba(150,150,150,0.6)",
                           line=dict(color="white", width=0.8)),
                name="No gol",
                hovertemplate="xG: %{customdata:.3f}<extra>No gol</extra>",
                customdata=no_gol["xg"].fillna(0)
            ))
        gol = tiros[tiros["es_gol"] == 1]
        if len(gol) > 0:
            fig.add_trace(go.Scatter(
                x=gol["x_m"], y=gol["y_m"], mode="markers",
                marker=dict(size=gol["xg"].fillna(0.05)*50+10,
                           color=COLORES["verde"], symbol="star",
                           line=dict(color="white", width=0.8)),
                name="Gol",
                hovertemplate="xG: %{customdata:.3f}<extra>Gol</extra>",
                customdata=gol["xg"].fillna(0)
            ))

        xg_total = tiros["xg"].sum()
        goles    = tiros["es_gol"].sum()
        fig.add_annotation(x=20, y=5,
            text=f"Tiros: {len(tiros)}  |  xG: {xg_total:.2f}  |  Goles: {goles}",
            showarrow=False, font=dict(size=11, color=COLORES["texto"]),
            bgcolor="rgba(0,0,0,0.5)")

    layout = get_layout_campo(titulo)
    layout["showlegend"] = True
    layout["legend"] = dict(x=0.01, y=0.99, bgcolor="rgba(0,0,0,0.3)", font=dict(size=10))
    fig.update_layout(**layout)
    return fig


def plot_bologna_tiros_concedidos(df_fuente, match_id, bologna_id, df_mei, modelo_xg, scaler_xg, titulo=None):
    df_partido = df_fuente[df_fuente["match_id"] == match_id].copy()
    rival_ids  = [r for r in df_partido["contestant_id"].unique() if r != bologna_id]

    if titulo is None:
        desc = df_mei[df_mei["match_id"]==match_id]["description"]
        titulo = f"Tiros concedidos — {desc.iloc[0] if len(desc)>0 else match_id}"

    fig = go.Figure()
    dibujar_campo_completo(fig)
    agregar_zona14(fig)

    if rival_ids:
        df_rival = df_partido[df_partido["contestant_id"].isin(rival_ids)].copy()
        tiros_rival = df_rival[
            df_rival["type_id"].isin(TIROS) &
            df_rival["x_m"].notna() &
            df_rival["y_m"].notna()
        ].copy()

        if len(tiros_rival) > 0:
            tiros_rival["xg"]     = calcular_xg_df(tiros_rival, modelo_xg, scaler_xg)
            tiros_rival["es_gol"] = (tiros_rival["type_id"] == 16).astype(int)

            no_gol = tiros_rival[tiros_rival["es_gol"] == 0]
            if len(no_gol) > 0:
                fig.add_trace(go.Scatter(
                    x=no_gol["x_m"], y=no_gol["y_m"], mode="markers",
                    marker=dict(size=no_gol["xg"].fillna(0.05)*50+7,
                               color="rgba(150,150,150,0.5)",
                               line=dict(color="white", width=0.8)),
                    name="No gol",
                    hovertemplate="xG: %{customdata:.3f}<extra>No gol</extra>",
                    customdata=no_gol["xg"].fillna(0)
                ))
            gol = tiros_rival[tiros_rival["es_gol"] == 1]
            if len(gol) > 0:
                fig.add_trace(go.Scatter(
                    x=gol["x_m"], y=gol["y_m"], mode="markers",
                    marker=dict(size=gol["xg"].fillna(0.05)*50+10,
                               color=COLORES["rojo"], symbol="star",
                               line=dict(color="white", width=0.8)),
                    name="Gol concedido",
                    hovertemplate="xG: %{customdata:.3f}<extra>Gol concedido</extra>",
                    customdata=gol["xg"].fillna(0)
                ))

            xg_conc = tiros_rival["xg"].sum()
            goles_c = tiros_rival["es_gol"].sum()
            fig.add_annotation(x=20, y=5,
                text=f"Tiros rival: {len(tiros_rival)}  |  xG conc.: {xg_conc:.2f}  |  Goles: {goles_c}",
                showarrow=False, font=dict(size=11, color=COLORES["texto"]),
                bgcolor="rgba(0,0,0,0.5)")

    layout = get_layout_campo(titulo)
    layout["showlegend"] = True
    layout["legend"] = dict(x=0.01, y=0.99, bgcolor="rgba(0,0,0,0.3)", font=dict(size=10))
    fig.update_layout(**layout)
    return fig


def plot_bologna_recuperaciones(df_fuente, match_id, bologna_id, df_mei, titulo=None):
    df_partido = df_fuente[
        (df_fuente["match_id"] == match_id) &
        (df_fuente["contestant_id"] == bologna_id)
    ].copy()

    if titulo is None:
        desc = df_mei[df_mei["match_id"]==match_id]["description"]
        titulo = f"Recuperaciones Bologna — {desc.iloc[0] if len(desc)>0 else match_id}"

    recs = df_partido[
        (df_partido["type_id"] == 49) &
        df_partido["x_m"].notna() & df_partido["y_m"].notna()
    ].copy()

    fig = go.Figure()
    dibujar_campo_completo(fig)

    if len(recs) > 0:
        fig.add_trace(go.Scatter(
            x=recs["x_m"], y=recs["y_m"], mode="markers",
            marker=dict(size=9, color=COLORES["bologna"], opacity=0.8,
                       line=dict(color="white", width=0.8)),
            name="Recuperación",
            hovertemplate="x: %{x:.1f}m<extra>Recuperación</extra>"
        ))

        altura_partido = recs["x_m"].mean()
        fig.add_shape(type="line", x0=altura_partido, y0=0, x1=altura_partido, y1=68,
                     line=dict(color="rgba(255,200,0,0.8)", width=2, dash="dash"))
        fig.add_annotation(x=altura_partido, y=5,
            text=f"Este partido: {altura_partido:.1f}m", showarrow=False,
            font=dict(size=10, color="rgba(255,200,0,0.9)"),
            bgcolor="rgba(0,0,0,0.5)")

        df_temp_recs = df_fuente[
            (df_fuente["contestant_id"] == bologna_id) &
            (df_fuente["type_id"] == 49) & df_fuente["x_m"].notna()
        ]
        altura_temp = df_temp_recs["x_m"].mean()
        fig.add_shape(type="line", x0=altura_temp, y0=0, x1=altura_temp, y1=68,
                     line=dict(color="rgba(255,255,255,0.3)", width=1.5, dash="dot"))
        fig.add_annotation(x=altura_temp, y=63,
            text=f"Temporada: {altura_temp:.1f}m", showarrow=False,
            font=dict(size=10, color="rgba(255,255,255,0.5)"),
            bgcolor="rgba(0,0,0,0.4)")

        for x_zona, label, x_label in [(35,"Z1",17.5),(70,"Z2",52.5),(105,"Z3",87.5)]:
            if x_zona < 105:
                fig.add_shape(type="line", x0=x_zona, y0=0, x1=x_zona, y1=68,
                             line=dict(color="rgba(255,255,255,0.15)", width=1, dash="dot"))
            fig.add_annotation(x=x_label, y=65, text=label, showarrow=False,
                              font=dict(size=10, color="rgba(255,255,255,0.35)"))

        n_z3  = len(recs[recs["x_m"] > 70])
        pct_z3 = n_z3 / len(recs) * 100
        fig.add_annotation(x=20, y=5,
            text=f"Total: {len(recs)}  |  En Z3: {n_z3} ({pct_z3:.0f}%)",
            showarrow=False, font=dict(size=11, color=COLORES["texto"]),
            bgcolor="rgba(0,0,0,0.5)")

    fig.update_layout(**get_layout_campo(titulo))
    return fig


def plot_bologna_centros_partido(df_fuente, match_id, bologna_id, df_mei, titulo=None):
    df_partido = df_fuente[
        (df_fuente["match_id"] == match_id) &
        (df_fuente["contestant_id"] == bologna_id)
    ].copy()

    if titulo is None:
        desc = df_mei[df_mei["match_id"]==match_id]["description"]
        titulo = f"Centros Bologna — {desc.iloc[0] if len(desc)>0 else match_id}"

    fig = go.Figure()
    dibujar_campo_completo(fig)
    agregar_zona14(fig)

    if "Cross" not in df_partido.columns:
        fig.update_layout(**get_layout_campo(titulo))
        return fig

    centros = df_partido[
        (df_partido["type_id"] == 1) &
        (df_partido["Cross"].astype(str).str.lower() == "si") &
        df_partido["x_m"].notna() & df_partido["y_m"].notna()
    ].copy()

    if len(centros) > 0:
        centros["banda"] = centros["y_m"].apply(
            lambda y: "Izquierda" if y > 34 else "Derecha"
        )
        centros["completado"] = (
            (centros["outcome"] == 1) &
            (centros["x_dest_m"] > 88.5) &
            (centros["y_dest_m"].between(13.6, 54.4))
        ).astype(int) if "x_dest_m" in centros.columns else 0

        colores_banda = {"Izquierda": "#3498DB", "Derecha": "#E67E22"}
        for banda in ["Izquierda", "Derecha"]:
            df_b = centros[centros["banda"] == banda]
            fallados    = df_b[df_b["completado"] == 0]
            completados = df_b[df_b["completado"] == 1]
            if len(fallados) > 0:
                fig.add_trace(go.Scatter(
                    x=fallados["x_m"], y=fallados["y_m"], mode="markers",
                    marker=dict(size=8, color=colores_banda[banda], opacity=0.3,
                               line=dict(color="white", width=0.5)),
                    legendgroup=banda, showlegend=False,
                    hovertemplate=f"Centro {banda} fallado<extra></extra>"
                ))
            if len(completados) > 0:
                fig.add_trace(go.Scatter(
                    x=completados["x_m"], y=completados["y_m"], mode="markers",
                    marker=dict(size=13, color=colores_banda[banda], opacity=0.95,
                               line=dict(color="white", width=1)),
                    name=banda, legendgroup=banda,
                    hovertemplate=f"Centro {banda} completado<extra></extra>"
                ))

        n_comp = centros["completado"].sum()
        pct_ef = n_comp / len(centros) * 100
        fig.add_annotation(x=20, y=5,
            text=f"Centros: {len(centros)}  |  Al área: {n_comp} ({pct_ef:.0f}%)",
            showarrow=False, font=dict(size=11, color=COLORES["texto"]),
            bgcolor="rgba(0,0,0,0.5)")

    layout = get_layout_campo(titulo)
    layout["showlegend"] = True
    layout["legend"] = dict(x=0.01, y=0.99, bgcolor="rgba(0,0,0,0.3)", font=dict(size=10))
    fig.update_layout(**layout)
    return fig


def plot_bologna_heatmap_partido(df_fuente, match_id, bologna_id, df_mei, titulo=None):
    df_partido = df_fuente[
        (df_fuente["match_id"] == match_id) &
        (df_fuente["contestant_id"] == bologna_id)
    ].copy()

    if titulo is None:
        desc = df_mei[df_mei["match_id"]==match_id]["description"]
        titulo = f"Heatmap ofensivo Bologna — {desc.iloc[0] if len(desc)>0 else match_id}"

    df_acc = df_partido[
        (df_partido["type_id"].isin([1, 43, 3])) &
        (df_partido["x_m"] > 52.5) &
        df_partido["x_m"].notna() & df_partido["y_m"].notna()
    ].copy()

    fig = go.Figure()

    if len(df_acc) > 0:
        COLS, ROWS = 9, 9
        X_MIN, X_MAX = 52.5, 105
        CELL_W = (X_MAX - X_MIN) / COLS
        CELL_H = 68 / ROWS
        df_acc["grid_x"] = ((df_acc["x_m"] - X_MIN) / CELL_W).clip(0, COLS-1).astype(int)
        df_acc["grid_y"] = (df_acc["y_m"] / CELL_H).clip(0, ROWS-1).astype(int)
        grid = df_acc.groupby(["grid_x","grid_y"]).size().reset_index(name="n")
        z_matrix = np.zeros((ROWS, COLS))
        for _, row in grid.iterrows():
            z_matrix[int(row["grid_y"]), int(row["grid_x"])] = row["n"]
        x_coords = [X_MIN + CELL_W * (i + 0.5) for i in range(COLS)]
        y_coords = [CELL_H * (j + 0.5) for j in range(ROWS)]
        fig.add_trace(go.Heatmap(
            z=z_matrix, x=x_coords, y=y_coords,
            colorscale="Blues", opacity=0.75, showscale=False,
            hovertemplate="Acciones: %{z:.0f}<extra></extra>"
        ))

    dibujar_campo_completo(fig)
    agregar_zona14(fig)
    fig.update_layout(**get_layout_campo(titulo))
    return fig


def plot_passing_network_partido(df_fuente, match_id, bologna_id, df_mei, titulo=None):
    desc = df_mei[df_mei["match_id"]==match_id]["description"]
    if titulo is None:
        titulo = f"Passing network Bologna — {desc.iloc[0] if len(desc)>0 else match_id}"

    df_partido = df_fuente[
        (df_fuente["match_id"] == match_id) &
        (df_fuente["contestant_id"] == bologna_id)
    ].copy()

    pases = df_partido[
        (df_partido["type_id"] == 1) & (df_partido["outcome"] == 1) &
        df_partido["player_id"].notna() &
        df_partido["x_m"].notna() & df_partido["y_m"].notna()
    ].copy()

    if len(pases) == 0:
        return go.Figure()

    sort_cols = ["period_id", "time_min"]
    if "time_sec" in pases.columns:
        sort_cols.append("time_sec")
    pases = pases.sort_values(sort_cols).copy()
    pases["receptor_id"] = pases["player_id"].shift(-1)
    pases = pases[(pases["receptor_id"] != pases["player_id"]) &
                  pases["receptor_id"].notna()].copy()

    if len(pases) == 0:
        return go.Figure()

    pos_jugadores = pases.groupby("player_id").agg(
        x_medio=("x_m", "mean"), y_medio=("y_m", "mean"),
        n_pases=("player_id", "count")
    ).reset_index()
    recepciones = pases.groupby("receptor_id").size().reset_index(name="recepciones")
    recepciones.columns = ["player_id", "recepciones"]
    pos_jugadores = pos_jugadores.merge(recepciones, on="player_id", how="left")
    pos_jugadores["recepciones"] = pos_jugadores["recepciones"].fillna(1)
    pos_jugadores = pos_jugadores[pos_jugadores["x_medio"] > 10].copy()

    top10 = pos_jugadores.nlargest(10, "n_pases")["player_id"].tolist()
    pos_jugadores = pos_jugadores[pos_jugadores["player_id"].isin(top10)].copy()

    pases_top = pases[pases["player_id"].isin(top10) & pases["receptor_id"].isin(top10)].copy()
    conexiones = pases_top.groupby(["player_id","receptor_id"]).size()        .reset_index(name="n_pases")
    conexiones = conexiones[conexiones["n_pases"] >= 2]

    if "player_name" in df_partido.columns:
        nombres = {}
        for _, row in df_partido[["player_id","player_name"]].drop_duplicates().iterrows():
            if row["player_id"] in top10:
                partes = str(row["player_name"]).strip().split()
                nombres[row["player_id"]] = partes[-1] if partes else str(row["player_id"])[:8]
    else:
        nombres = {pid: str(pid)[:6] for pid in top10}

    fig = go.Figure()
    dibujar_campo_completo(fig)

    max_p = conexiones["n_pases"].max() if len(conexiones) > 0 else 1
    for _, conn in conexiones.iterrows():
        orig = pos_jugadores[pos_jugadores["player_id"] == conn["player_id"]]
        dest = pos_jugadores[pos_jugadores["player_id"] == conn["receptor_id"]]
        if len(orig) == 0 or len(dest) == 0:
            continue
        grosor   = (conn["n_pases"] / max_p) * 8 + 0.5
        opacidad = 0.15 + (conn["n_pases"] / max_p) * 0.7
        fig.add_trace(go.Scatter(
            x=[orig["x_medio"].iloc[0], dest["x_medio"].iloc[0], None],
            y=[orig["y_medio"].iloc[0], dest["y_medio"].iloc[0], None],
            mode="lines",
            line=dict(width=grosor, color=f"rgba(255,255,255,{opacidad:.2f})"),
            showlegend=False, hoverinfo="skip"
        ))

    max_rec = pos_jugadores["recepciones"].max()
    tamanos = ((pos_jugadores["recepciones"] / max_rec) * 28 + 8).tolist()
    labels  = [nombres.get(pid, str(pid)[:8]) for pid in pos_jugadores["player_id"]]

    fig.add_trace(go.Scatter(
        x=pos_jugadores["x_medio"].tolist(),
        y=pos_jugadores["y_medio"].tolist(),
        mode="markers+text",
        marker=dict(size=tamanos, color=COLORES["bologna"],
                   line=dict(color="white", width=2), opacity=0.9),
        text=labels, textposition="top center",
        textfont=dict(size=9, color=COLORES["texto"]),
        showlegend=False, hovertemplate="%{text}<extra></extra>"
    ))

    fig.update_layout(
        title=dict(text=titulo, font=dict(size=14, color=COLORES["texto"])),
        plot_bgcolor=COLORES["fondo"], paper_bgcolor=COLORES["fondo"],
        font=dict(color=COLORES["texto"]),
        height=400, autosize=True, showlegend=False,
        xaxis=dict(range=[-4, 109], showgrid=False, zeroline=False, showticklabels=False),
        yaxis=dict(range=[-2, 70], showgrid=False, zeroline=False, showticklabels=False),
        margin=dict(l=10, r=10, t=50, b=10),
    )
    return fig


def plot_radar_mei_contextual(df_mei, df_mei_contextual, match_id, titulo=None):
    subindices_base = ["MEI_Inicio", "MEI_Creacion", "MEI_Finalizacion",
                       "MEI_Defensiva", "MEI_TransDef", "MEI_TransOf"]
    subindices_ctx = ["MEIC_inicio", "MEIC_creacion", "MEIC_finalizacion",
                  "MEIC_defensiva", "MEIC_trans_def", "MEIC_trans_of"]
    labels_radar    = ["Inicio", "Creación", "Finalización",
                       "Defensiva", "Trans. Def.", "Trans. Of."]

    df_base = df_mei[df_mei["match_id"] == match_id]
    if len(df_base) == 0:
        return go.Figure()

    if titulo is None:
        titulo = f"MEI Base vs Contextual — {df_base['description'].iloc[0]}"

    fig = go.Figure()

    vals_base = [df_base[s].iloc[0] for s in subindices_base]
    mei_val   = df_base["MEI"].iloc[0]
    res       = df_base["resultado"].iloc[0]
    color_res = (COLORES["verde"] if res == "W"
                 else "#F39C12" if res == "D"
                 else COLORES["rojo"])

    fig.add_trace(go.Scatterpolar(
        r=vals_base + [vals_base[0]], theta=labels_radar + [labels_radar[0]],
        fill="toself",
        fillcolor=f"rgba({int(color_res[1:3],16)},{int(color_res[3:5],16)},{int(color_res[5:7],16)},0.2)",
        line=dict(color=color_res, width=2.5),
        name=f"MEI Base ({mei_val:.0f})",
        hovertemplate="%{theta}: %{r:.1f}<extra>MEI Base</extra>"
    ))

    if df_mei_contextual is not None and len(df_mei_contextual) > 0:
        df_ctx = df_mei_contextual[df_mei_contextual["match_id"] == match_id]
        if len(df_ctx) > 0:
            cols_ok = all(s in df_ctx.columns for s in subindices_ctx)
            if cols_ok:
                vals_ctx  = [df_ctx[s].iloc[0] for s in subindices_ctx]
                mei_c_val = df_ctx["MEI_Contextual"].iloc[0]                             if "MEI_Contextual" in df_ctx.columns else None
                label_ctx = f"MEI Contextual ({mei_c_val:.0f})" if mei_c_val else "MEI Contextual"
                fig.add_trace(go.Scatterpolar(
                    r=vals_ctx + [vals_ctx[0]], theta=labels_radar + [labels_radar[0]],
                    fill="toself", fillcolor="rgba(107,174,214,0.15)",
                    line=dict(color="#6BAED6", width=2.5, dash="dash"),
                    name=label_ctx,
                    hovertemplate="%{theta}: %{r:.1f}<extra>MEI Contextual</extra>"
                ))
    else:
        df_w = df_mei[df_mei["resultado"] == "W"]
        if len(df_w) > 0:
            vals_ref = [df_w[s].mean() for s in subindices_base]
            fig.add_trace(go.Scatterpolar(
                r=vals_ref + [vals_ref[0]], theta=labels_radar + [labels_radar[0]],
                fill="toself", fillcolor="rgba(39,174,96,0.1)",
                line=dict(color=COLORES["verde"], width=1.5, dash="dot"),
                name="Ref: promedio victorias",
                hovertemplate="%{theta}: %{r:.1f}<extra>Ref victorias</extra>"
            ))

    fig.update_layout(
        polar=dict(
            radialaxis=dict(visible=True, range=[0, 100],
                           gridcolor="rgba(255,255,255,0.15)",
                           tickfont=dict(size=9, color=COLORES["texto"]),
                           tickvals=[25, 50, 75, 100]),
            angularaxis=dict(gridcolor="rgba(255,255,255,0.15)",
                            tickfont=dict(size=11, color=COLORES["texto"])),
            bgcolor=COLORES["fondo"]
        ),
        title=dict(text=titulo, font=dict(size=14, color=COLORES["texto"])),
        paper_bgcolor=COLORES["fondo"],
        font=dict(color=COLORES["texto"], family="Arial"),
        height=420, showlegend=True,
        legend=dict(x=0.78, y=0.95, bgcolor="rgba(0,0,0,0.4)", font=dict(size=10)),
        margin=dict(l=60, r=160, t=60, b=60),
    )
    return fig


def plot_tabla_kpis_partido(df_kpis, match_id, titulo=None):
    """Tabla de KPIs por fase del MEI — partido vs promedio temporada."""
    df_m = df_kpis[df_kpis["match_id"] == match_id]
    if len(df_m) == 0:
        return go.Figure()

    if titulo is None:
        titulo = f"KPIs MEI por fase — {df_m['description'].iloc[0]}"

    FASES = [
        ("🔵 INICIO (10%)", "salida y consolidación", [
            ("pct_sec_campo_rival",         "% secuencias → campo rival",       "mayor", 0.40),
            ("perdidas_pt_por_pos",         "Pérdidas primer tercio / posesión", "menor", 0.35),
            ("ratio_largo_cp",              "Ratio juego largo CP",             "menor", 0.25),
        ]),
        ("⚡ CREACIÓN (20%)", "progresión y generación", [
            ("xt_p90",                      "xT generado /90",                  "mayor", 0.65),
            ("duelos_1v1_p90",              "1v1 exitosos /90",                 "mayor", 0.20),
            ("ratio_banda_centro",          "Ratio banda/centro",               None, 0.15),
        ]),
        ("🎯 FINALIZACIÓN (15%)", "volumen y calidad de remate", [
            ("xg_p90",                      "xG propio /90",                    "mayor", 0.50),
            ("tiros_tras_centro_p90",       "Tiros tras centro /90",            "mayor", 0.25),
            ("pct_tiros_area",              "% tiros dentro del área",          "mayor", 0.25),
        ]),
        ("🛡️ DEFENSIVA (20%)", "organización sin balón", [
            ("xg_concedido_posicional",     "xG concedido posicional /90",      "menor", 0.35),
            ("pressing_success_rate",       "Pressing success rate",            "mayor", 0.35),
            ("altura_media_recuperaciones", "Altura media recuperaciones (m)",  "mayor", 0.30),
        ]),
        ("⚠️ TRANS. DEFENSIVA (25%)", "protección tras pérdida", [
            ("xg_concedido_post_perdida",   "xG concedido post-pérdida /90",    "menor", 0.60),
            ("tiros_post_perdida_p90",      "Tiros concedidos post-pérdida /90","menor", 0.25),
            ("tiempo_medio_a_tiro",         "Tiempo medio a tiro rival",        "mayor", 0.15),
        ]),
        ("🚀 TRANS. OFENSIVA (10%)", "amenaza tras recuperación", [
            ("xg_transicion_p90",           "xG en transición /90",             "mayor", 0.60),
            ("velocidad_transicion",        "Velocidad de transición",          "menor", 0.30),
            ("transiciones_of_p90",         "Transiciones ofensivas /90",       "mayor", 0.10),
        ]),
    ]

    FONDO  = "#0f151d"
    TEXTO  = COLORES["texto"]
    rows = []

    for fase_nombre, fase_desc, kpis_fase in FASES:
        for kpi, nombre, dir_fav, internal_weight in kpis_fase:
            if kpi not in df_m.columns or kpi not in df_kpis.columns:
                continue
            val_p_raw = df_m[kpi].iloc[0]
            val_t_raw = df_kpis[kpi].dropna().mean()
            partido_txt = "—" if pd.isna(val_p_raw) else f"{float(val_p_raw):.2f}"
            promedio_txt = "—" if pd.isna(val_t_raw) else f"{float(val_t_raw):.2f}"
            val_p = 0.0 if pd.isna(val_p_raw) else float(val_p_raw)
            val_t = 0.0 if pd.isna(val_t_raw) else float(val_t_raw)
            if pd.isna(val_p_raw) or pd.isna(val_t_raw) or dir_fav is None:
                status = "neutral"
            else:
                mejor = val_p >= val_t if dir_fav == "mayor" else val_p <= val_t
                status = "superior" if mejor else "inferior"
            rows.append({
                "fase": fase_nombre.split(" ", 1)[-1],
                "fase_desc": fase_desc,
                "nombre": nombre,
                "label": f"{fase_nombre.split(' ', 1)[0]} {nombre} · w {internal_weight:.2f}",
                "partido": float(val_p),
                "promedio": float(val_t),
                "partido_txt": partido_txt,
                "promedio_txt": promedio_txt,
                "peso": internal_weight,
                "status": status,
            })

    if not rows:
        return go.Figure()

    for r in rows:
        denom = max(abs(r["partido"]), abs(r["promedio"]), 1e-9)
        r["partido_norm"] = abs(r["partido"]) / denom * 100
        r["promedio_norm"] = abs(r["promedio"]) / denom * 100

    labels = [r["label"] for r in rows]
    colors = [
        "rgba(53,183,121,0.82)" if r["status"] == "superior"
        else "rgba(217,75,75,0.78)" if r["status"] == "inferior"
        else "rgba(154,166,178,0.72)"
        for r in rows
    ]
    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=[r["promedio_norm"] for r in rows], y=labels, orientation="h",
        marker=dict(color="rgba(128,148,166,0.22)", line=dict(color="rgba(128,148,166,0.38)", width=1)),
        text=[r["promedio_txt"] for r in rows],
        customdata=[[r["promedio_txt"], r["fase"], r["fase_desc"], r["peso"]] for r in rows],
        name="Promedio",
        hovertemplate="%{customdata[1]} — %{customdata[2]}<br>%{y}<br>Peso interno KPI: %{customdata[3]:.2f}<br>Promedio: %{customdata[0]}<extra></extra>",
    ))
    fig.add_trace(go.Bar(
        x=[r["partido_norm"] for r in rows], y=labels, orientation="h",
        marker=dict(color=colors, line=dict(color="rgba(248,250,252,0.42)", width=1)),
        text=[r["partido_txt"] for r in rows], textposition="outside",
        customdata=[[r["partido_txt"], r["fase"], r["fase_desc"], r["peso"]] for r in rows],
        name="Partido",
        hovertemplate="%{customdata[1]} — %{customdata[2]}<br>%{y}<br>Peso interno KPI: %{customdata[3]:.2f}<br>Partido: %{customdata[0]}<extra></extra>",
    ))

    fig.update_layout(
        title=dict(text=f"{titulo}<br><sup>18 KPIs oficiales MEI v2 · 3 por fase · pesos internos documentados</sup>", font=dict(size=14, color=TEXTO)),
        paper_bgcolor=FONDO,
        plot_bgcolor=FONDO,
        font=dict(color=TEXTO, family="Inter, Arial"),
        height=max(520, 90 + len(rows) * 30),
        barmode="overlay",
        bargap=0.36,
        margin=dict(l=245, r=58, t=64, b=42),
        legend=dict(orientation="h", x=0, y=1.06, bgcolor="rgba(15,21,29,0.0)"),
        xaxis=dict(
            range=[0, 112],
            gridcolor="rgba(128,148,166,0.10)",
            title="Escala relativa por KPI",
            ticksuffix="%",
        ),
        yaxis=dict(autorange="reversed", gridcolor="rgba(128,148,166,0.06)"),
    )
    return fig
