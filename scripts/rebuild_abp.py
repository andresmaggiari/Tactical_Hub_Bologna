#!/usr/bin/env python3
"""
Rebuild precomputed set-piece summaries for the Dash ABP tab.

The app keeps detailed corner maps from eventing, but competitive context for
cards should be precomputed offline to avoid expensive league-wide window joins
inside callbacks.
"""

from __future__ import annotations

import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from config import PROCESSED_DIR  # noqa: E402
from src.analisis_rival import calcular_xg_df  # noqa: E402


SHOT_TYPE_IDS = {13, 14, 15, 16}
PASS_TYPE_ID = 1
CORNER_WINDOW_SECONDS = 20
PENALTY_XG_FIXED = 0.76

OUTPUT_TEAM_ABP = PROCESSED_DIR / "team_abp_summary.csv"

EVENT_COLS = {
    "match_id", "event_id", "period_id", "time_min", "time_sec", "type_id",
    "event_name", "outcome", "contestant_id", "team_name", "team_short",
    "player_id", "player_name", "x_m", "y_m", "x_dest_m", "y_dest_m",
    "competition_name", "Corner taken", "From corner", "Corner situation",
    "Free kick", "Free kick taken", "Direct free", "Penalty", "description",
}
NUMERIC_COLS = [
    "period_id", "time_min", "time_sec", "type_id", "outcome",
    "x_m", "y_m", "x_dest_m", "y_dest_m",
]
EXTRA_EVENT_FILES = [
    PROCESSED_DIR / "uel_eventos.parquet",
    PROCESSED_DIR / "uel_eventos.csv",
    PROCESSED_DIR / "bologna_eventos_uel.csv",
    PROCESSED_DIR / "bologna_eventos_coppa.csv",
    PROCESSED_DIR / "bologna_eventos_coppa_2425.csv",
]
PLAYER_FILES = {
    "Serie A": PROCESSED_DIR / "jugadores_seasonstats_SerieA.csv",
    "Coppa Italia": PROCESSED_DIR / "jugadores_seasonstats_CoppaItalia.csv",
    "UEL": PROCESSED_DIR / "jugadores_seasonstats_UEL.csv",
}
COMP_PATTERNS = {
    "Serie A": "Serie A",
    "UEFA Europa League": "UEFA Europa League",
    "Coppa Italia": "Coppa Italia",
}
SEASON_COMP_MAP = {
    "Serie A": "Serie A",
    "UEFA Europa League": "UEL",
    "Coppa Italia": "Coppa Italia",
}


def _read_events() -> pd.DataFrame:
    parquet = PROCESSED_DIR / "liga_eventos.parquet"
    csv = PROCESSED_DIR / "liga_eventos.csv"
    if parquet.exists():
        base = pd.read_parquet(parquet)
    else:
        base = pd.read_csv(csv, usecols=lambda c: c in EVENT_COLS, low_memory=False)
    frames = [base]
    existing = set(base["match_id"].dropna().astype(str)) if "match_id" in base.columns else set()
    for path in EXTRA_EVENT_FILES:
        if not path.exists():
            continue
        if path.suffix == ".parquet":
            extra = pd.read_parquet(path)
            keep = [col for col in extra.columns if col in EVENT_COLS]
            extra = extra[keep].copy()
        else:
            extra = pd.read_csv(path, usecols=lambda c: c in EVENT_COLS, low_memory=False)
        if "match_id" in extra.columns:
            extra = extra[~extra["match_id"].astype(str).isin(existing)].copy()
            existing.update(extra["match_id"].dropna().astype(str).tolist())
        frames.append(extra)
    events = pd.concat(frames, ignore_index=True, sort=False)
    for col in NUMERIC_COLS:
        if col in events.columns:
            events[col] = pd.to_numeric(events[col], errors="coerce")
    if "period_id" in events.columns:
        events = events[events["period_id"].isin([1, 2])].copy()
    events["competition"] = events.get("competition_name", "").astype(str).map(_competition_label)
    return events


def _competition_label(value: str) -> str:
    text = str(value or "")
    for label, pattern in COMP_PATTERNS.items():
        if pattern.lower() in text.lower():
            return label
    return "Otra"


