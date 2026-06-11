#!/usr/bin/env python3
"""Rebuild Bologna MEI v2 datasets from the same event universe used by Dash."""

from __future__ import annotations

import shutil
from datetime import datetime
from pathlib import Path
import pickle

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROCESSED_DIR = ROOT / "data" / "processed"
BOLOGNA_ID = "ej5er0oyngdw138yuumwqbyqt"

EVENT_FILES = [
    PROCESSED_DIR / "liga_eventos.parquet",
    PROCESSED_DIR / "uel_eventos.parquet",
    PROCESSED_DIR / "uel_eventos.csv",
    PROCESSED_DIR / "bologna_eventos_uel.csv",
    PROCESSED_DIR / "bologna_eventos_coppa.csv",
    PROCESSED_DIR / "bologna_eventos_coppa_2425.csv",
]

TIROS = [13, 14, 15, 16]
ARCO_X, ARCO_Y = 105.0, 34.0
PALO_IZQ_Y, PALO_DER_Y = 30.34, 37.66
FEATURES_XG = [
    "distancia", "angulo", "es_cabeza", "dentro_area",
    "gran_ocasion", "desde_corner", "juego_abierto",
]

PHASE_WEIGHTS = {
    "MEI_Inicio": 0.10,
    "MEI_Creacion": 0.20,
    "MEI_Finalizacion": 0.15,
    "MEI_Defensiva": 0.20,
    "MEI_TransDef": 0.25,
    "MEI_TransOf": 0.10,
}

INTERNAL_WEIGHTS = {
    "inicio": {
        "pct_sec_campo_rival": 0.40,
        "perdidas_pt_por_pos": 0.35,
        "ratio_largo_cp": 0.25,
    },
    "creacion": {
        "xt_p90": 0.65,
        "duelos_1v1_p90": 0.20,
        "ratio_banda_centro": 0.15,
    },
    "finalizacion": {
        "xg_p90": 0.50,
        "tiros_tras_centro_p90": 0.25,
        "pct_tiros_area": 0.25,
    },
    "defensiva": {
        "xg_concedido_posicional": 0.35,
        "pressing_success_rate": 0.35,
        "altura_media_recuperaciones": 0.30,
    },
    "trans_def": {
        "xg_concedido_post_perdida": 0.60,
        "tiros_post_perdida_p90": 0.25,
        "tiempo_medio_a_tiro": 0.15,
    },
    "trans_of": {
        "xg_transicion_p90": 0.60,
        "velocidad_transicion": 0.30,
        "transiciones_of_p90": 0.10,
    },
}

PHASE_COLUMNS = {
    "inicio": "MEI_Inicio",
    "creacion": "MEI_Creacion",
    "finalizacion": "MEI_Finalizacion",
    "defensiva": "MEI_Defensiva",
    "trans_def": "MEI_TransDef",
    "trans_of": "MEI_TransOf",
}

DIRECTIONS = {
    "pct_sec_campo_rival": True,
    "perdidas_pt_por_pos": False,
    "ratio_largo_cp": False,
    "xt_p90": True,
    "duelos_1v1_p90": True,
    "ratio_banda_centro": True,
    "xg_p90": True,
    "tiros_tras_centro_p90": True,
    "pct_tiros_area": True,
    "xg_concedido_posicional": False,
    "pressing_success_rate": True,
    "altura_media_recuperaciones": True,
    "xg_concedido_post_perdida": False,
    "tiros_post_perdida_p90": False,
    "tiempo_medio_a_tiro": True,
    "xg_transicion_p90": True,
    "velocidad_transicion": False,
    "transiciones_of_p90": True,
}

META_COLS = [
    "match_id", "description", "local_date", "competition_name",
    "resultado", "team_position", "minutos",
]


def _load_model():
    with open(PROCESSED_DIR / "modelo_xg.pkl", "rb") as f:
        model = pickle.load(f)
    with open(PROCESSED_DIR / "scaler_xg.pkl", "rb") as f:
        scaler = pickle.load(f)
    return model, scaler


def _read_event_file(path: Path) -> pd.DataFrame:
    if path.suffix == ".parquet":
        return pd.read_parquet(path)
    return pd.read_csv(path, low_memory=False)


