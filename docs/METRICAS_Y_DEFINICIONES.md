# Metricas y definiciones de la app

Documento de cierre metodologico para TFM. Resume las metricas usadas en la app,
su fuente, formula general, normalizacion, tab donde aparecen y limitaciones.

La app combina:

- eventing Opta procesado en `data/processed/liga_eventos.*`;
- season stats procesados en `data/processed/jugadores_seasonstats_*.csv`;
- KPIs precomputados en `data/processed/*kpis*.csv`;
- outputs propios/precomputados de xG, xT, MEI, ABP y clusters.

## Principios generales

- Las metricas por 90 se calculan como `valor / minutos * 90` cuando hay minutos,
  o como `valor / partidos * 90` si la metrica esta a escala de partido y no hay
  minutos disponibles.
- Los porcentajes se calculan como `numerador / denominador * 100` y se omiten o
  muestran con cautela si el denominador es bajo.
- Los percentiles dependen de la competicion/muestra seleccionada.
- Las metricas invertidas usan la logica "menos es mejor" cuando aplica
  (por ejemplo xGC, PPDA si se interpreta como intensidad, perdidas castigadas).
- Eventing y season stats no siempre tienen la misma definicion; cuando hay
  season stats estables se usan para evitar confusiones, por ejemplo en tiros a
  puerta.
- xG, xT, MEI, transiciones, ABP y score de jugadores son modelos/proxies propios,
  no verdades absolutas.

## Equipo

### Perfil

| Nombre visible | Interno/columna | Formula/resumen | Fuente | Normalizacion | Estado |
|---|---|---|---|---|---|
| Cluster / estilo | `cluster`, `style_label` | Agrupacion de equipos por KPIs de estilo. | `liga_clusters.csv` | Competicion | OK interpretativo |
| Formacion principal | `formation` | Formacion mas frecuente detectada por match/eventing. | eventing processed | Moda por partidos | OK con limite de eventing |
| Forma reciente | resultados recientes | Secuencia W/D/L desde partidos detectados. | eventing / kpis partido | Ultimos partidos | OK |
| KPIs globales | varias columnas en `liga_kpis_equipos.csv` | Rendimiento agregado del equipo. | processed | Por 90, porcentaje o acumulado segun metrica | OK |
| Radar comparativo | metric set perfil | Percentiles vs competicion. | processed | Percentiles | OK |
| Percentiles por bloque | metricas agrupadas | Percentiles de Inicio, Creacion, Finalizacion, Defensa, Transiciones, ABP. | processed | Percentiles | OK |

Limitaciones: cluster describe estilo, no calidad absoluta. En UEL/Coppa la muestra
puede ser limitada.

### Inicio / Build-up

| Nombre visible | Interno/columna | Formula/resumen | Fuente | Normalizacion | Estado |
|---|---|---|---|---|---|
| Posesion | `possession`, `posesion` | Porcentaje de posesion del equipo. | season stats / processed | % | OK |
| Precision pase | `pass_accuracy`, `precision_pase` | Pases completados / pases intentados. | season stats / processed | % | OK |
| Salida corta | derivados goal kicks/pases GK | Proporcion de salidas cortas desde portero/saque de meta. | eventing | % o por partido | Proxy |
| Portero integrado | pases GK, participacion portero | Volumen/distribucion del portero en inicio. | eventing / season stats | Por 90 o por partido | Proxy |
| Goal kicks | `Goal Kick`, `goal_kicks` | Saques de meta detectados y destino. | eventing | Conteo / % | OK-eventing |
| Progresion desde campo propio | pases/progresiones desde campo propio | Acciones que avanzan hacia campo rival. | eventing | Por 90 / por partido | Proxy estable |
| Perdidas en salida | perdidas campo propio / secuencia inicio | Perdidas propias en zonas iniciales. | eventing | Por 90 / por partido | Proxy |

### Creacion