def _load_xg_model():
    model_path = PROCESSED_DIR / "modelo_xg.pkl"
    scaler_path = PROCESSED_DIR / "scaler_xg.pkl"
    if not model_path.exists() or not scaler_path.exists():
        return None, None
    with open(model_path, "rb") as f:
        model = pickle.load(f)
    with open(scaler_path, "rb") as f:
        scaler = pickle.load(f)
    return model, scaler


def _truthy(df: pd.DataFrame, col: str) -> pd.Series:
    if col not in df.columns:
        return pd.Series(False, index=df.index)
    series = df[col]
    if pd.api.types.is_numeric_dtype(series):
        return pd.to_numeric(series, errors="coerce").fillna(0).ne(0)
    vals = series.fillna("").astype(str).str.strip().str.lower()
    return vals.ne("") & ~vals.isin({"0", "false", "nan", "none", "no"})


def _timestamped(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["ts"] = pd.to_numeric(out.get("time_min"), errors="coerce").fillna(0) * 60 + pd.to_numeric(out.get("time_sec"), errors="coerce").fillna(0)
    return out


def _corner_mask(events: pd.DataFrame) -> pd.Series:
    type_id = pd.to_numeric(events.get("type_id"), errors="coerce")
    if "Corner taken" in events.columns:
        return type_id.eq(PASS_TYPE_ID) & _truthy(events, "Corner taken")
    x = pd.to_numeric(events.get("x_m"), errors="coerce")
    y = pd.to_numeric(events.get("y_m"), errors="coerce")
    return type_id.eq(PASS_TYPE_ID) & x.gt(100) & (y.lt(5) | y.gt(63))


def _filter_corner_side(corners: pd.DataFrame, side: str) -> pd.DataFrame:
    if corners.empty or side == "todos" or "y_m" not in corners.columns:
        return corners.copy()
    y = pd.to_numeric(corners["y_m"], errors="coerce")
    if side == "derecha":
        return corners[y <= 34].copy()
    return corners[y > 34].copy()


def _shot_origin(events: pd.DataFrame, shots: pd.DataFrame) -> pd.Series:
    origins = pd.Series("Regular Play", index=shots.index, dtype="object")
    for col in ["From corner", "Corner situation"]:
        if col in shots.columns:
            origins.loc[_truthy(shots, col)] = "Corner"
    if "Penalty" in shots.columns:
        origins.loc[_truthy(shots, "Penalty")] = "Penalty"
    if "Direct free" in shots.columns:
        origins.loc[_truthy(shots, "Direct free")] = "Direct Free Kick"
    if "Free kick" in shots.columns:
        origins.loc[_truthy(shots, "Free kick") & origins.eq("Regular Play")] = "Free Kick"

    corners = _timestamped(events.loc[_corner_mask(events), ["contestant_id", "match_id", "period_id", "time_min", "time_sec"]].copy())
    if corners.empty or shots.empty:
        return origins
    corner_groups = {
        key: group["ts"].to_numpy(dtype=float)
        for key, group in corners.groupby(["contestant_id", "match_id", "period_id"], dropna=False)
    }
    shots_ts = _timestamped(shots)
    for idx, shot in shots_ts.iterrows():
        if origins.loc[idx] != "Regular Play":
            continue
        key = (shot["contestant_id"], shot["match_id"], shot["period_id"])
        ts = corner_groups.get(key)
        if ts is None or len(ts) == 0:
            continue
        if ((ts <= float(shot["ts"])) & (ts >= float(shot["ts"]) - CORNER_WINDOW_SECONDS)).any():
            origins.loc[idx] = "Corner"
    return origins


def _load_player_stats() -> pd.DataFrame:
    frames = []
    for comp, path in PLAYER_FILES.items():
        if not path.exists():
            continue
        df = pd.read_csv(path, low_memory=False)
        df["competicion_dash"] = comp
        frames.append(df)
    if not frames:
        return pd.DataFrame()
    df = pd.concat(frames, ignore_index=True, sort=False)
    numeric_cols = [c for c in df.columns if c not in {"liga", "temporada", "competicion_dash", "equipo", "id", "nombre", "posicion", "dorsal"}]
    for col in numeric_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)
    return df


