# Arquitectura y archivos del proyecto

Este documento resume la organización técnica de Tactical Hub y el rol de cada carpeta/archivo principal.

La idea general del proyecto es:

```text
JSON raw / season stats
        -> ETL y normalización
        -> data/processed
        -> app Dash
        -> dashboards + exportes HTML/PDF
```

## Raíz del proyecto

### `README.md`

Documento principal del repositorio. Explica el objetivo del proyecto, módulos de la app, instalación, ejecución, estructura, datos excluidos y limitaciones metodológicas.

### `requirements.txt`

Lista de dependencias Python necesarias para ejecutar la app y los scripts principales.

### `config.py`

Configuración general del proyecto. Centraliza rutas base y parámetros compartidos.

### `rebuild_eventing.py`

Script de reconstrucción de la capa eventing procesada. Lee JSON/eventing original, normaliza eventos y genera archivos procesados compatibles con la app.

### `README_UPDATE_DATA.md`

Guía específica para actualizar datos. Explica cómo pasar de raw JSON a archivos procesados y cómo ejecutar el pipeline.

## `dashboard/`

Contiene la aplicación Dash.

### `dashboard/app.py`

Archivo principal de la app. Incluye:

- layout general;
- pestañas principales;
- callbacks;
- carga de datos procesados;
- visualizaciones de Equipo, Partido, Liga y Jugadores;
- exportes HTML/PDF;
- plantilla/ficha prepartido;
- integración de metodología y helpers.

Es el punto de entrada de la aplicación.

### `dashboard/assets/`

Archivos estáticos usados por Dash:

- CSS visual;
- escudos/logos;
- recursos visuales livianos.

Dash carga automáticamente esta carpeta.

## `src/`

Módulos auxiliares con lógica de análisis.

### `src/analisis_rival.py`

Helpers de análisis de equipo, rival y partido. Agrupa funciones para:

- KPIs de partido/equipo;
- métricas por fase;
- visualizaciones tácticas;
- reportes;
- análisis prepartido/rival;
- tablas y estructuras usadas por la app.

### `src/analisis_propio.py`

Helpers ligados al modelo propio de Bologna y al MEI. Incluye lógica para:

- Model Execution Index;
- fases sostén/freno;
- lectura del desempeño propio;
- validaciones internas del modelo.

### `src/opta_transform.py`

Funciones de transformación de datos Opta/Stats Perform. Se usa para convertir JSON/eventing original en tablas normalizadas.

### `src/__init__.py`

Marca la carpeta `src` como módulo Python.

## `scripts/`

Scripts de mantenimiento y regeneración de datos procesados.

### `scripts/update_data_pipeline.py`

Wrapper principal para actualizar datos. Permite ejecutar procesos de actualización por competición y mantener una secuencia reproducible.

### `scripts/rebuild_abp.py`

Recalcula métricas y agregados de acciones a balón parado.

### `scripts/rebuild_mei.py`

Recalcula la capa del MEI y sus componentes.

### `scripts/rebuild_style_clusters.py`

Recalcula clusters/estilos de equipo a partir de métricas agregadas.

### `scripts/rebuild_xt.py`

Recalcula la capa de xT proxy/beta usada por el análisis.

## `data/`

Estructura esperada de datos.

### `data/raw/`

Carpeta esperada para JSON/eventing original. No se incluye en GitHub por tamaño y restricciones de licencia.

### `data/processed/`

Carpeta esperada para CSV/parquet procesados usados por la app. No se incluyen los datasets completos.

Excepción incluida:

- `modelo_xg.pkl`
- `modelo_xg_meta.pkl`
- `scaler_xg.pkl`

Estos artefactos livianos permiten conservar el modelo xG entrenado sin publicar la base completa.

### `data/reference/`

Diccionarios livianos de referencia para tipos de evento y qualifiers.

### `data/README.md`

Explica qué datos no se suben, por qué, y cómo debe reconstruirse la estructura local.

## `docs/`

Documentación del proyecto.

### `docs/MANUAL_USO_APP.md`

Manual de uso funcional de la app. Explica cómo navegar módulos, filtros, exportes y flujo de análisis.

### `docs/METRICAS_Y_DEFINICIONES.md`

Documento metodológico de métricas. Incluye definiciones de KPIs, proxies, xG, xT, transiciones, ABP, rankings y limitaciones.

### `docs/GUION_PRESENTACION_TFM.md`

Guion narrativo para presentar el proyecto y acompañar el uso de la app.

### `docs/APP_CIERRE_MODULOS.md`

Resumen de cierre de módulos y estado funcional de la app.

### `docs/ARQUITECTURA_Y_ARCHIVOS.md`

Este documento. Resume la arquitectura del repositorio y el rol de cada archivo/carpeta principal.

## `notebooks/`

Notebooks metodológicos seleccionados, sin outputs ni rutas locales personales. Sirven como trazabilidad del proceso de construcción.

### `01_etl_parser.ipynb`

Exploración y construcción inicial del parser/ETL de datos.

### `02_exploracion_datos.ipynb`

Exploración inicial de la estructura y disponibilidad de datos.

### `03_kpis_ofensivos.ipynb`

Construcción y validación de KPIs ofensivos.

### `04_kpis_defensivos.ipynb`

Construcción y validación de KPIs defensivos.

### `05_kpis_transiciones.ipynb`

Construcción y validación de KPIs de transiciones.

### `06_modelo_xt.ipynb`

Desarrollo del proxy/modelo xT.

### `07_modelo_xg.ipynb`

Desarrollo y validación del modelo xG propio.

### `08_integracion_kpis.ipynb`

Integración de KPIs en tablas finales usadas por la app.

### `09_mei_calculo.ipynb`

Construcción del MEI.

### `10_targets_mei_contextual.ipynb`

Definición/validación de targets contextuales para MEI.

### `11_mei_contextual.ipynb`

Análisis contextual del MEI.

### `12_analisis_rival.ipynb`

Exploración de análisis de rival/prepartido.

### `13_analisis_propio.ipynb`

Exploración de análisis propio de Bologna.

### `14_clustering.ipynb`

Construcción y revisión de clusters de estilo.

### `15_documento_modelo_juego.ipynb`

Primeras salidas/documentos del modelo de juego.

### `16_metricas_nuevas.ipynb`

Iteraciones de métricas nuevas y mejoras posteriores.

## Archivos deliberadamente excluidos

No se suben al repositorio:

- JSON raw;
- CSV/parquet procesados completos;
- reportes HTML/PDF generados;
- outputs temporales;
- notebooks backup;
- checkpoints;
- cachés de Python;
- archivos locales del sistema.

Esto permite que el repositorio sea liviano, compartible y seguro, sin publicar datos licenciados.

