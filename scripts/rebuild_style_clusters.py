from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import davies_bouldin_score, silhouette_score
from sklearn.metrics import pairwise_distances
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from config import PROCESSED_DIR


BASE_STYLE_FEATURES = [
    "posesion_pct",
    "pases_por_min",
    "pct_precision_pase",
    "longitud_media_pase",
    "pct_pases_largos",
    "entradas_ultimo_tercio_p90",
    "centros_p90",
    "zona14_p90",
    "ratio_banda_centro",
    "ppda",
    "altura_rec",
    "recs_altas_p90",
    "pct_acelera",
    "pct_construye",
]

EXTENDED_STYLE_FEATURES = [
    "pct_gegenpressing",
    "trans_dest_izq",
    "trans_dest_centro",
    "trans_dest_der",
    "corners_p90",
    "pct_zona1",
    "pct_zona2",
    "pct_zona3",
    "pct_zona4",
]

PERFORMANCE_CONTEXT = [
    "xg_p90",
    "xg_concedido_p90",
    "xg_por_tiro",
    "xg_conc_por_tiro",
    "tiros_p90",
    "goles_partido",
    "goles_conc_partido",
    "xg_trans_p90",
    "xg_conc_post_perd_p90",
    "pct_corners_tiro",
]

TACTICAL_AUX_CONTEXT = [
    "pct_gegenpressing",
    "trans_dest_izq",
    "trans_dest_centro",
    "trans_dest_der",
    "pct_zona1",
    "pct_zona2",
    "pct_zona3",
    "pct_zona4",
    "pct_perd_peligrosas",
    "transiciones_p90",
    "velocidad_progresion",
]

K_FINAL = None
RANDOM_STATE = 42
N_INIT = 50


def _available_features(df: pd.DataFrame) -> tuple[list[str], list[str]]:
    candidates = BASE_STYLE_FEATURES + EXTENDED_STYLE_FEATURES
    available = [c for c in candidates if c in df.columns]
    missing = [c for c in candidates if c not in df.columns]
    if len(available) > 16:
        base_available = [c for c in BASE_STYLE_FEATURES if c in df.columns]
        return base_available, missing + [c for c in EXTENDED_STYLE_FEATURES if c in df.columns]
    return available, missing


def _prepare_matrix(df: pd.DataFrame, features: list[str]) -> tuple[np.ndarray, pd.DataFrame, StandardScaler]:
    x_raw = df[features].apply(pd.to_numeric, errors="coerce")
    x_filled = x_raw.copy()
    for col in features:
        x_filled[col] = x_filled[col].fillna(x_filled[col].median())
    scaler = StandardScaler()
    x_scaled = scaler.fit_transform(x_filled)
    return x_scaled, x_filled, scaler


def _evaluate_k(x_scaled: np.ndarray, ks: range = range(3, 6)) -> pd.DataFrame:
    rows = []
    for k in ks:
        labels = KMeans(n_clusters=k, random_state=RANDOM_STATE, n_init=N_INIT).fit_predict(x_scaled)
        sizes = pd.Series(labels).value_counts().sort_index()
        rows.append(
            {
                "k": k,
                "silhouette": silhouette_score(x_scaled, labels),
                "davies_bouldin": davies_bouldin_score(x_scaled, labels),
                "min_cluster_size": int(sizes.min()),
                "max_cluster_size": int(sizes.max()),
                "cluster_sizes": json.dumps({int(i): int(v) for i, v in sizes.items()}),
            }
        )
    return pd.DataFrame(rows)


def _choose_k(k_eval: pd.DataFrame) -> int:
    if K_FINAL is not None:
        return K_FINAL
    balanced = k_eval[k_eval["min_cluster_size"] >= 3].copy()
    if balanced.empty:
        balanced = k_eval.copy()
    balanced["score"] = (
        balanced["silhouette"].rank(ascending=False)
        + balanced["davies_bouldin"].rank(ascending=True)
        + balanced["min_cluster_size"].rank(ascending=False) * 0.5
    )
    return int(balanced.sort_values(["score", "k"]).iloc[0]["k"])


