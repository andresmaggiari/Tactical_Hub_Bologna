#!/usr/bin/env python3
"""
Rebuild location-based Expected Threat outputs.

This is an offline pipeline. It does not modify the Dash app and keeps the
current xT proxy available for comparison/fallback.
"""

from __future__ import annotations

import pickle
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from config import PROCESSED_DIR  # noqa: E402
from src.analisis_rival import calcular_xg_df  # noqa: E402


PITCH_LENGTH = 105.0
PITCH_WIDTH = 68.0
GRID_X = 16
GRID_Y = 12
SHOT_TYPE_IDS = {13, 14, 15, 16}
PASS_TYPE_ID = 1
SHOT_VALUE_ALPHA = 20.0
OPEN_PLAY_RESTART_WINDOW_SECONDS = 15.0
MAX_ITER = 1000
TOL = 1e-5

EXTRA_EVENT_FILES = [
    PROCESSED_DIR / "uel_eventos.parquet",
    PROCESSED_DIR / "uel_eventos.csv",
    PROCESSED_DIR / "bologna_eventos_uel.csv",
    PROCESSED_DIR / "bologna_eventos_coppa.csv",
    PROCESSED_DIR / "bologna_eventos_coppa_2425.csv",
]

OUTPUT_EVENTS = PROCESSED_DIR / "eventos_con_xt.parquet"
OUTPUT_EVENTS_ALL = PROCESSED_DIR / "eventos_con_xt_all.parquet"
OUTPUT_EVENTS_OPEN = PROCESSED_DIR / "eventos_con_xt_open_play.parquet"
OUTPUT_GRID = PROCESSED_DIR / "xt_grid.csv"
OUTPUT_GRID_ALL = PROCESSED_DIR / "xt_grid_all.csv"
OUTPUT_GRID_OPEN = PROCESSED_DIR / "xt_grid_open_play.csv"
OUTPUT_TEAM = PROCESSED_DIR / "team_xt_summary.csv"
OUTPUT_PLAYER = PROCESSED_DIR / "player_xt_summary.csv"
OUTPUT_REPORT = PROCESSED_DIR / "xt_validation_report.csv"
OUTPUT_REPORT_ALL = PROCESSED_DIR / "xt_validation_report_all.csv"
OUTPUT_REPORT_OPEN = PROCESSED_DIR / "xt_validation_report_open_play.csv"

EVENT_COLS = {
    "match_id",
    "event_id",
    "period_id",
    "time_min",
    "time_sec",
    "type_id",
    "event_name",
    "outcome",
    "contestant_id",
    "team_name",
    "team_short",
    "player_id",
    "player_name",
    "x_m",
    "y_m",
    "x_dest_m",
    "y_dest_m",
    "local_date",
    "competition_name",
    "description",
    "team_position",
    "Corner taken",
    "Free kick taken",
    "Free kick",
    "From corner",
    "Penalty",
    "Penalty goal",
    "Throw-in",
    "Throw in",
    "Throw Ins to Own Player",
    "Throw Ins to Opposition Player",
}

NUMERIC_COLS = [
    "period_id",
    "time_min",
    "time_sec",
    "type_id",
    "outcome",
    "x_m",
    "y_m",
    "x_dest_m",
    "y_dest_m",
]

SET_PIECE_TAG_COLS = [
    "Corner taken",
    "Free kick taken",
    "Free kick",
    "From corner",
    "Penalty",
    "Penalty goal",
    "Throw-in",
    "Throw in",
]


@dataclass
class XTModel:
    name: str
    xt: np.ndarray
    shot_prob: np.ndarray
    shot_value: np.ndarray
    move_prob: np.ndarray
    transition_matrix: np.ndarray
    n_actions: np.ndarray
    n_shots: np.ndarray
    n_moves: np.ndarray
    iterations: int
    error: float
    shot_value_alpha: float
    events_excluded_set_piece: int = 0


def _read_events(path: Path) -> pd.DataFrame:
    parquet_path = path.with_suffix(".parquet")
    if parquet_path.exists():
        return pd.read_parquet(parquet_path)
    return pd.read_csv(path, usecols=lambda c: c in EVENT_COLS, low_memory=False)


