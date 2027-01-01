# Pendientes de arte

Lista viva de lo que queda por hacer en los assets. Se anota aquí cuando algo se deja para después, y se
tacha (o se borra) cuando se cierra. Los diales y las medidas de cada asset siguen en el [README](README.md);
esto es solo la cola de trabajo.

Formato de cada pendiente: qué es, por qué importa y de dónde sale el dato.

## NPCs por código

### Falce-09

- [ ] **Abrir las patas.** Con las placas anchas de la 2.ª versión casi no se ven desde arriba: solo asoman a
  los lados de la cabeza. En la lámina son media silueta. Dial: las curvas de `PATAS` en `tools/falce-volumenes.py`.
- [ ] **Reducir la geometría tapada.** La norma low-poly marca 1 error: 15,6 % de triángulos nunca visibles
  (las placas montadas unas sobre otras). También avisa de triángulos: 7 252 contra 2 000–4 000.
- [ ] **Decidir si es agresivo.** Está dado de alta como no agresivo (migración `2026.12.30.1`), igual que el
  Tábano y el Erizo, porque el 1-1 es el mapa de entrada. Por concepto es un depredador.
- [ ] **Verlo vivo en el 1-1.** El autotest pasa, pero caza Tábanos: falta confirmar en el juego que los 4 Falces
  aparecen, se mueven y se dejan matar.

### Erizo-08

- [ ] **Estrechar el resplandor de las venas.** Con el pulso encendido el halo cubre casi toda la espina y la
  aclara, aunque el tono base ya es oscuro. Diales: `VENA_HALO`, `RAMA_HALO`, `HALO_LUZ` en `tools/erizo-volumenes.py`.
- [ ] **Reducir la geometría tapada.** La norma low-poly marca 1 error: 32,6 % de triángulos nunca visibles (el
  cuerpo bajo los pétalos y el ojo). Medido en la 3.ª versión, sin repetir después. Triángulos: 11 556 contra 2 000–4 000.
- [ ] **Verlo vivo en el 1-1.** Igual que el Falce: falta confirmar en el juego los 6 Erizos.

### Bastión-10

- [ ] **Dictamen del parecido.** 1.ª versión, solo en el bestiario. Falta que el usuario la vea.
- [ ] **Tres placas o seis.** La lámina de geometría dibuja seis placas desde arriba; se hicieron tres alternas,
  como el concepto, para dejar el frente abierto.
- [ ] **El marfil se quema con el sol del juego.** En el bestiario la placa sale casi blanca y se pierde el
  desconchado. Dial: `MARFIL` en `tools/bastion-volumenes.py`.
- [ ] **Errores de la norma low-poly.** 30 aristas no-manifold (la ranura de luz es un aro sin tapas) y 9,6 % de
  triángulos nunca visibles.
- [ ] **Verlo vivo en el 1-1.** Dado de alta en dev (migración `2026.12.30.2`, 3 en el 1-1); falta confirmarlo en el juego.

### Tenaza-11

- [ ] **Dictamen del parecido.** 3.ª versión (lomo hundido con reborde, juntas de panel), solo en el
  bestiario. Falta que el usuario la vea.
- [ ] **Las juntas transversales casi no se ven en el juego.** En el render sí; a 190 px se pierden. Diales:
  `JUNTA_ANCHO` y `JUNTA_TONO` en `tools/tenaza-volumenes.py`.
- [ ] **El lomo hundido es solo pintura y relieve.** Si se quiere que proyecte sombra, hay que hundirlo en la
  malla. Hay margen: 1 124 triángulos contra 2 000–4 000.
- [ ] **El lima amarillea en el pico del pulso.** Menos que antes, pero el canal y las toberas aún tiran a
  amarillo. Dial: `LUZ` en `tools/tenaza-volumenes.py`, o bajar `max_intensity` en la ficha del cliente.
- [ ] **Error de la norma low-poly.** 9,0 % de triángulos nunca visibles (bases de los bloques dentro del casco).
- [ ] **Verlo vivo en el 1-1.** Dado de alta en dev (migración `2026.12.30.3`, 3 en el 1-1); falta confirmarlo en el juego.

### Abisal-12

- [ ] **Dictamen del parecido.** 2.ª versión (cabeza más salida, antenas, almenas, remaches), solo en el
  bestiario. Falta que el usuario la vea.
- [ ] **Ver la cabeza en el juego.** El retrato del bestiario mira desde atrás y el anillo la tapa casi entera
  (asoman una franja y las antenas); la cabeza, las garras y los ojos solo están comprobados en los renders.