def _norm_team_name(value) -> str:
    text = str(value or "").lower()
    for token in [" fc 1909", " fc", " calcio 1913", " calcio", " bergamasca", " club"]:
        text = text.replace(token, "")
    return "".join(ch for ch in text if ch.isalnum())


def _season_penalty_summary(events: pd.DataFrame) -> pd.DataFrame:
    players = _load_player_stats()
    if players.empty or "equipo" not in players.columns:
        return pd.DataFrame(columns=["competition", "team_id"])
    team_names = events[["contestant_id", "team_name"]].dropna().drop_duplicates().copy()
    name_to_id = {_norm_team_name(row["team_name"]): row["contestant_id"] for _, row in team_names.iterrows()}
    rows = []
    for competition, comp_label in SEASON_COMP_MAP.items():
        df = players[players["competicion_dash"].astype(str).eq(comp_label)].copy()
        if df.empty:
            continue
        for team_name, group in df.groupby("equipo", dropna=False):
            team_id = name_to_id.get(_norm_team_name(team_name))
            if not team_id:
                continue
            taken = float(pd.to_numeric(group.get("Penalties Taken", 0), errors="coerce").fillna(0).sum())
            goals = float(pd.to_numeric(group.get("Penalty Goals", 0), errors="coerce").fillna(0).sum())
            faced = float(pd.to_numeric(group.get("Penalties Faced", 0), errors="coerce").fillna(0).sum())
            conceded = float(pd.to_numeric(group.get("Penalties Conceded", 0), errors="coerce").fillna(0).sum())
            saved = float(pd.to_numeric(group.get("Penalties Saved", group.get("Saves from Penalty", 0)), errors="coerce").fillna(0).sum())
            off_target = float(pd.to_numeric(group.get("Penalties Off Target", 0), errors="coerce").fillna(0).sum())
            faced_count = faced if faced > 0 else conceded
            rows.append({
                "competition": competition,
                "team_id": team_id,
                "penales_favor": taken,
                "goles_penal": goals,
                "xg_penal_estimado": taken * PENALTY_XG_FIXED,
                "penales_contra": faced_count,
                "penales_parados": saved,
                "goles_penal_contra_estimados": max(faced_count - saved - off_target, 0) if faced_count else 0,
                "xg_penal_contra_estimado": faced_count * PENALTY_XG_FIXED,
            })
    return pd.DataFrame(rows)


def _corner_followup(corners: pd.DataFrame, shots: pd.DataFrame) -> tuple[int, float, int]:
    if corners.empty or shots.empty:
        return 0, 0.0, 0
    corners_ts = _timestamped(corners)
    shots_ts = _timestamped(shots)
    count = goals = 0
    xg = 0.0
    for _, corner in corners_ts.iterrows():
        win = shots_ts[
            (shots_ts["match_id"] == corner["match_id"])
            & (shots_ts["period_id"] == corner["period_id"])
            & (shots_ts["contestant_id"] == corner["contestant_id"])
            & (shots_ts["ts"].between(corner["ts"], corner["ts"] + CORNER_WINDOW_SECONDS))
        ]
        count += len(win)
        xg += float(pd.to_numeric(win.get("xg"), errors="coerce").fillna(0).sum()) if not win.empty else 0.0
        goals += int(pd.to_numeric(win.get("gol"), errors="coerce").fillna(0).sum()) if not win.empty else 0
    return count, xg, goals


