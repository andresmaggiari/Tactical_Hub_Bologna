#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Reconstruye los CSVs de eventing desde JSON Opta con el parser canónico."""

import sys
import time
import argparse
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from config import (  # noqa: E402
    BOLOGNA_EVENTOS_ANT_CSV,
    BOLOGNA_EVENTOS_CSV,
    BOLOGNA_ID,
    COPPA_ANT_EVENTOS_CSV,
    COPPA_ANT_PARTIDOS_DIR,
    COPPA_EVENTOS_CSV,
    COPPA_PARTIDOS_DIR,
    LIGA_EVENTOS_ANT_CSV,
    LIGA_EVENTOS_CSV,
    PARTIDOS_ANT_DIR,
    PARTIDOS_DIR,
    PROCESSED_DIR,
    REFERENCE_DIR,
    UCL_EVENTOS_CSV,
    UCL_PARTIDOS_DIR,
    UEL_EVENTOS_CSV,
    UEL_EVENTOS_FULL_CSV,
    UEL_EVENTOS_FULL_PARQUET,
    UEL_PARTIDOS_DIR,
)
from src.opta_transform import process_json_dir  # noqa: E402


def _load_reference():
    event_types = pd.read_csv(REFERENCE_DIR / "F1_opta_event_types.csv")
    qualifier_types = pd.read_csv(REFERENCE_DIR / "F3_opta_qualifier_types.csv")
    return event_types, qualifier_types


def _write_dataset(nombre, partidos_dir, output_csv, event_types, qualifier_types, team_id=None):
    print(f"\nProcesando {nombre}", flush=True)
    print(f"  Origen: {partidos_dir}", flush=True)
    t0 = time.time()
    df, errors = process_json_dir(
        partidos_dir,
        event_types,
        qualifier_types,
        team_id=team_id,
        progress_label=nombre,
    )
    if len(df) == 0:
        print(f"  ⚠️ Sin eventos procesados ({len(errors)} errores)", flush=True)
        return df, errors

    output_csv.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_csv, index=False, encoding="utf-8-sig")
    print(f"  ✅ {output_csv.name}: {len(df):,} eventos, {df['match_id'].nunique()} partidos, {len(df.columns)} columnas", flush=True)
    print(f"  Tiempo: {time.time() - t0:.1f}s", flush=True)
    if errors:
        print(f"  ⚠️ Errores: {len(errors)}", flush=True)
        for err in errors[:5]:
            print(f"    - {err['archivo']}: {err['error']}", flush=True)
    return df, errors


def _write_parquet(nombre, df, output_parquet):
    if df is None or df.empty:
        return
    try:
        output_parquet.parent.mkdir(parents=True, exist_ok=True)
        df.to_parquet(output_parquet, index=False)
        print(f"  ✅ {output_parquet.name}: {output_parquet.stat().st_size/1024/1024:.1f} MB", flush=True)
    except Exception as exc:
        print(f"  ⚠️ No se pudo generar Parquet {nombre}: {exc}", flush=True)


def generar_parquet_dashboard():
    from update_data import generar_parquet_eventos

    generar_parquet_eventos()


def _parse_args():
    parser = argparse.ArgumentParser(description="Reconstruye eventing processed desde JSON Opta.")
    parser.add_argument(
        "--only",
        choices=["all", "serie_a", "uel", "coppa", "bologna"],
        default="all",
        help="Limita el procesamiento a un bloque. Por defecto reconstruye todo.",
    )
    return parser.parse_args()


def main():
    args = _parse_args()
    event_types, qualifier_types = _load_reference()
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    datasets = [
        ("serie_a", "Serie A 2025/26 liga", PARTIDOS_DIR, LIGA_EVENTOS_CSV, None, None),
        ("bologna", "Serie A 2025/26 Bologna", PARTIDOS_DIR, BOLOGNA_EVENTOS_CSV, BOLOGNA_ID, None),
        ("serie_a", "Serie A 2024/25 liga", PARTIDOS_ANT_DIR, LIGA_EVENTOS_ANT_CSV, None, None),
        ("bologna", "Serie A 2024/25 Bologna", PARTIDOS_ANT_DIR, BOLOGNA_EVENTOS_ANT_CSV, BOLOGNA_ID, None),
        ("bologna", "UCL 2024/25 Bologna", UCL_PARTIDOS_DIR, UCL_EVENTOS_CSV, BOLOGNA_ID, None),
        ("uel", "UEL 2025/26 completa", UEL_PARTIDOS_DIR, UEL_EVENTOS_FULL_CSV, None, UEL_EVENTOS_FULL_PARQUET),
        ("bologna", "UEL 2025/26 Bologna", UEL_PARTIDOS_DIR, UEL_EVENTOS_CSV, BOLOGNA_ID, None),
        ("coppa", "Coppa Italia 2025/26 Bologna", COPPA_PARTIDOS_DIR, COPPA_EVENTOS_CSV, BOLOGNA_ID, None),
        ("coppa", "Coppa Italia 2024/25 Bologna", COPPA_ANT_PARTIDOS_DIR, COPPA_ANT_EVENTOS_CSV, BOLOGNA_ID, None),
    ]
    if args.only != "all":
        allowed = {args.only}
        if args.only == "bologna":
            allowed = {"bologna"}
        datasets = [d for d in datasets if d[0] in allowed]

    all_errors = {}
    for _, nombre, partidos_dir, output_csv, team_id, output_parquet in datasets:
        df, errors = _write_dataset(nombre, partidos_dir, output_csv, event_types, qualifier_types, team_id=team_id)
        if output_parquet is not None:
            _write_parquet(nombre, df, output_parquet)
        if errors:
            all_errors[nombre] = errors

    if args.only in ("all", "serie_a"):
        generar_parquet_dashboard()

    print("\nResumen ETL eventing", flush=True)
    print(f"  Datasets con errores: {len(all_errors)}", flush=True)
    print(f"  Output: {PROCESSED_DIR}", flush=True)


if __name__ == "__main__":
    main()