def _drivers_from_z(row: pd.Series, max_items: int = 3) -> str:
    labels = {
        "posesion_pct": ("posesión alta", "posesión baja"),
        "pases_por_min": ("ritmo alto de pase", "ritmo bajo de pase"),
        "pct_precision_pase": ("alta precisión", "baja precisión"),
        "longitud_media_pase": ("pase medio largo", "pase medio corto"),
        "pct_pases_largos": ("juego directo", "poco pase largo"),
        "entradas_ultimo_tercio_p90": ("mucha llegada al último tercio", "poca llegada al último tercio"),
        "centros_p90": ("muchos centros", "pocos centros"),
        "zona14_p90": ("alta presencia en zona 14", "baja presencia en zona 14"),
        "ratio_banda_centro": ("orientación exterior", "orientación interior"),
        "ppda": ("PPDA alto", "presión intensa"),
        "altura_rec": ("recuperación alta", "recuperación baja"),
        "recs_altas_p90": ("muchas recuperaciones altas", "pocas recuperaciones altas"),
        "pct_acelera": ("acelera tras recuperar", "acelera poco"),
        "pct_construye": ("construye tras recuperar", "construye poco tras recuperar"),
    }
    vals = row.dropna().sort_values(key=lambda s: s.abs(), ascending=False)
    drivers = []
    for metric, z in vals.items():
        if abs(z) < 0.45:
            continue
        high_low = labels.get(metric, (metric + " alto", metric + " bajo"))
        drivers.append(high_low[0] if z > 0 else high_low[1])
        if len(drivers) >= max_items:
            break
    return ", ".join(drivers) if drivers else "perfil cercano a la media"


def _cluster_name(z: pd.Series) -> tuple[str, str]:
    possession = z.get("posesion_pct", 0)
    pass_rhythm = z.get("pases_por_min", 0)
    long_passes = z.get("pct_pases_largos", 0)
    pass_length = z.get("longitud_media_pase", 0)
    ppda = z.get("ppda", 0)
    high_recs = z.get("recs_altas_p90", 0)
    rec_height = z.get("altura_rec", 0)
    crosses = z.get("centros_p90", 0)
    wide = z.get("ratio_banda_centro", 0)
    accelerates = z.get("pct_acelera", 0)
    builds = z.get("pct_construye", 0)

    if possession >= 0.45 and long_passes <= -0.35 and pass_rhythm >= 0.25:
        return "Posesivo elaborado", "Alta posesión, ritmo de pase elevado y bajo uso de pase largo."
    if ppda <= -0.45 and high_recs >= 0.35 and rec_height >= 0.25:
        return "Presión alta", "PPDA bajo, recuperaciones altas y bloque adelantado."
    if possession <= -0.35 and long_passes >= 0.4 and pass_length >= 0.25:
        return "Directo / vertical", "Menor posesión, más pase largo y mayor longitud media de pase."
    if crosses >= 0.45 and wide >= 0.3:
        return "Exterior y centros", "Ataque orientado a bandas, centros y rutas exteriores."
    if accelerates >= 0.45 and builds <= -0.25:
        return "Transicional / acelerado", "Alta proporción de aceleraciones tras recuperación."
    if rec_height <= -0.35 and ppda >= 0.35:
        return "Bloque medio-bajo / reactivo", "PPDA alto y recuperaciones más bajas."
    return "Mixto equilibrado", "Métricas de estilo próximas a la media de liga."


def _name_clusters(df_out: pd.DataFrame, features: list[str]) -> pd.DataFrame:
    z_cols = [f"z_{f}" for f in features]
    cluster_z = df_out.groupby("cluster_estilo_id")[z_cols].mean()
    base_names = {}
    descriptions = {}
    drivers = {}
    used = {}
    for cluster_id, row in cluster_z.iterrows():
        z = row.rename({f"z_{f}": f for f in features})
        name, desc = _cluster_name(z)
        count = used.get(name, 0)
        used[name] = count + 1
        if count:
            top_driver = _drivers_from_z(z, 1).split(",")[0]
            name = f"{name} ({top_driver})"
        base_names[cluster_id] = name
        descriptions[cluster_id] = desc
        drivers[cluster_id] = _drivers_from_z(z)
    df_out["cluster_estilo_nombre"] = df_out["cluster_estilo_id"].map(base_names)
    df_out["cluster_estilo_descripcion"] = df_out["cluster_estilo_id"].map(descriptions)
    df_out["cluster_drivers"] = df_out["cluster_estilo_id"].map(drivers)
    return df_out