| Nombre visible | Interno/columna | Formula/resumen | Fuente | Normalizacion | Estado |
|---|---|---|---|---|---|
| Entradas ultimo tercio | entradas ultimo tercio | Acciones/pases que terminan en ultimo tercio. | eventing | Por 90 / por partido | OK-proxy |
| Entradas area | entradas area | Acciones/pases que terminan en area rival. | eventing | Por 90 / por partido | OK-proxy |
| Pases al area | pases al area | Pases completados al area rival. | eventing | Por 90 / por partido | OK |
| Pases clave | key pass / Intentional Assist | Pases que derivan en tiro. | eventing / season stats | Por 90 | OK si qualifier disponible |
| xA proxy | `xa_proxy` | Aproximacion interna a la calidad/volumen de pase final; no equivale al xA oficial de proveedor. | season stats / eventing | Por 90 / percentil | Proxy |
| xT proxy | `xt_proxy` | Proxy de amenaza por progresion, escala propia. | processed/eventing | Por 90 o indice | Proxy |
| xT beta | `xt_delta_pos_open`, `team_xt_summary.csv` | Modelo location-based beta entrenado offline con pases completados y tiros de juego abierto. | `eventos_con_xt_open_play.parquet` | Delta xT / por 90 | Beta |
| Zona 14 | pases desde Zona 14 | Pases/acciones desde carril central frontal al area. | eventing | Conteo / por partido | OK-proxy |
| Centros | Cross / centros | Centros detectados, completados y destino. | eventing / season stats | Por 90 / % | OK con limite de qualifiers |

xT proxy no es xT beta ni tiene escala comparable a modelos estandar. xA proxy es
una aproximacion interna y no equivale al xA oficial de proveedor.

### Finalizacion

| Nombre visible | Interno/columna | Formula/resumen | Fuente | Normalizacion | Estado |
|---|---|---|---|---|---|
| xG agregado /90 | `xg_p90`, xG propio | xG agregado del archivo processed por 90. En visuales de cadena se separa xG eventing y xG penal estimado. | modelo xG propio / processed | Por 90 | OK modelo propio |
| Tiros/90 | `shots_p90`, tiros | Tiros / minutos o partidos * 90. | eventing / season stats | Por 90 | OK |
| Tiros a puerta | shots on target | Tiros a puerta desde season stats cuando esta disponible; en partido depende de eventos disponibles. | season stats / eventing | Conteo / por 90 | OK con nota |
| % tiros a puerta | tiros a puerta / tiros | Proporcion de tiros que van a puerta. | season stats preferente | % | OK, cuidado volumen bajo |
| xG/tiro | xG / tiros | Calidad media de tiro. | modelo xG propio + tiros | Ratio | OK modelo propio |
| G-xG | goles - xG | Eficiencia de finalizacion. | eventing/season stats + xG propio | Diferencia | OK, sensible a muestra |
| Tiros dentro area | tiros con coordenadas en area | Tiros cuya localizacion cae dentro del area. | eventing | Conteo / % / por 90 | OK si coordenadas |
| Produccion por zona | tiros/xG por zona | Agrupacion espacial de tiros y xG. | eventing + xG propio | Conteo/xG | OK |
| xG por tipo de jugada | open play, corner, free kick, etc. | Suma xG agrupada por origen detectado. | eventing qualifiers + xG propio | Total / por 90 | Proxy segun qualifiers |

El xG es modelo propio de la app y puede diferir de proveedores externos.

### Defensa

