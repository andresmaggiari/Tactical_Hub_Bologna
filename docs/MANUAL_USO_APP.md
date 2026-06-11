# Manual de uso de la app

Manual operativo para usar la app como herramienta de analisis del TFM. El objetivo es que cualquier lector pueda entender que hace cada modulo, que filtros aplicar, que exportar y como interpretar los resultados.

La app no descarga datos en vivo. Trabaja sobre archivos ya procesados en `data/processed`.

## 1. Objetivo de la app

La app centraliza el analisis tactico y estadistico para:

- describir el modelo de juego de Bologna;
- construir perfiles base de rivales;
- analizar partidos pre y postpartido;
- comparar equipos dentro del contexto competitivo;
- revisar jugadores por rol y fase;
- generar anexos HTML/PDF para el TFM.

Debe leerse como una herramienta de apoyo al analista. No reemplaza el video, el criterio tactico ni la validacion manual.

## 2. Flujo recomendado

Para un analisis completo:

1. Ir a `Equipo` y seleccionar equipo, competicion, condicion y muestra.
2. Revisar `Perfil` para identidad general, cluster, KPIs principales y estructura base.
3. Revisar fases: `Inicio`, `Creacion`, `Finalizacion`, `Defensa`, `Transiciones`, `ABP`.
4. Exportar `HTML completo de Equipo` como anexo largo.
5. Exportar `PDF visual V2 de Equipo` como informe ejecutivo visual.
6. Ir a `Partido` para seleccionar partidos concretos y generar reporte postpartido.
7. Usar la herramienta auxiliar de prepartido para candidatos del rival, plantilla editable o ficha FODA/plan.
8. Revisar `Liga` para contexto competitivo y clusters.
9. Revisar `Jugadores` para encaje en rol, comparador, rankings y top por fase.
10. Usar `Metodologia` para defender definiciones, proxies y limitaciones.

## 3. Pestaña Modelo

La pestaña `Modelo` funciona como entrada conceptual del proyecto. Resume el enfoque del analisis, el uso del MEI y la logica general del modelo de juego.

Uso recomendado:

- usarla en la defensa oral para explicar el marco general;
- no usarla como anexo principal si ya se exportan informes de Equipo/Partido;
- conectar sus conceptos con la pestaña `Metodologia`.

## 4. Pestaña Equipo

La pestaña `Equipo` es el centro del analisis de modelo de juego o perfil base de rival.

### Filtros principales

- `Equipo`: equipo a analizar.
- `Competicion`: Serie A, UEFA Europa League, Coppa Italia o global si esta disponible.
- `Condicion`: todos, local o visitante.
- `Muestra`: temporada completa o ultimos partidos si se habilita el filtro.

Regla de lectura:

- si se filtra por competicion o condicion, los valores del equipo se recalculan sobre esa muestra;
- los rankings/percentiles se muestran solo cuando existe referencia competitiva homogenea;
- en muestras pequenas, especialmente UEL/Coppa, leer percentiles con cautela.

### Perfil

Responde:

- que tipo de equipo es;
- donde destaca;
- donde tiene alertas;
- que estructura base usa;
- como se ubica en el contexto competitivo.

Incluye:

- cards KPI principales;
- radar general;
- cluster/estilo;
- once base y estructura;
- fortalezas/alertas automaticas;
- notas de muestra.

Para Bologna se puede leer como modelo propio. Para rivales como Roma se debe leer como perfil base de rival.

### Inicio

Analiza salida, portero, progresion desde campo propio y seguridad inicial.

Preguntas guia:

- el equipo inicia corto o directo;
- cuanto participa el portero;
- por donde progresa desde campo propio;
- pierde en salida o protege bien la perdida.

### Creacion

Analiza como el equipo progresa y genera valor antes del remate.

Preguntas guia:

- crea por dentro o por fuera;
- utiliza Zona 14;
- genera centros;
- llega al area;
- quienes son los principales generadores.

