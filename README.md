# Tactical Hub — Bologna FC 1909

Aplicación Dash desarrollada para el Trabajo Final de Máster orientado al análisis táctico-estadístico de Bologna FC 1909, rivales y partidos.

La herramienta integra eventing procesado, KPIs de equipo, perfiles de jugadores, MEI, clusters de estilo y exportes HTML/PDF para construir informes de modelo de juego, prepartido y postpartido.

## Objetivo

Tactical Hub busca transformar datos de competición en una metodología reproducible:

```text
JSON raw / season stats
        ↓
ETL Python
        ↓
data/processed
        ↓
Dash app
        ↓
Equipo · Partido · Liga · Jugadores · Metodología · Exportes
```

La app no reemplaza la interpretación del analista. Organiza evidencia, calcula KPIs y facilita la validación de hipótesis tácticas.

## Módulos principales

- **Equipo**: perfil general, modelo por fases, rival scouting, fortalezas/alertas e informes HTML/PDF.
- **Partido**: análisis postpartido por fases, PDF compacto e informe HTML completo.
- **Liga**: contexto competitivo, rankings, scatter y clusters de estilo.
- **Jugadores**: perfiles por familia/rol, encaje en rol, comparador y rankings.
- **MEI**: Model Execution Index, índice propio de ejecución del modelo de Bologna.
- **Metodología**: definiciones, fuentes, proxies y limitaciones.

## Estructura del repositorio

```text
dashboard/
  app.py                 # Aplicación Dash
  assets/                # CSS y logos necesarios para la UI

src/
  analisis_rival.py      # Helpers de KPIs, visuales y partido/rival
  analisis_propio.py     # Helpers de MEI y análisis propio
  opta_transform.py      # Transformación de JSON Opta/Stats Perform

scripts/
  update_data_pipeline.py
  rebuild_abp.py
  rebuild_mei.py
  rebuild_style_clusters.py
  rebuild_xt.py

data/
  reference/             # Diccionarios Opta livianos incluidos
  raw/                   # No incluido: JSON raw por licencia/tamaño
  processed/             # No incluido: CSV/Parquet procesados por tamaño/licencia
                         # Incluye solo artefactos livianos del modelo xG

docs/
  ARQUITECTURA_Y_ARCHIVOS.md
  METRICAS_Y_DEFINICIONES.md
  MANUAL_USO_APP.md
  GUION_PRESENTACION_TFM.md

notebooks/
  01_etl_parser.ipynb
  02_exploracion_datos.ipynb
  03_kpis_ofensivos.ipynb
  04_kpis_defensivos.ipynb
  05_kpis_transiciones.ipynb
  06_modelo_xt.ipynb
  07_modelo_xg.ipynb
  08_integracion_kpis.ipynb
  09_mei_calculo.ipynb
  10_targets_mei_contextual.ipynb
  11_mei_contextual.ipynb
  12_analisis_rival.ipynb
  13_analisis_propio.ipynb
  14_clustering.ipynb
  15_documento_modelo_juego.ipynb
  16_metricas_nuevas.ipynb
```

## Datos

Los datos completos **no se incluyen** en GitHub por tamaño y licencia:

- `data/raw/`
- `data/processed/*.csv`
- `data/processed/*.parquet`
- informes generados en `reports/`
- outputs temporales

Sí se incluyen, como artefactos metodológicos livianos:

- notebooks seleccionados, sin outputs ni rutas locales personales;
- `data/processed/modelo_xg.pkl`;
- `data/processed/modelo_xg_meta.pkl`;
- `data/processed/scaler_xg.pkl`.

Para ejecutar la app con datos reales, copiar o regenerar la carpeta:

```text
data/processed/
```

Si se desea recalcular desde JSON raw, también hace falta disponer de:

```text
data/raw/
```

o configurar la variable `TACTICAL_HUB_RAW_DIR` apuntando a una carpeta externa con los JSON.

## Instalación

Requisitos recomendados:

- Python 3.10+
- Entorno virtual

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

En Windows:

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## Ejecutar la app

Desde la raíz del proyecto:

```bash
python3 -c "import dashboard.app as a; a.app.run(debug=False, port=8051)"
```

Abrir en navegador:

```text
http://127.0.0.1:8051/
```

Si los JSON raw están fuera del repositorio:

```bash
TACTICAL_HUB_RAW_DIR="/ruta/a/datos/raw" python3 -c "import dashboard.app as a; a.app.run(debug=False, port=8051)"
```

## Actualizar datos

Ver guía completa:

```text
README_UPDATE_DATA.md
```

Ejemplos:

```bash
python3 scripts/update_data_pipeline.py --competition serie_a
python3 scripts/update_data_pipeline.py --competition uel
```

Después de regenerar datos, reiniciar Dash.

## Exportes disponibles

- PDF compacto de Partido.
- HTML completo de Partido.
- HTML completo de Equipo.
- PDF visual de Equipo.
- Ficha FODA / plan prepartido.

Los exportes se generan localmente en `reports/`, carpeta excluida de Git.

## Limitaciones metodológicas

- El xG es un modelo propio y puede diferir de proveedores externos.
- xA proxy no equivale al xA oficial del proveedor.
- xT proxy / xT beta son aproximaciones internas de amenaza.
- MEI es un índice interpretativo específico de Bologna, no una métrica universal.
- Transiciones y ABP se calculan con reglas/ventanas sobre eventing, sin tracking.
- Rankings y percentiles dependen de la competición y muestra seleccionada.

## Comprobación rápida

```bash
python3 -m py_compile dashboard/app.py
python3 -m py_compile src/analisis_rival.py
python3 -m py_compile rebuild_eventing.py
python3 -m py_compile scripts/update_data_pipeline.py
```

## Licencia y datos

El código y la documentación pueden compartirse según la licencia que defina el autor del TFM.

Los datos raw/procesados de proveedor no se incluyen en este repositorio por restricciones de tamaño y licencia.
