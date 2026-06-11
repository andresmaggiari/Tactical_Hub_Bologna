# Guion de presentación TFM — Tactical Hub Bologna

Duración objetivo: 40-45 minutos.

Materiales:
- `Tactical_Hub_Bologna_TFM.pptx` como presentación principal.
- `Caso_Roma_Pre_Post_Tactical_Hub.pptx` como caso aplicado.
- `Anexo_PrePost_Partidos_Tactical_Hub_v3.pptx` como apoyo si queda tiempo o para preguntas.
- App Tactical Hub abierta para mostrar flujo real.

Idea fuerza:
Tactical Hub no es una colección de gráficos. Es un sistema metodológico para transformar datos eventing y season stats en análisis táctico reproducible: modelo propio, perfil de rival, plan prepartido y validación postpartido.

---

## 0. Apertura — 2 minutos

Slides: 1-2 del deck principal.

Guion:
> El proyecto se llama Tactical Hub Bologna FC 1909. El objetivo fue construir una herramienta de análisis que conecte datos, metodología táctica y toma de decisiones.
>
> La pregunta de fondo no fue solamente "qué datos tengo", sino cómo pasar del dato aislado a una lectura útil para cuerpo técnico o analista: entender el modelo propio, perfilar rivales, preparar partidos y validar después si el plan se cumplió.
>
> Por eso el flujo completo es: datos raw, procesamiento, KPIs por fases, análisis de equipo/rival, plan prepartido, postpartido y validación.

Mensaje clave:
- La app organiza evidencia.
- El analista interpreta y decide.
- El postpartido valida hipótesis.

---

## 1. Qué problema resuelve la herramienta — 3 minutos

Slides: 2-3.

Guion:
> En el análisis de fútbol muchas veces tenemos muchos gráficos, pero poca estructura. El riesgo es que cada visualización quede aislada.
>
> Tactical Hub intenta resolver eso con módulos conectados:
> Equipo para analizar modelo de juego y rival.
> Partido para el postpartido.
> Liga para ubicar contexto competitivo y estilos.
> Jugadores como apoyo por roles.
> Metodología para hacer explícitas definiciones, proxies y límites.
>
> La clave es que cada módulo responde una pregunta. Equipo responde cómo juega un equipo. Partido responde qué pasó en un partido concreto. Liga responde contra qué contexto se interpreta. Jugadores aporta soporte individual, sin reemplazar el análisis colectivo.

Demo opcional en app:
- Mostrar barra de tabs: Equipo, Partido, Liga, Jugadores, Metodología.
- No entrar todavía en detalle.

---

## 2. Metodología y flujo de datos — 5 minutos

Slides: 4-6.

Guion:
> La base son archivos JSON raw del proveedor, con eventos de partido: pases, tiros, recuperaciones, conducciones, duelos, faltas, córners, jugadores, equipos, minuto, coordenadas y qualifiers.
>
> Después hay una etapa ETL en Python. En esa etapa se normalizan columnas, equipos, jugadores, competición, fechas, match_id, contestant_id, tipos de evento y qualifiers. También se transforman coordenadas al campo usado por la app.
>
> A partir de eso se generan bases procesadas en CSV y Parquet dentro de `data/processed`: eventing limpio, KPIs de equipo, KPIs de jugador, xT, ABP, MEI y clusters.
>
> La app Dash no trabaja como una lectura manual del JSON cada vez. Lee esa capa procesada, aplica filtros de equipo, competición, condición y partido, y construye visualizaciones, rankings, percentiles e informes exportables.
>
> Esto es importante porque hace que el análisis sea reproducible: si cambian los datos, se regenera el pipeline; si no cambian, la app siempre devuelve la misma lectura.

Frase metodológica:
> También quise dejar explícitos los límites: xG es un modelo propio, xA es proxy, xT es proxy/beta, ABP y transiciones dependen de ventanas eventing. La metodología no intenta ocultar esas limitaciones, sino hacerlas defendibles.