def _similarity_table(df_out: pd.DataFrame, x_scaled: np.ndarray) -> pd.DataFrame:
    distances = pairwise_distances(x_scaled, metric="euclidean")
    rows = []
    xg_diff = pd.to_numeric(df_out.get("xg_p90", 0), errors="coerce").fillna(0) - pd.to_numeric(
        df_out.get("xg_concedido_p90", 0), errors="coerce"
    ).fillna(0)
    for i, team in df_out.reset_index(drop=True).iterrows():
        order = np.argsort(distances[i])
        for j in order:
            if i == j:
                continue
            similar = df_out.iloc[j]
            rows.append(
                {
                    "equipo_id": team["equipo_id"],
                    "equipo": team.get("nombre_corto", team.get("nombre", "")),
                    "equipo_similar_id": similar["equipo_id"],
                    "equipo_similar": similar.get("nombre_corto", similar.get("nombre", "")),
                    "distancia_estilo": round(float(distances[i, j]), 3),
                    "mismo_cluster": bool(team["cluster_estilo_id"] == similar["cluster_estilo_id"]),
                    "cluster_estilo_nombre": similar["cluster_estilo_nombre"],
                    "diferencia_xg_p90": round(float(xg_diff.iloc[j]), 3),
                }
            )
    return pd.DataFrame(rows)


def _centroid_validation(df_out: pd.DataFrame, x_scaled: np.ndarray) -> pd.DataFrame:
    labels = df_out["cluster_estilo_id"].to_numpy()
    centroids = {
        cluster_id: x_scaled[labels == cluster_id].mean(axis=0)
        for cluster_id in sorted(pd.unique(labels))
    }
    distances = np.array([
        np.linalg.norm(x_scaled[i] - centroids[labels[i]])
        for i in range(len(df_out))
    ])
    p50 = np.percentile(distances, 50)
    p85 = np.percentile(distances, 85)

    def status(distance: float) -> str:
        if distance <= p50:
            return "núcleo"
        if distance <= p85:
            return "frontera"
        return "outlier"

    validation = df_out[["equipo_id", "nombre", "nombre_corto", "cluster_estilo_nombre", "cluster_drivers"]].copy()
    validation["distancia_al_centroide"] = np.round(distances, 3)
    validation["estado_cluster"] = [status(d) for d in distances]
    validation["umbral_nucleo_p50"] = round(float(p50), 3)
    validation["umbral_outlier_p85"] = round(float(p85), 3)
    return validation


def _pct_rank(series: pd.Series, higher_is_more: bool = True) -> pd.Series:
    values = pd.to_numeric(series, errors="coerce")
    pct = values.rank(pct=True, method="average") * 100
    return pct if higher_is_more else 100 - pct


def _mean_available(row: pd.Series, cols: list[str]) -> float:
    vals = [row[c] for c in cols if c in row.index and pd.notna(row[c])]
    return float(np.mean(vals)) if vals else 50.0