def load_events() -> pd.DataFrame:
    frames = []
    seen_matches = set()
    for path in EVENT_FILES:
        if not path.exists():
            print(f"warning: missing event file {path}")
            continue
        df = _read_event_file(path)
        if "match_id" in df.columns:
            df = df[~df["match_id"].astype(str).isin(seen_matches)].copy()
            seen_matches.update(df["match_id"].dropna().astype(str).tolist())
        frames.append(df)
    if not frames:
        raise RuntimeError("No event files found.")
    events = pd.concat(frames, ignore_index=True, sort=False)
    for col in [
        "period_id", "type_id", "outcome", "x_m", "y_m", "x_dest_m", "y_dest_m",
        "time_min", "time_sec", "x", "y",
    ]:
        if col in events.columns:
            events[col] = pd.to_numeric(events[col], errors="coerce")
    if "period_id" in events.columns:
        events = events[events["period_id"].isin([1, 2])].copy()
    return events


def per90(value: float, minutes: float) -> float:
    return float(value) * 90.0 / minutes if minutes and minutes > 0 else np.nan


def _truthy(df: pd.DataFrame, col: str) -> pd.Series:
    if col not in df.columns:
        return pd.Series(False, index=df.index)
    return df[col].astype(str).str.lower().isin(["si", "sí", "true", "1", "yes"])


def _event_seconds(df: pd.DataFrame) -> pd.Series:
    mins = pd.to_numeric(df.get("time_min", 0), errors="coerce").fillna(0)
    secs = pd.to_numeric(df.get("time_sec", 0), errors="coerce").fillna(0)
    return mins * 60 + secs


def _distance(x1, y1, x2, y2):
    return np.sqrt((x2 - x1) ** 2 + (y2 - y1) ** 2)


def _calcular_distancia(x_m, y_m):
    return np.sqrt((ARCO_X - x_m) ** 2 + (ARCO_Y - y_m) ** 2)


def _calcular_angulo(x_m, y_m):
    ang_izq = np.arctan2(PALO_IZQ_Y - y_m, ARCO_X - x_m)
    ang_der = np.arctan2(PALO_DER_Y - y_m, ARCO_X - x_m)
    angulo = abs(ang_der - ang_izq)
    return 2 * np.pi - angulo if angulo > np.pi else angulo


def calcular_xg_df(shots: pd.DataFrame, model, scaler) -> pd.Series:
    if shots.empty:
        return pd.Series(dtype=float)
    df = shots.copy()
    df["distancia"] = df.apply(lambda r: _calcular_distancia(r["x_m"], r["y_m"]), axis=1)
    df["angulo"] = df.apply(lambda r: _calcular_angulo(r["x_m"], r["y_m"]), axis=1)
    df["es_cabeza"] = _truthy(df, "Head").astype(int)
    df["dentro_area"] = ((df["x_m"] > 88.5) & df["y_m"].between(13.6, 54.4)).astype(int)
    df["gran_ocasion"] = _truthy(df, "Big Chance").astype(int)
    df["desde_corner"] = _truthy(df, "From corner").astype(int)
    df["juego_abierto"] = _truthy(df, "Regular play").astype(int)
    valid = df["distancia"] < 60
    out = pd.Series(0.0, index=shots.index)
    if not valid.any():
        return out
    X = df.loc[valid, FEATURES_XG].fillna(0).values
    out.loc[df.loc[valid].index] = model.predict_proba(scaler.transform(X))[:, 1]
    return out


def _xt_value(x, y):
    if pd.isna(x) or pd.isna(y):
        return np.nan
    x_norm = np.clip(float(x) / 105.0, 0, 1)
    y_centrality = 1 - abs(float(y) - 34.0) / 34.0
    return max(0.0, x_norm ** 1.7 * (0.72 + 0.28 * max(y_centrality, 0)))


def _shots(df: pd.DataFrame, model, scaler) -> pd.DataFrame:
    out = df[df["type_id"].isin(TIROS) & df["x_m"].notna() & df["y_m"].notna()].copy()
    if out.empty:
        return out
    out["xg"] = calcular_xg_df(out, model, scaler).reindex(out.index).fillna(0)
    out["gol"] = ((out["type_id"] == 16) & (pd.to_numeric(out.get("outcome"), errors="coerce") == 1)).astype(int)
    return out


