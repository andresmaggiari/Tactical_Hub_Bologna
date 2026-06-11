# Datos

Esta carpeta define la estructura esperada por Tactical Hub, pero no incluye los datos completos en GitHub.

## Por que no se incluyen los datos

Los archivos raw y processed completos se excluyen por:

- tamaño elevado;
- posible licencia/restriccion del proveedor de eventing;
- necesidad de evitar publicar JSON Opta/Stats Perform o datasets derivados completos.

## Estructura esperada

```text
data/
  raw/          # JSON/eventing original local, excluido de Git
  processed/    # CSV/parquet procesados usados por la app, excluidos de Git
                # excepcion: artefactos livianos del modelo xG
```

La app lee principalmente desde:

```text
data/processed/
```

## Configuracion de datos raw

Para regenerar datos procesados desde una ubicacion local, definir:

```bash
export TACTICAL_HUB_RAW_DIR="/ruta/a/datos/raw"
```

Si no se define la variable, el proyecto asume por defecto:

```text
data/raw/
```

## Regeneracion de datos procesados

Pipeline general:

```bash
python3 rebuild_eventing.py
python3 scripts/update_data_pipeline.py --competition serie_a --season 2025_26
```

Para UEFA Europa League:

```bash
python3 scripts/update_data_pipeline.py --competition uel --season 2025_26
```

Despues de regenerar datos, reiniciar Dash para que la app lea la nueva capa `data/processed`.

## Archivos excluidos

Por defecto `.gitignore` excluye:

- `data/raw/`
- `data/processed/*.csv`
- `data/processed/*.parquet`
- backups y caches de processed

Se mantienen incluidos como artefactos reproducibles del proyecto:

- `data/processed/modelo_xg.pkl`
- `data/processed/modelo_xg_meta.pkl`
- `data/processed/scaler_xg.pkl`

Si se desea publicar una muestra pequena, se recomienda crear una carpeta separada, por ejemplo:

```text
data/sample/
```

y documentar explicitamente su origen y alcance.