def _tactical_style_labels(df_out: pd.DataFrame) -> pd.DataFrame:
    df = df_out.copy()
    pct_cols = {}
    for col in [
        "posesion_pct", "pases_por_min", "pct_precision_pase", "longitud_media_pase",
        "pct_pases_largos", "pct_construye", "pct_acelera", "recs_altas_p90",
        "altura_rec", "pct_gegenpressing", "entradas_ultimo_tercio_p90",
        "centros_p90", "ratio_banda_centro", "pct_perd_peligrosas",
    ]:
        if col in df.columns:
            pct_cols[f"p_{col}"] = _pct_rank(df[col], True)
    if "ppda" in df.columns:
        pct_cols["p_presion_intensidad"] = _pct_rank(df["ppda"], False)
        pct_cols["p_ppda_alto"] = _pct_rank(df["ppda"], True)
    if pct_cols:
        df = pd.concat([df, pd.DataFrame(pct_cols, index=df.index)], axis=1)

    rows = []
    for _, row in df.iterrows():
        comb_signals = [
            row.get("p_posesion_pct", np.nan) >= 65,
            row.get("p_pases_por_min", np.nan) >= 65,
            row.get("p_pct_precision_pase", np.nan) >= 65,
            row.get("p_pct_construye", np.nan) >= 65,
        ]
        comb_count = sum(bool(x) for x in comb_signals if pd.notna(x))
        long_high = row.get("p_pct_pases_largos", 0) >= 65
        direct_signal = (
            row.get("p_pct_pases_largos", 0) >= 70
            or row.get("p_longitud_media_pase", 0) >= 70
        ) and not (row.get("p_posesion_pct", 0) >= 65 and row.get("p_pases_por_min", 0) >= 65)
        combinative_signal = comb_count >= 3 and not long_high
        if combinative_signal:
            offensive = "Combinativo"
        elif direct_signal:
            offensive = "Directo"
        else:
            offensive = "Mixto"

        pressure_score = _mean_available(row, ["p_presion_intensidad", "p_recs_altas_p90", "p_altura_rec", "p_pct_gegenpressing"])
        containment_score = _mean_available(row, ["p_ppda_alto"])
        if "p_altura_rec" in row.index and pd.notna(row.get("p_altura_rec")):
            containment_score = np.mean([containment_score, 100 - row.get("p_altura_rec")])
        if "p_recs_altas_p90" in row.index and pd.notna(row.get("p_recs_altas_p90")):
            containment_score = np.mean([containment_score, 100 - row.get("p_recs_altas_p90")])
        defensive = "Presionante" if pressure_score >= containment_score else "Contención"

        combined_scores = {
            "Posesión / Posición": _mean_available(row, ["p_posesion_pct", "p_pases_por_min", "p_pct_construye", "p_entradas_ultimo_tercio_p90"]),
            "Contrapresión": _mean_available(row, ["p_pct_gegenpressing", "p_recs_altas_p90", "p_presion_intensidad"]),
            "Ritmo alto": _mean_available(row, ["p_pct_acelera", "p_pct_pases_largos"]),
            "Ritmo bajo": _mean_available(row, ["p_pct_construye", "p_posesion_pct"]),
            "Conservador": _mean_available(row, ["p_pct_construye"]),
            "Táctico / Mixto": 55.0,
        }
        if "p_pct_acelera" in row.index and pd.notna(row.get("p_pct_acelera")):
            combined_scores["Ritmo bajo"] = np.mean([combined_scores["Ritmo bajo"], 100 - row.get("p_pct_acelera")])
            combined_scores["Conservador"] = np.mean([combined_scores["Conservador"], 100 - row.get("p_pct_acelera")])
        if "p_pct_pases_largos" in row.index and pd.notna(row.get("p_pct_pases_largos")):
            combined_scores["Posesión / Posición"] = np.mean([combined_scores["Posesión / Posición"], 100 - row.get("p_pct_pases_largos")])
            combined_scores["Conservador"] = np.mean([combined_scores["Conservador"], 100 - row.get("p_pct_pases_largos")])
        if "p_pct_perd_peligrosas" in row.index and pd.notna(row.get("p_pct_perd_peligrosas")):
            combined_scores["Conservador"] = np.mean([combined_scores["Conservador"], 100 - row.get("p_pct_perd_peligrosas")])

        ordered = sorted(combined_scores.items(), key=lambda item: item[1], reverse=True)
        combined = ordered[0][0]
        combined_secondary = ordered[1][0] if len(ordered) > 1 else ""
        if ordered[0][1] < 62 or (len(ordered) > 1 and ordered[0][1] - ordered[1][1] < 5):
            combined = "Táctico / Mixto"

        driver_parts = []
        driver_rules = [
            ("posesión alta", row.get("p_posesion_pct", 0) >= 70),
            ("posesión baja", row.get("p_posesion_pct", 100) <= 30),
            ("ritmo alto de pase", row.get("p_pases_por_min", 0) >= 70),
            ("pase largo alto", row.get("p_pct_pases_largos", 0) >= 70),
            ("bajo pase largo", row.get("p_pct_pases_largos", 100) <= 35),
            ("PPDA bajo", row.get("p_presion_intensidad", 0) >= 65),
            ("recuperación alta", row.get("p_altura_rec", 0) >= 65),
            ("alto pct_construye", row.get("p_pct_construye", 0) >= 65),
            ("alto pct_acelera", row.get("p_pct_acelera", 0) >= 65),
            ("muchos centros", row.get("p_centros_p90", 0) >= 70),
        ]
        for label, ok in driver_rules:
            if ok:
                driver_parts.append(label)
        if not driver_parts:
            driver_parts.append("perfil equilibrado en métricas de estilo")

        rows.append({
            "estilo_ofensivo": offensive,
            "estilo_defensivo": defensive,
            "estilo_combinado": combined,
            "estilo_combinado_secundario": combined_secondary,
            "estilo_combinado_score": round(float(ordered[0][1]), 1),
            "estilo_tactico_resumen": f"{offensive} · {defensive} · {combined}",
            "estilo_tactico_drivers": ", ".join(driver_parts[:4]),
        })
    return pd.concat([df_out, pd.DataFrame(rows, index=df_out.index)], axis=1)


