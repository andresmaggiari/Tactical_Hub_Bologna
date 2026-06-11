# config.py — rutas del proyecto TFM Bologna FC
# Importar en cualquier notebook: from config import *

import os
from pathlib import Path

# Raíz del proyecto
PROYECTO = Path(__file__).resolve().parent

# Datos raw. Por defecto se espera data/raw, pero puede apuntarse a una
# ubicacion local externa con TACTICAL_HUB_RAW_DIR.
DATOS_RAW = Path(os.getenv("TACTICAL_HUB_RAW_DIR", PROYECTO / "data" / "raw"))
SERIE_A = DATOS_RAW / "Italy_Serie_A"

# Temporada principal
TEMPORADA = "2025-2026"
TEMPORADA_DIR = SERIE_A / TEMPORADA
PARTIDOS_DIR = TEMPORADA_DIR / "partidos"
EQUIPOS_DIR = TEMPORADA_DIR / "equipos"
BOLOGNA_DIR = EQUIPOS_DIR / "Bologna_FC_1909"
BOLOGNA_JSONS_DIR = BOLOGNA_DIR / "jsons"

# Archivos clave Bologna
BOLOGNA_MATCHES = BOLOGNA_JSONS_DIR / "matches_equipo.json"
BOLOGNA_SEASONSTATS = BOLOGNA_JSONS_DIR / "seasonstats.json"
BOLOGNA_SQUAD = BOLOGNA_JSONS_DIR / "squad.json"
BOLOGNA_JUGADORES = BOLOGNA_DIR / "Bologna_FC_1909_jugadores.csv"
BOLOGNA_JUGADORES_STATS = BOLOGNA_DIR / "Bologna_FC_1909_jugadores_seasonstats.csv"

# Archivo con stats de todos los jugadores de la liga
LIGA_JUGADORES_STATS = EQUIPOS_DIR / "jugadores_seasonstats.csv"
MATCHES_IDS = TEMPORADA_DIR / "matches_ids.csv"

# Datos procesados
PROCESSED_DIR = PROYECTO / "data" / "processed"
BOLOGNA_EVENTOS_CSV = PROCESSED_DIR / "bologna_eventos.csv"
LIGA_EVENTOS_CSV = PROCESSED_DIR / "liga_eventos.csv"
BOLOGNA_SEASONSTATS_CSV = PROCESSED_DIR / "bologna_seasonstats.csv"

# Referencia Opta
REFERENCE_DIR = PROYECTO / "data" / "reference"

# Outputs
FIGURES_DIR = PROYECTO / "outputs" / "figures"
REPORTS_DIR = PROYECTO / "outputs" / "reports"

# ID Bologna en los datos Opta
BOLOGNA_ID = "ej5er0oyngdw138yuumwqbyqt"
BOLOGNA_NOMBRE = "Bologna_FC_1909"

# Temporada anterior
TEMPORADA_ANT = "2024-2025"
TEMPORADA_ANT_DIR = SERIE_A / TEMPORADA_ANT
PARTIDOS_ANT_DIR = TEMPORADA_ANT_DIR / "partidos"

# Europa League
UEL_DIR = DATOS_RAW / "UEFA_UEFA_Europa_League" / "2025-2026"
UEL_PARTIDOS_DIR = UEL_DIR / "partidos"

# Coppa Italia
COPPA_DIR = DATOS_RAW / "Italy_Coppa_Italia" / "2025-2026"
COPPA_PARTIDOS_DIR = COPPA_DIR / "partidos"

# Outputs adicionales
LIGA_EVENTOS_ANT_CSV = PROCESSED_DIR / "liga_eventos_serieA_2425.csv"
BOLOGNA_EVENTOS_ANT_CSV = PROCESSED_DIR / "bologna_eventos_2425.csv"
UEL_EVENTOS_CSV = PROCESSED_DIR / "bologna_eventos_uel.csv"
UEL_EVENTOS_FULL_CSV = PROCESSED_DIR / "uel_eventos.csv"
UEL_EVENTOS_FULL_PARQUET = PROCESSED_DIR / "uel_eventos.parquet"
COPPA_EVENTOS_CSV = PROCESSED_DIR / "bologna_eventos_coppa.csv"

# Champions League
UCL_DIR = DATOS_RAW / "UEFA_UEFA_Champions_League" / "2024-2025"
UCL_PARTIDOS_DIR = UCL_DIR / "partidos"

# Coppa Italia 2024/25
COPPA_ANT_DIR = DATOS_RAW / "Italy_Coppa_Italia" / "2024-2025"
COPPA_ANT_PARTIDOS_DIR = COPPA_ANT_DIR / "partidos"

# Outputs
UCL_EVENTOS_CSV = PROCESSED_DIR / "bologna_eventos_ucl.csv"
COPPA_ANT_EVENTOS_CSV = PROCESSED_DIR / "bologna_eventos_coppa_2425.csv"
# ============================================================
# DICCIONARIO DE FORMACIONES OPTA
# Verificado manualmente contra Transfermarkt — Serie A 2025/26
# qualifier 130 (Team Formation) → nombre de formación
# ============================================================
FORMACIONES_OPTA = {
    2:  "4-4-2",
    3:  "4-1-2-1-2",
    4:  "4-3-3",
    5:  "4-5-1",
    6:  "4-4-1-1",
    7:  "4-1-4-1",
    8:  "4-2-3-1",
    9:  "4-3-2-1",
    10: "5-3-2",
    11: "5-4-1",
    12: "3-5-2",
    13: "3-4-3",
    14: "3-1-3-1-2",
    15: "4-2-2-2",
    16: "3-5-1-1",
    17: "3-4-2-1",
    18: "3-4-1-2",
    19: "3-1-4-2",
    20: "Otra",
    21: "4-1-3-2",
    22: "Otra",
    23: "4-3-1-2",
    24: "4-2-3-1",
    25: "4-2-3-1",
}