| Nombre visible | Interno/columna | Formula/resumen | Fuente | Normalizacion | Estado |
|---|---|---|---|---|---|
| xGC/90 | xG concedido por 90 | Suma xG rival / minutos o partidos * 90. | eventing rival + xG propio | Por 90 | OK modelo propio |
| Tiros concedidos/90 | tiros rivales / 90 | Tiros del rival concedidos. | eventing | Por 90 | OK |
| xGC/tiro | xG concedido / tiros concedidos | Calidad media de tiro concedido. | eventing + xG propio | Ratio | OK |
| Entradas area concedidas | entradas rivales al area | Acciones/pases rivales que terminan en area propia. | eventing | Por 90 / por partido | Proxy |
| Centros concedidos | centros rivales | Centros rivales detectados. | eventing | Por 90 / conteo | OK |
| PPDA | pases rivales permitidos / acciones defensivas altas | Intensidad de presion: menor PPDA implica mas presion. | processed/eventing | Ratio | OK-proxy |
| Altura recuperacion | media y de recuperaciones | Altura media de recuperaciones propias. | eventing coordenadas | Metros | OK si coordenadas |
| Recuperaciones altas | recuperaciones en zona alta | Recuperaciones propias en ultimo tramo/campo rival. | eventing | Conteo / por 90 | OK-proxy |
| Bloque defensivo | altura/zonas de acciones defensivas | Lectura de bloque por recuperaciones y acciones defensivas. | eventing | Metros / distribucion | Proxy |

### Transiciones

| Nombre visible | Interno/columna | Formula/resumen | Fuente | Normalizacion | Estado |
|---|---|---|---|---|---|
| Transicion ofensiva | recuperacion propia -> amenaza propia 15s | Tiro/entrada/amenaza propia posterior a recuperacion propia dentro de 15s. | eventing | Conteo/xG/por 90 | Proxy |
| Transicion defensiva | perdida propia -> amenaza rival 15s | Tiro/entrada/amenaza rival posterior a perdida propia dentro de 15s. | eventing | Conteo/xG/por 90 | Proxy |
| Contrapresion <=5s | recuperacion propia tras perdida | Recuperacion propia dentro de 5s tras perdida. | eventing | % / conteo | Proxy |
| Reaccion <=10s | recuperacion propia tras perdida | Recuperacion dentro de 10s tras perdida. | eventing | % / conteo | Proxy |
| xG post-recuperacion | xG de tiros propios post-rec | Suma xG de tiros propios asociados a recuperacion previa. Cada tiro cuenta maximo una vez. | eventing + xG propio | Total / por partido | Proxy |
| xG post-perdida concedido | xG rival tras perdida propia | Suma xG rival asociada a perdida previa. Cada tiro cuenta maximo una vez. | eventing + xG propio | Total / por partido | Proxy |
| Tiros post-recuperacion | tiros propios post-rec | Tiros propios dentro de ventana 15s. | eventing | Conteo | Proxy |
| Perdidas castigadas | perdidas que acaban en amenaza rival | Perdidas propias con tiro/entrada rival posterior. | eventing | Conteo / % | Proxy |

La ventana fija de 15s se usa por comparabilidad y estabilidad.

### ABP

| Nombre visible | Interno/columna | Formula/resumen | Fuente | Normalizacion | Estado |
|---|---|---|---|---|---|
| Corners/90 | corners | Corners ejecutados / tiempo o partidos. | eventing / `team_abp_summary.csv` | Por 90 | OK |
| % corners con tiro | corners con tiro / corners | Corners propios que derivan en tiro en ventana ABP. | eventing | % | Proxy |
| xG corner/90 | xG de tiros asociados a corner | Suma xG tras corner / 90. Puede incluir segunda jugada. | eventing + xG propio | Por 90 | Proxy |
| Goles corner | goles asociados a corner | Goles tras corner/segunda jugada. | eventing | Conteo | Proxy |
| Corners concedidos/90 | corners rivales | Corners concedidos / 90. | eventing | Por 90 | OK |
| Tiros concedidos tras corner | tiros rivales tras corner | Tiros rivales asociados a corner. | eventing | Conteo / por 90 | Proxy |
| xG corner concedido | xG rival tras corner | Suma xG rival asociada a corner. | eventing + xG propio | Total / por 90 | Proxy |
| Goles concedidos corner | goles rivales tras corner | Goles rivales asociados a corner. | eventing | Conteo | Proxy |

