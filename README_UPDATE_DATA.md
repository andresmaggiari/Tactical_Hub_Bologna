# Actualizacion de datos

Este documento describe como actualizar los datos de la app cuando se agregan
partidos, JSONs raw o nuevos archivos de season stats.

La app no se actualiza solo copiando datos nuevos. El dashboard lee
principalmente archivos ya procesados en `data/processed` al arrancar. Si se
agregan datos raw, hay que regenerar processed/precomputados y despues reiniciar
Dash para limpiar caches en memoria.

## Resumen operativo

Flujo recomendado:

1. Copiar los JSONs raw o season stats nuevos a las carpetas esperadas.
2. Ejecutar:

```bash
python scripts/update_data_pipeline.py --competition serie_a --season 2025_26
```

3. Reiniciar Dash:

```bash
python dashboard/app.py
```

Para revisar que pasos correria sin ejecutar nada:

```bash
python scripts/update_data_pipeline.py --competition serie_a --season 2025_26 --dry-run
```

Para regenerar la base eventing completa de UEFA Europa League, necesaria para
analizar partidos de rivales como Roma:

```bash
python scripts/update_data_pipeline.py --competition uel --season 2025_26
```

Ese flujo genera `data/processed/uel_eventos.csv` y
`data/processed/uel_eventos.parquet`. Si esos archivos existen, la app los usa
para UEL; si no existen, mantiene el fallback legacy
`data/processed/bologna_eventos_uel.csv`.

Para limpiar cache de rivales antes de recalcular:

```bash
python scripts/update_data_pipeline.py --competition serie_a --season 2025_26 --clear-cache
```

## Rutas raw actuales

Las rutas base estan definidas en `config.py`. Por defecto se espera
`data/raw/`, pero puede apuntarse a otra carpeta con:

```bash
export TACTICAL_HUB_RAW_DIR="/ruta/a/datos/raw"
```

- Base raw: `$TACTICAL_HUB_RAW_DIR` o `data/raw/`
- Serie A: `Italy_Serie_A/2025-2026`
- Partidos Serie A: `Italy_Serie_A/2025-2026/partidos`
- Equipos Serie A: `Italy_Serie_A/2025-2026/equipos`
- Bologna: `Italy_Serie_A/2025-2026/equipos/Bologna_FC_1909`
- UEL: `UEFA_UEFA_Europa_League/2025-2026/partidos`
- Coppa Italia: `Italy_Coppa_Italia/2025-2026/partidos`
- Coppa Italia 2024/25: `Italy_Coppa_Italia/2024-2025/partidos`
- UCL 2024/25: `UEFA_UEFA_Champions_League/2024-2025/partidos`

Limitacion importante: estas rutas estan orientadas a Serie A 2025/26 + Bologna.
Una nueva temporada o nueva competicion puede requerir actualizar `config.py` y
los nombres de archivos processed.

## Archivos processed que consume la app

Principales archivos de eventos/KPIs:

- `data/processed/liga_eventos.parquet`
- `data/processed/liga_eventos.csv`
- `data/processed/liga_kpis_equipos.csv`
- `data/processed/uel_kpis_equipos.csv`
- `data/processed/uel_eventos.csv`
- `data/processed/uel_eventos.parquet`
- `data/processed/bologna_kpis_maestro.csv`
- `data/processed/bologna_kpis_ofensivos.csv`
- `data/processed/bologna_kpis_defensivos.csv`
- `data/processed/bologna_kpis_transiciones.csv`
- `data/processed/liga_kpis_inicio.csv`
- `data/processed/liga_kpis_transicion.csv`

MEI:

- `data/processed/bologna_mei.csv`
- `data/processed/bologna_mei_contextual.csv`
- `data/processed/mei_contextual_targets_base.json`

xT:

- `data/processed/eventos_con_xt.parquet`
- `data/processed/eventos_con_xt_open_play.parquet`
- `data/processed/team_xt_summary.csv`
- `data/processed/player_xt_summary.csv`
- `data/processed/xt_grid.csv`
- `data/processed/xt_grid_open_play.csv`

ABP:

- `data/processed/team_abp_summary.csv`

Jugadores:

- `data/processed/jugadores_seasonstats_SerieA.csv`
- `data/processed/jugadores_seasonstats_UEL.csv`
- `data/processed/jugadores_seasonstats_CoppaItalia.csv`

Liga / estilos:

- `data/processed/liga_clusters.csv`
- `data/processed/liga_clusters_metadata.csv`
- `data/processed/liga_similitud_estilo.csv`
- `data/processed/bologna_rendimiento_clusters.csv`

Modelos propios:

- `data/processed/modelo_xg.pkl`
- `data/processed/scaler_xg.pkl`
- `data/processed/modelo_xg_meta.pkl`

Cache:

- `data/processed/cache_rivales/*.json`

## Flujo manual equivalente

El wrapper ejecuta estos scripts en orden:

```bash
python rebuild_eventing.py
python update_pipeline.py
python scripts/rebuild_abp.py
python scripts/rebuild_xt.py
python scripts/rebuild_mei.py
python scripts/rebuild_style_clusters.py
```