Demo app:
- Ir a Metodología.
- Mostrar que están documentadas definiciones de xG, xA proxy, transiciones 15s, ABP y MEI.

---

## 3. Modelo de juego de Bologna por fases — 13 minutos

Slides: 7-22.

### 3.1 Perfil general e identidad — 2 minutos

Slides: 8-10.

Guion:
> El primer bloque analiza a Bologna como modelo propio. La lectura general muestra un equipo con presión competitiva, progresión y amenaza tras recuperación.
>
> Pero el modelo no se resume en un número. Por eso lo organizo por fases: Inicio, Creación, Finalización, Defensa, Transiciones y ABP.
>
> Cada fase tiene una pregunta táctica. Por ejemplo: Inicio pregunta cómo progresa desde campo propio. Creación pregunta dónde genera ventajas. Transición defensiva pregunta qué pasa después de perder.

Demo app:
- Equipo -> Bologna -> Serie A -> Perfil.
- Mostrar cards principales y radar general.
- Mostrar once base si está estable.

### 3.2 Inicio — 2 minutos

Slide: 11.

Guion:
> En Inicio, Bologna aparece como un equipo con portero integrado y capacidad de progresar por pase desde campo propio.
>
> La lectura no es "sale siempre corto", sino salida mixta: puede usar portero, centrales y doble pivote, pero también alternar pase largo.
>
> El trade-off es la seguridad: cuando el equipo quiere progresar y atraer, aumenta la exposición ante pérdida.

Demo app:
- Equipo -> Inicio.
- Mostrar salida del portero o progresión desde campo propio.

### 3.3 Creación — 2 minutos

Slides: 12-13.

Guion:
> En Creación, Bologna genera mucho por amplitud y por llegada a bandas altas.
>
> La visual de rutas de entrada al área no muestra pases individuales, sino rutas agregadas por zona de origen y destino. Toma pases, conducciones y centros completados cuyo destino entra al área, y luego asocia si en los 10 segundos posteriores aparece tiro o xG.
>
> Por eso sirve para ver patrones: desde qué zonas entra el equipo al área y si esas rutas terminan generando valor.
>
> Una alerta aparece en el pase final: xA proxy no se presenta como xA oficial, sino como aproximación interna a calidad/volumen del último pase.

Demo app:
- Equipo -> Creación.
- Mostrar Top rutas de entrada al área.
- Mostrar centros / creación exterior.

### 3.4 Finalización — 2 minutos

Slides: 14-15.

Guion:
> En Finalización, Bologna tiene volumen competitivo y buena llegada al área, pero aparece una alerta en precisión/calidad media del tiro.
>
> Separé xG eventing, xG penal estimado y xG total aproximado para evitar contradicciones. La cadena permite explicar que el perfil general puede incluir penales estimados, mientras algunas visualizaciones eventing muestran xG sin penal.
>
> Lo relevante no es solo cuántos tiros genera, sino desde dónde, con qué calidad y cuánto transforma eso en gol.

Demo app:
- Equipo -> Finalización.
- Mostrar cadena de finalización.

### 3.5 Defensa — 2 minutos

Slides: 16-17.

Guion:
> Defensivamente, Bologna intenta defender hacia adelante. Tiene presión competitiva y recuperación relativamente alta.
>
> La alerta no es tanto volumen total concedido, sino calidad de ocasiones concedidas. Cuando la presión se supera, el rival puede llegar a zonas de alto valor.
>
> Esta lectura es importante porque conecta con transición defensiva: el riesgo no aparece aislado, sino ligado a pérdida, altura, ocupación y rest defense.

Demo app:
- Equipo -> Defensa.
- Mostrar recuperaciones por zona y tiros/rutas rivales al área.

### 3.6 Transiciones — 3 minutos

Slides: 18-19.

