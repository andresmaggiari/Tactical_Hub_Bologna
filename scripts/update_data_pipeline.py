#!/usr/bin/env python3
"""Wrapper conservador para regenerar processed/precomputados.

Este script no cambia calculos ni rutas: solo orquesta scripts existentes en
orden, valida archivos esperados y recuerda reiniciar Dash.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PROCESSED_DIR = ROOT / "data" / "processed"
SUPPORTED_COMPETITIONS = {"serie_a", "uel", "coppa"}
SUPPORTED_SEASONS = {"2025_26"}


@dataclass
class Step:
    name: str
    command: list[str]
    optional_key: str | None = None


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Regenera archivos processed del dashboard desde scripts existentes."
    )
    parser.add_argument(
        "--competition",
        required=True,
        choices=sorted(SUPPORTED_COMPETITIONS),
        help="Competicion objetivo inicial. Hoy solo orienta logs/validacion.",
    )
    parser.add_argument(
        "--season",
        required=True,
        help="Temporada objetivo. Valor soportado actualmente: 2025_26.",
    )
    parser.add_argument("--skip-xt", action="store_true", help="Omitir rebuild de xT beta.")
    parser.add_argument("--skip-abp", action="store_true", help="Omitir rebuild de ABP.")
    parser.add_argument("--skip-mei", action="store_true", help="Omitir rebuild de MEI Bologna.")
    parser.add_argument("--skip-clusters", action="store_true", help="Omitir rebuild de clusters.")
    parser.add_argument("--dry-run", action="store_true", help="Mostrar pasos sin ejecutarlos.")
    parser.add_argument(
        "--clear-cache",
        action="store_true",
        help="Borrar solo JSONs de data/processed/cache_rivales antes de ejecutar.",
    )
    return parser.parse_args()


def build_steps(args: argparse.Namespace) -> list[Step]:
    python = sys.executable
    eventing_cmd = [python, "rebuild_eventing.py"]
    if args.competition == "uel":
        eventing_cmd.append("--only")
        eventing_cmd.append("uel")
    elif args.competition == "coppa":
        eventing_cmd.append("--only")
        eventing_cmd.append("coppa")
    return [
        Step("Eventing Opta -> CSV/parquet", eventing_cmd),
        Step("Pipeline KPIs/notebooks base", [python, "update_pipeline.py"]),
        Step("ABP summary", [python, "scripts/rebuild_abp.py"], "abp"),
        Step("xT beta", [python, "scripts/rebuild_xt.py"], "xt"),
        Step("MEI Bologna", [python, "scripts/rebuild_mei.py"], "mei"),
        Step("Clusters de estilo", [python, "scripts/rebuild_style_clusters.py"], "clusters"),
    ]


def should_skip(step: Step, args: argparse.Namespace) -> bool:
    return (
        (step.optional_key == "xt" and args.skip_xt)
        or (step.optional_key == "abp" and args.skip_abp)
        or (step.optional_key == "mei" and args.skip_mei)
        or (step.optional_key == "clusters" and args.skip_clusters)
    )


def clear_cache(dry_run: bool) -> tuple[int, Path]:
    cache_dir = PROCESSED_DIR / "cache_rivales"
    if dry_run:
        return 0, cache_dir
    if not cache_dir.exists():
        cache_dir.mkdir(parents=True, exist_ok=True)
        return 0, cache_dir
    count = 0
    for path in cache_dir.glob("*.json"):
        path.unlink()
        count += 1
    return count, cache_dir


def run_step(step: Step, dry_run: bool) -> tuple[bool, float]:
    cmd_display = " ".join(step.command)
    print(f"\n[PIPELINE] {step.name}")
    print(f"[PIPELINE] comando: {cmd_display}")
    if dry_run:
        return True, 0.0

    start = time.perf_counter()
    result = subprocess.run(step.command, cwd=ROOT)
    elapsed = time.perf_counter() - start
    if result.returncode != 0:
        print(f"[PIPELINE] ERROR {step.name} ({elapsed:.1f}s, exit={result.returncode})")
        return False, elapsed
    print(f"[PIPELINE] OK {step.name} ({elapsed:.1f}s)")
    return True, elapsed


def expected_files(args: argparse.Namespace) -> list[Path]:
    files = [
        PROCESSED_DIR / "liga_eventos.parquet",
        PROCESSED_DIR / "liga_eventos.csv",
        PROCESSED_DIR / "liga_kpis_equipos.csv",
    ]
    if args.competition == "uel":
        files.extend([
            PROCESSED_DIR / "uel_eventos.csv",
            PROCESSED_DIR / "uel_eventos.parquet",
            PROCESSED_DIR / "uel_kpis_equipos.csv",
        ])
    if not args.skip_abp:
        files.append(PROCESSED_DIR / "team_abp_summary.csv")
    if not args.skip_xt:
        files.append(PROCESSED_DIR / "team_xt_summary.csv")
    if not args.skip_mei:
        files.append(PROCESSED_DIR / "bologna_mei.csv")
    if not args.skip_clusters:
        files.append(PROCESSED_DIR / "liga_clusters.csv")
    return files


def validate_outputs(args: argparse.Namespace) -> list[Path]:
    print("\n[PIPELINE] Validacion de archivos esperados")
    missing = []
    for path in expected_files(args):
        if path.exists():
            size_mb = path.stat().st_size / 1024 / 1024
            print(f"  OK      {path.relative_to(ROOT)} ({size_mb:.1f} MB)")
        else:
            print(f"  WARNING falta {path.relative_to(ROOT)}")
            missing.append(path)
    return missing


def print_expected_files(args: argparse.Namespace) -> None:
    print("\n[PIPELINE] Archivos processed esperados")
    for path in expected_files(args):
        print(f"  - {path.relative_to(ROOT)}")


def main() -> int:
    args = parse_args()
    start_total = time.perf_counter()

    print("[PIPELINE] Update data pipeline")
    print(f"[PIPELINE] root={ROOT}")
    print(f"[PIPELINE] competition={args.competition} season={args.season}")
    if args.season not in SUPPORTED_SEASONS:
        print(
            "[PIPELINE] WARNING: esta version esta orientada a 2025_26; "
            "para otra temporada puede hacer falta actualizar config/rutas."
        )
    if args.competition != "serie_a":
        print(
            "[PIPELINE] Nota: el paso de eventing se limita a la competicion indicada "
            "cuando hay soporte; los precomputados posteriores siguen usando el universo configurado."
        )

    if args.clear_cache:
        if args.dry_run:
            print(f"[PIPELINE] dry-run: limpiaria JSONs en {PROCESSED_DIR / 'cache_rivales'}")
        else:
            count, cache_dir = clear_cache(False)
            print(f"[PIPELINE] cache_rivales limpiado: {count} JSONs ({cache_dir})")

    ok_steps: list[tuple[str, float]] = []
    skipped: list[str] = []
    errors: list[str] = []

    for step in build_steps(args):
        if should_skip(step, args):
            print(f"\n[PIPELINE] OMITIDO {step.name}")
            skipped.append(step.name)
            continue
        ok, elapsed = run_step(step, args.dry_run)
        if ok:
            ok_steps.append((step.name, elapsed))
            continue
        errors.append(step.name)
        break

    if args.dry_run:
        print_expected_files(args)
        missing = []
    else:
        missing = validate_outputs(args)
    elapsed_total = time.perf_counter() - start_total

    print("\n[PIPELINE] Resumen")
    print(f"  OK: {len(ok_steps)}")
    for name, elapsed in ok_steps:
        suffix = "dry-run" if args.dry_run else f"{elapsed:.1f}s"
        print(f"    - {name}: {suffix}")
    print(f"  Omitidos: {len(skipped)}")
    for name in skipped:
        print(f"    - {name}")
    print(f"  Errores: {len(errors)}")
    for name in errors:
        print(f"    - {name}")
    if missing:
        print(f"  Warnings archivos faltantes: {len(missing)}")
    print(f"  Tiempo total: {elapsed_total:.1f}s")
    print("\n[PIPELINE] Reiniciar Dash para limpiar caches en memoria.")

    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