- [ ] **Los remaches no se ven.** Pintados en dos hileras, quedan bajo módulos y almenas. Diales: `REMACHE_Y`
  y `REMACHE_RADIO` en `tools/abisal-volumenes.py`.
- [ ] **Las mangueras salen algo cobrizas.** El sol cálido tiñe el acero. Diales: `ACERO` y `ACERO_SOMBRA` en
  `tools/abisal-volumenes.py`.
- [ ] **Detalle que falta frente al concepto.** Los módulos de la panza (no se ven desde arriba). Hay margen:
  2 808 triángulos contra 2 000–4 000.
- [ ] **Sin animación.** Las garras y el cuello piden moverse; hoy solo late la luz.
- [ ] **Error de la norma low-poly.** 9,7 % de triángulos nunca visibles (tapas de piezas enterradas).
- [ ] **Verlo vivo en el 1-1.** Dado de alta en dev (migración `2026.12.30.4`, 3 en el 1-1); falta confirmarlo en el juego.

### Tríada-13

- [ ] **Dictamen del parecido.** 2.ª versión (rebaje y remaches en los marcos, tentáculos en S), solo en el
  bestiario. Falta que el usuario la vea.
- [ ] **Pivote en la caja o en el ojo.** Está en el centro de la caja porque el validador rechaza el otro; así
  el ojo queda 0,21 a proa y al girar se desplaza. Dial: `PIVOTE_EN_OJO` en `tools/triada-volumenes.py`. Si se
  prefiere el ojo, hay que enseñarle la simetría triple a `validar-modelo.py`.
- [ ] **Los remaches casi no se leen en el juego.** En el render sí; a 190 px quedan en un punto tenue. Dial:
  `REMACHE_RADIO` en `tools/triada-volumenes.py`.
- [ ] **Detalle que falta frente al concepto.** Bandas de los acoples y vetas del iris (están, pero no se leen
  a 190 px). Queda margen: 3 002 triángulos contra 2 000–4 000.
- [ ] **Sin animación.** Los tentáculos piden moverse; hoy solo late la luz.
- [ ] **Sin marcadores de cañón.** Tiene seis cañones y los disparos no salen de ellos.
- [ ] **Error de la norma low-poly.** 11,2 % de triángulos nunca visibles (tapas de piezas enterradas).
- [ ] **Verla viva en el 1-1.** Dada de alta en dev (migración `2026.12.30.5`, 3 en el 1-1); falta confirmarlo en el juego.

### Anémona-14

- [ ] **Dictamen del parecido.** 3.ª versión (roseta en volumen y redondeada, núcleo de los bulbos marcado),
  solo en el bestiario. Falta que el usuario la vea.
- [ ] **Sin margen de triángulos.** 3 764 de 4 000: cualquier detalle nuevo en geometría hay que pagarlo
  quitando de otro sitio (bulbos de 8 lados, cilios).
- [ ] **Los pétalos no se funden entre sí.** En el concepto los nervios de pétalos vecinos se unen en la base y
  hacia la boca; aquí cada gota es un lazo suelto que toca al vecino.
- [ ] **Los bulbos no se ven translúcidos.** En el concepto son gotas de cristal con el núcleo dentro; aquí son
  opacos con el núcleo pintado encima.
- [ ] **Los tentáculos de atrás tapan los bulbos diagonales** en el retrato del juego.
- [ ] **Falda de abajo sin detalle.** El concepto tiene pliegues radiales en la vista inferior; aquí es crema liso.
- [ ] **Sin animación.** Tentáculos y bulbos piden esqueleto; hoy solo respira la luz.
- [ ] **Error de la norma low-poly.** 7,6 % de triángulos nunca visibles (tapas de piezas enterradas).
- [ ] **Verla viva en el 1-1.** Dada de alta en dev (migración `2026.12.31.1`, 3 en el 1-1); falta confirmarlo en el juego.

### Prisma-15

- [ ] **Dictamen del parecido.** 2.ª versión (cristal grande en prisma con cincel), solo en el bestiario.
  Falta que el usuario la vea.
- [ ] **Malla enterrada.** 17,1 % de triángulos nunca visibles (norma: 5 %; era 33,6 %): las agujas se siguen
  cruzando cerca del centro. Bajarlo más pide repartirlas sin solape en vez de al azar.