Guion:
> En transición ofensiva, Bologna sí tiene una señal fuerte: tras recuperar, puede generar amenaza rápido. La ventana principal que usa la herramienta es de 15 segundos.
>
> En transición defensiva, la métrica clave no es culpar a un jugador, sino medir riesgo estructural: pérdidas propias que derivan en tiro rival dentro de 15 segundos, tiros concedidos tras pérdida, xG concedido y reacción.
>
> La lectura metodológica es importante: pérdidas /90 es exposición y estilo; pérdidas castigadas y xG post-pérdida se acercan más al riesgo.

Demo app:
- Equipo -> Transiciones.
- Mostrar ofensiva: recuperaciones y amenaza posterior <=15s.
- Mostrar defensiva: pérdidas y castigo rival <=15s.

### 3.7 ABP y jugadores soporte — 2 minutos

Slides: 20-22.

Guion:
> ABP queda como módulo propio. No lo integro al MEI final para no mezclar fases de juego corrido con pelota parada, pero sí se analiza con detalle.
>
> En ABP ofensiva miro volumen de córners, destino, cadena posterior, xG de córner y especialistas. En ABP defensiva miro qué concede el equipo y hacia dónde van los envíos rivales.
>
> La capa de jugadores no es scouting individual profundo. Sirve para mostrar qué jugadores sostienen cada fase del modelo: salida, creación, finalización, defensa, transición y ABP. El análisis individual completo queda en la pestaña Jugadores.

Demo app:
- Equipo -> ABP.
- Mostrar lanzadores y rematadores de córner si querés destacar la última mejora.

---

## 4. Contexto competitivo y clusters — 6 minutos

Slides: 23-28.

Guion:
> El segundo bloque agrega contexto. Un KPI aislado no dice lo mismo si se compara contra toda la liga, contra rivales similares o contra estilos distintos.
>
> Por eso incorporé clustering de estilo. Los clusters no clasifican equipos como buenos o malos. Agrupan comportamientos: posesión, ritmo de pase, presión, progresión, juego directo, recuperación y construcción tras recuperación.
>
> En la versión actual hay tres grandes perfiles: Posesivo elaborado, Bloque medio-bajo/reactivo y Directo/vertical.
>
> Bologna aparece dentro de Posesivo elaborado, pero como perfil singular/outlier. Eso es interesante: comparte rasgos de posesión y presión, pero también tiene componentes más directos y de recuperación alta.

Resultados actuales de Bologna vs clusters:
- Directo / vertical: 5 partidos, 3-1-1, 2.00 puntos/partido, MEI medio 51.3.
- Bloque medio-bajo / reactivo: 17 partidos, 8-4-5, 1.65 puntos/partido, MEI medio 48.8.
- Posesivo elaborado: 9 partidos, 2-1-6, 0.78 puntos/partido, MEI medio 33.0.

Guion:
> Esta lectura permite pasar de contexto a decisión. Contra rivales que presionan alto, el foco es salida y pérdidas. Contra rivales bajos, el foco es calidad de tiro y no caer en centros forzados. Contra rivales verticales, el foco es rest defense.

Demo app:
- Liga -> Clusters.
- Mostrar mapa de estilos.
- Mostrar tabla de equipos similares.

---

## 5. MEI: índice de ejecución del modelo — 7 minutos

Slides: 29-32.

Guion:
> El MEI es el índice de ejecución del modelo. No mide calidad universal ni predice por sí solo el resultado.
>
> Mide cuánto se parece la ejecución de Bologna en un partido a los principios definidos para su modelo: Inicio, Creación, Finalización, Defensa, Transición defensiva y Transición ofensiva.
>
> Cada fase tiene KPIs propios y pesos. La transición defensiva pesa más porque, para este modelo, el riesgo tras pérdida tiene impacto alto en la estabilidad del partido.
>
> El output no es solo MEI total. También muestra fase sostén y fase freno. Eso es clave para el postpartido: permite decir qué fase sostuvo el rendimiento y cuál limitó el plan.