def _build_sequences(match: pd.DataFrame, team_id: str) -> list[pd.DataFrame]:
    sort_cols = [c for c in ["period_id", "time_min", "time_sec", "event_id"] if c in match.columns]
    data = match.sort_values(sort_cols).copy()
    data["ts"] = _event_seconds(data)
    sequences = []
    current = []
    last_team = None
    last_ts = None
    for idx, row in data.iterrows():
        is_team = row.get("contestant_id") == team_id
        if not is_team:
            if current:
                sequences.append(data.loc[current].copy())
                current = []
            last_team = row.get("contestant_id")
            last_ts = row.get("ts")
            continue
        gap = np.inf if last_ts is None else float(row.get("ts", 0) - last_ts)
        starts_new = last_team != team_id or gap > 20
        if starts_new and current:
            sequences.append(data.loc[current].copy())
            current = []
        current.append(idx)
        last_team = team_id
        last_ts = row.get("ts")
        if row.get("type_id") in [1, 3, 43] and pd.to_numeric(row.get("outcome"), errors="coerce") == 0:
            sequences.append(data.loc[current].copy())
            current = []
    if current:
        sequences.append(data.loc[current].copy())
    return sequences


def _shots_after(events: pd.DataFrame, shots: pd.DataFrame, seconds: int, same_team=True) -> tuple[int, float, list[float]]:
    if events.empty or shots.empty:
        return 0, 0.0, []
    ev = events.copy()
    sh = shots.copy()
    ev["ts"] = _event_seconds(ev)
    sh["ts"] = _event_seconds(sh)
    count = 0
    xg = 0.0
    times = []
    for _, row in ev.iterrows():
        win = sh[
            (sh["match_id"] == row.get("match_id"))
            & (pd.to_numeric(sh.get("period_id"), errors="coerce") == row.get("period_id"))
            & (sh["ts"].between(row["ts"], row["ts"] + seconds))
        ].copy()
        if same_team:
            win = win[win["contestant_id"] == row.get("contestant_id")]
        else:
            win = win[win["contestant_id"] != row.get("contestant_id")]
        if not win.empty:
            first = win.sort_values("ts").iloc[0]
            count += 1
            xg += float(win["xg"].sum())
            times.append(float(first["ts"] - row["ts"]))
    return count, xg, times


def _match_minutes(df_eq: pd.DataFrame) -> float:
    max_min = pd.to_numeric(df_eq.get("time_min"), errors="coerce").max()
    return 90.0 if pd.isna(max_min) or max_min < 45 else float(max_min)