def rebuild() -> pd.DataFrame:
    events = _read_events()
    events = events[events["competition"].isin(COMP_PATTERNS)].copy()
    model, scaler = _load_xg_model()
    shots_mask = pd.to_numeric(events.get("type_id"), errors="coerce").isin(SHOT_TYPE_IDS) & events.get("x_m").notna()
    shots = events.loc[shots_mask].copy()
    if model is not None and scaler is not None and not shots.empty:
        shots["xg"] = calcular_xg_df(shots, model, scaler).reindex(shots.index).fillna(0)
    else:
        shots["xg"] = 0.0
    shots["gol"] = pd.to_numeric(shots.get("type_id"), errors="coerce").eq(16).astype(int)
    shots["shot_origin"] = _shot_origin(events, shots)
    corners = events.loc[_corner_mask(events)].copy()

    rows = []
    for competition, comp_events in events.groupby("competition", dropna=False):
        team_ids = sorted(comp_events["contestant_id"].dropna().unique().tolist())
        comp_shots = shots[shots["competition"].eq(competition)].copy()
        comp_corners = corners[corners["competition"].eq(competition)].copy()
        matches_by_team = comp_events.groupby("contestant_id")["match_id"].nunique()
        for team_id in team_ids:
            team_name = comp_events.loc[comp_events["contestant_id"].eq(team_id), "team_name"].dropna()
            team_name = str(team_name.iloc[0]) if not team_name.empty else str(team_id)
            matches = int(matches_by_team.get(team_id, 0))
            minutes = max(matches, 1) * 90
            team_match_ids = set(comp_events.loc[comp_events["contestant_id"].eq(team_id), "match_id"].dropna().astype(str))

            own_corner_shots = comp_shots[(comp_shots["contestant_id"].eq(team_id)) & (comp_shots["shot_origin"].eq("Corner"))].copy()
            own_corners_all = comp_corners[comp_corners["contestant_id"].eq(team_id)].copy()
            opp_corners_all = comp_corners[
                comp_corners["match_id"].astype(str).isin(team_match_ids)
                & comp_corners["contestant_id"].ne(team_id)
            ].copy()
            opp_corner_shots = comp_shots[
                comp_shots["match_id"].astype(str).isin(team_match_ids)
                & comp_shots["contestant_id"].ne(team_id)
                & comp_shots["shot_origin"].eq("Corner")
            ].copy()

            for side in ["todos", "izquierda", "derecha"]:
                own_corners = _filter_corner_side(own_corners_all, side)
                opp_corners = _filter_corner_side(opp_corners_all, side)
                own_shots, own_xg, own_goals = _corner_followup(own_corners, own_corner_shots)
                opp_shots, opp_xg, opp_goals = _corner_followup(opp_corners, opp_corner_shots)
                n_own_corners = int(len(own_corners))
                n_opp_corners = int(len(opp_corners))
                rows.append({
                    "competition": competition,
                    "corner_side": side,
                    "equipo_id": team_id,
                    "team_id": team_id,
                    "team_name": team_name,
                    "matches": matches,
                    "minutes": minutes,
                    "corners_p90": n_own_corners / minutes * 90,
                    "pct_corners_tiro": own_shots / max(n_own_corners, 1) * 100,
                    "corner_shots_p90": own_shots / minutes * 90,
                    "xg_corner_p90": own_xg / minutes * 90,
                    "goles_corner": own_goals,
                    "corners_conc_p90": n_opp_corners / minutes * 90,
                    "corner_shots_conc_p90": opp_shots / minutes * 90,
                    "xg_corner_conc_p90": opp_xg / minutes * 90,
                    "goles_corner_conc": opp_goals,
                    "corners": n_own_corners,
                    "corner_shots": own_shots,
                    "xg_corner": own_xg,
                    "corners_conc": n_opp_corners,
                    "corner_shots_conc": opp_shots,
                    "xg_corner_conc": opp_xg,
                })

    out = pd.DataFrame(rows)
    penalties = _season_penalty_summary(events)
    if not penalties.empty:
        out = out.merge(penalties, left_on=["competition", "team_id"], right_on=["competition", "team_id"], how="left")
    for col in [
        "penales_favor", "goles_penal", "xg_penal_estimado", "penales_contra",
        "penales_parados", "goles_penal_contra_estimados", "xg_penal_contra_estimado",
    ]:
        if col not in out.columns:
            out[col] = 0.0
        out[col] = pd.to_numeric(out[col], errors="coerce").fillna(0)
    OUTPUT_TEAM_ABP.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(OUTPUT_TEAM_ABP, index=False)
    return out


def main() -> None:
    out = rebuild()
    print(f"ABP summary written: {OUTPUT_TEAM_ABP}")
    print(f"Rows: {len(out)}")
    if not out.empty:
        print(out.groupby("competition")["team_id"].nunique().to_string())
        preview_cols = ["competition", "team_name", "corners_p90", "pct_corners_tiro", "xg_corner_p90", "corners_conc_p90", "xg_corner_conc_p90"]
        print(out.sort_values(["competition", "xg_corner_p90"], ascending=[True, False])[preview_cols].head(12).to_string(index=False))


if __name__ == "__main__":
    main()