Validación:
> Para validar que el MEI tiene sentido, lo contrasté con resultado, xG diferencial y sensibilidad de pesos.
>
> Con la base actual, MEI vs puntos da r = +0.368, una señal significativa. MEI vs xG diferencial da r = +0.644 en partidos con xG diferencial disponible.
>
> Cuando MEI supera 70, Bologna ganó 87.5% de esos partidos. Cuando MEI cae por debajo de 40, la derrota sube a 53.8%.
>
> La lectura no es "MEI predice el resultado". La lectura es: cuando Bologna ejecuta mejor su modelo, tiende a competir mejor; cuando se aleja del modelo, aumenta el riesgo.

Demo app:
- Modelo/MEI si lo mostrás, o Partido postpartido con MEI.

Nota de defensa:
> Si preguntan por causalidad: el MEI no demuestra causalidad, pero sí consistencia empírica y utilidad diagnóstica.

---

## 6. Caso Roma: prepartido + postpartido — 9 minutos

Cambiar a `Caso_Roma_Pre_Post_Tactical_Hub.pptx`.

Slides: 1-2.

Guion:
> El caso Roma es el ejemplo completo del flujo. La idea es mostrar cómo la herramienta no termina en el perfil promedio, sino que acompaña un proceso: perfil base, ajuste contextual, partidos comparables, FODA, plan, KPIs a monitorear y validación postpartido.

### 6.1 Perfil rival — 2 minutos

Slides: 3-5.

Guion:
> Roma se perfila como equipo de estructura estable, normalmente 3-4-2-1, con tres centrales, carrileros y mediapuntas.
>
> En Serie A ofrece muestra amplia: presión alta, posesión relativamente alta, progresión y amenaza post-recuperación.
>
> En UEL visitante la muestra es menor, por eso se usa como ajuste contextual, no como verdad absoluta. Si cambia competición o condición, cambia la muestra.

Demo app:
- Equipo -> Roma -> Serie A.
- Luego Roma -> UEFA Europa League -> visitante si querés mostrar que los filtros cambian la lectura.

### 6.2 Fases críticas — 3 minutos

Slides: 6-13.

Guion:
> La lectura por fases permite convertir el perfil de Roma en riesgos específicos.
>
> En Inicio, el riesgo para Bologna es que Roma condicione la salida.
>
> En Creación, los carrileros y los sectores exteriores aparecen como foco de progresión.
>
> En Finalización, Roma combina volumen con llegada al área.
>
> En Defensa, presiona alto y recupera adelante.
>
> En Transición ofensiva, la alerta principal es el ataque tras recuperación.
>
> En ABP, aparecen volumen de córners, ejecutantes y rematadores.

Frase clave:
> Lo importante es que cada fase se transforma en una decisión de plan: qué permitir, qué negar, dónde asumir riesgo y qué KPI mirar después.

### 6.3 Comparables, FODA y plan — 2 minutos

Slides: 14-18.

Guion:
> Los partidos comparables no son una decisión automática de la app. Son candidatos para que el analista elija.
>
> La herramienta propone partidos por contexto: competición, condición, rival fuerte, partido directo o incidencias como roja temprana. Después el analista decide cuáles realmente sirven.
>
> Con esa evidencia se arma FODA y plan: salida mixta, tercer hombre, atacar espalda de carrileros, proteger pérdidas interiores, vigilar zona 14 y ABP.

Demo app:
- Partido -> Herramienta auxiliar de prepartido.
- Mostrar partidos candidatos o ficha FODA/plan si está generada.

### 6.4 Postpartido — 2 minutos

Slides: 19-21.

Guion:
> El postpartido valida hipótesis. En Bologna 1-1 Roma, el partido fue equilibrado en xG, pero Roma generó más amenaza tras recuperación.
>
> La hipótesis de que Inicio podía ser fase freno se confirma. La hipótesis de que Roma podía dañar en transición también aparece.
>
> Al mismo tiempo, Bologna sostuvo el partido desde Finalización y controló relativamente la ABP rival.
>
> Esto cierra el ciclo: el prepartido no queda como diagnóstico previo; se convierte en una hipótesis que el postpartido confirma, matiza o corrige.

Demo app:
- Partido -> Bologna vs Roma.
- Mostrar PDF compacto o informe HTML si querés enseñar output final.