Nota: `xA proxy` no es xA oficial. Es una aproximacion interna a pase final/creacion.

### Finalizacion

Analiza remates, xG, goles, calidad de tiro y eficiencia.

Puntos importantes:

- `xG agregado /90` puede incluir xG penal estimado segun el bloque;
- la cadena de finalizacion separa `xG eventing`, `xG penal estimado` y `xG total aprox.`;
- los goles son totales salvo que se indique lo contrario.

### Defensa

Analiza presion, tiros concedidos, xG concedido, recuperaciones, centros/rutas rivales y proteccion del area.

Lecturas clave:

- menor PPDA implica mayor intensidad de presion;
- menor xG concedido suele ser mejor;
- la altura de recuperacion describe donde se recupera, no por si sola la calidad defensiva.

### Transiciones

Se separa en transicion ofensiva y defensiva.

Transicion ofensiva:

- recuperacion propia seguida de amenaza dentro de 15 segundos;
- xG post-recuperacion;
- tiros tras recuperacion;
- decision post-recuperacion;
- rapidez hasta tiro si existe.

Transicion defensiva:

- perdida propia seguida de tiro rival dentro de 15 segundos;
- perdidas castigadas;
- tiros concedidos tras perdida;
- xG concedido tras perdida;
- contrapresion <=5s;
- reaccion <=10s.

Nota metodologica: la transicion defensiva describe riesgo estructural. No debe leerse como culpa individual.

### ABP

Analiza acciones a balon parado, principalmente corners y tiros asociados.

Incluye:

- corners ofensivos;
- corners concedidos;
- tiros tras corner;
- xG asociado a corner;
- goles de corner si existen;
- penales si la fuente es confiable.

ABP es una proxy desde eventing. Puede incluir segunda jugada cuando la ventana de asociacion lo permite.

### Exportes de Equipo

Exportes recomendados:

- `Exportar informe completo HTML`: anexo largo, completo e interactivo.
- `Exportar PDF visual V2`: informe ejecutivo visual para anexos o capturas.

Uso sugerido:

- HTML completo para anexo tecnico;
- PDF Visual V2 para entregar una version curada y visual;
- capturas del PDF/HTML para slides.

## 5. Pestaña Partido

La pestaña `Partido` permite analizar partidos concretos.

### Filtros

- `Equipo`: equipo desde cuya perspectiva se lista el partido.
- `Competicion`: todas, Serie A, UEFA Europa League o Coppa Italia si hay datos.
- `Partido`: partido seleccionado.

El filtro de competicion evita mezclar Serie A y UEL al revisar rivales.

### Boton Analizar partido

Carga:

- contexto;
- marcador;
- KPIs bilaterales;
- shotmap;
- fases de partido;
- transiciones;
- ABP;
- MEI si participa Bologna.

Si un partido no carga:

- verificar que exista eventing procesado;
- verificar que el equipo seleccionado participe en el partido;
- cambiar filtro de competicion a `Todas` si no aparece.

### Reporte

El reporte resume el partido con:

- equipos y marcador;
- goles, xG, tiros, posesion, pases, PPDA;
- lectura rapida automatica;
- MEI de Bologna si corresponde;
- shotmap y principales visuales tacticas.

La lectura rapida intenta contar la historia tactica del partido, por ejemplo:

- victoria con menor xG;
- empate con diferencia de produccion esperada;
- MEI alto/medio/bajo;
- fase sosten y fase freno;
- transiciones o ABP como focos.

### Exportes de Partido

- `Exportar PDF compacto`: lamina corta de postpartido.
- `Exportar informe completo HTML`: anexo largo por fases.

Si el PDF muestra una advertencia de visual no renderizada, el problema suele estar en la exportacion Plotly/Kaleido/Chrome, no en el calculo de metricas.

## 6. Herramienta auxiliar de prepartido

Dentro de `Partido` existe un acordeon de apoyo:

`Herramienta auxiliar: partidos candidatos para prepartido`.