def _compute_match_kpis(match: pd.DataFrame, team_id: str, model, scaler) -> dict:
    df_eq = match[match["contestant_id"] == team_id].copy()
    df_opp = match[match["contestant_id"] != team_id].copy()
    minutes = _match_minutes(df_eq)

    shots_for = _shots(df_eq, model, scaler)
    shots_against = _shots(df_opp, model, scaler) if not df_opp.empty else pd.DataFrame()
    passes = df_eq[df_eq["type_id"] == 1].copy()
    completed_passes = passes[pd.to_numeric(passes.get("outcome"), errors="coerce") == 1].copy()
    carries = df_eq[df_eq["type_id"] == 43].copy()
    recoveries = df_eq[df_eq["type_id"].isin([49, 8, 7]) & df_eq["x_m"].notna()].copy()
    recoveries = recoveries[(recoveries["type_id"].isin([49, 8])) | ((recoveries["type_id"] == 7) & (pd.to_numeric(recoveries.get("outcome"), errors="coerce") == 1))]
    losses = df_eq[df_eq["type_id"].isin([1, 3, 43]) & (pd.to_numeric(df_eq.get("outcome"), errors="coerce") == 0) & df_eq["x_m"].notna()].copy()

    sequences = _build_sequences(match, team_id)
    start_own = [s for s in sequences if not s.empty and pd.to_numeric(s["x_m"], errors="coerce").dropna().iloc[0] < 52.5] if sequences else []
    reach_rival = 0
    for seq in start_own:
        xs = pd.concat([pd.to_numeric(seq.get("x_m"), errors="coerce"), pd.to_numeric(seq.get("x_dest_m"), errors="coerce")])
        if xs.max(skipna=True) >= 52.5:
            reach_rival += 1
    pct_sec_campo_rival = reach_rival / max(len(start_own), 1) * 100 if start_own else np.nan

    first_third_losses = losses[pd.to_numeric(losses["x_m"], errors="coerce") <= 35]
    perdidas_pt_por_pos = len(first_third_losses) / max(len(start_own), 1) if start_own else np.nan

    own_half_passes = passes[passes["x_m"].notna() & (passes["x_m"] < 52.5) & passes["x_dest_m"].notna() & passes["y_dest_m"].notna()].copy()
    if own_half_passes.empty:
        ratio_largo_cp = np.nan
    else:
        dist = _distance(own_half_passes["x_m"], own_half_passes["y_m"], own_half_passes["x_dest_m"], own_half_passes["y_dest_m"])
        ratio_largo_cp = float((dist > 32).mean())

    actions_xt = pd.concat([completed_passes, carries[pd.to_numeric(carries.get("outcome"), errors="coerce") == 1]], ignore_index=False, sort=False)
    actions_xt = actions_xt[actions_xt["x_m"].notna() & actions_xt["y_m"].notna() & actions_xt["x_dest_m"].notna() & actions_xt["y_dest_m"].notna()].copy()
    if actions_xt.empty:
        xt_total = 0.0
    else:
        start_xt = actions_xt.apply(lambda r: _xt_value(r["x_m"], r["y_m"]), axis=1)
        end_xt = actions_xt.apply(lambda r: _xt_value(r["x_dest_m"], r["y_dest_m"]), axis=1)
        xt_total = float(np.maximum(end_xt - start_xt, 0).sum())

    dribble_mask = df_eq["type_id"].isin([3, 50])
    duels_1v1 = df_eq[dribble_mask & (pd.to_numeric(df_eq.get("outcome"), errors="coerce") == 1)]

    offensive_events = df_eq[df_eq["x_m"].notna() & (df_eq["x_m"] > 35) & df_eq["type_id"].isin([1, 3, 43])].copy()
    if offensive_events.empty:
        ratio_banda_centro = np.nan
    else:
        band = offensive_events[(offensive_events["y_m"] < 20.4) | (offensive_events["y_m"] > 47.6)]
        center = offensive_events[offensive_events["y_m"].between(20.4, 47.6)]
        ratio_banda_centro = len(band) / max(len(center), 1)

    xg_for = float(shots_for["xg"].sum()) if not shots_for.empty else 0.0
    pct_tiros_area = (
        len(shots_for[(shots_for["x_m"] > 88.5) & shots_for["y_m"].between(13.6, 54.4)]) / len(shots_for) * 100
        if not shots_for.empty else np.nan
    )
    crosses = passes[_truthy(passes, "Cross")].copy()
    cross_shots, _, _ = _shots_after(crosses, shots_for, 8, same_team=True)

    xg_against = float(shots_against["xg"].sum()) if not shots_against.empty else np.nan
    regular_against = shots_against[_truthy(shots_against, "Regular play")] if not shots_against.empty else shots_against
    xg_pos = float(regular_against["xg"].sum()) if regular_against is not None and not regular_against.empty else (0.0 if not df_opp.empty else np.nan)

    if df_opp.empty:
        pressing_success_rate = np.nan
    else:
        opp_own_passes = df_opp[(df_opp["type_id"] == 1) & (df_opp["x_m"].notna()) & (df_opp["x_m"] < 52.5)]
        high_recs = recoveries[pd.to_numeric(recoveries["x_m"], errors="coerce") > 60]
        pressing_success_rate = len(high_recs) / max(len(opp_own_passes), 1) * 100 if len(opp_own_passes) else np.nan
    altura_media_recuperaciones = float(pd.to_numeric(recoveries["x_m"], errors="coerce").mean()) if not recoveries.empty else np.nan

    opp_shots_post_loss, xg_post_loss, loss_to_shot_times = _shots_after(losses, shots_against, 15, same_team=False)

    shots_post_rec, xg_post_rec, rec_to_shot_times = _shots_after(recoveries, shots_for, 12, same_team=True)
    transiciones_of = len(recoveries)

    goals_for = int(((df_eq["type_id"] == 16) & (pd.to_numeric(df_eq.get("outcome"), errors="coerce") == 1)).sum())
    goals_against = int(((df_opp["type_id"] == 16) & (pd.to_numeric(df_opp.get("outcome"), errors="coerce") == 1)).sum()) if not df_opp.empty else np.nan
    resultado = df_eq["resultado"].dropna().iloc[0] if "resultado" in df_eq.columns and df_eq["resultado"].notna().any() else ("W" if pd.notna(goals_against) and goals_for > goals_against else "D" if pd.notna(goals_against) and goals_for == goals_against else "L" if pd.notna(goals_against) else "")

    return {
        "match_id": df_eq["match_id"].iloc[0],
        "description": df_eq["description"].dropna().iloc[0] if "description" in df_eq.columns and df_eq["description"].notna().any() else str(df_eq["match_id"].iloc[0])[:16],
        "local_date": str(df_eq["local_date"].dropna().iloc[0])[:10] if "local_date" in df_eq.columns and df_eq["local_date"].notna().any() else "",
        "competition_name": df_eq["competition_name"].dropna().iloc[0] if "competition_name" in df_eq.columns and df_eq["competition_name"].notna().any() else "",
        "resultado": resultado,
        "team_position": df_eq["team_position"].dropna().iloc[0] if "team_position" in df_eq.columns and df_eq["team_position"].notna().any() else "",
        "minutos": minutes,
        "xt_p90": per90(xt_total, minutes),
        "ratio_banda_centro": ratio_banda_centro,
        "xg_p90": per90(xg_for, minutes),
        "tiros_tras_centro_p90": per90(cross_shots, minutes),
        "pct_tiros_area": pct_tiros_area,
        "xg_concedido_p90": per90(xg_against, minutes) if pd.notna(xg_against) else np.nan,
        "xg_contraataque_p90": per90(xg_post_rec, minutes),
        "tiros_post_rec_p90": per90(shots_post_rec, minutes),
        "contraataques_p90": per90(transiciones_of, minutes),
        "pct_sec_campo_rival": pct_sec_campo_rival,
        "perdidas_pt_por_pos": perdidas_pt_por_pos,
        "ratio_largo_cp": ratio_largo_cp,
        "duelos_1v1_p90": per90(len(duels_1v1), minutes),
        "xg_concedido_posicional": per90(xg_pos, minutes) if pd.notna(xg_pos) else np.nan,
        "pressing_success_rate": pressing_success_rate,
        "altura_media_recuperaciones": altura_media_recuperaciones,
        "ppda": np.nan,
        "xg_concedido_post_perdida": per90(xg_post_loss, minutes) if not shots_against.empty else np.nan,
        "tiros_post_perdida_p90": per90(opp_shots_post_loss, minutes) if not shots_against.empty else np.nan,
        "tiempo_medio_a_tiro": float(np.mean(loss_to_shot_times)) if loss_to_shot_times else np.nan,
        "xg_transicion_p90": per90(xg_post_rec, minutes),
        "velocidad_transicion": float(np.mean(rec_to_shot_times)) if rec_to_shot_times else np.nan,
        "transiciones_of_p90": per90(transiciones_of, minutes),
    }