---

## 7. Anexo de casos — 3 minutos opcional

Cambiar a `Anexo_PrePost_Partidos_Tactical_Hub_v3.pptx`.

Guion:
> Además del caso Roma, armé casos compactos para Lazio, Sassuolo y la vuelta contra Roma.
>
> El objetivo no es profundizar todos en la defensa, sino mostrar que el flujo es repetible: perfil rival, FODA/plan, KPIs a monitorear y validación postpartido.
>
> Los casos muestran algo importante: el perfil promedio del rival no se aplica mecánicamente. El marcador, la localía, una roja, el calendario o un gol temprano pueden alterar el guion.

Si falta tiempo:
- Mostrar solo slide de aprendizaje comparativo.

---

## 8. Cierre — 3 minutos

Volver al deck principal o cerrar desde Caso Roma.

Guion:
> La contribución del trabajo no es haber creado una métrica aislada, sino un flujo completo de análisis.
>
> Primero, estructura el modelo propio por fases.
>
> Segundo, contextualiza rivales y estilos.
>
> Tercero, convierte evidencia en plan prepartido.
>
> Cuarto, valida postpartido con KPIs, MEI y fases sostén/freno.
>
> Y quinto, deja una herramienta operativa: no solo una presentación, sino una app que permite repetir el proceso con otros equipos y partidos.
>
> La conclusión principal es que el dato no reemplaza al analista. Lo ayuda a ordenar evidencia, hacer explícitas sus hipótesis y aprender del contraste entre plan y partido real.

Frase final:
> Tactical Hub funciona como una capa metodológica entre datos y decisión táctica.

---

## Revisión de coherencia de las presentaciones

Estado general:
- La historia principal es coherente con la app: pipeline, Equipo, Partido, Liga, Jugadores, Metodología, MEI, prepartido y postpartido.
- La slide de validación MEI del deck principal ya parece actualizada con los valores vigentes: r = +0.368, r = +0.644, MEI >70 = 87.5% victorias, MEI <40 = 53.8% derrotas.
- El caso Roma está alineado con el uso metodológico actual: Serie A como perfil estructural, UEL visitante como ajuste contextual, comparables como candidatos, y postpartido como validación.

Puntos a revisar antes de presentar:
- Evitar decir que los clusters miden calidad. Decir siempre que miden estilo/comportamiento.
- Cuando menciones Roma UEL visitante, aclarar que la muestra es menor y contextual.
- En slides con números de partidos, si no querés entrar en discusión técnica, decir "muestra Serie A" o "muestra UEL visitante" en vez de defender demasiado el número exacto.
- Mantener la distinción xG eventing / xG penal estimado / xG total aprox.
- Decir siempre "xA proxy" y "xT proxy/beta".
- MEI solo para Bologna, no como índice universal de todos los equipos.

---

## Preguntas probables y respuestas cortas

**¿El MEI predice resultados?**  
No. Mide ejecución del modelo propio. La validación muestra relación positiva con puntos y xG diferencial, pero no pretende ser predictor universal.

**¿Por qué no incluir ABP en el MEI?**  
Porque ABP se analiza como módulo específico, pero no se mezcla con fases de juego corrido para evitar que el índice pierda claridad metodológica.

**¿Qué aporta la app frente a mirar dashboards sueltos?**  
Estructura. Ordena preguntas tácticas, mantiene definiciones constantes y conecta prepartido con postpartido.

**¿Qué hace el analista y qué hace la app?**  
La app calcula, organiza y visualiza evidencia. El analista interpreta, selecciona comparables, arma FODA y decide plan.

**¿Por qué usar proxies?**  
Porque hay información que no viene como métrica oficial en la fuente. Se declara como proxy para mantener transparencia y no sobreprometer.

**¿Qué limitación principal tiene?**  
Depende de eventing y season stats; no tiene tracking. Por eso algunas lecturas, como presión, transiciones o ABP, son aproximaciones estructuradas y deben contrastarse con vídeo.