def rebuild_style_clusters() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    source_path = PROCESSED_DIR / "liga_kpis_equipos.csv"
    df = pd.read_csv(source_path)
    if len(df) < 8:
        raise ValueError("No hay suficientes equipos para recalcular clustering de estilo.")

    features, missing = _available_features(df)
    if len(features) < 6:
        raise ValueError(f"No hay suficientes features de estilo disponibles: {features}")

    x_scaled, x_filled, scaler = _prepare_matrix(df, features)
    k_eval = _evaluate_k(x_scaled)
    k_final = _choose_k(k_eval)

    labels = KMeans(n_clusters=k_final, random_state=RANDOM_STATE, n_init=N_INIT).fit_predict(x_scaled)
    pca = PCA(n_components=2, random_state=RANDOM_STATE)
    coords = pca.fit_transform(x_scaled)

    keep_cols = [
        c
        for c in ["equipo_id", "nombre", "nombre_corto", "codigo", "n_partidos"]
        + features
        + [c for c in PERFORMANCE_CONTEXT if c in df.columns]
        + [c for c in TACTICAL_AUX_CONTEXT if c in df.columns and c not in features]
        if c in df.columns
    ]
    df_out = df[keep_cols].copy()
    if "xg_p90" in df.columns and "xg_concedido_p90" in df.columns:
        df_out["xg_diff_p90"] = pd.to_numeric(df["xg_p90"], errors="coerce") - pd.to_numeric(
            df["xg_concedido_p90"], errors="coerce"
        )
    df_out["cluster_estilo_id"] = labels
    df_out["estilo_pca1"] = coords[:, 0]
    df_out["estilo_pca2"] = coords[:, 1]
    df_out["pca_var1"] = pca.explained_variance_ratio_[0]
    df_out["pca_var2"] = pca.explained_variance_ratio_[1]
    df_out["features_usadas"] = ", ".join(features)
    df_out["features_faltantes"] = ", ".join(missing)
    for idx, feature in enumerate(features):
        df_out[f"z_{feature}"] = x_scaled[:, idx]

    df_out = _name_clusters(df_out, features)
    validation = _centroid_validation(df_out, x_scaled)
    df_out = df_out.merge(
        validation[["equipo_id", "distancia_al_centroide", "estado_cluster"]],
        on="equipo_id",
        how="left",
    )
    df_out = _tactical_style_labels(df_out)
    df_out["cluster"] = df_out["cluster_estilo_id"]
    df_out["cluster_nombre"] = df_out["cluster_estilo_nombre"]

    metadata = k_eval.copy()
    metadata["k_final"] = metadata["k"] == k_final
    metadata["features_usadas"] = ", ".join(features)
    metadata["features_faltantes"] = ", ".join(missing)
    metadata["pca_var1"] = pca.explained_variance_ratio_[0]
    metadata["pca_var2"] = pca.explained_variance_ratio_[1]
    metadata["n_equipos"] = len(df)

    similarity = _similarity_table(df_out, x_scaled)

    df_out.to_csv(PROCESSED_DIR / "liga_clusters.csv", index=False)
    metadata.to_csv(PROCESSED_DIR / "liga_clusters_metadata.csv", index=False)
    similarity.to_csv(PROCESSED_DIR / "liga_similitud_estilo.csv", index=False)
    validation.to_csv(PROCESSED_DIR / "liga_clusters_validacion.csv", index=False)
    validation_tactical = df_out[[
        "equipo_id", "nombre", "nombre_corto", "cluster_estilo_nombre", "estado_cluster",
        "estilo_ofensivo", "estilo_defensivo", "estilo_combinado",
        "cluster_drivers", "estilo_tactico_drivers",
    ]].copy()
    validation_tactical.to_csv(PROCESSED_DIR / "liga_estilos_tacticos_validacion.csv", index=False)
    return df_out, metadata, similarity


if __name__ == "__main__":
    clusters, meta, simil = rebuild_style_clusters()
    final_row = meta[meta["k_final"]].iloc[0]
    print("✅ Clustering de estilo recalculado")
    print(f"Features usadas ({len(str(final_row['features_usadas']).split(', '))}): {final_row['features_usadas']}")
    if final_row["features_faltantes"]:
        print(f"⚠️  Features omitidas: {final_row['features_faltantes']}")
    print("\nCalidad por k:")
    print(meta[["k", "silhouette", "davies_bouldin", "min_cluster_size", "max_cluster_size", "k_final"]].round(3).to_string(index=False))
    print("\nClusters:")
    print(clusters.groupby(["cluster_estilo_id", "cluster_estilo_nombre"]).size().to_string())