def build_kpis(events: pd.DataFrame, model, scaler) -> pd.DataFrame:
    bologna_matches = (
        events.loc[events["contestant_id"] == BOLOGNA_ID, "match_id"]
        .dropna().drop_duplicates().tolist()
    )
    rows = []
    for match_id in bologna_matches:
        match = events[events["match_id"] == match_id].copy()
        if match.empty:
            continue
        rows.append(_compute_match_kpis(match, BOLOGNA_ID, model, scaler))
    out = pd.DataFrame(rows)
    out["local_date_dt"] = pd.to_datetime(out["local_date"], errors="coerce")
    out = out.sort_values(["local_date_dt", "match_id"]).drop(columns=["local_date_dt"]).reset_index(drop=True)
    return out


def normalize_kpi(series: pd.Series, inverse=False) -> pd.Series:
    result = pd.Series(index=series.index, dtype=float)
    values = pd.to_numeric(series, errors="coerce")
    valid = values.notna()
    if valid.sum() == 0:
        return result
    pct = values[valid].rank(pct=True) * 100
    result.loc[valid] = 100 - pct if inverse else pct
    return result


def weighted_available(row: pd.Series, weights: dict[str, float], suffix="_norm") -> float:
    vals = {}
    valid_weights = {}
    for key, weight in weights.items():
        value = row.get(f"{key}{suffix}", np.nan)
        if pd.notna(value):
            vals[key] = float(value)
            valid_weights[key] = weight
    if not vals:
        return np.nan
    total = sum(valid_weights.values())
    return sum(vals[key] * valid_weights[key] / total for key in vals)