- [ ] **El cristal no es translúcido.** Es opaco con facetas pintadas; el concepto tiene refracción y arcoíris.
- [ ] **Los satélites no flotan ni orbitan.** Van fijos en la malla; piden animación o nodos aparte.
- [ ] **Sin estado de sobrecarga.** El concepto trae una variante violeta; no hay nada en el cliente que la use.
- [ ] **Justo sobre el mínimo de triángulos.** 2 128 contra 2 000–4 000: hay margen de sobra para más detalle.
- [ ] **Verlo vivo en el 1-1.** Dado de alta en dev (migración `2026.12.31.2`, 3 en el 1-1); falta confirmarlo en el juego.

### Geoda-16

- [ ] **Dictamen del parecido.** 3.ª pasada (placas rotas con astillas, cavidad honda, roca gris), solo en el bestiario.
  Falta que el usuario la vea.
- [ ] **La roca no es blanca.** Es gris piedra, para separarla del cristal; aun así quedan caras salmón en
  la sombra de las placas (luz ambiente cálida del juego). El concepto la tiene blanca con grano.
- [ ] **El núcleo flota.** Está a media altura de la cavidad para que la cámara inclinada lo vea; en el
  concepto asienta en el fondo.
- [ ] **Malla enterrada.** 25,4 % de triángulos nunca visibles (norma: 5 %).
- [ ] **Sin estado de furia.** El concepto trae una variante roja; no hay nada en el cliente que la use.
- [ ] **Sin animación.** Solo respira la luz del núcleo, la cavidad y la base de las agujas.
- [ ] **Verla viva en el 1-1.** Dada de alta en dev (migración `2026.12.31.3`, 3 en el 1-1); falta confirmarlo en el juego.

### Égida-17

- [ ] **Dictamen del parecido.** 2.ª pasada (mentón, cuernos anchos, quiebro, boca de propulsor), solo en el
  bestiario. Falta que el usuario la vea.
- [ ] **El mentón no tiene muesca.** Es facetado y lleva su placa blanca, pero falta la muesca central del
  concepto; además queda a proa y la cámara del juego casi no lo enseña.
- [ ] **Bisagras gruesas y simples.** Son un cilindro con banda de oro; faltan los discos concéntricos.
- [ ] **Malla enterrada.** 12,8 % de triángulos nunca visibles (norma: 5 %).
- [ ] **Sin animación.** Los brazos tienen bisagra pero no se mueven; solo respira la luz.
- [ ] **Verla viva en el 1-1.** Dada de alta en dev (migración `2026.12.31.4`, 3 en el 1-1); falta confirmarlo en el juego.

### Monolito-18

- [ ] **Dictamen del parecido.** 2.ª pasada (tiras continuas, antenas, hangar con hueco), solo en el bestiario. Falta que el usuario lo vea.
- [ ] **Las Égidas lo protegen.** Dato de diseño del usuario; no hay nada en el server ni en el cliente que
  lo haga (escolta, aparecer juntos, defenderlo). Falta decidir cómo.
- [ ] **Hangar vacío.** Ya tiene hueco, pero dentro no hay nada: ni los drones del concepto ni interior.
- [ ] **Sin estados.** El concepto trae reposo / impacto / despliegue (la compuerta se abre); aquí la de proa
  está siempre abierta y las otras tres siempre cerradas.
- [ ] **Antenas bajas.** No pueden pasar de la cúpula o el validador rechaza por alto; en el concepto son
  más largas. El relieve fino del blindaje sigue pintado (por tono de placa).
- [ ] **Tamaño.** 230 px provisional: es grande en pantalla; falta decidirlo viéndolo junto a las Égidas.
- [ ] **Malla enterrada.** 20,3 % de triángulos nunca visibles (norma: 5 %).
- [ ] **Verlo vivo en el 1-1.** Alta en dev hecha (migración `2026.12.31.5`, 2 en el mapa, sin escolta);
  falta que el usuario lo vea moverse y pelear, y el tamaño junto a las Égidas.

### Saeta (nave, tres diseños: base, fuego, polar)

`tools/saeta-volumenes.py` · 1.ª versión, una malla y tres pinturas. Falta que el usuario la vea.

- [ ] **Verla en el juego.** Sin alta en el server; colores sin comprobar con la luz del mundo.
- [ ] **Detalle del concepto que falta.** Rejillas a los lados de la cabina, ranuras de las mejillas, facetas del morro, soportes de las placas, tornillos, y el diseño fuego lleva llamas también en las mejillas.
- [ ] **Base azulado.** En el render de Blender el gris sale azulado (albedo frío a propósito para la luz cálida del juego); comprobar en el juego que se lee gris.
- [ ] **Dos cañones por lado, un marcador.** `canon_izq`/`canon_der` van entre las dos bocas de cada barquilla.
- [ ] **Norma low-poly.** 4 triángulos degenerados (la aguja), 2 aristas no-manifold, 10,1 % nunca visibles.