def _coerce_numeric(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    for col in NUMERIC_COLS:
        if col in out.columns:
            out[col] = pd.to_numeric(out[col], errors="coerce")
    return out


def load_events() -> pd.DataFrame:
    base_path = PROCESSED_DIR / "liga_eventos.csv"
    base = _coerce_numeric(_read_events(base_path))
    if "period_id" in base.columns:
        base = base[base["period_id"].isin([1, 2])].copy()

    frames = [base]
    existing_matches = set(base["match_id"].dropna().astype(str)) if "match_id" in base.columns else set()
    for path in EXTRA_EVENT_FILES:
        if not path.exists():
            continue
        extra = _read_events(path)
        keep = [col for col in extra.columns if col in EVENT_COLS]
        extra = extra[keep].copy()
        extra = _coerce_numeric(extra)
        if "period_id" in extra.columns:
            extra = extra[extra["period_id"].isin([1, 2])].copy()
        if "match_id" in extra.columns:
            extra = extra[~extra["match_id"].astype(str).isin(existing_matches)].copy()
            existing_matches.update(extra["match_id"].dropna().astype(str).tolist())
        if not extra.empty:
            frames.append(extra)
    return pd.concat(frames, ignore_index=True, sort=False)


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


def _truthy_tag(series: pd.Series) -> pd.Series:
    if series.empty:
        return pd.Series(False, index=series.index)
    if pd.api.types.is_numeric_dtype(series):
        return pd.to_numeric(series, errors="coerce").fillna(0).ne(0)
    vals = series.fillna("").astype(str).str.strip().str.lower()
    return vals.ne("") & ~vals.isin({"0", "false", "nan", "none", "no"})


def _competition_key(value: str) -> str:
    text = str(value or "").lower()
    if "europa" in text or "uel" in text:
        return "UEFA Europa League"
    if "coppa" in text:
        return "Coppa Italia"
    return "Serie A"


def normalize_events(events: pd.DataFrame) -> pd.DataFrame:
    out = pd.DataFrame(index=events.index)
    out["match_id"] = events.get("match_id")
    out["event_id"] = events.get("event_id")
    out["period_id"] = events.get("period_id")
    out["time_min"] = events.get("time_min")
    out["time_sec"] = events.get("time_sec")
    out["competition"] = events.get("competition_name", "Sin competición")
    out["competition"] = out["competition"].map(_competition_key)
    out["team_id"] = events.get("contestant_id")
    out["team_name"] = events.get("team_name", events.get("team_short"))
    out["player_id"] = events.get("player_id")
    out["player_name"] = events.get("player_name")
    out["event_name"] = events.get("event_name")
    out["type_id"] = pd.to_numeric(events.get("type_id"), errors="coerce")
    out["outcome"] = pd.to_numeric(events.get("outcome"), errors="coerce")
    out["x_start"] = pd.to_numeric(events.get("x_m"), errors="coerce")
    out["y_start"] = pd.to_numeric(events.get("y_m"), errors="coerce")
    out["x_end"] = pd.to_numeric(events.get("x_dest_m"), errors="coerce")
    out["y_end"] = pd.to_numeric(events.get("y_dest_m"), errors="coerce")
    out["is_shot"] = out["type_id"].isin(SHOT_TYPE_IDS)
    out["is_goal"] = out["type_id"].eq(16)
    out["is_pass"] = out["type_id"].eq(PASS_TYPE_ID)
    out["success"] = out["outcome"].eq(1)
    out["abs_time"] = (
        pd.to_numeric(out["period_id"], errors="coerce").fillna(0).clip(lower=0) * 3600
        + pd.to_numeric(out["time_min"], errors="coerce").fillna(0) * 60
        + pd.to_numeric(out["time_sec"], errors="coerce").fillna(0)
    )

    event_txt = out["event_name"].fillna("").astype(str).str.lower()
    restart_words = event_txt.str.contains(r"corner|free kick|throw|penalty|set piece|goal kick", regex=True)
    tag_restart = pd.Series(False, index=out.index)
    for col in SET_PIECE_TAG_COLS:
        if col in events.columns:
            tag_restart = tag_restart | _truthy_tag(events[col]).reindex(out.index, fill_value=False)
    out["is_set_piece_event"] = restart_words | tag_restart
    out["is_set_piece_context"] = _mark_set_piece_context(out)
    return out


def _mark_set_piece_context(events: pd.DataFrame) -> pd.Series:
    context = pd.Series(False, index=events.index)
    required = {"match_id", "team_id", "abs_time", "is_set_piece_event"}
    if not required.issubset(events.columns):
        return context

    for (_, _), group in events.groupby(["match_id", "team_id"], dropna=False, sort=False):
        group = group.sort_values("abs_time")
        times = group["abs_time"].to_numpy(dtype=float)
        restart_times = times[group["is_set_piece_event"].to_numpy(dtype=bool)]
        if restart_times.size == 0:
            continue
        idx = group.index.to_numpy()
        marked = np.zeros(len(group), dtype=bool)
        for t in restart_times:
            marked |= (times >= t) & (times <= t + OPEN_PLAY_RESTART_WINDOW_SECONDS)
        context.loc[idx[marked]] = True
    return context


def _valid_xy(df: pd.DataFrame, x_col: str, y_col: str) -> pd.Series:
    x = pd.to_numeric(df[x_col], errors="coerce")
    y = pd.to_numeric(df[y_col], errors="coerce")
    return x.notna() & y.notna() & x.between(0, PITCH_LENGTH) & y.between(0, PITCH_WIDTH)


def _cell_indexes(x: pd.Series, y: pd.Series) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    xi = np.clip((pd.to_numeric(x, errors="coerce") / PITCH_LENGTH * GRID_X).astype(int), 0, GRID_X - 1)
    yi = np.clip((pd.to_numeric(y, errors="coerce") / PITCH_WIDTH * GRID_Y).astype(int), 0, GRID_Y - 1)
    flat = yi * GRID_X + xi
    return xi.to_numpy(), yi.to_numpy(), flat.to_numpy()


def _minutes_by_match(events: pd.DataFrame) -> pd.DataFrame:
    cols = ["competition", "team_id", "team_name", "match_id"]
    if events.empty:
        return pd.DataFrame(columns=cols + ["minutes"])
    tmp = events[cols + ["time_min"]].copy()
    tmp["time_min"] = pd.to_numeric(tmp["time_min"], errors="coerce")
    minutes = tmp.groupby(cols, dropna=False)["time_min"].max().reset_index(name="minutes")
    minutes["minutes"] = minutes["minutes"].fillna(90).clip(lower=45)
    return minutes


def _smooth_shot_values(shots: pd.DataFrame, shot_cells: np.ndarray, alpha: float = SHOT_VALUE_ALPHA) -> tuple[np.ndarray, np.ndarray]:
    n_cells = GRID_X * GRID_Y
    sums = np.zeros(n_cells, dtype=float)
    counts = np.zeros(n_cells, dtype=float)
    if shots.empty:
        return sums.reshape(GRID_Y, GRID_X), counts.reshape(GRID_Y, GRID_X)
    xg = pd.to_numeric(shots["xg"], errors="coerce").fillna(0).to_numpy()
    np.add.at(sums, shot_cells, xg)
    np.add.at(counts, shot_cells, 1)
    global_mean = float(np.nanmean(xg)) if len(xg) else 0.08
    values = (sums + alpha * global_mean) / (counts + alpha)
    return values.reshape(GRID_Y, GRID_X), counts.reshape(GRID_Y, GRID_X)


def train_xt(name: str, moves: pd.DataFrame, shots: pd.DataFrame, events_excluded_set_piece: int = 0) -> XTModel:
    n_cells = GRID_X * GRID_Y
    _, _, move_start = _cell_indexes(moves["x_start"], moves["y_start"])
    _, _, move_end = _cell_indexes(moves["x_end"], moves["y_end"])
    _, _, shot_start = _cell_indexes(shots["x_start"], shots["y_start"])

    move_counts = np.zeros(n_cells, dtype=float)
    shot_counts = np.zeros(n_cells, dtype=float)
    np.add.at(move_counts, move_start, 1)
    np.add.at(shot_counts, shot_start, 1)

    action_counts = move_counts + shot_counts
    shot_prob_flat = np.divide(shot_counts, action_counts, out=np.zeros(n_cells), where=action_counts > 0)
    move_prob_flat = np.divide(move_counts, action_counts, out=np.zeros(n_cells), where=action_counts > 0)

    shot_value, _ = _smooth_shot_values(shots, shot_start)
    shot_prob = shot_prob_flat.reshape(GRID_Y, GRID_X)
    move_prob = move_prob_flat.reshape(GRID_Y, GRID_X)

    transition = np.zeros((n_cells, n_cells), dtype=float)
    for s, e in zip(move_start, move_end):
        transition[s, e] += 1
    row_sums = transition.sum(axis=1)
    transition = np.divide(transition, row_sums[:, None], out=np.zeros_like(transition), where=row_sums[:, None] > 0)

    xt = np.zeros((GRID_Y, GRID_X), dtype=float)
    shot_component = shot_prob * shot_value
    error = np.inf
    iteration = 0
    for iteration in range(1, MAX_ITER + 1):
        future = transition @ xt.reshape(-1)
        new_xt = shot_component.reshape(-1) + move_prob.reshape(-1) * future
        error = float(np.max(np.abs(new_xt.reshape(GRID_Y, GRID_X) - xt)))
        xt = new_xt.reshape(GRID_Y, GRID_X)
        if error < TOL:
            break

    return XTModel(
        name=name,
        xt=xt,
        shot_prob=shot_prob,
        shot_value=shot_value,
        move_prob=move_prob,
        transition_matrix=transition,
        n_actions=action_counts.reshape(GRID_Y, GRID_X),
        n_shots=shot_counts.reshape(GRID_Y, GRID_X),
        n_moves=move_counts.reshape(GRID_Y, GRID_X),
        iterations=iteration,
        error=error,
        shot_value_alpha=SHOT_VALUE_ALPHA,
        events_excluded_set_piece=events_excluded_set_piece,
    )


def _central_area_dest_rates(model: XTModel) -> np.ndarray:
    dest_cells = []
    for y in range(GRID_Y):
        for x in range(GRID_X):
            x_min = x * PITCH_LENGTH / GRID_X
            y_min = y * PITCH_WIDTH / GRID_Y
            y_max = (y + 1) * PITCH_WIDTH / GRID_Y
            if x_min >= 91.875 and y_min >= 28.333 and y_max <= 39.667:
                dest_cells.append(y * GRID_X + x)
    if not dest_cells:
        return np.zeros(GRID_X * GRID_Y)
    return model.transition_matrix[:, dest_cells].sum(axis=1)


def build_grid_output(model: XTModel) -> pd.DataFrame:
    rows = []
    central_rates = _central_area_dest_rates(model)
    for y in range(GRID_Y):
        for x in range(GRID_X):
            flat = y * GRID_X + x
            x_min = x * PITCH_LENGTH / GRID_X
            x_max = (x + 1) * PITCH_LENGTH / GRID_X
            y_min = y * PITCH_WIDTH / GRID_Y
            y_max = (y + 1) * PITCH_WIDTH / GRID_Y
            lateral = y_max <= 22.667 or y_min >= 45.333
            high_x = x_min >= 85.3125
            low_shot = model.n_shots[y, x] <= 5
            central_rate = float(central_rates[flat])
            is_cutback_zone = bool(high_x and lateral and low_shot and central_rate >= 0.04 and model.n_moves[y, x] >= 25)
            rows.append(
                {
                    "model": model.name,
                    "cell_x": x,
                    "cell_y": y,
                    "x_min": x_min,
                    "x_max": x_max,
                    "y_min": y_min,
                    "y_max": y_max,
                    "xt_value": model.xt[y, x],
                    "shot_prob": model.shot_prob[y, x],
                    "shot_value": model.shot_value[y, x],
                    "move_prob": model.move_prob[y, x],
                    "n_actions": model.n_actions[y, x],
                    "n_shots": model.n_shots[y, x],
                    "n_moves": model.n_moves[y, x],
                    "central_area_transition_rate": central_rate,
                    "is_cutback_zone": is_cutback_zone,
                    "cell_note": "zona de pase/cutback de alto valor" if is_cutback_zone else "",
                }
            )
    return pd.DataFrame(rows)


def _assign_xt_columns(events: pd.DataFrame, model: XTModel, suffix: str) -> pd.DataFrame:
    out = events.copy()
    for col in [f"xt_start_{suffix}", f"xt_end_{suffix}", f"xt_delta_{suffix}", f"xt_delta_pos_{suffix}"]:
        out[col] = np.nan
    move_mask = out["is_shot"].eq(False)
    if move_mask.any():
        mx, my, _ = _cell_indexes(out.loc[move_mask, "x_start"], out.loc[move_mask, "y_start"])
        ex, ey, _ = _cell_indexes(out.loc[move_mask, "x_end"], out.loc[move_mask, "y_end"])
        start_vals = model.xt[my, mx]
        end_vals = model.xt[ey, ex]
        delta = end_vals - start_vals
        out.loc[move_mask, f"xt_start_{suffix}"] = start_vals
        out.loc[move_mask, f"xt_end_{suffix}"] = end_vals
        out.loc[move_mask, f"xt_delta_{suffix}"] = delta
        out.loc[move_mask, f"xt_delta_pos_{suffix}"] = np.maximum(delta, 0)
    shot_mask = out["is_shot"].eq(True)
    if shot_mask.any():
        sx, sy, _ = _cell_indexes(out.loc[shot_mask, "x_start"], out.loc[shot_mask, "y_start"])
        out.loc[shot_mask, f"xt_start_{suffix}"] = model.xt[sy, sx]
    return out


def assign_xt(norm: pd.DataFrame, moves_all: pd.DataFrame, shots_all: pd.DataFrame, model_all: XTModel, model_open: XTModel) -> pd.DataFrame:
    out_cols = [
        "match_id",
        "competition",
        "team_id",
        "team_name",
        "player_id",
        "player_name",
        "type_id",
        "event_name",
        "outcome",
        "x_start",
        "y_start",
        "x_end",
        "y_end",
        "is_shot",
        "is_goal",
        "is_set_piece_event",
        "is_set_piece_context",
        "xg",
    ]
    out = pd.concat([moves_all, shots_all], ignore_index=True, sort=False)
    out = out[[c for c in out_cols if c in out.columns]].copy()
    out = _assign_xt_columns(out, model_all, "all")
    out = _assign_xt_columns(out, model_open, "open")

    compat = {
        "xt_start": "xt_start_open",
        "xt_end": "xt_end_open",
        "xt_delta": "xt_delta_open",
        "xt_delta_pos": "xt_delta_pos_open",
    }
    for old, new in compat.items():
        out[old] = out[new]
    return out


def _load_real_minutes() -> pd.DataFrame:
    files = {
        "Serie A": PROCESSED_DIR / "jugadores_seasonstats_SerieA.csv",
        "Coppa Italia": PROCESSED_DIR / "jugadores_seasonstats_CoppaItalia.csv",
        "UEFA Europa League": PROCESSED_DIR / "jugadores_seasonstats_UEL.csv",
    }
    frames = []
    for comp, path in files.items():
        if not path.exists():
            continue
        df = pd.read_csv(path, usecols=lambda c: c in {"id", "nombre", "equipo", "Time Played"}, low_memory=False)
        if df.empty or "Time Played" not in df.columns:
            continue
        tmp = pd.DataFrame(index=df.index)
        tmp["competition"] = comp
        tmp["player_id"] = df.get("id")
        tmp["player_id_key"] = tmp["player_id"].astype(str).str.strip()
        tmp["player_name"] = df.get("nombre")
        tmp["team_name_season"] = df.get("equipo")
        tmp["minutes_real"] = pd.to_numeric(df.get("Time Played"), errors="coerce")
        tmp = tmp[tmp["minutes_real"].notna() & tmp["minutes_real"].gt(0)].copy()
        frames.append(tmp)
    if not frames:
        return pd.DataFrame(columns=["competition", "player_id", "player_id_key", "player_name", "minutes_real"])
    real = pd.concat(frames, ignore_index=True, sort=False)
    real = real.sort_values("minutes_real", ascending=False).drop_duplicates(["competition", "player_id_key"])
    return real


def build_summaries(events_xt: pd.DataFrame, all_events: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    minutes_match = _minutes_by_match(all_events)
    minutes_team = (
        minutes_match.groupby(["competition", "team_id", "team_name"], dropna=False)
        .agg(matches=("match_id", "nunique"), minutes=("minutes", "sum"))
        .reset_index()
    )
    move_events = events_xt[events_xt["is_shot"].eq(False)].copy()

    team = (
        move_events.groupby(["competition", "team_id", "team_name"], dropna=False)
        .agg(
            xt_total_all=("xt_delta_all", "sum"),
            xt_pos_total_all=("xt_delta_pos_all", "sum"),
            xt_total_open=("xt_delta_open", "sum"),
            xt_pos_total_open=("xt_delta_pos_open", "sum"),
            actions_with_xt=("xt_delta_all", "count"),
            actions_with_xt_open=("xt_delta_open", "count"),
        )
        .reset_index()
    )
    team = minutes_team.merge(team, on=["competition", "team_id", "team_name"], how="left").fillna(
        {
            "xt_total_all": 0,
            "xt_pos_total_all": 0,
            "xt_total_open": 0,
            "xt_pos_total_open": 0,
            "actions_with_xt": 0,
            "actions_with_xt_open": 0,
        }
    )
    for suffix in ["all", "open"]:
        team[f"xt_p90_{suffix}"] = team[f"xt_total_{suffix}"] / team["minutes"].replace(0, np.nan) * 90
        team[f"xt_pos_p90_{suffix}"] = team[f"xt_pos_total_{suffix}"] / team["minutes"].replace(0, np.nan) * 90
    team["xt_p90"] = team["xt_p90_open"]
    team["xt_pos_p90"] = team["xt_pos_p90_open"]
    team["xt_total"] = team["xt_total_open"]
    team["xt_pos_total"] = team["xt_pos_total_open"]
    team["xt_per_action"] = team["xt_total_open"] / team["actions_with_xt_open"].replace(0, np.nan)
    team = team.fillna(0)

    player = (
        move_events.groupby(["competition", "team_id", "team_name", "player_id", "player_name"], dropna=False)
        .agg(
            xt_total_all=("xt_delta_all", "sum"),
            xt_pos_total_all=("xt_delta_pos_all", "sum"),
            xt_total_open=("xt_delta_open", "sum"),
            xt_pos_total_open=("xt_delta_pos_open", "sum"),
            actions_with_xt=("xt_delta_all", "count"),
            actions_with_xt_open=("xt_delta_open", "count"),
        )
        .reset_index()
    )
    player_matches = (
        all_events[all_events["player_id"].notna()]
        .groupby(["competition", "team_id", "team_name", "player_id", "player_name"], dropna=False)["match_id"]
        .nunique()
        .reset_index(name="matches")
    )
    player = player_matches.merge(
        player,
        on=["competition", "team_id", "team_name", "player_id", "player_name"],
        how="left",
    ).fillna(
        {
            "xt_total_all": 0,
            "xt_pos_total_all": 0,
            "xt_total_open": 0,
            "xt_pos_total_open": 0,
            "actions_with_xt": 0,
            "actions_with_xt_open": 0,
        }
    )
    player["minutes_estimated"] = player["matches"] * 90
    real_minutes = _load_real_minutes()
    player["player_id_key"] = player["player_id"].astype(str).str.strip()
    player = player.merge(
        real_minutes[["competition", "player_id_key", "minutes_real"]],
        on=["competition", "player_id_key"],
        how="left",
    )
    player = player.drop(columns=["player_id_key"], errors="ignore")
    player["minutes"] = player["minutes_real"].fillna(player["minutes_estimated"])
    player["minutes_source"] = np.where(player["minutes_real"].notna(), "real", "estimated")
    for suffix in ["all", "open"]:
        player[f"xt_p90_{suffix}"] = player[f"xt_total_{suffix}"] / player["minutes"].replace(0, np.nan) * 90
        player[f"xt_pos_p90_{suffix}"] = player[f"xt_pos_total_{suffix}"] / player["minutes"].replace(0, np.nan) * 90
        player[f"xt_p90_real_{suffix}"] = player[f"xt_total_{suffix}"] / player["minutes_real"].replace(0, np.nan) * 90
        player[f"xt_pos_p90_real_{suffix}"] = player[f"xt_pos_total_{suffix}"] / player["minutes_real"].replace(0, np.nan) * 90
    player["xt_p90"] = player["xt_p90_open"]
    player["xt_pos_p90"] = player["xt_pos_p90_open"]
    player["xt_total"] = player["xt_total_open"]
    player["xt_pos_total"] = player["xt_pos_total_open"]
    player["xt_p90_real"] = player["xt_p90_real_open"]
    player["xt_pos_p90_real"] = player["xt_pos_p90_real_open"]
    player["xt_per_action"] = player["xt_total_open"] / player["actions_with_xt_open"].replace(0, np.nan)
    player = player.fillna(0)
    return team, player


def _current_proxy_team_summary() -> pd.DataFrame:
    path = PROCESSED_DIR / "liga_kpis_equipos.csv"
    if not path.exists():
        return pd.DataFrame()
    df = pd.read_csv(path)
    if "xt_proxy_p90" not in df.columns:
        return pd.DataFrame()
    cols = ["equipo_id", "xt_proxy_p90", "xg_p90", "entradas_area_p90", "pases_clave_p90"]
    return df[[c for c in cols if c in df.columns]].copy()


def _recommendation(warnings: list[str], shots: pd.DataFrame, grid_open: pd.DataFrame, corr_proxy: float | None, corr_xg: float | None) -> str:
    absurd_own = grid_open[(grid_open["x_max"] <= 52.5) & (grid_open["xt_value"] >= grid_open["xt_value"].quantile(0.95))]
    few_shot_high = grid_open[(grid_open["xt_value"] >= grid_open["xt_value"].quantile(0.90)) & (grid_open["n_shots"] <= 2)]
    orientation_ok = not shots.empty and float(shots["x_start"].mean()) >= 70
    corr_ok = corr_proxy is not None and corr_xg is not None and corr_proxy >= 0.45 and corr_xg >= 0.35
    if warnings or not orientation_ok or not absurd_own.empty:
        return "Requiere revisión"
    if corr_ok and len(few_shot_high) <= 8:
        return "Listo para integrar como beta"
    return "Integrar solo como métrica secundaria/beta"


def build_validation_report(
    variant: str,
    raw_events: pd.DataFrame,
    norm_events: pd.DataFrame,
    moves: pd.DataFrame,
    shots: pd.DataFrame,
    model: XTModel,
    grid: pd.DataFrame,
    team: pd.DataFrame,
    player: pd.DataFrame,
    warnings: list[str],
    invalid_coord_count: int,
    null_dest_count: int,
    corr_proxy: float | None = None,
    corr_xg: float | None = None,
) -> pd.DataFrame:
    rows = []

    def add(section: str, metric: str, value, detail: str = ""):
        rows.append({"variant": variant, "section": section, "metric": metric, "value": value, "detail": detail})

    add("parametros", "grid", f"{GRID_X}x{GRID_Y}")
    add("parametros", "shot_value_alpha", SHOT_VALUE_ALPHA)
    add("parametros", "open_play_restart_window_seconds", OPEN_PLAY_RESTART_WINDOW_SECONDS)
    add("volumen", "eventos_cargados", len(raw_events))
    add("volumen", "movimientos_validos", len(moves))
    add("volumen", "tiros_validos", len(shots))
    add("volumen", "eventos_set_piece_excluidos", model.events_excluded_set_piece)
    add("descartes", "coordenadas_invalidas", invalid_coord_count)
    add("descartes", "destino_nulo_movimientos", null_dest_count)
    add("modelo", "iteraciones", model.iterations)
    add("modelo", "error_final", model.error)
    add("xT", "min", float(np.nanmin(model.xt)))
    add("xT", "max", float(np.nanmax(model.xt)))
    add("xT", "media", float(np.nanmean(model.xt)))
    add("sanity", "media_x_tiros", float(shots["x_start"].mean()) if not shots.empty else np.nan)
    add("sanity", "media_x_goles", float(shots.loc[shots["is_goal"], "x_start"].mean()) if shots["is_goal"].any() else np.nan)

    high_low_shots = grid[(grid["xt_value"] >= grid["xt_value"].quantile(0.90)) & (grid["n_shots"] <= 2)]
    add("outliers", "celdas_xt_alto_pocos_tiros", len(high_low_shots), "xt>=P90 y n_shots<=2")
    add("cutback", "celdas_cutback", int(grid["is_cutback_zone"].sum()), "zona de pase/cutback de alto valor")

    for i, row in grid.sort_values("xt_value", ascending=False).head(15).reset_index(drop=True).iterrows():
        detail = f"cell=({int(row['cell_x'])},{int(row['cell_y'])}); shots={int(row['n_shots'])}; actions={int(row['n_actions'])}; {row.get('cell_note','')}"
        add("top_celdas", f"top_{i + 1}", round(float(row["xt_value"]), 6), detail)

    for i, row in grid[grid["is_cutback_zone"]].sort_values("xt_value", ascending=False).head(15).reset_index(drop=True).iterrows():
        detail = f"cell=({int(row['cell_x'])},{int(row['cell_y'])}); central_rate={row['central_area_transition_rate']:.3f}; shots={int(row['n_shots'])}"
        add("cutback", f"top_{i + 1}", round(float(row["xt_value"]), 6), detail)

    suffix = "open" if variant == "open_play" else "all"
    team_col = f"xt_p90_{suffix}"
    player_col = f"xt_pos_p90_real_{suffix}" if f"xt_pos_p90_real_{suffix}" in player.columns else f"xt_pos_p90_{suffix}"
    for i, row in team.sort_values(team_col, ascending=False).head(10).reset_index(drop=True).iterrows():
        add("top_equipos_xt_p90", f"top_{i + 1}", round(float(row[team_col]), 4), str(row["team_name"]))

    eligible = player[(player["minutes_real"].fillna(0) >= 450) | ((player["minutes_real"].fillna(0) <= 0) & (player["matches"] >= 5))]
    for i, row in eligible.sort_values(player_col, ascending=False).head(10).reset_index(drop=True).iterrows():
        add("top_jugadores_xt_pos_p90", f"top_{i + 1}", round(float(row[player_col]), 4), f"{row['player_name']} · {row['team_name']}")

    if corr_proxy is not None:
        add("correlacion", "xt_open_vs_xt_proxy_p90" if variant == "open_play" else "xt_all_vs_xt_proxy_p90", corr_proxy)
    if corr_xg is not None:
        add("correlacion", "xt_open_vs_xg_p90" if variant == "open_play" else "xt_all_vs_xg_p90", corr_xg)

    for warning in warnings:
        add("warning", "warning", warning)
    return pd.DataFrame(rows)


def _team_correlations(team: pd.DataFrame) -> dict[str, float | None]:
    proxy = _current_proxy_team_summary()
    out = {"open_proxy": None, "open_xg": None, "all_proxy": None, "all_xg": None}
    if proxy.empty:
        return out
    total_team = (
        team.groupby(["team_id", "team_name"], dropna=False)
        .agg(xt_p90_open=("xt_p90_open", "mean"), xt_p90_all=("xt_p90_all", "mean"))
        .reset_index()
        .rename(columns={"team_id": "equipo_id"})
    )
    merged = total_team.merge(proxy, on="equipo_id", how="inner")
    if len(merged) >= 3:
        out["open_proxy"] = float(merged["xt_p90_open"].corr(merged["xt_proxy_p90"]))
        out["all_proxy"] = float(merged["xt_p90_all"].corr(merged["xt_proxy_p90"]))
        if "xg_p90" in merged.columns and merged["xg_p90"].notna().sum() >= 3:
            out["open_xg"] = float(merged["xt_p90_open"].corr(merged["xg_p90"]))
            out["all_xg"] = float(merged["xt_p90_all"].corr(merged["xg_p90"]))
    return out


def _print_top(title: str, df: pd.DataFrame, cols: list[str], sort_col: str, n: int = 10) -> None:
    print(f"\n{title}")
    if df.empty:
        print("Sin datos")
        return
    print(df.sort_values(sort_col, ascending=False).head(n)[cols].to_string(index=False))


def main() -> None:
    warnings: list[str] = []
    raw = load_events()
    norm = normalize_events(raw)

    model_xg, scaler_xg = _load_xg_model()
    norm["xg"] = np.nan
    shots_mask = norm["is_shot"] & _valid_xy(norm, "x_start", "y_start")
    if model_xg is not None and scaler_xg is not None and shots_mask.any():
        try:
            xg_values = calcular_xg_df(raw.loc[shots_mask].copy(), model_xg, scaler_xg)
            norm.loc[shots_mask, "xg"] = xg_values.reindex(raw.loc[shots_mask].index).to_numpy()
        except Exception as exc:
            warnings.append(f"No se pudo calcular xG con modelo propio; fallback goles/tiro. Error: {exc}")
    if norm.loc[shots_mask, "xg"].isna().any():
        goal_rate = norm.loc[shots_mask, "is_goal"].mean() if shots_mask.any() else 0.08
        norm.loc[shots_mask, "xg"] = norm.loc[shots_mask, "xg"].fillna(goal_rate)

    valid_origin = _valid_xy(norm, "x_start", "y_start")
    valid_dest = _valid_xy(norm, "x_end", "y_end")
    null_dest_count = int((norm["is_pass"] & norm["x_end"].isna() & norm["y_end"].isna()).sum())
    invalid_coord_count = int((norm["is_pass"] & (~valid_origin | (~norm["x_end"].isna() & ~valid_dest))).sum())

    moves_all = norm[norm["is_pass"] & norm["success"] & valid_origin & valid_dest].copy()
    same_point = (moves_all["x_start"].round(3) == moves_all["x_end"].round(3)) & (
        moves_all["y_start"].round(3) == moves_all["y_end"].round(3)
    )
    moves_all = moves_all[~same_point].copy()
    shots_all = norm[norm["is_shot"] & valid_origin].copy()

    open_mask = ~norm["is_set_piece_context"].fillna(False)
    moves_open = moves_all[open_mask.reindex(moves_all.index, fill_value=False)].copy()
    shots_open = shots_all[open_mask.reindex(shots_all.index, fill_value=False)].copy()
    events_excluded_set_piece = int((~open_mask).sum())

    shot_mean_x = float(shots_all["x_start"].mean()) if not shots_all.empty else np.nan
    goal_mean_x = float(shots_all.loc[shots_all["is_goal"], "x_start"].mean()) if shots_all["is_goal"].any() else np.nan
    if pd.isna(shot_mean_x) or shot_mean_x < 70:
        warnings.append(f"Sanity check fuerte: media x_start de tiros baja ({shot_mean_x:.2f}); revisar orientación.")
    if not pd.isna(goal_mean_x) and goal_mean_x < 70:
        warnings.append(f"Sanity check fuerte: media x_start de goles baja ({goal_mean_x:.2f}); revisar orientación.")

    model_all = train_xt("all", moves_all, shots_all)
    model_open = train_xt("open_play", moves_open, shots_open, events_excluded_set_piece=events_excluded_set_piece)
    events_xt = assign_xt(norm, moves_all, shots_all, model_all, model_open)
    grid_all = build_grid_output(model_all)
    grid_open = build_grid_output(model_open)
    grid_compat = grid_open.copy()
    team, player = build_summaries(events_xt, norm)

    corrs = _team_correlations(team)
    recommendation = _recommendation(warnings, shots_all, grid_open, corrs["open_proxy"], corrs["open_xg"])
    report_all = build_validation_report(
        "all",
        raw,
        norm,
        moves_all,
        shots_all,
        model_all,
        grid_all,
        team,
        player,
        warnings,
        invalid_coord_count,
        null_dest_count,
        corrs["all_proxy"],
        corrs["all_xg"],
    )
    report_open = build_validation_report(
        "open_play",
        raw,
        norm,
        moves_open,
        shots_open,
        model_open,
        grid_open,
        team,
        player,
        warnings + [f"Recomendación automática: {recommendation}"],
        invalid_coord_count,
        null_dest_count,
        corrs["open_proxy"],
        corrs["open_xg"],
    )
    report = pd.concat([report_all, report_open], ignore_index=True, sort=False)

    OUTPUT_EVENTS.parent.mkdir(parents=True, exist_ok=True)
    events_xt.to_parquet(OUTPUT_EVENTS, index=False)
    events_xt.to_parquet(OUTPUT_EVENTS_ALL, index=False)
    events_xt[~events_xt["is_set_piece_context"].fillna(False)].to_parquet(OUTPUT_EVENTS_OPEN, index=False)
    grid_compat.to_csv(OUTPUT_GRID, index=False)
    grid_all.to_csv(OUTPUT_GRID_ALL, index=False)
    grid_open.to_csv(OUTPUT_GRID_OPEN, index=False)
    team.to_csv(OUTPUT_TEAM, index=False)
    player.to_csv(OUTPUT_PLAYER, index=False)
    report.to_csv(OUTPUT_REPORT, index=False)
    report_all.to_csv(OUTPUT_REPORT_ALL, index=False)
    report_open.to_csv(OUTPUT_REPORT_OPEN, index=False)

    print("xT location-based rebuild v2 completo")
    print(f"Eventos cargados: {len(raw):,}")
    print(f"Movimientos all/open: {len(moves_all):,} / {len(moves_open):,}")
    print(f"Tiros all/open: {len(shots_all):,} / {len(shots_open):,}")
    print(f"Eventos excluidos contexto ABP open-play: {events_excluded_set_piece:,}")
    print(f"All: iter={model_all.iterations} error={model_all.error:.8f} rango=({np.nanmin(model_all.xt):.6f}, {np.nanmax(model_all.xt):.6f})")
    print(f"Open: iter={model_open.iterations} error={model_open.error:.8f} rango=({np.nanmin(model_open.xt):.6f}, {np.nanmax(model_open.xt):.6f})")
    print(f"Media x tiros: {shot_mean_x:.2f} | media x goles: {goal_mean_x:.2f}")
    print(f"Correlaciones equipo: open-proxy={corrs['open_proxy']:.3f} open-xG={corrs['open_xg']:.3f} all-open={team['xt_p90_all'].corr(team['xt_p90_open']):.3f}")
    print(f"Recomendación automática: {recommendation}")

    _print_top(
        "Top celdas open-play por xT:",
        grid_open,
        ["cell_x", "cell_y", "xt_value", "n_actions", "n_shots", "shot_prob", "shot_value", "move_prob", "is_cutback_zone"],
        "xt_value",
        15,
    )
    _print_top(
        "Top equipos por xt_p90_open:",
        team,
        ["competition", "team_name", "matches", "xt_p90_open", "xt_pos_p90_open", "actions_with_xt_open"],
        "xt_p90_open",
        10,
    )
    eligible = player[(player["minutes_real"].fillna(0) >= 450) | ((player["minutes_real"].fillna(0) <= 0) & (player["matches"] >= 5))]
    _print_top(
        "Top jugadores por xt_pos_p90_real/open:",
        eligible,
        ["competition", "player_name", "team_name", "minutes", "minutes_source", "xt_pos_p90_open", "actions_with_xt_open"],
        "xt_pos_p90_open",
        15,
    )
    if warnings:
        print("\nWarnings:")
        for warning in warnings:
            print(f"- {warning}")
    print("\nArchivos generados:")
    for path in [
        OUTPUT_EVENTS,
        OUTPUT_EVENTS_ALL,
        OUTPUT_EVENTS_OPEN,
        OUTPUT_GRID,
        OUTPUT_GRID_ALL,
        OUTPUT_GRID_OPEN,
        OUTPUT_TEAM,
        OUTPUT_PLAYER,
        OUTPUT_REPORT,
        OUTPUT_REPORT_ALL,
        OUTPUT_REPORT_OPEN,
    ]:
        print(f"- {path}")


if __name__ == "__main__":
    main()