Para reconstruir solo el eventing UEL completo:

```bash
python rebuild_eventing.py --only uel
```

`bologna_eventos_uel.csv` queda como archivo legacy/fallback focalizado en
Bologna. `uel_eventos.csv/parquet` es la base recomendada para análisis de
rivales UEL porque incluye ambos equipos de todos los JSONs raw disponibles.

Opciones para omitir pasos:

```bash
python scripts/update_data_pipeline.py --competition serie_a --season 2025_26 --skip-xt
python scripts/update_data_pipeline.py --competition serie_a --season 2025_26 --skip-abp --skip-mei
python scripts/update_data_pipeline.py --competition serie_a --season 2025_26 --skip-clusters
```

## Mapa de dependencias

### Partido nuevo de Serie A

1. Copiar JSON raw del partido a `PARTIDOS_DIR`.
2. Ejecutar `rebuild_eventing.py`.
3. Ejecutar `update_pipeline.py`.
4. Ejecutar `scripts/rebuild_abp.py`.
5. Ejecutar `scripts/rebuild_xt.py` si se quiere actualizar xT beta.
6. Ejecutar `scripts/rebuild_mei.py` si el partido involucra a Bologna.
7. Ejecutar `scripts/rebuild_style_clusters.py`.
8. Reiniciar Dash.

Tabs afectadas:

- Equipo: Perfil, Inicio, Creacion, Finalizacion, Defensa, Transiciones, ABP.
- Partido: selector, Reporte, fases, exportes.
- Liga: contexto, clusters y rankings si se recalculan.
- Jugadores: solo si tambien se actualizan season stats.

### Partido nuevo de Bologna en UEL/Coppa

1. Copiar JSON raw a `UEL_PARTIDOS_DIR` o `COPPA_PARTIDOS_DIR`.
2. Ejecutar pipeline completo.
3. Regenerar MEI si se quiere incorporar el partido al indice contextual.
4. Reiniciar Dash.

Limitacion: UEL/Coppa pueden tener muestra rival incompleta. Interpretar
rankings/percentiles con cautela.

### Partido nuevo o rival de Bologna en UEL

1. Copiar JSON raw a `UEL_PARTIDOS_DIR`.
2. Ejecutar:

```bash
python scripts/update_data_pipeline.py --competition uel --season 2025_26
```

3. Reiniciar Dash.

Tabs afectadas:

- Partido: selector UEL para equipos con eventos procesados, incluidos rivales
  como Roma.
- Equipo: fases del equipo/rival cuando haya eventos suficientes.
- Exportes: PDF compacto y HTML completo de Partido para partidos UEL con ambos
  equipos disponibles.

Si solo existe `bologna_eventos_uel.csv`, la app conserva el comportamiento
anterior: se pueden analizar partidos UEL de Bologna, pero no la muestra completa
de rivales.

### Nuevos season stats

1. Copiar/actualizar el archivo raw correspondiente.
2. Ejecutar `update_pipeline.py` si ese script regenera season stats processed.
3. Verificar `jugadores_seasonstats_*.csv`.
4. Reiniciar Dash.

Tabs afectadas:

- Jugadores.
- Algunas lecturas de Equipo/Partido cuando se usa season stats para evitar
  confundir tiros bloqueados con tiros a puerta.

### Nueva competicion

Hoy no es automatico. Requiere:

- definir rutas raw en `config.py`;
- decidir nombre canonico de competicion;
- generar eventos/KPIs processed;
- generar season stats si existen;
- revisar referencias competitivas, rankings, clusters y selectores.

### Nueva temporada

Hoy no esta generalizado multi-temporada. Requiere:

- actualizar `TEMPORADA` y rutas en `config.py`;
- decidir si se preservan outputs 2025/26 o se sobreescriben;
- regenerar processed;
- revisar MEI, Liga y clusters;
- reiniciar Dash.

## Caches

La app usa caches en memoria y archivos cacheados en `data/processed/cache_rivales`.

- Reiniciar Dash despues del pipeline es obligatorio para evitar datos viejos en memoria.
- Usar `--clear-cache` para borrar solo JSONs de `data/processed/cache_rivales`.
- No borrar otros archivos de `data/processed` salvo que se sepa que son outputs regenerables.

## Validacion recomendada

Despues de actualizar, revisar:

- numero de partidos detectados;
- equipos detectados;
- filas de eventos;
- columnas obligatorias;
- duplicados de `match_id`;
- fechas y competicion;
- tiros detectados;
- xG no nulo cuando corresponda;
- season stats disponibles;
- ABP summary generado si no se omitio;
- xT summary generado si no se omitio;
- MEI generado si Bologna participa;
- clusters generados si se recalcularon.

## Limitaciones actuales

- Flujo orientado a Serie A 2025/26 + Bologna.
- MEI esta pensado para Bologna, no como metrica universal de equipos.
- Liga esta planteada como contexto Serie A 2025/26.
- UEL/Coppa pueden tener universo comparativo limitado.
- Algunos datos raw dependen de rutas absolutas en `config.py`.
- El wrapper no reescribe scripts existentes ni cambia calculos.
- No hay procesamiento desde la UI.