### Ascua (nave, tres diseños: base, fuego, polar)

`tools/ascua-volumenes.py` · 2.ª pasada (hombros, hojas en placas, costilla). En dev desde la migración 2026.12.31.9. Falta que el usuario la vuele.

- [x] **Acero pardo.** Resuelto subiendo el sol del mundo (`tilt` 125 en `lighting.json` del cliente, 31-dic-2026). Manta y Nimbo recapturadas con la luz nueva: bien.
- [ ] **Fuselaje.** Ya tiene hombros y lomo; falta el morro facetado del concepto.
- [ ] **Placas de ala.** Inclinadas, pero sin canto biselado.
- [ ] **Un solo cañón, dos marcadores.** `canon_izq` y `canon_der` están juntos en la boca; falta ver disparando si los dos rayos se leen como uno.
- [ ] **Norma low-poly.** 10 aristas no-manifold, 12,6 % nunca visibles.

### Manta-04 (nave, tres diseños: base, fuego, polar)

`tools/manta-volumenes.py` · 3.ª pasada (pintura y nitidez del horneado). En dev desde la migración 2026.12.31.8. Falta que el usuario la vuele.

- [x] **Plata rosada.** Resuelto con el sol alto del mundo (31-dic-2026): base y polar salen plata fría, sin tocar la textura.
- [ ] **Decidir cómo se eligen los diseños.** Hoy son tres fichas de nave sueltas; el cliente no tiene sistema de diseños.
- [ ] **Forma.** Cuerpo ensanchado (4.ª pasada). Los brazos siguen sin fundirse con él y los motores no tienen el detalle de la lámina (tubos curvos, rejillas modeladas).
- [ ] **Rosas de los vientos.** En el juego miden unos 6 px y casi no se leen.
- [ ] **Norma low-poly.** 16 triángulos degenerados, 8 aristas no-manifold, 13,1 % nunca visibles.

### Nimbo-03 (nave)

- [ ] **Dictamen del parecido.** 2.ª pasada (máscara de proa, rejillas, turbina). Falta que el usuario la vea.
- [ ] **Pilotarla.** Alta en dev hecha (migración `2026.12.31.7`) y activa en las cuentas de dev; falta que
  el usuario la vuele. Sus números son los de la Phoenix: falta decidir su sitio frente a ella.
- [ ] **El cristal es opaco.** Asiento, luces de cabina y reflejo van pintados sobre la cúpula; no hay
  interior ni transparencia.
- [ ] **Proa.** Los brazos de la máscara quedan casi tapados por el aro del cono; en el concepto se ven.
- [ ] **Turbina.** Modelada, pero solo vista en Blender: falta verla en el juego desde popa, con la llama.
- [ ] **Norma low-poly.** 27,7 % de triángulos nunca visibles (norma: 5 %); las aristas no-manifold se fueron al abrir la boca del propulsor.
- [ ] **Tamaño.** 141 px, copiado de la Phoenix.

### Tábano-07

- [ ] **Velocidad 300 o 360.** Se bajó a 300 (migración `2026.12.29.4`) para que la Phoenix lo alcance; queda
  por decidir si se queda ahí.

### Los cuatro

- [ ] **Afinar los números.** Los stats de Tábano, Erizo, Falce, Bastión, Tenaza, Abisal, Tríada, Anémona, Prisma, Geoda, Égida y Monolito son
  provisionales, puestos por escalera de tiempo en matarlos (35 / 40 / 45 / 50 / 55 / 60 / 65 / 70 / 75 / 80 / 85 / 90 s con el
  ION-1). Falta ajustarlos jugando.
- [ ] **Un Abisal mató a TestBot en el autotest.** La primera corrida tras el alta (30-dic) acabó en
  `AUTOTEST TIMEOUT en fase 2` con «Tu nave fue destruida por Abisal-12» en el chat; la repetición pasó con 0
  muertes. Causa sin confirmar: un Abisal pega 20 por segundo y tarda 60 s en caer, así que solo no mata una
  nave de 5 000; o TestBot arrastraba daño de corridas anteriores, o le pegaba más de un bicho. Importa
  porque el autotest caza la presa más cercana y cada especie más dura lo acerca al límite de 190 s.
- [ ] **`dev-run.ps1` se cuelga cuando tiene que arrancar el game server.** El server hereda la salida del
  script y la orden que lo lanzó no vuelve nunca, aunque el autotest termine bien. Pasa con tubería y con
  redirección a archivo. Vive en `mex-orbit-client/tools/dev-run.ps1`.