ABP se modela como proxy desde eventing. No se usan como metrica principal
metricas legacy dudosas sin referencia robusta.

## Partido

### Reporte y PDF compacto

| Nombre visible | Interno/columna | Formula/resumen | Fuente | Normalizacion | Estado |
|---|---|---|---|---|---|
| Goles | goles | Resultado del partido. | eventing / overview | Conteo | OK |
| xG | xG propio partido | Suma xG del partido por equipo. | modelo xG propio | Total partido | OK |
| Tiros | shots | Tiros del partido. | eventing | Conteo | OK |
| A puerta | shots on target | Tiros a puerta segun eventos disponibles. | eventing partido | Conteo | OK con nota |
| Posesion | possession | Posesion del partido. | eventing/processed overview | % | OK |
| Pases | passes | Pases intentados/completados segun fuente. | eventing/processed | Conteo | OK |
| Precision pase | pass accuracy | Pases completados / intentados. | eventing/processed | % | OK |
| PPDA | ppda | Menor PPDA = mas presion. | eventing/processed | Ratio | OK-proxy |
| Lectura rapida | reglas editoriales | Bullets con xG, eficacia, volumen, PPDA y MEI si aplica. | contexto partido | Texto | OK |
| Shotmap | tiros + xG + resultado | Localizacion, forma por resultado, color por equipo, tamano por xG. | eventing + xG propio | Visual | OK |
| MEI compacto | MEI partido Bologna | Total, fase sosten y fase freno si Bologna participa. | `bologna_mei.csv` | Indice 0-100 aprox. | Interpretativo |

MEI no se muestra como metrica bilateral local/visitante porque es especifico de
Bologna.

### Fases de Partido

Las subtabs Inicio, Creacion, Finalizacion, Defensa, Transiciones y ABP usan las
mismas definiciones de Equipo pero filtradas al `match_id` seleccionado. El HTML
completo de Partido funciona como anexo por fases y no como copia del PDF.

## Liga

| Nombre visible | Interno/columna | Formula/resumen | Fuente | Normalizacion | Estado |
|---|---|---|---|---|---|
| Clusters | `cluster` | Agrupacion de KPIs de estilo. | `liga_clusters.csv` | Competicion | OK interpretativo |
| Estado cluster | nucleo/frontera/outlier | Lectura de distancia/pertenencia al cluster. | metadata clusters | Categoria | OK |
| Scatter configurable | ejes seleccionados | Compara dos metricas del dataset de liga. | `liga_kpis_equipos.csv` / clusters | Valores o percentiles | OK |
| Rankings eje X/Y | metrica eje X/Y | Ordena equipos por cada eje seleccionado. | liga kpis | Ranking | OK |
| Percentiles | percentil liga | Posicion relativa dentro de competicion. | liga kpis | Percentil | OK |

Clusters describen estilo, no rendimiento absoluto. En muestras pequenas los
clusters/outliers deben leerse con cautela.

## Jugadores

### Posiciones y familias

Familias visibles:

- Porteros.
- Centrales.
- Laterales / carrileros.
- Mediocentros.
- Interiores / mediapuntas.
- Extremos.
- Delanteros.

La posicion especifica puede venir de eventing, proveedor o heuristica. Puede
reflejar funcion tactica observada, no posicion natural.

### Roles por familia

Porteros:

- Portero de juego de pies.
- Portero directo.
- Portero conservador.
- Portero de parada.

Centrales:

- Central constructor.
- Central seguro.
- Central anticipador.
- Central dominante aereo.

Laterales / carrileros:

- Lateral profundo.
- Lateral asociativo.
- Lateral defensivo.
- Lateral ida y vuelta.

Mediocentros:

- Organizador.
- Pivote seguro.
- Recuperador.
- Box-to-box.
- Vertical.

Interiores / mediapuntas:

- Creativo.
- Llegador.
- Asociativo.
- Presionador.

Extremos:

- 1v1 / regate.
- Profundo.
- Centrador.
- Extremo finalizador.
- Trabajador defensivo.

Delanteros:

- Rematador.
- Asociativo.
- Delantero referencia.
- Presionador.
- Delantero al espacio.

### Metricas de jugadores

| Nombre visible | Interno/columna | Formula/resumen | Fuente | Normalizacion | Estado |
|---|---|---|---|---|---|
| Encaje en rol | `score_rol` | Promedio de percentiles de metricas asociadas al rol principal. | season stats / processed | 0-100 | Proxy heuristico |
| score_rol interno | `score_rol` | Key interna del encaje en rol. | calculo app | 0-100 | Proxy |
| Radar | metric set por familia/rol | Percentiles de metricas comparables. | jugadores season stats | Percentiles | OK si referencia suficiente |
| Ranking por rol | metrica seleccionada | Orden dentro de familia/rol y minimo de minutos. | jugadores season stats | Ranking / percentil | OK con cautela |
| Comparador | jugadores A/B | Radar superpuesto + tabla de diferencias. | jugadores season stats | Percentiles/valores | OK |
| Top por fase | metricas por fase | Top interno del equipo o ranking segun filtros. | jugadores season stats | Ranking | OK con nota |
| Alertas plantilla | minutos + encaje | Dependencia, recambio, mucho minuto/bajo encaje, diferencial con pocos minutos. | jugadores season stats | Reglas heuristicas | Proxy |
| xA proxy | `xa_proxy` | Aproximacion interna a la calidad/volumen de pase final; no equivale al xA oficial de proveedor. | season stats/eventing | Por 90 / percentil | Proxy |
| Save proxy | save proxy | Lectura limitada de porteros sin xGoT/PSxG. | season stats si existe | % / por 90 | Proxy |
| Muestra | minutos | <450 baja, 450-899 media, >=900 robusta. | season stats | Categoria | OK |

Encaje en rol no es calidad absoluta. Sirve para comparar ajuste estadistico
dentro de familia/rol. Las metricas porcentuales pueden inflarse con volumen bajo.
Porteros tienen lectura limitada sin xGoT/PSxG.

## MEI

MEI significa Model Execution Index.

| Nombre visible | Interno/columna | Formula/resumen | Fuente | Normalizacion | Estado |
|---|---|---|---|---|---|
| MEI total | `MEI` | Indice sintetico ponderado de ejecucion del modelo de Bologna. | `bologna_mei.csv` | Indice 0-100 aprox. | Interpretativo |
| Inicio | `MEI_Inicio` | Subindice de inicio/build-up. | KPIs Bologna | 0-100 aprox. | Interpretativo |
| Creacion | `MEI_Creacion` | Subindice de creacion. | KPIs Bologna | 0-100 aprox. | Interpretativo |
| Finalizacion | `MEI_Finalizacion` | Subindice de finalizacion. | KPIs Bologna | 0-100 aprox. | Interpretativo |
| Defensa | `MEI_Defensiva` | Subindice defensivo. | KPIs Bologna | 0-100 aprox. | Interpretativo |
| T. Ofensiva | `MEI_TransOf` | Subindice de transicion ofensiva. | KPIs Bologna | 0-100 aprox. | Interpretativo |
| T. Defensiva | `MEI_TransDef` | Subindice de transicion defensiva. | KPIs Bologna | 0-100 aprox. | Interpretativo |
| Fase sosten | max subindice | Fase con mayor aporte relativo. | MEI fases | Categoria | Interpretativo |
| Fase freno | min subindice | Fase que mas limita el indice. | MEI fases | Categoria | Interpretativo |

MEI es un indice sintetico interpretativo de Bologna, no ranking universal de
calidad ni metrica bilateral local/visitante.

## xG

