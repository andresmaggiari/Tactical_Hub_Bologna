# -*- coding: utf-8 -*-
"""Transformadores Opta F24/F9 para el proyecto Bologna.

Este módulo centraliza el parser que antes vivía en notebooks. Mantiene las
columnas que usa el dashboard y añade la lógica corregida de formación/posición.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


FORMATION_MAPPING = {
    "1": "",
    "2": "442",
    "3": "41212",
    "4": "433",
    "5": "451",
    "6": "4411",
    "7": "4141",
    "8": "4231",
    "9": "4321",
    "10": "532",
    "11": "541",
    "12": "352",
    "13": "343",
    "14": "31312",
    "15": "4222",
    "16": "3511",
    "17": "3421",
    "18": "3412",
    "19": "3142",
    "20": "",
    "21": "4132",
    "22": "",
    "23": "4312",
    "24": "4231",
    "25": "4231",
}


FORMATION_POSITION_MAPPING = {
    "442": {"1": "GK", "2": "RB", "3": "LB", "4": "MC", "5": "CB", "6": "CB", "7": "RM", "8": "CM", "9": "CF", "10": "CF", "11": "LM"},
    "41212": {"1": "GK", "2": "RB", "3": "LB", "4": "CDM", "5": "CB", "6": "CB", "7": "MC", "8": "CAM", "9": "CF", "10": "CF", "11": "MC"},
    "433": {"1": "GK", "2": "RB", "3": "LB", "4": "MC", "5": "CB", "6": "CB", "7": "MC", "8": "MC", "9": "CF", "10": "LW", "11": "RW"},
    "451": {"1": "GK", "2": "RB", "3": "LB", "4": "MC", "5": "CB", "6": "CB", "7": "RM", "8": "MC", "9": "CAM", "10": "CF", "11": "LM"},
    "4411": {"1": "GK", "2": "RB", "3": "LB", "4": "MC", "5": "CB", "6": "CB", "7": "RM", "8": "MC", "9": "CF", "10": "SS", "11": "LM"},
    "4141": {"1": "GK", "2": "RB", "3": "LB", "4": "CDM", "5": "CB", "6": "CB", "7": "RM", "8": "MC", "9": "CF", "10": "MC", "11": "LM"},
    "4231": {"1": "GK", "2": "RB", "3": "LB", "4": "CDM", "5": "CB", "6": "CB", "7": "RW", "8": "CDM", "9": "CF", "10": "CAM", "11": "LW"},
    "4321": {"1": "GK", "2": "RB", "3": "LB", "4": "CDM", "5": "CB", "6": "CB", "7": "MC", "8": "MC", "9": "CF", "10": "CAM", "11": "CAM"},
    "532": {"1": "GK", "2": "RWB", "3": "LWB", "4": "CB", "5": "CB", "6": "CB", "7": "MC", "8": "CDM", "9": "CF", "10": "CF", "11": "MC"},
    "541": {"1": "GK", "2": "RWB", "3": "LWB", "4": "CB", "5": "CB", "6": "CB", "7": "RM", "8": "MC", "9": "CF", "10": "MC", "11": "LM"},
    "352": {"1": "GK", "2": "RWB", "3": "LWB", "4": "CB", "5": "CB", "6": "CB", "7": "MC", "8": "MC", "9": "CF", "10": "CF", "11": "CAM"},
    "343": {"1": "GK", "2": "RWB", "3": "LWB", "4": "CB", "5": "CB", "6": "CB", "7": "MC", "8": "MC", "9": "CF", "10": "RW", "11": "LW"},
    "31312": {"1": "GK", "2": "RWB", "3": "LWB", "4": "CDM", "5": "CB", "6": "CB", "7": "CB", "8": "MC", "9": "CF", "10": "CAM", "11": "SS"},
    "4222": {"1": "GK", "2": "RB", "3": "LB", "4": "CDM", "5": "CB", "6": "CB", "7": "CDM", "8": "CAM", "9": "CF", "10": "CF", "11": "CAM"},
    "3511": {"1": "GK", "2": "RWB", "3": "LWB", "4": "CB", "5": "CB", "6": "CB", "7": "MC", "8": "MC", "9": "CF", "10": "SS", "11": "CAM"},
    "3421": {"1": "GK", "2": "RWB", "3": "LWB", "4": "CB", "5": "CB", "6": "CB", "7": "MC", "8": "MC", "9": "CAM", "10": "CAM", "11": "CF"},
    "3412": {"1": "GK", "2": "RWB", "3": "LWB", "4": "CB", "5": "CB", "6": "CB", "7": "MC", "8": "MC", "9": "CAM", "10": "CF", "11": "CF"},
    "3142": {"1": "GK", "2": "RWB", "3": "LWB", "4": "CB", "5": "CB", "6": "CB", "7": "CDM", "8": "MC", "9": "MC", "10": "CF", "11": "CF"},
    "4132": {"1": "GK", "2": "RB", "3": "LB", "4": "CDM", "5": "CB", "6": "CB", "7": "RM", "8": "MC", "9": "CF", "10": "CF", "11": "LM"},
    "4312": {"1": "GK", "2": "RB", "3": "LB", "4": "CDM", "5": "CB", "6": "CB", "7": "MC", "8": "MC", "9": "CF", "10": "CF", "11": "CAM"},
}


def load_json_robusto(json_path: Path):
    with open(json_path, "r", encoding="utf-8", errors="ignore") as f:
        raw = f.read()

    if not raw or not raw.strip():
        raise ValueError("Empty file")

    raw = raw.lstrip("\ufeff").strip()
    if not raw:
        raise ValueError("Empty file after stripping BOM/whitespace")

    first_non_space = next((ch for ch in raw if not ch.isspace()), None)
    if first_non_space in ("{", "["):
        return json.loads(raw)

    start_obj = raw.find("{")
    start_arr = raw.find("[")
    candidates = [pos for pos in (start_obj, start_arr) if pos != -1]
    if candidates:
        start = min(candidates)
        closing_char = "}" if raw[start] == "{" else "]"
        end = raw.rfind(closing_char)
        if end == -1 or end <= start:
            raise ValueError("Could not find a valid closing bracket for JSON inside JSONP")
        return json.loads(raw[start:end + 1])

    if raw.lstrip().startswith("<"):
        raise ValueError("File looks like HTML, not JSON/JSONP")
    raise ValueError("Content not recognized as JSON/JSONP")


def _as_list(value):
    if value is None:
        return []
    if isinstance(value, list):
        return value
    if isinstance(value, dict):
        return [value]
    return []


def _split_qualifier_list(value):
    if value in (None, "N/A", "Si"):
        return []
    return [part.strip() for part in str(value).split(",") if part.strip()]


def _to_float_or_none(value):
    if value in (None, "", "N/A", "Si"):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def get_position(row):
    formation = str(row.get("formation", "") or "")
    pos_number = str(row.get("Team Player Formation", "") or "")
    return FORMATION_POSITION_MAPPING.get(formation, {}).get(pos_number, "N/A")


def process_opta_json_with_qualifier_columns(json_data, event_types, qualifier_types_df):
    match_info = json_data.get("matchInfo", {}) or {}
    match_id = match_info.get("id", "N/A")
    coverage_level = match_info.get("coverageLevel", "N/A")
    local_date = match_info.get("localDate", "N/A")
    local_time = match_info.get("localTime", "N/A")
    week = match_info.get("week", "N/A")
    number_of_periods = match_info.get("numberOfPeriods", "N/A")
    period_length = match_info.get("periodLength", "N/A")
    description = match_info.get("description", "N/A")

    competition = match_info.get("competition", {}) or {}
    tournament = match_info.get("tournamentCalendar", {}) or {}
    venue = match_info.get("venue", {}) or {}
    match_details = json_data.get("liveData", {}).get("matchDetails", {}) or {}
    scores = match_details.get("scores", {}) or {}
    score_ft = scores.get("ft", {}) or {}
    score_ht = scores.get("ht", {}) or {}
    winner = match_details.get("winner", "N/A")

    contestants = _as_list(match_info.get("contestant"))
    team_info = {}
    home_id = away_id = None
    score_home_ft = score_away_ft = score_home_ht = score_away_ht = None
    for contestant in contestants:
        team_id = contestant.get("id")
        if not team_id:
            continue
        team_info[team_id] = {
            "name": contestant.get("officialName", "N/A"),
            "short_name": contestant.get("name", "N/A"),
            "code": contestant.get("code", "N/A"),
            "position": contestant.get("position", "N/A"),
        }
        if contestant.get("position") == "home":
            home_id = team_id
            score_home_ft = score_ft.get("home")
            score_home_ht = score_ht.get("home")
        elif contestant.get("position") == "away":
            away_id = team_id
            score_away_ft = score_ft.get("away")
            score_away_ht = score_ht.get("away")

    event_name_by_id = dict(zip(event_types["eventTypeId"], event_types["eventTypeName"]))
    qualifier_types = qualifier_types_df["qualifierTypeName"].tolist()
    qualifier_type_ids = set(qualifier_types_df["qualifierTypeId"].values)
    qualifier_name_by_id = dict(zip(qualifier_types_df["qualifierTypeId"], qualifier_types_df["qualifierTypeName"]))
    empty_qualifier_values = dict.fromkeys(qualifier_types, "N/A")

    events = _as_list(json_data.get("liveData", {}).get("event"))
    processed_events = []
    team_formations = {}
    team_player_mappings = {}
    periodos_excluir = {5, 16}

    for event in events:
        period_id = event.get("periodId")
        skip_output = period_id in periodos_excluir

        type_id = event.get("typeId")
        contestant_id = event.get("contestantId")
        player_id = event.get("playerId")
        x = event.get("x")
        y = event.get("y")
        event_name = event_name_by_id.get(type_id, "Unknown")
        team_details = team_info.get(contestant_id, {"name": "N/A", "short_name": "N/A", "code": "N/A", "position": "N/A"})
        es_visitante = contestant_id == away_id

        x_m = x * 105 / 100 if x is not None else None
        y_m = y * 68 / 100 if y is not None else None

        qualifiers = _as_list(event.get("qualifier"))
        qualifier_values = empty_qualifier_values.copy()
        represented_qualifiers = []
        non_represented_qualifiers = []

        for qualifier in qualifiers:
            qualifier_id = qualifier.get("qualifierId")
            qualifier_value = qualifier.get("value", None)
            if qualifier_id in qualifier_type_ids:
                qualifier_name = qualifier_name_by_id[qualifier_id]
                qualifier_values[qualifier_name] = qualifier_value if qualifier_value else "Si"
                represented_qualifiers.append(f"{qualifier_name}: {qualifier_value if qualifier_value else 'Si'}")
            else:
                non_represented_qualifiers.append(f"ID: {qualifier_id}, Value: {qualifier_value if qualifier_value else 'N/A'}")

        x_dest_raw = _to_float_or_none(qualifier_values.get("Pass End X"))
        y_dest_raw = _to_float_or_none(qualifier_values.get("Pass End Y"))
        x_dest_m = x_dest_raw * 105 / 100 if x_dest_raw is not None else None
        y_dest_m = y_dest_raw * 68 / 100 if y_dest_raw is not None else None

        if event_name in ("Team setp up", "Team set up", "Formation change"):
            team_formation_value = qualifier_values.get("Team Formation")
            if team_formation_value and team_formation_value != "N/A":
                team_formations[contestant_id] = team_formation_value

            involved = _split_qualifier_list(qualifier_values.get("Involved"))
            jersey_numbers = _split_qualifier_list(qualifier_values.get("Jersey Number"))
            team_player_formation = _split_qualifier_list(qualifier_values.get("Team Player Formation"))
            player_positions = _split_qualifier_list(qualifier_values.get("Player Position"))

            mapping = {}
            for idx, pid in enumerate(involved):
                mapping[pid] = {
                    "Jersey Number": jersey_numbers[idx] if idx < len(jersey_numbers) else "N/A",
                    "Team Player Formation": team_player_formation[idx] if idx < len(team_player_formation) else "N/A",
                    "Player Position": player_positions[idx] if idx < len(player_positions) else "N/A",
                }
            team_player_mappings[contestant_id] = mapping

        if skip_output:
            continue

        qualifier_values["Team Formation"] = team_formations.get(contestant_id, "N/A")
        player_mapping = team_player_mappings.get(contestant_id, {}).get(player_id, {})
        qualifier_values["Jersey Number"] = player_mapping.get("Jersey Number", "N/A")
        qualifier_values["Team Player Formation"] = player_mapping.get("Team Player Formation", "N/A")
        qualifier_values["Player Position"] = player_mapping.get("Player Position", "N/A")

        formation = FORMATION_MAPPING.get(str(qualifier_values["Team Formation"]), "")
        position = FORMATION_POSITION_MAPPING.get(formation, {}).get(str(qualifier_values["Team Player Formation"]), "N/A")

        if contestant_id == home_id:
            goles_favor = score_home_ft
            goles_contra = score_away_ft
            goles_favor_ht = score_home_ht
            goles_contra_ht = score_away_ht
            resultado = "W" if winner == "home" else ("L" if winner == "away" else "D")
        else:
            goles_favor = score_away_ft
            goles_contra = score_home_ft
            goles_favor_ht = score_away_ht
            goles_contra_ht = score_home_ht
            resultado = "W" if winner == "away" else ("L" if winner == "home" else "D")

        processed_events.append({
            "match_id": match_id,
            "event_id": event.get("eventId"),
            "general_id": event.get("id"),
            "period_id": period_id,
            "time_min": event.get("timeMin"),
            "time_sec": event.get("timeSec"),
            "timeStamp": event.get("timeStamp"),
            "lastModified": event.get("lastModified"),
            "type_id": type_id,
            "event": event_name,
            "event_name": event_name,
            "outcome": event.get("outcome"),
            "contestant_id": contestant_id,
            "team_name": team_details["name"],
            "team_short": team_details["short_name"],
            "team_code": team_details["code"],
            "team_position": team_details["position"],
            "es_visitante": es_visitante,
            "player_id": player_id,
            "player_name": event.get("playerName"),
            "x_raw": x,
            "y_raw": y,
            "x": x,
            "y": y,
            "x_m": x_m,
            "y_m": y_m,
            "x_dest_m": x_dest_m,
            "y_dest_m": y_dest_m,
            "coverage_level": coverage_level,
            "local_date": local_date,
            "local_time": local_time,
            "week": week,
            "number_of_periods": number_of_periods,
            "period_length": period_length,
            "description": description,
            "competition_id": competition.get("id", "N/A"),
            "competition_name": competition.get("name", "N/A"),
            "competition_known_name": competition.get("knownName", "N/A"),
            "competition_sponsor_name": competition.get("sponsorName", "N/A"),
            "competition_code": competition.get("competitionCode", "N/A"),
            "season": tournament.get("name", "N/A"),
            "venue_id": venue.get("id", "N/A"),
            "venue_long_name": venue.get("longName", "N/A"),
            "venue_name": venue.get("longName", "N/A"),
            "home_id": home_id,
            "away_id": away_id,
            "resultado": resultado,
            "goles_favor_ft": goles_favor,
            "goles_contra_ft": goles_contra,
            "goles_favor_ht": goles_favor_ht,
            "goles_contra_ht": goles_contra_ht,
            "winner": winner,
            "represented_qualifiers": "; ".join(represented_qualifiers),
            "non_represented_qualifiers": "; ".join(non_represented_qualifiers),
            **qualifier_values,
            "formation": formation,
            "position": position,
        })

    return pd.DataFrame(processed_events)


def process_json_file(json_path: Path, event_types: pd.DataFrame, qualifier_types_df: pd.DataFrame) -> pd.DataFrame:
    return process_opta_json_with_qualifier_columns(load_json_robusto(json_path), event_types, qualifier_types_df)


def process_json_dir(
    json_dir: Path,
    event_types: pd.DataFrame,
    qualifier_types_df: pd.DataFrame,
    team_id: str | None = None,
    progress_label: str | None = None,
):
    dfs = []
    errors = []
    json_files = sorted(json_dir.glob("*.json"))
    for idx, json_path in enumerate(json_files, start=1):
        try:
            df = process_json_file(json_path, event_types, qualifier_types_df)
            if team_id is not None:
                if "contestant_id" not in df.columns:
                    df = pd.DataFrame()
                else:
                    df = df[df["contestant_id"] == team_id].copy()
            if len(df):
                dfs.append(df)
        except Exception as exc:
            errors.append({"archivo": json_path.name, "error": str(exc)})
        if progress_label and (idx == 1 or idx % 25 == 0 or idx == len(json_files)):
            print(f"  {progress_label}: {idx}/{len(json_files)} JSONs", flush=True)
    if not dfs:
        return pd.DataFrame(), errors
    return pd.concat(dfs, ignore_index=True), errors