Su objetivo no es decidir automaticamente que partidos son comparables. Sirve para listar partidos candidatos del rival que el analista puede revisar.

Filtros:

- rival;
- competicion;
- condicion del rival;
- maximo de partidos candidatos.

La tabla muestra etiquetas de contexto como:

- misma competicion;
- misma condicion;
- partido reciente;
- partido directo;
- contexto condicionado por roja temprana;
- muestra util, revisar video.

### Plantilla prepartido editable

Genera un HTML largo con:

- contexto;
- perfil base del rival;
- partidos candidatos;
- patrones detectados;
- FODA editable;
- riesgos;
- oportunidades;
- plan de partido;
- KPIs a monitorear;
- validacion postpartido esperada.

Uso recomendado:

- cuando se quiera un documento largo de trabajo;
- no usarlo como slide directa;
- completar manualmente las secciones tacticas.

### Ficha FODA / plan

Genera una ficha compacta tipo una pagina:

- FODA especifico;
- plan con balon;
- plan sin balon;
- KPIs a monitorear;
- hipotesis a validar postpartido.

Uso recomendado:

- como capa manual sobre el PDF Visual V2 del rival;
- como material de defensa oral;
- como resumen del criterio del analista.

## 7. Pestaña Liga

La pestaña `Liga` da contexto competitivo.

Sirve para:

- ver clusters de estilo;
- comparar equipos en scatter;
- revisar rankings por eje;
- detectar similitudes o perfiles extremos.

Regla de lectura:

- cluster describe estilo, no rendimiento;
- un equipo puede tener un estilo claro y no necesariamente rendir bien;
- el scatter depende de las metricas seleccionadas.

## 8. Pestaña Jugadores

La pestaña `Jugadores` analiza perfiles individuales sin reemplazar scouting tradicional.

### Filtros

- competicion;
- posicion/familia;
- rol;
- equipo;
- minutos minimos;
- metrica de ranking;
- comparacion entre jugadores.

### Encaje en rol

`Encaje en rol` es un compuesto heuristico calculado contra jugadores comparables.

No significa:

- calidad absoluta;
- valor de mercado;
- titularidad garantizada.

Si significa:

- ajuste estadistico al rol definido;
- comparacion dentro de una familia;
- punto de partida para revisar video.

### Roles

La app usa familias y roles:

- Portero;
- Central;
- Lateral;
- Mediocentro;
- Mediapunta;
- Extremo;
- Delantero.

Cada rol usa metricas coherentes con su funcion. Ejemplos:

- portero constructor: pases, precision, distribucion;
- central constructor: pases, precision, pases largos, conducciones progresivas;
- lateral profundo: centros, toques en ultimo tercio, progresion;
- mediocentro recuperador: recuperaciones, intercepciones, duelos;
- extremo finalizador: tiros, goles, toques en area;
- delantero asociativo: pases clave, asistencias, xA proxy.

### Subtabs

- `Perfil de jugador`: ficha individual y radar.
- `Rankings por rol`: ranking dentro del grupo comparable.
- `Comparador`: compara dos jugadores.
- `Top por fase`: lideres por fase.
- `Alertas de plantilla`: minutos, dependencia y encaje.

Leer siempre junto a minutos y volumen de acciones.

## 9. Pestaña Metodologia

La pestaña `Metodologia` es clave para defender el TFM.

Debe usarse para explicar:

- fuentes de datos;
- limpieza y normalizacion;
- xG propio;
- xG eventing vs xG penal estimado vs xG total aprox.;
- xA proxy;
- xT proxy y xT beta;
- MEI;
- clusters;
- rankings/percentiles;
- transiciones en ventana de 15s;
- ABP como proxy;
- roles de jugadores;
- limitaciones.

Definiciones clave:

- `xG`: modelo propio aplicado a tiros disponibles.
- `xA proxy`: aproximacion interna a pase final; no equivale al xA oficial.
- `xT proxy`: amenaza por progresion, escala propia.
- `xT beta`: modelo location-based experimental.
- `MEI`: Model Execution Index, especifico de Bologna.
- `Transicion ofensiva`: recuperacion propia y amenaza posterior en 15s.
- `Transicion defensiva`: perdida propia y amenaza rival posterior en 15s.
- `ABP`: proxy de balon parado desde eventing.

## 10. Exportes recomendados para el TFM

### Anexos principales

- `informe_equipo_bologna_serie_a.html`
- `informe_equipo_roma_serie_a.html`
- `informe_equipo_roma_uefa_europa_league.html`
- `informe_completo_bologna_vs_roma.html`
- `reporte_partido_YYYY_MM_DD_equipo_vs_rival.pdf`
- `prepartido_bologna_vs_roma_uefa_europa_league.html`
- `ficha_prepartido_bologna_vs_roma_uefa_europa_league.html`

### Para slides

Usar capturas de:

- Perfil Equipo;
- once base;
- cadena de finalizacion;
- transicion defensiva;
- ABP;
- PDF compacto Partido;
- ficha FODA/plan.

### Para defensa oral

Mostrar en vivo:

- Equipo > Perfil;
- Equipo > Transiciones;
- Partido > Reporte;
- Partido > PDF/HTML export;
- Metodologia para definiciones.

## 11. Problemas frecuentes

### No aparece un equipo en una competicion

Posibles causas:

- no hay eventing procesado para ese equipo/competicion;
- solo existen KPIs agregados, pero no eventos;
- el filtro de competicion esta demasiado restringido.

Solucion:

- probar `Todas`;
- revisar que exista `data/processed/uel_eventos.*` o archivo equivalente;
- correr pipeline si se agregaron raw nuevos.

### El PDF tarda o falla

Posibles causas:

- Kaleido/Chrome no pudo exportar una figura Plotly;
- figura muy pesada;
- entorno de navegador desactualizado.

Solucion:

- reintentar export;
- verificar Chrome/Kaleido;
- si aparece panel `Visual no renderizada`, revisar la version HTML para esa figura.

### Una metrica no tiene ranking

No siempre es error.

Puede ocurrir porque:

- no hay referencia competitiva homogenea;
- la metrica depende de muestra parcial;
- la metrica es de exposicion/estilo y no conviene rankearla.

### UEL tiene muestras mas pequenas

Los equipos pueden tener pocos partidos. Leer rankings/percentiles con cautela y reforzar con video.

### MEI no aparece para rivales

Es correcto. MEI es un indice especifico de Bologna y no debe mostrarse como metrica universal de equipos.

## 12. Checklist antes de entregar

1. Verificar que la app cargue en `http://127.0.0.1:8051`.
2. Validar `Equipo > Bologna > Serie A`.
3. Validar `Equipo > Roma > Serie A`.
4. Validar `Equipo > Roma > UEFA Europa League`.
5. Exportar HTML Equipo de Bologna y Roma.
6. Exportar PDF Visual V2 de Equipo.
7. Analizar Bologna vs Roma.
8. Exportar PDF compacto y HTML completo de Partido.
9. Generar plantilla prepartido o ficha FODA/plan.
10. Revisar que no haya `None`, `nan`, placeholders o visuales rotas visibles.
11. Revisar que los escudos se vean.
12. Revisar que el filtro de competicion coincida con el informe exportado.
13. Revisar que las conclusiones automaticas sean prudentes.
14. Usar la pestaña `Metodologia` para justificar proxies y limites.

## 13. Criterio final de lectura

La app debe ayudar a responder:

- como juega el equipo;
- que fases sostienen su modelo;
- que fases generan alertas;
- ante que contextos/rivales cambia su rendimiento;
- que partidos conviene revisar;
- que hipotesis tacticas se van a validar postpartido.

La lectura final siempre debe combinar:

- datos;
- visuales;
- video;
- contexto competitivo;
- criterio del analista.