def build_mei(kpis: pd.DataFrame) -> pd.DataFrame:
    df = kpis.copy()
    all_kpis = [k for phase in INTERNAL_WEIGHTS.values() for k in phase.keys()]
    for kpi in all_kpis:
        df[f"{kpi}_norm"] = normalize_kpi(df[kpi], inverse=not DIRECTIONS[kpi]) if kpi in df.columns else np.nan
    for phase, weights in INTERNAL_WEIGHTS.items():
        df[PHASE_COLUMNS[phase]] = df.apply(lambda row: weighted_available(row, weights), axis=1)

    def mei_row(row):
        vals = {}
        weights = {}
        for col, weight in PHASE_WEIGHTS.items():
            if pd.notna(row.get(col, np.nan)):
                vals[col] = float(row[col])
                weights[col] = weight
        if not vals:
            return np.nan
        total = sum(weights.values())
        return round(sum(vals[col] * weights[col] / total for col in vals), 2)

    df["MEI"] = df.apply(mei_row, axis=1)
    norm_cols = [f"{k}_norm" for k in all_kpis]
    subindices = list(PHASE_WEIGHTS.keys())
    return df[META_COLS + subindices + ["MEI"] + norm_cols].copy()


def backup(path: Path) -> None:
    if not path.exists():
        return
    stamp = datetime.now().strftime("%Y%m%d_%H%M")
    shutil.copy2(path, path.with_name(f"{path.name}.bak_{stamp}"))


def rebuild_contextual(mei: pd.DataFrame) -> pd.DataFrame:
    path = PROCESSED_DIR / "bologna_mei_contextual.csv"
    ctx_cols = [
        "match_id", "MEI", "MEI_Contextual", "description", "local_date",
        "competition_name", "resultado", "team_position", "MEIC_inicio",
        "MEIC_creacion", "MEIC_finalizacion", "MEIC_defensiva",
        "MEIC_trans_def", "MEIC_trans_of", "cuadrante",
    ]
    if path.exists():
        old = pd.read_csv(path)
    else:
        old = pd.DataFrame(columns=ctx_cols)
    base = mei[["match_id", "MEI", "description", "local_date", "competition_name", "resultado", "team_position"]].copy()
    old = old[old["match_id"].astype(str).isin(base["match_id"].astype(str))].copy() if "match_id" in old.columns else old
    old = old[old.get("MEI_Contextual", pd.Series(index=old.index, dtype=float)).notna()].copy()
    old_keep = old.drop(columns=[c for c in ["MEI", "description", "local_date", "competition_name", "resultado", "team_position"] if c in old.columns], errors="ignore")
    merged = base.merge(old_keep, on="match_id", how="inner")
    for col in ctx_cols:
        if col not in merged.columns:
            merged[col] = np.nan
    return merged[ctx_cols]


def main() -> None:
    model, scaler = _load_model()
    events = load_events()
    kpis = build_kpis(events, model, scaler)
    mei = build_mei(kpis)
    contextual = rebuild_contextual(mei)

    for path in [
        PROCESSED_DIR / "bologna_kpis_maestro.csv",
        PROCESSED_DIR / "bologna_mei.csv",
        PROCESSED_DIR / "bologna_mei_contextual.csv",
    ]:
        backup(path)

    kpis.to_csv(PROCESSED_DIR / "bologna_kpis_maestro.csv", index=False, encoding="utf-8-sig")
    mei.to_csv(PROCESSED_DIR / "bologna_mei.csv", index=False, encoding="utf-8-sig")
    contextual.to_csv(PROCESSED_DIR / "bologna_mei_contextual.csv", index=False, encoding="utf-8-sig")

    event_matches = events.loc[events["contestant_id"] == BOLOGNA_ID, "match_id"].dropna().nunique()
    missing = sorted(set(events.loc[events["contestant_id"] == BOLOGNA_ID, "match_id"].dropna().astype(str)) - set(mei["match_id"].astype(str)))
    print("MEI rebuild complete")
    print(f"Event matches Bologna: {event_matches}")
    print(f"KPIs rows: {len(kpis)} | MEI rows: {len(mei)}")
    print(f"Max event date: {pd.to_datetime(events.loc[events['contestant_id'] == BOLOGNA_ID, 'local_date'], errors='coerce').max().date()}")
    print(f"Max MEI date: {pd.to_datetime(mei['local_date'], errors='coerce').max().date()}")
    print(f"Missing event matches in MEI: {len(missing)}")
    if missing:
        print("\n".join(missing))


if __name__ == "__main__":
    main()