| Nombre visible | Interno/columna | Formula/resumen | Fuente | Normalizacion | Estado |
|---|---|---|---|---|---|
| xG | xG propio | Probabilidad estimada de gol por tiro segun modelo propio. | `modelo_xg.pkl`, eventing | Por tiro / suma | OK modelo propio |
| xG agregado /90 | xG propio / 90 | Suma xG agregada. En cadena de finalizacion se desglosa xG eventing y xG penal estimado para evitar ambiguedad. | modelo xG + processed/eventos | Por 90 | OK |
| xG concedido | xG rival | Suma xG de tiros rivales. | modelo xG + eventos | Total / por 90 | OK |

El xG es propio de la app y puede diferir de otros modelos por variables,
calibracion, qualifiers y disponibilidad de datos.

## xT proxy / xT beta

| Nombre visible | Interno/columna | Formula/resumen | Fuente | Normalizacion | Estado |
|---|---|---|---|---|---|
| xT proxy | `xt_proxy` o derivados | Proxy de amenaza por progresion; escala propia. | eventing/processed | Por 90 / indice | Proxy |
| xT beta | `xt_delta_pos_open` | Modelo location-based beta con pases completados y tiros de juego abierto. | `eventos_con_xt_open_play.parquet` | Delta xT / por 90 | Beta |
| xT equipo | `team_xt_summary.csv` | Agregado por equipo. | processed xT | Por 90 / total | Beta |
| xT jugador | `player_xt_summary.csv` | Agregado por jugador. | processed xT | Por 90 / total | Beta |

xT proxy no es xT beta ni tiene escala comparable a xT estandar. xT beta no
reemplaza aun al proxy en todas las vistas.

## Exportes

| Export | Contenido | Fuente | Estado |
|---|---|---|---|
| PDF compacto Partido | Lamina corta de entrenador: KPIs, lectura rapida, shotmap, fases clave, MEI/ABP/transiciones si aplica. | Contexto Partido + figuras exportadas | OK |
| HTML completo Partido | Anexo analitico por fases: contexto, campograma, Inicio, Creacion, Finalizacion, Defensa, Transiciones, ABP, metodologia. | Helpers de Partido | OK |
| HTML completo Equipo | Scouting por fases: Perfil, Inicio, Creacion, Finalizacion, Defensa, Transiciones, ABP, DAFO, metodologia. | Helpers de Equipo | OK |
| PDF visual V2 Equipo | Informe ejecutivo visual de perfil/fases para anexos; complementa al HTML completo de Equipo. | Helpers de Equipo + figuras estaticas | OK con limite visual de radares |

Los HTML mantienen Plotly interactivo cuando es posible. El PDF usa imagenes
estaticas y composicion compacta.

## Metricas directas vs proxies

Metricas mas directas:

- minutos;
- apariciones;
- titularidades;
- goles;
- asistencias;
- tiros;
- tiros a puerta si viene de season stats;
- pases;
- precision pase;
- centros;
- corners;
- tarjetas/cambios;
- formaciones detectadas cuando el qualifier esta disponible.

Metricas proxy o interpretativas:

- xG propio;
- xT proxy;
- xT beta;
- xA proxy;
- MEI;
- PPDA;
- transiciones 15s;
- ABP asociada a corner/segunda jugada;
- Encaje en rol / `score_rol`;
- posicion especifica heuristica;
- roles principal/secundario;
- save proxy;
- clusters/estilos.

## Limitaciones metodologicas

- Rankings y percentiles dependen de la competicion y muestra seleccionada.
- UEL/Coppa pueden tener universo comparativo incompleto.
- Eventing no siempre conserva todos los qualifiers necesarios.
- xG y xT son modelos propios/beta, no modelos propietarios externos.
- xA proxy es una aproximacion interna y no equivale al xA oficial de proveedor.
- Transiciones y ABP son aproximaciones por ventanas/reglas sobre eventing.
- Encaje en rol no mide calidad absoluta.
- Jugadores no incorpora edad, contrato, mercado ni salario.
- Porteros estan limitados sin xGoT/PSxG.
