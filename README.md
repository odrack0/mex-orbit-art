# mex-orbit-art

La fuente de todo el arte del juego: **cero assets heredados — identidad visual propia desde el vector**.

> **MexOrbit** es nombre temporal del proyecto. Documentación en español.

## Qué es

- **Los archivos fuente** (vectorial: SVG/proyectos de edición) de naves, aliens, drones, items, efectos, mapas/fondos y UI — la base vectorial de naves ya aprobada en fase 0 es el punto de partida del estilo.
- **El pipeline de exportación**: de fuente vectorial a los formatos que `mex-orbit-client` consume (spritesheets/texturas/atlas), reproducible y documentado.
- **La guía de identidad visual**: paleta, estilo, y la iconografía de las 5 familias de nombres del diseño (materiales, legendarios, códigos de equipo, constelaciones, taxonomía alien).

## Qué NO es

- No es el repo de assets *importados* del cliente (eso es salida del pipeline, versionada en `mex-orbit-client`); aquí vive la **fuente**.
- Nada derivado de BigPoint entra a este repo — ni sprites, ni trazas, ni paletas calcadas.

## Organización (propuesta inicial, por definir con el pilar de arte)

```
ships/        # naves (constelaciones)
aliens/       # taxonomía (Vex → Imperator)
items/        # iconografía de equipo, materiales, consumibles
ui/           # design system: componentes, iconos, tipografía
maps/         # fondos y elementos de mapa
fx/           # efectos (láseres, explosiones, recubrimientos)
pipeline/     # scripts de exportación
brand/        # identidad (nota: el nombre del juego es temporal — nada de logos definitivos aún)
```

## Vídeos en bucle -> atlas animado

> **RETIRADO el 1-sep-2026.** El cliente es 3D en los tres niveles de calidad y la malla es el
> único cuerpo de cada entidad: no se hornean PNG de media/baja ni se sacan atlas de vídeo.
> Esta sección queda como historia de cómo se calibró; sus herramientas ya no están en `tools/`.

`tools/video-atlas.py` convierte un vídeo con croma verde en la rejilla de fotogramas que monta el
cliente. El master vive en `source/renders/<Nombre>.mp4`: sin él no se puede reexportar a otros fps
ni a otra resolución.

**La celda se elige por lo que el bicho mide en pantalla** (`screen_size` de su JSON), no copiando la
del anterior. Un Gravit de 124 px en una celda de 384 es triple muestreo que nadie ve y que se paga
entero en VRAM: con 256 cuesta 12,2 MB en vez de 27,6.

| bicho | en pantalla | celda | VRAM |
|---|---|---|---|
| Gravon | 214 px | 384 | 27,6 MB |
| Skarnox | 208 px | 384 | 27,6 MB |
| Ferox | 190 px | 320 | 19,1 MB |
| Mordax | 186 px | 320 | 19,1 MB |
| Vex | 141 px | 256 | 12,2 MB |
| Vexor | 178 px | 320 | 11,7 MB |
| Gravit | 124 px | 256 | 12,2 MB |
| Vorax | 232 px | 128×512 | 12,2 MB |
| caja | 96 px | 192 | 6,9 MB |
| portal | 380 u | 384 | 14,1 MB |
| base | 820 u | 632×1048 | 40,4 MB |

La del Vorax no es cuadrada a propósito: es un gusano de 125×638 y cuadrarlo tiraría el 80% de cada
celda.

**La celda y los fps son el mismo dial, y la base lo enseñó.** El área del atlas es celda × número de
fotogramas, así que subir uno obliga a bajar el otro. La base se dibuja a 820 px de ancho: con 48
fotogramas a 12 fps la celda no pasaba de 320, o sea el render **reducido a la mitad y luego ampliado
2,56×** — contornos deshechos y líneas de panel ilegibles. A 4 fps caben 16 celdas de 632×1048, que es
la resolución completa del render, con una ampliación de 1,30×.

Lo que decide si el cambio sale gratis es **cuánto se mueve el sujeto**, y eso se mide en la salida
del script: triplicar el intervalo entre fotogramas subió el paso normal de 2,25 a 3,00 sobre 255. Un
balanceo lento aguanta pocos fotogramas; un bicho que aletea, no. Mirar ese número antes de bajar los
fps, no después.

Y un límite que conviene tener presente: un sujeto **grande en pantalla y con muchos fotogramas** no
cabe nítido a ningún precio razonable. Dibujar la base a 820 px con 48 fotogramas afilados serían
219 MB. Si hiciera falta esa fluidez, la salida no es el atlas: es **cámara fija en el render y que se
muevan solo las luces**, y entonces el cuerpo va en un PNG nítido y barato y solo la capa emisiva se
anima. Se probó a separarlas de este vídeo restando el mínimo temporal y no salió, porque aquí se
mueve la base entera.

**No todo asset animado es un bucle.** Con `RANGO=ini:fin` se exporta un tramo como **secuencia de un
disparo** y se salta el análisis de bucle entero. Es lo que necesita el portal, que reposa en su
primer fotograma y reproduce el encendido una sola vez al activarlo: ahí no hay costura que cerrar, y
el recorte al mejor cierre le comería justo el final, que es donde el portal se queda.

```
RANGO=0:24 py -3 tools/video-atlas.py source/renders/Portal.mp4 exports/portal-anim.png 12 384
```

El recorte del rango va **antes** de calcular la caja de la unión: encuadrar contando fotogramas que
se van a tirar agranda la caja y encoge al bicho dentro de su celda.

`RANGO` y `SECUENCIA` son **independientes**, aunque nacieran juntas con el portal. El Vexor pliega y
despliega las alas dos veces en sus 4 s: quiere `RANGO=0:25` (media película, misma animación, la
mitad de VRAM) pero **sigue siendo un bucle** y su costura importa. Recortar y no-cerrar son dos
decisiones distintas.

**Antes de exportar entero, mirar si el vídeo se repite.** Medir el salto del fotograma `k` contra el
`0` para todo `k` y buscar el primer valle: si lo hay, ahí está el ciclo real y el resto es VRAM
tirada.

**Y el valle solo cuenta si cierra igual de bien que el vídeo entero.** El Vexor recortaba porque su
valle empataba con el total (0,95 contra 0,99). El Ferox tiene uno que ahorraría 7 MB y no se usa,
porque cierra a 1,49× cuando el entero cierra a 0,5×: un sub-bucle que cierra *peor* no es un ciclo
repetido, es un parecido, y recortar ahí quita movimiento real.

**Y si no hay ciclo, puede que no haga falta.** El vídeo del Vex es una **rampa** —se enciende y
despliega las alas y ahí se queda—, con una costura de 3,9× que ningún recorte arregla. Se reproduce
con vaivén (`"pingpong": true` en su JSON) y el cierre sale perfecto por construcción sin gastar un
fotograma más. Ojo: eso solo vale si el movimiento **no tiene dirección privilegiada**. Los aros del
Gravon tienen rotación neta y al revés se mecerían; un ala que se abre no, porque cerrarse es su
vuelta.

**Antes de exportar, medir el vídeo.** Cuatro vídeos se rechazaron por el mismo tipo de fallo, y los
tres números que los cazan son baratos:

| medida | bueno | rechazado |
|---|---|---|
| deriva del centroide | Gravit 6×2 px · Mordax 0×11 px | Vorax v1: 55×37 px |
| variación de la caja | Gravit 0 px · Mordax 6×32 px | Vorax v1: 70×196 px |
| fondo | croma verde | Gravon v1 negro: el metal oscuro no se separa |
| luz de borde | ninguna | Base v2: el 57% del anillo del objeto llega teal |

El cuarto fue la primera caja de carga, en perspectiva 3/4 con suelo y reflejo — eso no lo caza un
número, lo caza mirar. El contrato de render está en `prompts/README.md`.

La quinta medida es la última en llegar y la aprendió la base: **el croma no debe ILUMINAR al sujeto.**
Si el generador pone luz de rebote verde en el contorno, esa luz está pintada en el arte y ningún
recorte la quita — no es mezcla con el fondo, es iluminación. Se intentó despillar solo el anillo
restando en la dirección del croma y el borde salió **magenta**, porque ahí el verde-azulado del croma
y las tiras de luz cian de la propia base son el mismo píxel. Se mide igual que lo demás: qué
porcentaje del anillo exterior del objeto, **en el vídeo sin tocar**, tiene verde y azul por encima
del rojo.

## Cuánto detalle admite una nave

La Phoenix v1 era un render fotorrealista con suciedad, franjas de peligro y rótulos («POD 749»,
«ORION LOGISTICS»). Se ve magnífica a 512 px y no se ve en el juego, porque **la nave se dibuja a
141 px y el zoom baja hasta 0,1**. Un rótulo de cinco píxeles a esa escala no es detalle: es ruido que
además hierve al moverse.

El criterio no es «menos detalle» a ojo, se mide a tamaño de juego:

| | contraste a 141 px | a 35 px |
|---|---|---|
| Phoenix v1 (fotorreal) | 31,1 | 29,4 |
| Phoenix v2 (limpia) | **43,6** | **42,1** |

Lo que sobrevive al tamaño final es **silueta y contraste de valor**, no la densidad de detalle. La v2
gana un 40% de contraste y a 35 px se sigue leyendo como nave; la v1 a ese tamaño es una mancha parda.
Los cañones de la v2 sobresalen más, y eso también ayuda: ensanchan la silueta, que es lo primero que
lee el ojo de lejos.

La mitad técnica de este mismo problema está en el cliente y es el filtrado de textura — sin mipmaps
el contorno se puntea. Está documentado en el README de `mex-orbit-client`.

## Relieve: mapas de normales (ruta C)

`tools/gen-normal.py` deriva un mapa de normales **del propio render**. Existe porque el arte es
cenital y los sprites rotan, así que su iluminación gira con ellos: el brillo del casco apunta siempre
al mismo sitio *relativo a la nave*, nunca al mismo sitio del mundo, y el ojo lee eso como recorte de
papel. Con el mapa, el shader reilumina contra una luz fija en el mundo y al virar el reflejo **barre**
el casco.

Lo que **no** da: volumen. La silueta sigue plana y no hay escorzo. Es relieve, no perspectiva — la
alternativa que sí da perspectiva es el atlas de rotación, y ese obliga a rehacer el catálogo entero
con un solo ángulo de cámara.

La altura sale de dos fuentes que hacen cosas distintas:

| fuente | qué aporta | por qué así |
|---|---|---|
| silueta | el volumen del cuerpo | la distancia al borde aproxima un casco redondeado; el radio sale de la propia pieza, así que un casco ancho abomba más que una antena |
| luminancia **pasada por alto** | paneles, remaches, greebles | cruda trae cocida la luz del render (un degradado suave), y entonces el mapa cree que la nave es una rampa |

**La fuerza no se pasa a mano: se resuelve** para que la inclinación media de la normal caiga en un
objetivo (30° por defecto). Un factor fijo da un resultado distinto en cada asset —depende del
contraste del render y del tamaño del export— y entonces cada nave se ilumina con una intensidad
distinta sin que nadie sepa por qué. Se ve en las dos Phoenix: la misma inclinación pide fuerza 27,2
en una y 40,9 en la otra.

El defecto conocido de derivar altura de la luminancia es que **lo claro sube**, así que un rótulo
pintado se convierte en un bulto. Con un render de arcilla no pasa —ahí el sombreado *es* la forma—;
con uno sucio y rotulado, sí. Otra razón por la que un render limpio vale más que uno bonito.

La dirección de la luz **no** vive aquí: es una sola para todo el mundo y está en el cliente
(`AssetDefs.LUZ_MUNDO_GRADOS`). Dos objetos con su propia luz se leen como dos recortes pegados.

### Atlas y resolución

Con `ATLAS=colsxfilas` se procesa una rejilla. Cada celda va por su cuenta —la silueta y el paso alto
no pueden cruzar el borde, ahí empieza otro fotograma— pero **la fuerza se resuelve una sola vez para
toda la hoja**: por celda, cada fotograma tendría su propia intensidad y el bicho parpadearía al
animarse.

Con `ESCALA=0.5` el mapa sale a media resolución, y eso no es una concesión: las normales son de
frecuencia más baja que el color, y a tamaño completo **doblarían la VRAM del asset**. A la mitad
cuesta un 25%. Los nueve bichos suman +40 MB y la estación +10.

Media, no menos: bajar a 0,3 ahorraría otros 3 MB por bicho pero cambia el resultado iluminado a
tamaño de juego un **9,9%**, y eso se ve. Medido sobre el Ferox a 190 px, que es lo que mide en
pantalla.

**Los emisivos SÍ necesitan protección, y medirlo en el asset equivocado casi lo oculta.** Medido sobre el Ferox salía un 2%, así que no se escribió: como la altura sale de la
luminancia, las normales derivadas apuntan hacia la luz del propio render y el relieve refuerza el
sombreado que el arte ya traía. Pero el Ferox casi no tiene luz propia. En la caja de carga —tubos de
neón— y en el portal —plasma— la misma cuenta da el negocio entero, y el shader acabó protegiéndolos.

La lección no es sobre emisivos: **un asset no basta para decidir una regla del pipeline.** El que se
elija para medir decide la respuesta.

## El recorte del croma

No es un umbral con desenfoque encima, y dejó de serlo porque la base lo delató. Umbralizar cuantiza
el contorno a píxeles enteros y difuminar después no recupera la forma. El recorte estima un **alfa
continuo** a partir del verdor y luego **desmezcla**: un píxel de borde es `objeto·α + croma·(1−α)`,
así que se le resta lo que puso el croma y se divide por α. El borde sale del color que tiene el
objeto, con su forma real. El *despill* clásico no basta: baja el canal verde, pero lo que el croma
aportó en luminancia se queda dentro y el ribete se ve igual, oscuro en vez de verde.

Un hueco cerrado dentro de la silueta es fondo **si es verde**, y mota si no lo es. Antes se decidía
por tamaño (< 2500 px se rellenaba) y el tamaño nunca fue el criterio: los vanos del aro de la base
miden ~1.400 px y se quedaban dentro, rellenos de croma.

**Y el atlas se sangra.** Godot filtra en bilineal y al filtrar mezcla el RGB de los téxeles vecinos
**sin mirar su alfa**: un téxel transparente que guarde croma verde no es inofensivo por ser
invisible, su color entra en la media y tiñe el borde del de al lado. Por eso cada píxel transparente
recibe el color del píxel opaco más cercano. A 1× casi no se nota; la base se dibuja a más de 1× y
ahí cada téxel del contorno se reparte entre varios píxeles de pantalla.

Se comprueba mirando el verdor del borde opaco del atlas contra el del render sin tocar: si coinciden
(−11,6 contra −12,4 en la base), lo que queda es el arte y no el croma.

## Modelos 3D -> asset de juego: LA RECETA

Lo que pedirle a Meshy, y por qué cada cosa:

| ajuste | valor | por qué |
|---|---|---|
| **Generar** | **sin textura** | Sale el ALTO (1,5–3 M de tris): es la geometría del juego. Va a `crudo/alto/<bicho>.glb`. Lo que Meshy cobra es esto. |
| **Remesh** | **adaptativo, Ultra (~100–120 k)** | Desde el 3-sep-2026 el remesh es el LIENZO de la textura, no la malla del juego (ver «La cadena desde el alto»). El adaptativo pone los triángulos en púas y filos, que es donde la pintura tiene que caer bien; el fijo de 100 k los gasta en placas lisas. Va a `crudo/<bicho>.glb`. |
| Textura | sobre el remesh, una vez | Solo el remesh se texturiza. El alto texturizado se probó (3-sep): miles de islas de UV diminutas, franjas con dientes y menos resolución efectiva; no sirve. |
| Imagen | 3/4, **alas abiertas** | La pose de la imagen es la pose de reposo, y es la única que vas a tener. Se anima hacia adentro, nunca al revés. |
| Visión múltiple | apagado | Necesita vistas laterales que no existen todavía. |
| Texturas | 4096 | Se bajan aquí a 1024 (alta) o 512 (media). |
| Licencia | privada | |

Y la cadena, cuatro comandos (los dos primeros desde el 3-sep-2026, ver «La cadena desde el alto»):

```bash
# alto -> malla del juego (100 k) vestida con la textura del remesh
blender --background --factory-startup --python tools/decimar-y-vestir.py -- \
    source/3d-models/crudo/alto/<bicho>.glb source/3d-models/crudo/<bicho>.glb <tmp>/<bicho>-vestido.glb 100000 2048 0.08

# + el relieve del alto como mapa de normales
blender --background --factory-startup --python tools/hornear-normales.py -- \
    source/3d-models/crudo/alto/<bicho>.glb <tmp>/<bicho>-vestido.glb <tmp>/<bicho>-horneado.glb 2048 0.02 0.1

# -> master normalizado (canal de emision, ganancia, soldadura)
UMBRAL=0.25 blender --background --factory-startup --python tools/normalize-model.py -- \
    <tmp>/<bicho>-horneado.glb source/3d-models/<bicho>.glb 1024 c 1.0 0.0005

# master -> asset de juego con esqueleto
blender --background --factory-startup --python tools/riguear-modelo.py -- \
    source/3d-models/vexor-v3.glb <cliente>/pruebas/vexor.glb 0.30 0.22 0.32 3
```

### Los dos diales, y cuál de los dos importa

Medido con 30 bichos en pantalla, sobre gráficos integrados:

| cambio | qué compra | qué cuesta |
|---|---|---|
| **512 → 1024 de textura** | **mucha nitidez** | 170 → 176 fps (nada) · VRAM 3 → 12 MB |
| 10 k → 31 k triángulos | filos algo más suaves | 135 → 83 fps (−38%) |

**Los polígonos cuestan fps; la textura cuesta VRAM.** Y en un bicho cuyo detalle
vive en el mapa de normales, la textura es donde está el retorno. Por eso el
asset va a 10 k tris con textura de 1024 y no al revés.

> **Superado el 2 y el 3-sep-2026:** con los LOD automáticos del import de Godot los
> triángulos dejaron de costar (30 bichos de 150 k = 30 de 56 k, ver «La cadena desde
> el alto»). Lo de la VRAM sigue en pie: la malla del juego va a 100 k y la textura a 1024.

A 12 MB por especie, los nueve bichos son 108 MB contra los 58 del bestiario en
atlas de hoy. A 512 serían 27 MB. Ahí está el escalón de `quality.gd`: **alta =
1024, media = 512, mismo GLB.**

## Modelos 3D -> asset de juego

`tools/normalize-model.py` convierte lo que devuelve Meshy en algo que el cliente
puede comer. **No es un paso de limpieza opcional: el crudo incumple el contrato
por los cuatro costados** y el primer Vexor lo enseñó de golpe.

**HISTÓRICO (el ejemplo de abajo ya no corre tal cual).** En esta primera pasada
el script todavía decimaba (el tercer argumento era un presupuesto de triángulos):
el crudo de Meshy no traía el remesh resuelto y hacía falta una segunda mano local,
en dos pasos (master de trabajo, luego asset de juego). Desde el 31-ago-2026 el
remesh se resuelve EN Meshy y el decimador salió del script entero — ver «El
remesh vive en Meshy» en las trampas de abajo. El ejemplo se deja porque explica
por qué existe el contrato del script, no como receta vigente.

```bash
# crudo -> master de trabajo
blender --background --factory-startup --python tools/normalize-model.py -- \
    source/3d-models/crudo/vexor-texture.glb source/3d-models/vexor.glb 200000 1024 r

# master -> asset de juego
blender --background --factory-startup --python tools/normalize-model.py -- \
    source/3d-models/vexor.glb <cliente>/pruebas/vexor.glb 15000 512 r
```

| paso | crudo de Meshy | master de trabajo | asset de juego |
|---|---|---|---|
| triángulos | 1 965 610 | 200 000 | **15 000** |
| textura | 2048 | 1024 | **512** |
| peso | 78,2 MB | 7,4 MB | **0,8 MB** |
| VRAM | 48 MB | 16 MB | **4 MB** |

**Los 15 000 valen para el JUEGO y no para mirar de cerca**, y la diferencia
costó una confusión entera. Medido a 700 px con encuadre cerrado:

| tris | cómo se ve de cerca |
|---|---|
| 3,06 M (crudo) | referencia |
| **200 000** | indistinguible del crudo |
| 50 000 | empiezan a asomar las facetas |
| **15 000** | claramente poligonal: filos rectos, vetas dentadas, púas convertidas en esquirlas |

A tamaño de juego —178 px— los 15 000 se leen perfectos y las esquirlas son
subpíxel. **Pero en cuanto el bicho ocupa el triple, se ven.** Por eso el master
de trabajo va a 200 000: no es margen por si acaso, es el presupuesto para
mirarlo.

La primera versión de esta tabla decía que 15 000 eran indistinguibles de dos
millones. Estaba medida sobre el Vexor v1 y **renderizada a 356 px**, donde
cualquier defecto es subpíxel. Dos errores a la vez, y explicaron un rato largo
buscando en Godot un fallo que estaba en la decimación.

Y para comparar: el atlas animado del mismo Vexor cuesta **11,7 MB** y solo sirve
para un rumbo. El modelo cuesta 4 y sirve para todos, más cualquier elevación de
cámara.

### Las cuatro cosas que arregla, y por qué cada una

- **Tumbarlo.** Meshy lee la imagen como un póster y devuelve el modelo de pie,
  con el largo en Z. Al tumbarlo −90° en X el largo pasa a +Y, que al exportar a
  glTF es −Z, que es el «adelante» de Godot: la proa acaba mirando donde debe sin
  tocar nada más. **El paso es idempotente** — mira la caja y solo rota si el alto
  es la dimensión mayor, porque el script también se corre sobre su propia salida
  y rotar a ciegas ponía el master de pie otra vez.
- **Pivote al centro.** El giro es sobre el origen; descentrado, el bicho orbita
  en vez de virar. No se ve en una captura fija, aparece en cuanto gira.
- **Decimar y bajar texturas.** Ver la tabla.
- **Emisión.** Meshy pinta las vetas y los núcleos en el albedo y deja
  `emissiveFactor` a cero: se ve rojo, pero no es luz. Se derivan por dominancia
  de canal —la misma heurística que `extract-emissive.py`— pero **una sola vez,
  horneada en su textura**, en vez de adivinarla en cada render. En el Vexor el
  22% de la textura emite, y son sus dos núcleos.

### Qué se versiona y qué no

`source/3d-models/crudo/` está **ignorado**: son 78 MB por modelo, diez veces el
archivo más grande de este repo, y git no olvida. Lo que se versiona es el master
de trabajo, del que se re-exporta a cualquier presupuesto. Los dos millones de
triángulos no hacen falta para nada; si alguna vez hicieran, se regeneran desde
Meshy igual que se regeneraría un vídeo.

**Un modelo se valida antes de normalizarlo**, con
`mex-orbit-testing/assets/validar-modelo.py`.

### Elegir la pose: `tools/frames-de-video.py`

Meshy congela **una** pose, la de la imagen que le des, y no hay forma de sacarle
un rango de movimiento. El primer Vexor se generó desde un fotograma con las alas
pegadas al cuerpo, y por eso salió una concha donde el ala y el flanco son la
misma superficie: no hay nada que abrir, y la animación se queda en doblar un
filo.

De ahí la regla, que es lo contrario de lo intuitivo:

> **Modela en la pose más EXTENDIDA y anima hacia adentro.** Un hueso o una clave
> de forma siempre pueden juntar geometría; ninguno puede inventar superficie que
> no se modeló.

```bash
py -3 tools/frames-de-video.py source/renders/Vexor.mp4 source/frames/Vexor 24
```

Saca los fotogramas ya sin croma, todos en el **mismo lienzo cuadrado** —si cada
uno se recortara a su caja, el bicho cambiaría de tamaño entre poses y Meshy
recibiría dos escalas distintas— y **mide el ancho de la silueta** para decir cuál
es el más abierto y cuál el más cerrado. Es el mismo criterio con el que se
encontró la bisagra en la malla, aplicado al vídeo.

En el Vexor: 96 fotogramas, silueta de 695 a 1147 px (un recorrido del 39%),
**f029 el más abierto y f052 el más cerrado**. Y en f029 se ve el fondo entre los
dedos del ala y el cuerpo, que es exactamente la separación que obliga a Meshy a
modelar volúmenes distintos.

Los fotogramas **no se versionan**: se regeneran del `.mp4`, que sí está en git.

### Partir y animar: `partir-en-piezas.py` + rotación de nodos

**Este es el camino bueno.** `animar-alas.py`, más abajo, quedó como referencia
histórica: funciona, pero cuesta tres veces más.

```bash
blender --background --factory-startup --python tools/partir-en-piezas.py -- \
    <entrada.glb> <salida.glb> 0.30 vexor
```

Meshy nunca entrega una cáscara limpia: son cientos de trozos solapados (431 en el
Vexor v1, 1340 en el v2). Eso, que parece un defecto, es la salida — cada trozo se
asigna **entero** a cuerpo, `ala_izq` o `ala_der` según dónde caiga su centro.
Nada se corta, así que no hay agujeros ni interiores huecos, y las UV sobreviven.
La opción «Dividir» de Meshy sobra, y menos mal: entrega las piezas sin textura y
solo deja texturizar el modelo entero.

Y **el movimiento no va en el GLB.** El cliente ya mueve el pulso, la ondulación y
los anillos desde `_process`; plegar un ala es lo mismo, dos rotaciones:

```gdscript
ala_izq.rotation.y = -ang
ala_der.rotation.y =  ang
```

Medido con 150 bichos plegando alas: **149,8 fps por nodos contra 48,4 por clave
de forma**, y solo un 4% por debajo del modelo quieto. Un nodo rotado es una
matriz; una clave de forma son deltas por vértice.

`tools/animar-nodos.py` existe para cuando haga falta una animación *authorada*
dentro del GLB, y documenta dos trampas del exportador que costaron dos pasadas:
hay que poner `rotation_mode = "XYZ"` (el importador deja los objetos en
cuaternión y el exportador tira la animación entera sin avisar), y cada pieza con
su propia Action sale como una animación **separada**.

**Partir por RADIO: `partir-centro.py` (1-sep-2026).** El portal necesita que el vórtice
aparezca y gire y el aro se quede quieto, y Meshy lo entrega en un solo objeto. Es el mismo
principio de `partir-en-piezas.py` —repartir **islas enteras** (trozos conectados por aristas),
sin cortar nada— con otro criterio: una isla va al centro si su vértice más interior queda por
debajo de un radio, medido en el plano del disco (los dos ejes anchos; el fino es la normal).

```bash
blender --background --factory-startup --python tools/partir-centro.py -- \
    source/3d-models/portal.glb <cliente>/assets/world/portal.glb 0.52
```

La primera versión **cortaba triángulos** por su centroide (r 0,56) y el borde interior del aro
salió en dientes de sierra (reportado en vivo): el disco del vórtice entra por debajo del anillo
hasta r 0,65 con triángulos largos y planos —292 cruzaban el corte, de r 0,40 a 0,65— y partirlos
por la mitad repartía cada uno entre las dos piezas. Repartir islas enteras por su radio mínimo
tampoco bastó (tres rondas en vivo): el disco no es solo «lo que entra por debajo de r 0,52».
**Todo se midió en la malla** (1018 islas) y el reparto quedó en cinco criterios, en este orden:

1. **Radio**: la isla entra por debajo de `RADIO` (0,52) → centro. 94 islas. El aro empieza en
   r 0,56 (salta ×5 en el histograma radial) y ninguna isla suya baja de 0,52.
2. **Losa**: el disco es una lámina fina a altura fija —se mide de los vértices de las islas del
   criterio 1 casi planas, percentiles 2–98 ± 0,004: z +0,000..+0,041— y sus islas siguen por
   debajo del anillo hasta r 0,66. Una isla que empieza entre `RADIO` y `LABIO` (0,62) pero vive
   entera en la losa es disco, no anillo (el anillo baja a z −0,03/−0,09 en esa franja). 18 islas.
   Con min/max en vez de percentiles la losa bajaba a −0,013 y se llevaba el suelo del anillo.
3. **Astillas de isla**: 1–3 triángulos que cruzan más de 0,10 de radio por la cara superior
   (z +0,109), basura del remesh que con el disco escondido se ve como pinchos. 13 islas.
4. **Islas mixtas, triángulo a triángulo**: la pared interior del aro viene fusionada con trozos
   del disco (islas de r 0,53–0,70 con z −0,06..+0,03). Dentro de ellas va al centro cada
   triángulo con la firma del disco: plano, los tres vértices en la losa, entra por debajo de
   `LABIO`. Corta por donde el disco toca la pared, no por un círculo; la pared no es plana y se
   queda. 433 triángulos.
5. **Largo**: en el anillo ningún triángulo legítimo cruza más de ~0,03 de radio (p95 de la pared
   interior 0,02–0,03); uno que cruza `LARGO` (0,06) o más por dentro del labio es astilla
   (medidas: 0,07 a 0,39). 7 triángulos — los últimos que asomaban.

`INFORME=1` imprime lo que queda del aro por dentro del labio, isla por isla, con planitud, z y
largo: es como se afinaron los criterios, no a ojo. Salen `aro` (36 544 tris) y `centro` (4 176)
con el mismo material; el cliente busca el hijo `centro` y le pone el giro y la aparición
(`portal_node.gd`).

### Animación por clave de forma: `tools/animar-alas.py`

Meshy da malla estática. Las alas se pliegan con una **clave de forma**, no con
esqueleto: un armature pide modo edición y pintar pesos, y los operadores de modo
fallan en silencio con `--background`. Una clave de forma es dato puro, glTF la
exporta como morph target y Godot la reproduce.

```bash
blender --background --factory-startup --python tools/animar-alas.py -- \
    <cliente>/pruebas/vexor.glb <cliente>/pruebas/vexor-anim.glb 0.26 0.30 42 1 26
```

**La bisagra se mide, no se estima.** En el Vexor el ancho salta de 0,512 a 1,102
en t=0,75: ahí acaban las placas del tórax y empiezan las alas, o sea |x| ≈ 0,26.
Y el mismo perfil confirma el `from: 0.68` de `undulate` medido en el sprite 2D —
el ancho cae de 0,968 a 0,619 en t≈0,28, que es el mismo sitio. **El modelo y el
sprite coinciden en dónde acaba el tórax.**

El pliegue no es rígido: el peso va de 0 en la bisagra a 1 una banda más afuera,
así que el ala se *dobla* en vez de girar en bloque, y de paso no deja arruga dura
en la unión. 26 fotogramas, un ciclo, y **el bucle cierra por construcción** — el
último fotograma repite el primero. Toda la maquinaria de medir la costura y
buscar el valle se cae con esto.

Y sale gratis algo que en 2D costó trabajo: las vetas emisivas se pliegan con las
placas. En el sprite eso obligó a que `undulate` y `undulate_add` compartieran un
include; aquí la emisión es un material de la misma malla y no puede
desincronizarse.

**El precio de la clave de forma está medido, y no es en peso sino en dibujo.**
Cuesta 0,3 MB sobre el asset de juego, pero con 150 instancias en pantalla el
mero hecho de que la malla tenga morph target baja de 190 a 113 fps *sin
reproducir nada*. A población real (20–30 bichos) el coste es del 17–22% y el
suelo se queda en 109 fps. Si algún día hicieran falta 150 bichos animados a la
vez, la salida es esqueleto: unas pocas matrices en vez de deltas por vértice.

### Lo que el pipeline de modelos NO resuelve

El **abdomen que ondula** no se hornea. `undulate` es continuo y reacciona al
estado (`idle: 0.5` es cuánto se menea parado), así que en 3D pasa a ser un vertex
shader o un hueso movido por código — nunca keyframes, que lo congelarían.

Y el **pulso emisivo** tampoco: es luz, no geometría. Pero gana algo al mudarse.
Hoy corre en su propio reloj (`speed: 3.2` → periodo 1,96 s) al lado de un ciclo
de alas de 2,17 s: se separan del todo cada ~21 s, así que el destello *no* está
sincronizado con el aleteo aunque lo parezca. Con la animación en el GLB, el
shader puede leer su fase y entonces el destello cae en el aleteo por
construcción.

## Relación con otros repos

| Repo | Relación |
|---|---|
| `mex-orbit-client` | Consumidor de las exportaciones |
| `mex-orbit-docs` | El pilar 05-arte define la dirección; aquí se ejecuta |
| `mex-orbit-testing` | Valida los assets antes y después: `validar-video.py`, `validar-modelo.py` |

## Estado

Repo recién creado.


### El halo horneado: por qué media lleva glow dentro del PNG

> **RETIRADO el 1-sep-2026.** El cliente es 3D en los tres niveles de calidad y la malla es el
> único cuerpo de cada entidad: no se hornean PNG de media/baja ni se sacan atlas de vídeo.
> Esta sección queda como historia de cómo se calibró; sus herramientas ya no están en `tools/`.

En calidad **alta** el brillo del rojo lo hace el `Environment` del `SubViewport`
con `glow_enabled`: lo que pasa de 1 se **derrama** a los píxeles vecinos. En
**media** no hay entorno, hay un PNG — y sin halo horneado el resultado no era
más oscuro, era **de otro carácter**: mismo brillo medio, pero media con
manchones planos reventados y alta con el rojo vivo y halo.

Medido sobre el mismo bicho (rojo medio del píxel y % de píxeles por encima de
0,8, recortando a 1 en los dos lados porque es lo que la pantalla da):

| | rojo medio | reventados |
|---|---|---|
| media, antes | 0,370 | 19,1 % |
| **media, con halo horneado** | **0,373** | **10,1 %** |
| alta con glow (la referencia) | 0,377 | 8,7 % |

El 1,4 % que queda es diferencia de **encuadre** entre las dos imágenes, no de
acabado: la silueta de media ocupa 98 687 px y la de alta 79 200. Afinar más sería
perseguir ruido de la propia medición.

**Los cuatro diales** (`GLOW_*` en `hornear-sprite.py`, todos con variable de
entorno del mismo nombre para poder barrerlos sin editar):

| dial | valor | qué hace |
|---|---|---|
| `GLOW_NUCLEO` | 0,09 | atenúa el núcleo. El horneado sale **más caliente** que la emisión de Godot al mismo pulso; sin bajarlo, media revienta el doble |
| `GLOW_UMBRAL` | 0,25 | desde dónde brilla, sobre el color **premultiplicado** |
| `GLOW_RADIO` | 0,06 | cuánto se extiende, en fracción del lado |
| `GLOW_FUERZA` | 1,8 | cuánto se devuelve como halo |

Tres cosas que costaron una pasada cada una y no son obvias:

- **El halo sale de la emisión original y el núcleo se atenúa después.** Al revés,
  bajar el núcleo dejaba la imagen por debajo del umbral y el halo desaparecía.
  Es además lo físico: un bloom reparte energía, no la quita.
- **El alfa tiene que crecer con el halo.** Cae fuera de la silueta, donde el
  render trae alfa 0, y el cliente monta esta capa en blend **aditivo**, que
  multiplica por alfa. Sin devolvérselo, el halo se multiplica por cero.
- **La ruta de salida se pasa a absoluta.** Blender resuelve un `render.filepath`
  relativo contra su propia ruta base, no contra el directorio de lanzamiento: con
  `exports/horno` el render se fue a un sitio fantasma, el script dijo que había
  horneado y los PNG se quedaron igual. Sin error ninguno.


### Los diales son POR BICHO, no del pipeline

> **RETIRADO el 1-sep-2026.** El cliente es 3D en los tres niveles de calidad y la malla es el
> único cuerpo de cada entidad: no se hornean PNG de media/baja ni se sacan atlas de vídeo.
> Esta sección queda como historia de cómo se calibró; sus herramientas ya no están en `tools/`.

Los valores por defecto de `hornear-sprite.py` y las bisagras de `riguear-modelo.py`
se calibraron con el Vexor. **No se heredan**: cada bicho se mide. El Vex lo dejó
claro — es más largo que ancho, al revés que el Vexor, y emite en un solo ojo en
vez de en toda la superficie.

| | Vexor | Vex | Ferox | Skarnox |
|---|---|---|---|---|
| caja (ancho × largo × alto) | 1,911 × 1,611 × 0,590 | 1,526 × 1,916 × 0,548 | 1,071 × 1,903 × 0,567 | 1,906 × 1,786 × 1,353 — **bola achatada** |
| triángulos | 10 254 (remesh ya al presupuesto) | 12 000 (crudo a 31 148, decimado) | 12 000 (crudo a 31 181, decimado) | 10 150 (remesh ya al presupuesto) |
| `BISAGRA` / `BANDA` del ala | 0,30 / 0,22 | **0,18 / 0,16** | **0,24 / 0,14** | sin alas (3,0) |
| `COLA_DESDE` | 0,32 | **0,24** | **0,28** | 0 — sin cola |
| `CUERNO_DESDE` | 0,13 | 0,12 | **0 — sin cuernos** | 0 — solo raíz |
| `GLOW_NUCLEO` | 0,09 | **0,22** | 0,09 | 0,09 |
| `GLOW_UMBRAL` | 0,25 | 0,25 | 0,25 | **0,05** |
| `GLOW_RADIO` / `GLOW_FUERZA` | 0,06 / 1,8 | **0,09 / 3,8** | 0,06 / 1,8 | **0,20 / 0,9** |
| `HORNO_SOL` / `HORNO_AMBIENTE` | 1,08 / 0,30 | 0,80 / 0,18 | 1,28 / 0,50 | 1,28 / 0,40 |
| ganancia de emisión | 1,0 | 1,0 | 1,0 | **2,0** |
| emisión derivada | 38-47 % de la textura | 16,5 % | 5,4 % real (ver abajo) | grietas + núcleo, p99 0,54 |
| `cuernos_grados` (cliente) | 14 | **0 — no se lee** | — | — |

Cómo se sacó cada uno:

- **Las bisagras, del perfil de la malla.** El ancho por banda de Y da el salto:
  en el Vex, `|X|` p95 pasa de 0,101 a 0,749 entre Y −0,599 y −0,479, así que ahí
  empiezan las alas y ahí acaba la cola (`COLA_DESDE` = 0,24 del largo).
- **`GLOW_*`, barriendo contra la medición.** El Vex emite en un solo ojo, así que
  subir el núcleo casi no mueve la media (0,09 → 0,22 solo dio 0,201 → 0,205): la
  palanca es el halo. Con radio 0,09 y fuerza 3,8 media queda en **0,231** contra
  los **0,233** de alta.
- **`cuernos_grados` = 0 porque se midió.** A 35° el cuerno del Vex desplaza su
  centroide **0,51 px** contra los 2,28 del Vexor, y a su tamaño real de 141 px la
  pose y el reposo son indistinguibles. Sus cuernos son más verticales: el giro no
  cambia la silueta. Animar lo que no se ve es gastar por nada.
- **El Ferox y la cobertura que asusta sin razón.** `normalize-model.py` reporta
  que con canal `r` emite el **80,6 %** de su textura — huele a la trampa de la
  estación (encender el casco entero), pero medido no lo es: el marfil del cuerpo
  es apenas r-dominante (máscara ~0,04, emisiva resultante ~0,02) y los acentos
  reales —ojos y vetas rojas, albedo 0,72/0,19/0,21— son el **5,4 %** por encima
  de 0,35 con p99 de 0,62. La cifra de cobertura sola no dice nada: hay que mirar
  la **distribución** de la máscara antes de tocar el canal o la ganancia. Con los
  `GLOW_*` por defecto media homologa sin tocar nada: rojo medio 0,464 contra
  0,474 de alta con glow al pico del pulso.
- **Sus cuchillas son las alas, y la bisagra tiene el valle en |X| 0,22–0,26**: el
  cuerpo acaba en 0,20 y el lóbulo de la cuchilla va de 0,26 a 0,54. En el cliente
  van a **30° en el eje 1** (a +30 se pliegan al cuerpo, a −30 se abren en abanico,
  sin cruzarse; cada extremo cambia la silueta un 30 % a 190 px) y la cola a
  **12° en el eje 2** (el 0 no la mueve: 0,4 % de silueta).
- **El Skarnox es una bola y su palanca de horno es el UMBRAL.** Ni la geometría ni
  la concentración de la máscara delatan el cráter (radios 0,865–0,909, concentración
  0,07): se localizó **rendiendo las seis vistas** — miraba a −Y, y el tumbado
  estándar de −90 en X lo deja en el alto. Ojo: el eje «fino» de su caja (1,873 en Y,
  un 1,5 % menor) es ruido — el tumbado acertó de casualidad; en una bola la
  orientación se dice y se verifica con render. Y en el horno, `GLOW_NUCLEO`/`FUERZA`
  no movían la media (0,196 → 0,201 con núcleo ×2,4: puntos calientes, no derrame)
  porque `GLOW_UMBRAL=0,25` está por encima de lo que las grietas rinden **a pulso 1**
  — el halo se calcula antes de multiplicar por el pico del pulso, mientras el bloom
  de alta ve la emisión ya multiplicada. Y cuando la lava pidió más color, la
  palanca fue la **ganancia de emisión en el normalizador** (1,0 → 2,0): doblar la
  fuente obligó a bajar la fuerza del halo de 4,2 a **2,0** — el halo pertenece a
  la pareja modelo+emisiva, igual que `HORNO_AMBIENTE` pertenece a la pareja
  modelo+textura en la Phoenix. Cada retexturizado lo volvió a demostrar: el v2
  (p99 0,671 contra 0,537) bajó la fuerza de 2,0 a 1,2, y el v3 (p99 0,749, el
  vigente, ya bajo la luz nueva del mundo) la dejó en **0,9** — media 0,450
  contra 0,450 de alta con glow al pico (pulse 2,6), clavado. Desde el v2 ya no
  es bola perfecta (alto 1,353): entra «ya en el plano» con eje fino real y las
  seis vistas confirman el cráter al alto sin girar nada. El resto
  de su intensidad vive en el JSON: suelo del pulso en 1,2 (la lava no se apaga),
  el pase de `lava` que viaja (solo de alta), y desde ago-2026 el bloque **`luz`**
  — la excepción por bicho a la luz del mundo: existe el bloque **`luz`**
  del JSON — la excepción por bicho a la luz del mundo, hoy SIN USUARIOS: se
  barrió en el Skarnox (0/0 → 0,15 → 0,20 → 0,25 → 0,50), el Vexor (50 %) y la
  Phoenix (65 %) y se decidió volver al mundo para todos. Si se retoma: el horno
  espeja la luz del bicho (sol × su factor axial), el halo SUBE cuanta menos luz
  exterior haya (el derrame del glow pesa más sobre base oscura), y el bicho se
  mira junto a un vecino normal.

### Naves: los anclajes de motores y cañones

Una nave necesita dos cosas que un bicho no: por dónde escupen los motores y por
dónde sale el láser. En 2D son puntos en píxeles de la textura y funcionan porque
las llamas cuelgan del sprite y giran con él. **En 3D el sprite ya no gira** —gira
el modelo dentro del viewport— así que unas coordenadas de textura se quedarían
clavadas en pantalla mientras la nave da la vuelta.

`tools/marcar-anclajes.py` mete en el GLB nodos vacíos `tobera_1..N` y
`canon_izq`/`canon_der` con su posición **en unidades del modelo**, que es lo único
que sobrevive a un cambio de encuadre. Es la convención que `validar-modelo.py` ya
comprobaba desde antes de que existiera la herramienta.

```bash
blender --background --factory-startup --python tools/marcar-anclajes.py -- \
    source/3d-models/phoenix.glb <cliente>/assets/ships/phoenix.glb 0.09 0.75 60 4
```

Las posiciones se **miden**: de cada tobera se toma su punto más trasero (la llama
sale de la boca, no del centro de masa) y de cada cañón la punta delantera (un
cañón es un tubo). Medido en el Phoenix: toberas en X −0,262 / −0,125 / +0,125 /
+0,258, que en proporción son los mismos cuatro motores que el JSON 2D tenía en
−58 / −25 / 24 / 57.

**El número de toberas se pasa como argumento** y no se adivina. Contarlas por los
valles del histograma falló dos veces: el valle entre la tobera de fuera y la de
dentro de cada lado tiene 129 vértices contra una media de 164, así que el Phoenix
salía con 2. Con el número dado se usa la **simetría** de la nave —partir por el
centro y cada lado en dos— y solo se aceptan cortes que dejen los dos lados con
tamaño suficiente; sin esa condición el corte se va a los bins del borde, donde
por construcción hay pocos vértices, y el grupo no llega a partirse.


### El horno también tiene luz, y ahora ESPEJA la del cliente

> **RETIRADO el 1-sep-2026.** El cliente es 3D en los tres niveles de calidad y la malla es el
> único cuerpo de cada entidad: no se hornean PNG de media/baja ni se sacan atlas de vídeo.
> Esta sección queda como historia de cómo se calibró; sus herramientas ya no están en `tools/`.

**Desde el cambio de luz del mundo (ago-2026)** el horno replica el rig del
cliente (`AssetDefs.ambiente_mundo`): fondo del color del ambiente (azul grisáceo
0,35/0,40/0,55 — antes el nodo Background se quedaba en el gris 0,05 por defecto
de Blender y la fuerza multiplicaba casi-nada, por eso los valores viejos parecen
de otra escala), **la curva FILMIC exacta de Godot sobre el pase BASE**
(`HORNO_FILMIC`, encendida por defecto: el filmic con blanco 1 levanta los medios
0,5 → 0,69, y sin ella perseguir la diferencia con ambiente lavaba el contraste
sin llegar), y defaults `HORNO_SOL=1.28` / `HORNO_AMBIENTE=0.5` (eran 1.6/0.65 con
el sol blanco 1.0; con el sol cian a 0.8 el axial escala a 0.8×1.6=1.28 y el ambiente
sigue al del cliente, 0.5) — el sol del sprite es axial y el del cliente rasante a −54°.

Calibrado por bicho contra `medir_emision.tscn` (media / alta, al pico del pulso).
**Recalibrado ago-2026 al PUERTO DEL LEGACY** (mundo pasa a sol cian 0xA3FFFF a 0.8 y
ambiente naranja 0xFF855C a 0.5): el sol cian baja el rojo de la cara iluminada de
alta y el ambiente naranja (rojo 1.0, contra el 0.35 del azul viejo) lo sube en la
base de media, asi que `HORNO_AMBIENTE` bajo mucho en todos. El sol se escalo por la
energia (x0.8) y el ambiente se re-barrio contra `medir_emision`:

| | `HORNO_SOL` | `HORNO_AMBIENTE` | media | alta |
|---|---|---|---|---|
| Vexor | 1,08 | 0,30 | 0,463 | 0,451 |
| Vex | 0,80 | 0,18 | 0,252 | 0,248 |
| Vorax | 0,80 | 0,23 | 0,230 | 0,222 |
| Ferox | 1,28 | 0,50 | 0,681 | 0,648 |
| Skarnox | 1,28 | 0,40 | 0,458 | 0,438 |
| Phoenix | 1,28 | **0,15** | 0,265 | 0,260 |

Los valores VIEJOS (luz blanca): Vexor 1,35/0,65 · Vex 1,0/0,45 · Vorax 1,0/0,55 ·
Ferox 1,6/0,65 · Skarnox 1,6/0,65 · Phoenix 1,6/0,35. El halo (`GLOW_*`) NO cambio:
es la forma de la emision, independiente de la luz del mundo.

**Para un metal el ambiente va al revés que antes.** Un metal casi no tiene
difuso: devuelve lo que hay alrededor. En la era del fondo gris-0,05 la Phoenix
necesitaba `HORNO_AMBIENTE=1.7` para no salir negra; con el fondo ya del color
del ambiente real refleja de sobra y el dial baja a **0,35** — menos que un
bicho, porque en Godot el metal ni siquiera ve el ambiente de color (no hay
mapa de reflexión) y en Blender sí. El dial sigue siendo de la **pareja
modelo+textura** y se recalibra con cada cambio de cualquiera de los dos.
Y ojo: homologar es parecerse al modelo en alta, no al PNG que había antes.

**La ESTACIÓN es el caso extremo de todo lo anterior**, y estrenó dos diales:
`HORNO_ELEVACION=30` (la cámara oblicua del cliente, con el encuadre de
`extension_vista` — las ocho esquinas proyectadas, no la huella) y
`HORNO_LUZ=mundo` (no rota, así que la regla de la luz axial no aplica y lleva
el sol direccional real, azimut 315 y elevación −54, `HORNO_SOL=0.8` = el sol del
cliente 1:1, no el axial ×1.6). Su casco es metálico por textura, así que el ambiente
le baja hasta **0,15** — con más, media salía mucho más clara que alta. El halo va apagado (`GLOW_FUERZA=0`, igual que su
`glow: false` de alta) y `GLOW_NUCLEO=3.0` hace de ganancia: cuece en la capa
emisiva el `emision: 3.0` del modelo, porque el pulso 2D no lo multiplica.
Homologado en el juego contra alta: 0,0749 contra 0,0809 en el mismo recorte.
Su atlas de video queda como respaldo con la luz vieja: solo se monta si el
GLB no carga.

## El catálogo entero por la cadena solo-malla (1-sep-2026)

El usuario reexportó de Meshy los once crudos (remesh + retexturizado) el mismo día en que el
cliente pasó a «todo 3D» y la malla quedó como único cuerpo. Entraron los once; estos son los
diales con los que salió cada uno, para que la próxima vuelta no vuelva a medir lo que ya está medido:

| | canal | `UMBRAL` | tris | tumbado | rig | nota |
|---|---|---|---|---|---|---|
| Vex | r | — | 10 434 | −90 X | alas 0,18/0,16 · cola 0,24 · cuernos | igual que antes |
| Vexor | r | — | 9 802 | −90 X | alas 0,30/0,22 · cola 0,32 · cuernos | 47,9 % emite (38–47 % antes) |
| Vorax | c | — | 10 194 | −90 X | RADIAL=8 (36, 82, 102, 122, 146, 188, 286, 342°) | mismos ángulos que la v1: misma forma |
| Ferox | r | — | 10 386 | −90 X | alas 0,24/0,14 · cola 0,28 · sin cuernos | 90,4 % «emite» — la cobertura benigna de siempre |
| Phoenix | r | — | **101 860** | −90 X | 6 toberas en anillo `x@z` (rebanada **0,06**: a 0,10 se pegan de dos en dos) · 2 cañones | bocas encendidas 80F0FF 0,6/0,25/0,5 |
| Gravit | r | — | **30 422** | −90 X | ninguno (disco, perfil sin lóbulos) | |
| Gravon | r | — | **42 606** | −90 X | ninguno (disco) | trae normal y MR propios |
| Mordax | r | **0,3** | **104 194** | −90 X | ninguno (bola) | cuerpo rojo oscuro con venas: sin umbral emitía el 99,9 %; con 0,3 el 9,5 % |
| Skarn | r | — | **9 884** (2-sep: remesh de Meshy a 4,9 k quads + `hornear-normales.py` desde el alto de 3 032 364; antes 104 424, y a 19 177 se veía igual) | +90 Y +90 Z (eje fino X) | ninguno (bola) | orientación verificada con `repro_orientation`; en el bestiario no se distingue del de 104 k |
| ACI-01 (nombre TEMPORAL; nació como Drony) | c con `UMBRAL=0.25 LIMPIAR=3 PLANO=1` (v4 Tripo: cian saturado, 5,9 % en bruto → 4,4 % limpio, p99 0,82; emisión uniforme (0, 0,80, 0,82)) | — | **13 686** (v4, 3-sep noche: modelo PULIDO de Tripo, cadena corta; las v2/v3 de Meshy tenían 20 846) | `TUMBAR=0` (esfera 0,962 × 0,996 × 1,000: el tumbado automático elige un eje al azar) | ninguno | ojo en +Z del GLB = popa horizontal = mirando a la cámara (lo elegido para este bicho desde la v2): `orientation` a cero; migración BD 2026.09.02.2 |
| ACI-02 (nombre temporal) | c con `UMBRAL=0.25` y ganancia 2,5 (ojo y ventanillas cian pálido: 0,7 % de la textura, p99 0,08) | — | **12 739** (2-sep: remesh + `hornear-normales.py` desde el alto de 1 957 548) | ya en el plano (platillo con tentáculos colgando) | radial COLGANTE: `RADIAL=4 RADIAL_DESDE=0.30 RADIAL_ARCO=22 RADIAL_Z_DESDE=-0.33 RADIAL_Z_HASTA=-0.52` → `brazo_1..4` (218–299 verts cada uno, suma 1,0) | ojo principal en la cara +Z → `orientation.yaw: 180`; migración BD 2026.09.02.3 |
| ACI-02 (nombre temporal) | c con `UMBRAL=0.25` y ganancia 2,5 (v2: el cian vuelve pálido, 0,7 % de la textura, p99 0,12) | — | **58 106** (v2, 2-sep noche: remesh + `hornear-normales.py` desde el alto de 1 881 202; **cuatro veces el presupuesto**, pide remesh a 6–7 k quads) | ya en el plano (platillo con tentáculos colgando) | radial COLGANTE: `RADIAL=4 RADIAL_DESDE=0.30 RADIAL_ARCO=22 RADIAL_Z_DESDE=-0.35 RADIAL_Z_HASTA=-0.52` → `brazo_1..4` (384–1094 verts, suma 1,0) | ojo hacia la cámara con `yaw 0` (a proa sería 180); migración BD 2026.09.02.3 |
| ACI-03 (nombre temporal) | c con `UMBRAL=0.25` (3,7 % de la textura traspasada, cian saturado de serie) | — | **99 992** (v3, 3-sep: `decimar-y-vestir.py` desde el alto de 1 940 772, vestido con el remesh Ultra de 121 110; primer caso de la cadena nueva) | ya en el plano (media luna, alto 32 %) | ninguno | ojo en la cápsula del vértice, cara +X → `orientation.yaw: 270` (los brazos de la U quedan atrás); migración BD 2026.09.02.4 |
| ACI-04 (nombre temporal) | c con `UMBRAL=0.25` (ojo y franjas cian saturado: 1,5 % de la textura, p99 0,91) | — | **19 295** (2-sep: remesh + `hornear-normales.py` desde el alto de 1 947 890; por encima de 15 k, pide remesh a 6–7 k quads si aparece en grupo) | ya en el plano (esfera, alto 82 %) | CUERNOS = las MANOS: `GIRO_Z=180 CUERNO_X_MIN=0.30` con `3.0 0.10 0 0 0.15 0.05` (161/153 verts: solo las puntas de las tenazas; la primera versión las montó como alas y movía el brazo entero) | ojo y franjas en la cara +Z; la malla del cliente va girada 180 en el rig, así que el JSON no lleva yaw; pinza eje 1 (medido con `repro_bone_axis`: el 2 casi no la mueve); migración BD 2026.09.02.5 |
| ACI-04 (nombre temporal) | c con `UMBRAL=0.25` (ojo y franjas cian saturado: 1,8 % de la textura, p99 0,95) | — | **78 751** (v3, 2-sep noche: remesh + `hornear-normales.py` desde el alto de 1 882 536; con LOD no cuesta fps, ver «El presupuesto de triángulos, medido otra vez») | ya en el plano (esfera, alto 73 %) | CUERNOS = las MANOS: `GIRO_Z=180 CUERNO_X_MIN=0.30` con `3.0 0.10 0 0 0.15 0.05` (1 313/1 015 verts: solo las puntas) | ojo y franjas a proa con yaw 0 (la malla del cliente va girada 180 en el rig); pinza eje 1; migración BD 2026.09.02.5 |
| ACI-05 (nombre temporal) | c con `UMBRAL=0.25` (pinzas, ojo y góndolas cian saturado: 7,2 % de la textura, p99 0,97) | — | **54 086** (2-sep: remesh de Meshy a ~27 k quads + `hornear-normales.py` desde el alto de 1 926 876; **3,6 veces el presupuesto**, pide remesh a 6–7 k quads) | ya en el plano (alargado, alto 33 %) | ninguno | eje largo en X, pinzas y ojo en −X → `orientation.yaw: 270`; migración BD 2026.09.02.6 |
| Caja | y | — | **49 592** | −90 X | — | ámbar, el color de su punto en el minimapa |
| Portal | c | — | **40 720** | **`TUMBAR=0`** (de pie, como el jumpgate del DO) | `partir-centro.py` a **r 0,52** (islas + losa + astillas + largo) → `aro` 36 544 + `centro` 4 176 | el cliente lo pone de cara a la cámara y centrado en el plano de vuelo (la nave se queda dentro); encendido = luces del aro en rampa **parpadeando** + destello, 2,1 s; el **centro** (el vórtice) va oculto siempre desde el 2-sep (`encendido.vortice: false`, la animación no gustó) |

**Deuda aceptada por el usuario:** siete de los once llegaron sin remesh (en negrita), entre 2 y 7
veces el presupuesto de 15 000 — Skarn y Mordax a 104 k con 5 ejemplares cada uno en el 1-1, y la
caja a 50 k con una por cada bicho caído. Está medido que 10 k → 31 k cuesta un 38 % de fps; si el
fps baja, la salida es reexportarlos de Meshy con el remesh puesto, no decimarlos aquí.

**Medido en vivo esa misma tarde (iGPU AMD, 1080p, ALTA): los fps no bajaron y la memoria de
textura se quedó en ~350 MB.** Léase con cuidado: el juego corre con VSync a 60, así que el fps no
se mueve hasta que el frame pase de 16,7 ms — el 38 % del banco se midió con VSync apagado. Lo que
dice el dato es que la iGPU sigue por debajo de 16,7 ms con los siete pesados dentro: el margen se
está gastando, no es que no exista. La memoria cuadra: once entidades × 3 mapas de 1024 (~12 MB
cada una, ~130 MB el catálogo) — los seis nuevos ocupan lo que los atlas viejos liberaron por la
mañana (106 MB); el resto es el fondo.

**`UMBRAL` es un dial nuevo del normalizador** (variable de entorno, 0 = como siempre): por debajo
de esa dominancia la máscara es 0 y por encima se reescala a 0..1. Nace del Mordax, que ES del
color de su acento (cuerpo rojo oscuro, venas rojo vivo — máscara p50 0,18, cinco veces el marfil
del Ferox): la trampa de la estación, pero sin un segundo color al que huir. Con `UMBRAL=0.3`
quedan las venas (p90 0,31, p99 0,80). Es la tercera herramienta contra la cobertura que engaña,
junto al canal secundario (`c`) y a la suma (`c+m`).

**Gravit, Gravon, Mordax y Skarn van SIN esqueleto**: el perfil `|X| p95` por bandas es una
campana lisa en los cuatro (discos y bolas, sin lóbulos de ala ni cola) y el anillo exterior no
tiene N picos limpios que justifiquen un radial. Su vida es el pulso de emisión; si alguno pide
gesto, se mide como dice el skill (simular sin riguear, rendir a tamaño de juego).

## Horneado alto → bajo: el detalle de 100 k en una malla de 12 k (2-sep-2026)

Los bichos nuevos «solo se ven bien por encima de 100 k caras». Dos cosas antes de aceptarlo: en el
juego un bicho mide 124–248 px de lado (`screen_size`), o sea unos cuatro triángulos por píxel a
100 k, y Godot genera LODs al importar — el fps no lo delata, la memoria y la carga sí. Y el paso
que resuelve esto es el clásico que **Meshy no tiene** (lo dice él mismo: remesh sí, bake no): hornear
el relieve del modelo alto en un **mapa de normales** sobre su remesh bajo.

```bash
blender --background --factory-startup --python tools/hornear-normales.py --     <alto.glb> <bajo.glb> <salida.glb> [lado=2048] [extrusion=0.02] [rayo=0.1]
```

`alto` es el crudo de Meshy a 100 k; `bajo` su remesh de Meshy a 10–20 k (mismo generado, mismo
espacio); la salida es el bajo con el mapa horneado colgado de su Normal Map, listo para
`normalize-model.py` como cualquier crudo. **Dónde va cada uno:** el remesh texturizado en
`source/3d-models/crudo/<bicho>.glb` (donde siempre) y el alto de 1,5–3 M, que sale de Meshy SIN
textura (solo se usa su geometría), en `source/3d-models/crudo/alto/<bicho>.glb`; `crudo/` entero
está fuera de git, así que ninguno de los dos se versiona: lo versionado es el master que sale de
normalizar. `decimar:N` en vez de `bajo` decima el alto para PROBAR
sin remesh (mismas UV; solo para medir). Cycles en CPU, 8 muestras: el Skarn de 104 424 tris se hornea
en **2,1 s** sobre 12 000. El script rechaza un mapa plano (desviación < 0,005: los modelos no se
solapan o el rayo es corto). `extrusion` (la jaula) y `rayo` (alcance) van en unidades del modelo y
son punto de partida, no dial cerrado.

**Medido en el bestiario**, retrato de ALTA con recorte central ×2: el Skarn a 12 k + normales es
indistinguible del de 104 k — placas, grietas de lava y cristales iguales. Regla que queda: un bicho
que «necesita» 100 k se remeshea en Meshy a 12–15 k y se hornea aquí; los 100 k se quedan en
`crudo/` como fuente del bake.

### El Drony (hoy `aci-01`, nombre temporal): cuando Meshy no pinta las luces, no hay canal que las saque (2-sep-2026)

El concepto del Drony es una esfera negra con un ojo azul y franjas de luz azul saturada. Dos
texturizados de Meshy (el segundo con un prompt que pedía «PURE SATURATED CYAN, no white lights»)
dieron lo mismo: cuerpo gris azulado uniforme y unas lentes cian **pálido** (r 0,52 · g 0,65 · b
0,68, saturación 0,25) en el 0,8 % de la textura; el cian por dominancia da p99 0,08, o sea nada.
Meshy repartió el tinte por el cuerpo entero en vez de pintar franjas. Para rescatar al menos las
lentes, `normalize-model.py` ganó el canal **`l`** (luminancia): emite lo que está por encima de
`UMBRAL` de brillo, con el color del propio píxel; sirve para luces pálidas sobre cuerpo oscuro y
va SIEMPRE con umbral (0,4–0,5), o el cuerpo entero emite un poco. En el retrato el Drony sale como
bola gris con un destello: la textura no tiene lo que el concepto pide, y eso se resuelve en Meshy
(texturizar con la imagen del concepto como referencia, o repintar el emisivo a mano), no aquí.

**Resuelto la misma tarde (v2):** el concepto rehecho con el contrato de `prompts/README.md`
(luces como parches planos de cian saturado, cuerpo gris plomo, luz pareja) dio una textura con el
cian al 9,3 % y p99 0,98 — extraído por canal `c` sin ganancia, con `UMBRAL=0.25`. En el retrato las
franjas brillan como en el concepto. La lección: el emisivo se decide en la imagen de Gemini, no en
Meshy ni en la ganancia del normalizador.

**Corrección de la comparación del Skarn**: las tres capturas «idénticas» de esa tarde eran la
misma imagen del 1-sep (el bestiario de hoy escribe `autotest-<bicho>.png` sin sufijo de calidad;
el `-alta` era del día anterior). La comparación real, 104 424 contra 9 884 + normales, sigue
siendo buena —placas, lava y cristales en su sitio— pero **no idéntica**: el bajo se lee un punto
más suave. El usuario lo aprobó en vivo.

### El pulso invisible: el albedo tiene que apagarse donde emite (2-sep-2026)

El ACI-01 «no cambiaba de intensidad». La traza en vivo decía que sí: `emission_energy_multiplier`
iba de 0,05 a 3,0 sobre el material activo del `MeshInstance3D` que se dibuja. Y dos bestiarios con
la emisiva **fija** en 0,05 y en 3,0 salían iguales (brillo 0,63 y 0,68). La causa: el normalizador
extraía la emisiva del base color pero **dejaba el cian saturado en el albedo**, y el sol lo iluminaba
a 0,63 con la emisión a cero. Lo mismo le pasa a la lava del Skarn (0,29 en ambos extremos) y a
cualquier bicho con acento saturado: su pulso solo asomaba como glow encima de un color ya encendido.

`normalize-model.py` ahora **apaga el albedo en la proporción de la máscara** (`APAGAR`, env, 1,0 por
defecto = a negro donde la máscara es 1; 0 = como antes). Medido tras el cambio: 0,35 con la emisiva a
0,05 y 0,57 a 3,0, y a la vista las franjas pasan de teal apagado a cian encendido. Regla: **el color
de una luz viene de la emisión, no del sol sobre un albedo saturado.** Los nueve bichos anteriores
siguen normalizados sin apagar; su pulso se verá igual de tímido hasta que se regeneren por la cadena.

### Tentáculos que cuelgan: el rig radial gana una rampa de altura (2-sep-2026)

El ACI-02 es un disco con tentáculos colgando. El rig radial del Vorax reparte por radio y ángulo
en el plano del disco, y ahí **el borde del disco y los tentáculos comparten radio y ángulo**: solo
la altura los separa (el disco baja hasta z −0,39; los tentáculos, medidos por bandas de z, llegan a
−0,59 y por debajo de −0,47 forman **cuatro haces** en 55°, 110°, 230° y 280°). Con `RADIAL_Z_DESDE`
y `RADIAL_Z_HASTA` (env) el peso lleva una tercera rampa por z —0 en el borde del disco, 1 en la
punta—, los picos angulares se miden solo por debajo del borde (si no, el disco los tapa) y los
huesos bajan con el tentáculo en vez de vivir en el plano. Sin esas dos variables, el rig radial es
el de siempre. Resultado en el ACI-02: cuatro `brazo_N` con 218–299 vértices cada uno, suma de pesos
exactamente 1,0, y el disco sin un solo vértice en ellos. Se anima con la onda de brazos del cliente
(`arms` en su JSON); en el bestiario la diferencia entre dos fotogramas cae solo en las puntas.

### Manos que abren y cierran: cuernos con la malla girada (2-sep-2026)

El ACI-04 tiene un par de brazos con tenazas al frente. Montarlos como **alas** (bisagra en |x|)
movía el brazo entero, y lo pedido era solo la mano. La mano es el gesto de los **cuernos** (la
pinza del Vex), pero el rig busca los cuernos hacia +Y y este bicho traía el ojo y las manos en −Y.
Dos variables nuevas de `riguear-modelo.py`: `GIRO_Z` (grados) gira la malla sobre el eje vertical
antes de riguear —así la proa del rig y la del bicho coinciden y el cliente no necesita
`orientation.yaw`— y `CUERNO_X_MIN` deja fuera de los cuernos el centro (|x| pequeño), porque la
cara redonda entre las dos manos también caía en la banda de proa y se pellizcaba con ellas. El eje
del gesto se **midió** con `tests/repro_bone_axis`: el 2, que es el del Vex, aquí casi no mueve la
mano (diferencia 0,1 contra el reposo); el 1 la abre en el plano (0,3) y el 0 la levanta hacia la
cámara (0,3). Un eje no se hereda del bicho de al lado.

### El presupuesto de triángulos, medido otra vez con LOD (2-sep-2026, noche)

Los bichos de formas finas (tentáculos del ACI-02, pinzas del ACI-05) pierden silueta al remeshear a
15 k, y las normales horneadas no devuelven silueta. Antes de imponer el presupuesto, se midió lo que
cuesta no cumplirlo, con `tests/bench_3d` en la iGPU de referencia y 15 bichos en pantalla:

| Modelo | tris/bicho | tris en pantalla | fps media | 1 % peor |
|---|---|---|---|---|
| Skarn | 9 884 | 148 k | 103,5 | 93,7 |
| ACI-02 | 58 106 | 872 k | 102,0 | 96,3 |
| ACI-05 | 54 086 | 811 k | 108,0 | 77,2 |

Seis veces más triángulos, el mismo fps. La medida vieja («10 k → 31 k cuesta un 38 %») era de antes
de los LOD automáticos del import de Godot (`meshes/generate_lods`), que a la distancia de juego
dibujan un nivel reducido. **Regla nueva:** un bicho de formas finas se remeshea a lo que su silueta
pida (hasta ~60 k); lo que sigue mandando es la VRAM de texturas (12 MB por asset a 1024) y la carga.
El validador pasa a avisar a 60 000, que es la alarma contra un crudo sin remeshear (100 k+), no un
dial. Las filas de ACI-02 y ACI-05 que decían «pide remesh» quedan sin efecto.

## Dos casos que el Vorax destapó en la cadena 3D

**El eje fino no siempre entra en Y.** `normalize-model.py` tumbaba el modelo mirando cuál es la
dimensión menor, y solo sabía hacerlo desde Y. El Vorax llegó con el fino en **X**, así que imprimió
un aviso y **no tumbó nada** — y como ese aviso convive con un «ya venía en el plano» en la línea
siguiente, el modelo se dio por bueno **de pie**. Lo cazó el validador, no el script.

Ahora cubre las dos entradas. El contrato son dos cosas, no una: el eje fino acaba en **Z** (el alto
de un juego cenital) y el largo en **+Y** (que al exportar a glTF es −Z, el «adelante» de Godot).
Desde X hacen falta dos giros —+90 en Y y +90 en Z—; ninguno de 90° sobre un solo eje lleva dos ejes
a la vez a donde se quiere.

**Un bicho puede no tener alas.** `riguear-modelo.py` montaba `ala_izq`/`ala_der` y
`cuerno_izq`/`cuerno_der` siempre. En un gusano no hay dónde: el perfil del Vorax no da un solo salto
lateral (0,41 de ancho en la proa a 0,22 en la popa, sin escalón). Forzar la bisagra por encima del
ancho máximo los habría creado igual, **sin un solo vértice que pese en ellos** — y un hueso muerto no
avisa, se descubre el día que alguien intenta animarlo. Peor aún: la bisagra también acota los
cuernos, así que subirla les habría dado la cabeza entera.

Las alas se saltan si **ningún vértice pasa la bisagra** (la señal es la malla, no un parámetro), y
los cuernos con `CUERNO_DESDE = 0`. Y el peso pasa a **cero**, no a la rampa: dejar la rampa haría que
los vértices del borde pesaran en un hueso inexistente y al normalizar le robaran peso al cuerpo, que
es como se aplasta una malla sin que nadie sepa por qué.

| Vorax | valor | de dónde sale |
|---|---|---|
| tris | 14 998 | el crudo traía 28 126, el doble del presupuesto |
| `BISAGRA` | 0,50 | por encima del ancho máximo (0,430) = sin alas |
| `CUERNO_DESDE` | 0 | los dientes son un anillo, no un par simétrico |
| `COLA_DESDE` / `COLA_SEG` | 0,78 / **6** | casi todo el cuerpo ondula, y una onda que recorre necesita más segmentos que un coletazo |

## Emisión de color SECUNDARIO, y el rig radial

**Un color secundario no lo ve la extracción por canal.** La máscara era
`canal − max(los otros dos)`, y el cian es verde **y** azul altos a la vez: ninguno domina al otro, así
que sale ~0. Medido en el Vorax de cristales: por canal, el verde cazaba un 6,3% con p99 de 0,031
—ruido— y el azul un 0,0%. Como cian (`min(g,b) − r`): un 40% con p99 de 0,569.

No es que el bicho no brillara: **la herramienta no sabía mirar**, y habría pasado por la cadena sin
emisión y sin un solo aviso. Ahora el canal acepta `c/m/y` además de `r/g/b`.

**Y un bicho puede ser radial.** `riguear-modelo.py` sabía de alas, cola y cuernos. El Vorax es una
estrella de ocho tentáculos: con `RADIAL=8` monta un anillo de huesos hermanos colgados de la raíz.
Los ángulos **se miden** de la malla con un histograma angular circular —el envolvente importa: sin él
un brazo a 358° se parte en dos— y salen irregulares: 36, 84, 102, 122, 146, 188, 286 y 342. Repartir
360/8 habría puesto huesos entre dos brazos.

El peso de un brazo es el producto de dos rampas, **radial y angular**: con solo una, el hueso se
lleva un anillo entero o una cuña que llega al centro. Y los brazos vecinos se reparten el solape en
vez de sumar más de 1 — el mismo fallo que tuvieron los cuernos.

**Tercer interruptor: la cola.** Intentar apagarla con los diales no la apaga; deja `cola_1` cogiendo
peso entero encima del de `raiz`, y la suma por vértice salió **2,000 exacto** — la firma de dos huesos
reclamando lo mismo al 100%. Ahora `COLA_SEG = 0` la salta, como `BISAGRA` alta salta las alas y
`CUERNO_DESDE = 0` los cuernos.

## La estación: dos casos que un bicho no tiene

**Un asset puede tener DOS colores de acento.** La estación lleva el rótulo en magenta (p99 0,298) y
las ventanas en cian (p99 0,153): con un solo canal, uno de los dos se queda apagado. Y pedir el de
más cobertura era peor —el azul domina en el **92,2 %** de la textura porque el casco entero es
azul-gris, así que habría encendido la torre entera. El canal acepta ahora una suma: `c+m` toma el
**máximo** de las dos máscaras, no la suma, porque un píxel es del acento que más domine y no de los
dos a la vez.

**Y no todo se tumba.** El contrato del normalizador —el eje fino acaba en el alto— codifica «objeto
plano visto desde arriba», que es lo que son los bichos y las naves. Una estación es una **torre
vertical**: tumbarla la acuesta. No hay heurística que distinga los dos casos mirando la caja, porque
la diferencia no está en el modelo sino en cómo se mira, así que se dice con `TUMBAR=0`.

| estación | valor | por qué |
|---|---|---|
| `TUMBAR` | **0** | es una torre, no un objeto plano |
| tris | 30 228, **sin decimar** | es UNA instancia, no quince como un Vex |
| canal | `c+m` | rótulo magenta + ventanas cian |

## La cadena desde el alto: decimar y vestir (3-sep-2026)

Tres medidas con el ACI-03 cambiaron de sitio la malla del juego. Hasta hoy era el remesh de Meshy
(4–7 k quads, luego «lo que pida la silueta») con las normales horneadas del alto encima. Y los
defectos que se veían en el juego —placas derretidas, púas romas, un agujero en el brazo del ACI-03,
los huecos del ACI-05— no venían de la cantidad de triángulos: venían del remesh.

**1. Geometría** (`tools/escalera_lod` en el scratch, renders en gris a 45° desde el alto de
1 940 772): Decimate de Blender a 150 k, 100 k, 75 k y 50 k conserva juntas, filos y púas en los
cuatro; a 50 k solo se ablandan los detalles más pequeños. El remesh de Meshy, con 56 265, sale
derretido y con el agujero. **Con los mismos triángulos, el Decimate del alto gana.**

**2. Coste**, `tests/bench_3d` con **30** bichos (lo que cabe en el 1-1), iGPU de referencia:

| Malla | tris/bicho | tris en pantalla | fps media |
|---|---|---|---|
| Decimate 150 k | 150 000 | 4,5 M | 81,9 |
| Decimate 100 k | 100 000 | 3,0 M | 81,9 |
| Remesh Meshy (v2) | 56 265 | 1,7 M | 81,2 |

Ojo a la corrección: en un juego cenital **no hay reparto cerca/medio/lejos**; el LOD de Godot va por
tamaño en pantalla y los 30 están a la misma distancia, así que los 4,5 M son reales. Aun así, gratis.

**3. Textura.** La malla decimada no trae UV ni pintura. Tres vías probadas, misma cámara:
- **Traspaso desde el remesh texturizado** (UV automáticas por ángulo + bake *selected to active*
  del color, 20 s): franjas cian limpias y líneas de panel más nítidas que en el remesh. **Gana.**
- **Textura heredada del alto texturizado** (Meshy texturizando los 1,9 M; el Decimate conserva UV):
  franjas con dientes y costuras, paneles con ruido — miles de islas diminutas y la misma textura
  repartida entre todas. No sirve; no se vuelve a generar.
- El remesh como malla (lo de antes): descartado por el punto 1.

**La receta que queda.** En Meshy: generar **sin textura** (el alto), remesh **adaptativo Ultra**
(~100–120 k) y texturizar **solo el remesh**, una vez. Es lo mismo que se hacía, cambiando el remesh
de 50 k a Ultra: a 100 k sigue al alto casi al milímetro y la pintura cae donde están las juntas; con
5 k se pintaría sobre una forma redondeada y las franjas saldrían corridas. La resolución de la
textura no depende del remesh (la fija Meshy; este ACI-03 llegó a 2048). Y como el remesh ya no es la
malla, sus agujeros dejan de importar: a lo sumo un punto sin color en el traspaso.

`tools/decimar-y-vestir.py <alto> <remesh_tex> <salida> [tris=100000] [lado=2048] [distancia=0.08]`
decima el alto (collapse), despliega UV automáticas (66°, margen 0,002), hornea el color base como
pase de color del difuso y el metallic-roughness emitiendo la imagen del remesh (bake EMIT), y saca
un Principled listo para `hornear-normales.py` (que ahora recibe esta malla como `bajo`) y después
`normalize-model.py`. Rechaza una textura más de la mitad negra (los dos modelos no comparten espacio
o la distancia es corta); el «pixeles sin color» que imprime incluye el hueco entre islas (un 27 % en
el ACI-03 es normal). **100 k es el punto medido**, no un techo: 30 de 150 k dan lo mismo. El
validador avisa a 120 000 (alarma contra un alto sin decimar) y admite texturas de 1024, que es lo que
saca la cadena desde hace semanas.

**Primer caso: ACI-03 v3**, 99 992 tris, vestido con el remesh Ultra de 121 110, normales del alto
(desviación 0,12/0,08/0,23), canal `c` al 3,7 %, bestiario en verde. Las especies anteriores siguen
con su remesh como malla hasta que se rehagan por esta cadena; nada obliga a rehacerlas de golpe.

## Variantes de silueta: elegir el presupuesto ANTES de vestir (3-sep-2026)

`tools/variantes-silueta.py <alto.glb> <carpeta_salida> [planar=1] [tris=30000,20000,15000,10000,8000,5000]`
saca de un alto de Meshy una escalera de mallas game-ready **sin UV, bake ni textura**, para elegir
con los ojos (y con un número) qué presupuesto conserva la silueta y los cambios de plano de una nave
hard-surface. No es «de dos millones a 5 k de un tirón»: la cadena es
MASTER_ORIGINAL (el GLB intacto) → MASTER_REPAIRED (validar, degenerados, merge conservador, sueltos,
normales, agujeros pequeños) → CLEAN_SOURCE (Decimate **planar** a 1°, que solo quita la
triangulación inútil de las placas) → cada presupuesto por **Collapse independiente** desde
CLEAN_SOURCE, con simetría si la detecta, y de cada uno dos versiones: **A** tal cual y **B** con
Shrinkwrap a MASTER_REPAIRED (nearest surface, offset 0). Todo triangulado, un GLB por variante, más
`informe.md` y un `.blend` con la escena entera para comparar en el visor.

Los diales viven relativos a la diagonal de la caja, para que no dependan de la escala de Meshy:
merge a 1e-5·diag (solo duplicados exactos), islas basura < 100 caras (el cubo suelto que Meshy
exporta a veces), agujeros «pequeños» ≤ 16 lados y ≤ 2 % de la diagonal de perímetro — **los grandes
no se tocan, se listan** con centro y caja, porque pueden ser cavidades del diseño —, simetría si la
mediana del espejo baja de 0,3 % de la diagonal, y sombreado suave con arista dura a 30° (sin esto el
GLB parte 3 vértices por triángulo). Dos medidas que cambiaron el script: `remove_doubles` tarda 21
min en 1 M de vértices aunque no fusione nada, así que antes se mira con una rejilla numpy si hay
candidatos; y un KDTree llenado desde Python tarda 12 min, el BVH nativo 3 s.

La métrica de cada variante es la distancia a MASTER_REPAIRED en % de la diagonal: «pierde» (una
muestra de 100 k vértices del master a la superficie de la variante: la silueta que ya no cubre) e
«inventa» (los vértices de la variante al master: cuánto se despega). **Primer caso, ACI-03** (alto de
1 940 772 tris, cerrado y manifold, sin agujeros ni basura; planar 1° lo deja en 1 474 996):

| tris | pierde mean / p99 (A) | inventa mean / p99 (A) | pierde mean / p99 (B) |
|---:|---|---|---|
| 30 000 | 0,005 / 0,021 | 0,010 / 0,033 | 0,010 / 0,035 |
| 15 000 | 0,009 / 0,038 | 0,016 / 0,052 | 0,017 / 0,059 |
| 10 000 | 0,013 / 0,060 | 0,021 / 0,069 | 0,024 / 0,086 |
| 5 000 | 0,034 / 0,148 | 0,037 / 0,129 | 0,052 / 0,186 |

Dos cosas que el número ya dice: el Shrinkwrap deja «inventa» en cero por construcción pero **duplica
lo que se pierde**, porque el Collapse ya coloca cada vértice en el punto óptimo entre planos y
proyectarlo al vecino más cercano lo saca de ahí; y la pérdida crece suave hasta 10 k y se dispara en
5 k (p99 de 0,15 % de la diagonal: un cuarto de píxel si la nave se dibuja a ~180 px, pero es el p99, no el máximo). El veredicto visual queda
pendiente; el número solo acota entre qué candidatos mirar.

## Fuente pulida (Tripo): la cadena corta (3-sep-2026, noche)

El usuario consiguió en Tripo modelos **ya pulidos y texturizados a 10–15 k**. El ACI-01 v4 entró
así: 13 686 tris en una pieza, UV limpias, juntas de panel modeladas de verdad (no pintadas), color
base a 8192, cian saturado (5,9 %, p99 0,82). Lo que NO trae: metallic-roughness ni mapa de normales,
así que el material va con los valores fijos del cliente (`lighting.json`: rugosidad 0,35 sin mapa,
metal 0) y el relieve es solo la geometría. Comparado a 45° con el v3 de Meshy (20 846 tris + normales
del alto): silueta y juntas más limpias, textura más clara y uniforme (albedo medio 0,34 contra 0,29),
sin la pátina metálica del remesh. Es una elección de look, no una pérdida técnica.

**La cadena corta:** `normalize-model.py` (canal de emisión, soldadura, 1024) → `validar-modelo.py`
→ JSON → bestiario. Ni `crudo/alto/`, ni `decimar-y-vestir.py`, ni `hornear-normales.py`: esos son
para cuando la fuente es Meshy (alto + remesh). Las dos cadenas conviven; la larga no muere.

Dos cosas que el modelo pulido enseñó:
- **`TUMBAR=0` en cuerpos casi esféricos.** La caja del dron es 0,962 × 0,996 × 1,000: el tumbado
  automático tomó X como «eje fino» y giró el modelo a un sitio arbitrario (el ojo quedó al oeste y
  escondido). Con `TUMBAR=0` se respeta la orientación de Tripo y el ojo sale en +Z del GLB.
- **Nombres limpios.** Tripo bautiza la imagen con el prompt (`sci-fi+sphere+prop+3d+model_basecolor`)
  y el material con un hash, y Godot extrae las texturas con esos nombres. `normalize-model.py`
  renombra ahora cada imagen por su papel (`base_color`, `metallic_roughness`, `normal`) y un
  material con nombre generado pasa a `mat`.

Los pulidos van a `source/3d-models/pulido/<bicho>.glb`, fuera de git como `crudo/`; el master sí.

## Las luces manchadas: limpiar la máscara y aplanar la emisión (3-sep-2026, noche)

Los generadores pintan **dentro** de los parches de luz lo mismo que fuera: sombra de las juntas,
polvo, metal. La emisiva, que hasta hoy era «albedo × máscara», salía con esas manchas: franjas
con un degradado oscuro por el borde y núcleos con vetas. `normalize-model.py` gana dos diales de
entorno, medidos con el ACI-01 de Tripo:

- **`LIMPIAR=N`**: la máscara se binariza y se pasa por un **cierre** (tapa agujeros y manchas de
  hasta 2N px) y una **apertura** (borra motas sueltas de menos de 2N px), con numpy solo (el
  Blender no trae scipy: dilatar es el máximo en ventana y erosionar el mínimo, por filas y
  columnas). N va en píxeles **a la resolución de salida** (1024): 3 tapa lo normal; 8 se comió
  las líneas finas del dron (4,9 % → 3,3 %, un 40 % del área). Nunca más de la mitad del grosor
  de la franja más fina. Con 3: 4,9 % → 4,4 %, tapado 0,11 %, quitado 0,56 %.
- **`PLANO=1`** (o `PLANO=00ffff`): la emisión pasa a ser de **un solo color uniforme**, la mediana
  de los píxeles encendidos (el ACI-01 dio (0, 0,80, 0,82)) o el hex que se pida, por la ganancia.
  Es la regla del pipeline aprobado: la textura dice **dónde** hay energía, el motor dice **cómo**
  se ve. La IA deja de ser responsable del color de la luz.

Y un detalle que salió al probarlo: con la máscara binaria, el **borde suave** que se queda fuera
(dominancia entre el umbral y 0,5) seguía cian en el albedo, y el sol lo encendía como un ribete
alrededor de cada luz. `APAGAR` oscurece ahora el máximo de las dos máscaras, la limpia y la suave.

Receta para un pulido de Tripo: `TUMBAR=0 UMBRAL=0.25 LIMPIAR=3 PLANO=1`. Las especies de Meshy
anteriores no se tocan hasta que se rehagan: su emisiva con color del albedo también valía.

## Nave modelada por código: el Tábano-07 (29-dic-2026)

Una nave **dura, simétrica y repetida** no se genera en Meshy: se construye por piezas con un script
de Blender. El Tábano-07 salió así de tres láminas de concepto (`source/3d-models/procedural/tabano-07/concepto/`):
un motor sirve para los cuatro, las hélices quedan separadas con el origen en su eje y **la emisión
es un material**, no un color que hay que adivinar en el albedo.

```bash
# master de detalle (biseles): renders/, tabano-07-volumenes.glb y .blend
blender --background --factory-startup --python tools/tabano-volumenes.py -- source/3d-models/procedural/tabano-07

# asset de juego: tabano-07-juego.glb, renders-juego/ y reporte-juego.txt
JUEGO=1 blender --background --factory-startup --python tools/tabano-volumenes.py -- source/3d-models/procedural/tabano-07
```

Las medidas salen de la vista superior de la lámina de geometría (100 px = 1 unidad, `s` = píxeles
desde el morro). Dos decisiones se apartan de las láminas a propósito: el **casco es más bajo** que
la vista lateral (manda el concepto en tres cuartos) y los **brazos van del casco a cada motor**
(como el concepto, no como la vista superior). El tamaño de los motores sigue la lámina de
geometría; el concepto los pinta más grandes y está por dictaminar.

| dial | valor | qué mueve |
|---|---|---|
| `CASCO` | 10 estaciones | perfil del casco: medio ancho, techo y panza por `s` |
| `CASCO_LADOS` | 12 | la sección es un polígono (techo y costados planos) |
| `CABEZA` | 4 estaciones × 4 puntos | la cabeza facetada |
| `MOTOR_GRANDE` / `MOTOR_CHICO` | r 0,60 / 0,35 | posición, radio y largo de los motores |
| `PLACA_*` | ancho 40°, grosor 0,045 | las hojas rojas del lomo, sus cortes y el escalón |
| `PANELES_CASCO` | 5 | paneles del costado; dejan libres los huecos de los brazos |
| `ALETA_*` | punta en x 0,80, z 0,98 | las aletas de cola |
| `BISEL` / `BISEL_ANGULO` | 0,012 / 40° | bisel del master (no entra al juego) |
| `JUEGO_DIRECCIONES` | 96 | direcciones de la prueba de cara oculta |

**Lo que hace `JUEGO=1`, y por qué:**

- **Sin biseles.** A tamaño de juego miden menos de un píxel; la auditoría los contaba como
  geometría que no se ve (71,8 % del master).
- **Una malla por material.** El cliente solo trata la superficie 0 de cada `MeshInstance3D`
  (`AssetDefs.materials_3d`): con varias superficies en una malla, la emisión no pulsaría.
- **Fuera las caras que no se ven desde ninguna dirección** (lo enterrado bajo otra pieza): 29,4 %
  de las caras. Un choque del rayo con la **propia** cara no cuenta — en un quad alabeado el centro
  cae bajo la diagonal con que el árbol lo triangula, y la aleta salía sin tapas.
- **Pivote en el centro de la caja** y marcadores `tobera_1..4` / `canon_izq`/`canon_der`.
- Motores de 24 lados (32 en el master): la norma pide ≤ 24.

Medido: 9 996 triángulos (24 092 el master), `validar-modelo.py` APTO, y en
`asset-audit/validate_asset.py --type=player_ship --screen-size 170` densidad 205 tris / 1 000 px².
Quedan cuatro errores de la norma: caras duplicadas (104) y aristas no-manifold (120) son de la
auditoría, que apila las cuatro hélices en el origen porque no aplica la posición de los nodos; las
10 piezas de grosor cero son las lamas de luz, que sin su cara oculta quedan en lámina; y 7,7 % de
triángulos «nunca visibles» (tope 5 %) está sin resolver — la auditoría mira desde 18 direcciones.

**Trampas:** EEVEE en `--background` se cae al crear el contexto de GPU desde una herramienta sin
ventana (`GPU_fence_signal`); el script renderiza con Cycles en CPU (~12 s las cinco vistas). Y
`bm.verts.index_update()` después de soldar, antes de fiarse de un índice.

### Texturas y desgaste (29-dic-2026, noche)

`JUEGO=1` ahora también viste la nave, sin salir del script (`texturizar()`):

1. **UV automáticas** del cuerpo y las cuatro hélices en UN atlas (`smart_project` a 66° y reempaquetado por
   la forma real de cada isla).
2. **Materiales procedurales** por pieza (`_nodos_desgaste`): el filo se detecta con el nodo Bevel (donde la
   normal redondeada se aparta de la de la cara), los rincones con oclusión ambiental, y tres ruidos en
   coordenadas de objeto (fino, medio, grande) roen el filo, sueltan desconchones en la pintura y manchan.
3. **Cuatro mapas horneados a 1024** con Cycles: `base_color`, `metallic_roughness`, `emissive` y `normal`
   (el normal lleva el bisel que la malla de juego ya no tiene). Quedan en `texturas/` como PNG y dentro del
   GLB como JPEG.
4. **Un solo material** al final (`Tabano`): el cuerpo pasa de seis mallas a una, y el GLB de 10 piezas a 5.

| Dial | Valor | Qué mueve |
|---|---|---|
| `TEX_LADO` | 1024 | lado de los mapas (el contrato del cliente) |
| `TEX_MUESTRAS` | 24 | muestras de Cycles al hornear (bisel y oclusión son de rayos) |
| `TEX_MARGEN` / `TEX_ISLA` | 2 px / 0,003 | sangrado y separación entre islas |
| `BISEL_HORNEADO` | 0,025 | radio del bisel que va al mapa de normales |
| `FILO_ANCHO` | 0,03 | hasta dónde llega el desgaste desde una arista |
| `DESGASTE` | tabla por material | color, metal y rugosidad; lo que asoma en el filo; cuánto se gasta; desconchones; mugre |
| `EMISION_COLORES` | naranja rojizo → ámbar | color de las lamas de luz |

Medido: 9 996 tris, 5 mallas, 4 mapas de 1024 (~16 MB de VRAM sin comprimir), GLB de 1,2 MB, `validar-modelo.py`
**APTO**. El horneado añade ~40 s a la exportación. En la norma low-poly siguen los cuatro errores de antes
(ninguno es de textura) y aparece un aviso nuevo: **ocupación de UV 0,44** contra 0,75 pedido — son 150 piezas
pequeñas y las islas salen diminutas; `smart_project` solo daba 0,34. Subirla pide costuras a mano por pieza.

Trampas:

- **El nombre de la textura en Godot sale del ARCHIVO de la imagen**, no del nombre del datablock: guardar
  `texturas/base_color.png` da `tabano_base_color.jpg` en el cliente; con `tabano_base_color.png` salía
  `tabano_tabano_base_color.jpg`.
- **Al cambiar los nombres de las texturas hay que borrar `tabano.glb.import` y su caché** en
  `.godot/imported/` antes de reimportar: Godot conserva la importación vieja y el modelo no carga
  («Resource file not found» en cascada).
- El desgaste es **procedural y uniforme**: no sabe dónde roza la nave de verdad.

### Calcas: número de casco y franjas de aviso (29-dic-2026, noche)

**Son diseño propio: las láminas de concepto no traen ningún número, rótulo ni franja.** Se añadieron a
petición; apagarlas es un dial (`CALCA_TEXTO = ""`, `FRANJA = None`).

No son geometría ni una imagen pegada en el atlas: viven **dentro del material**, proyectadas por la posición
del punto en el modelo, antes del desgaste — así los filos gastados y la mugre les pasan por encima.

- **Número:** `_imagen_texto()` convierte el texto en malla con la fuente de Blender y la rasteriza con numpy a
  una máscara; el material la proyecta desde arriba sobre la capota de cada motor grande (solo en `Pintura` y
  solo por encima de medio radio del motor). Se lee derecho visto desde arriba con la proa hacia arriba, en
  los dos lados.
- **Franja:** en el `Titanio` de la boca de los cuatro motores, rayas diagonales por ángulo alrededor del eje
  del motor. Los pares por vuelta son **enteros** para que cierre sin costura.

| Dial | Valor | Qué mueve |
|---|---|---|
| `CALCA_TEXTO` | `"07"` | el número (`""` lo quita) |
| `CALCA_ALTO` | 0,42 | alto del número en unidades del modelo |
| `CALCA_COLOR` | blanco hueso | color del número |
| `FRANJA` | (0,31 · 0,43) | tramo del motor que ocupa, en fracciones de su largo (`None` la quita) |
| `FRANJA_PARES` | (12, 8) | pares amarillo/negro por vuelta: motor grande, motor chico |
| `FRANJA_COLORES` | ámbar, negro | los dos colores |

Límite al escribirlo (antes del atlas en espejo, ver más abajo): 55 px por unidad medidos — los «85» que se anotaron aquí eran una estimación mal hecha —, así que un número de 0,42 ocupaba ~23 px de alto. **Un rótulo
pequeño (el nombre en el casco, texto de servicio) no se leería**; por eso no hay. Pide antes subir la
ocupación de UV (0,44) o dar a esa pieza más sitio en el atlas.

### Detalle de la lámina: titanio cepillado, juntas, tornillos y grano (29-dic-2026, noche)

Lo que la lámina de texturas sí enseña y faltaba. Todo es procedural, dentro del material, y va a tres mapas
a la vez: oscurece el color, mueve la rugosidad y entra como relieve al mapa de normales (nodo Bump encadenado
tras el bisel).

- **Cepillado** (todo el `Titanio`): un ruido estirado a lo largo de la nave, que da vetas transversales.
- **Juntas de panel** (solo motores): una textura de ladrillo en el espacio (arco, largo) de cada motor, con
  paneles **enteros** por vuelta para que cierre sin costura y filas alternadas, como en la lámina. `|x|`
  dobla los dos lados, así que son dos texturas y no cuatro.
- **Tornillos** (solo motores): uno cada medio panel, pegado al borde de cada anillo; cabeza en relieve y
  hueco central hundido.
- **Grano** (toda la `Pintura`): ruido fino en color, rugosidad y relieve.

| Dial | Valor | Qué mueve |
|---|---|---|
| `CEPILLADO` / `CEPILLADO_FUERZA` | 40 / 0,24 | vetas por unidad y cuánto mueven tono y rugosidad (0 = liso) |
| `PANELES_MOTOR` | (8, 8) · (6, 6) | paneles por vuelta y anillos a lo largo: motor grande, motor chico |
| `JUNTA` | 0,022 | ancho de la junta |
| `TORNILLO` | 0,026 | radio del tornillo (0 = sin tornillos) |
| `GRANO` / `GRANO_FUERZA` | 42 / 0,35 | escala del grano y su relieve (0 = pintura lisa) |
| `RELIEVE` | 0,012 | profundidad de juntas y tornillos en el mapa de normales |

El titanio bajó de 0,42 a **0,35** de gris, hacia el gunmetal de la lámina. Con 0,14 de fuerza el cepillado no
se veía en el render; a 0,24 sí.

Medido: mismos 9 996 tris, `validar-modelo.py` APTO; el desbalance del albedo subió de 0,012 a 0,139 (las
juntas oscurecen el color; el aviso salta en 0,22). **A tamaño de juego** las juntas se leen en los motores y
el cepillado en la cabeza; **los tornillos miden ~4 px en el atlas y en vuelo no se distinguen** — son detalle
para el zoom cercano. Sigue sin haber juntas ni tornillos fuera de los motores (cabeza, columna, brazos).

### El atlas en espejo (29-dic-2026, noche)

El atlas era el cuello de botella de todo el detalle fino. Medido con `_medir_uv` (área de UV contra área 3D):
**55 px por unidad** y **950 islas**. La causa no era el empaquetado sino lo que se empaquetaba.

| Variante | px por unidad |
|---|---|
| como estaba (66°, margen 0,004) | 55 |
| margen 0,002 | 69 |
| `smart_project` a 80° | 69 (no une nada) |
| `smart_project` a 89° | 82, con 498 islas — pero estira las caras casi de canto: descartado |
| **espejo**, margen 0,004 | 87 |
| **espejo**, margen 0,003 | 95 |
| **espejo**, margen 0,003, interiores al 35 % | **99** |

Quedó la última: **×1,8 de nitidez lineal con los mismos 1024**. La ocupación de la norma pasa de 0,44 a 0,66
(sigue en aviso: pide 0,75).

- **Espejo** (`UV_ESPEJO`): cada cara de la mitad izquierda toma las UV de su reflejo en la derecha, y las
  hélices `_I` las de su gemela `_D` (`_emparejar_espejo` casa caras por centro, lados, material y área;
  `_copiar_uv` casa esquina a esquina y **falla** si alguna queda sin pareja). 2 345 de las ~5 000 caras
  comparten sitio. Lo que cruza el plano de simetría o no tiene pareja conserva UV propias.
- **La capota del motor grande queda fuera del espejo**: reflejado, el «07» se leería al revés.
- **Interiores encogidos** (`UV_ENCOGER`): las islas del material `Interior` (el negro de dentro de los
  motores) van al 35 % de su tamaño.
- Empaquetado con giro libre (`rotate_method="ANY"`).

Consecuencias: el desgaste es **simétrico** (los mismos desconchones a los dos lados) y las franjas de aviso
del lado izquierdo salen reflejadas. El mapa de normales con UV reflejadas se comprobó en Godot (vista cenital
y autotest): los dos lados se iluminan igual.

Para probar variantes sin hornear: `UV_SOLO=1` sale tras medir, y `UV_ANGULO`, `TEX_ISLA`, `UV_INTERIOR` y
`UV_ESPEJO` se pueden pasar por variable de entorno. La medida queda en `reporte-juego.txt`.

No se hizo: coser a mano las caras de cada pieza para bajar de 950 islas (una caja son hoy hasta seis islas).
Es lo que falta para llegar al 0,75 de la norma.

### El Tábano es un NPC (29-dic-2026, noche)

Se montó primero como nave de jugador por error mío; el usuario aclaró que es un **NPC**. En el cliente vive en
`assets/npcs/tabano.glb` + `data/npcs/tabano.json`, y en el server en `npc_catalog` (migración `2026.12.29.2`).
El asset no cambió: un NPC monta igual las llamas y las bocas desde los marcadores `tobera_*` / `canon_*`
(las llamas solo con la calidad `engine` ≥ 1). Las capturas `juego-combate.png` y `juego-bestiario.png` son
del Tábano como NPC; las de cuando se pilotaba se borraron.

Consecuencia para las calcas: **todos los Tábanos llevan el mismo «07»**. Si molesta, `CALCA_TEXTO = ""`.

## NPC orgánico por código: el Erizo-08 (29-dic-2026)

Segundo modelo por código, y el primero **orgánico**. Sale de tres láminas (`source/3d-models/procedural/erizo-08/concepto/`).
Funciona porque la criatura es de simetría radial: no se esculpe, se describe.

```bash
blender --background --factory-startup --python tools/erizo-volumenes.py -- source/3d-models/procedural/erizo-08
# SIN_TEXTURA=1 delante: solo la forma con materiales planos (rápido, para afinar la silueta)
```

Deja `erizo-08-juego.glb`, `texturas/`, `renders/` y `reporte.txt`. Tarda ~1 minuto.

**La forma es una superficie en coordenadas polares.** Cada rayo que sale del centro llega hasta el contorno de
la estrella, `contorno(ángulo)`, y el alto a lo largo del rayo es un perfil central (cúpula del cuerpo + cresta
de la espina) que cae a cero en el contorno. Arriba y abajo comparten el vértice del contorno: el filo de las
espinas es una arista viva. Encima van dos anillos de **pétalos** en espiral (hojas con el borde de fuera
levantado) y el **ojo**, un casquete de esfera.

| Dial | Valor | Qué mueve |
|---|---|---|
| `LARGO` | (1,00 · 0,81) | radio de la punta: espina larga y corta (medido en la lámina) |
| `CUERPO` | 0,47 | radio del cuerpo, donde nacen los valles |
| `ESPINA_AFILADO` | 2,5 | más = espinas más finas |
| `ESPINA_GIRO` | 26 | grados que se curva la punta, en hoz (0 = rectas, como la lámina de geometría) |
| `ESPINA_CAIDA` | 0,05 | lo que baja la punta bajo el plano |
| `CRESTA_FILO` | 0,9 | perfil a través de la espina: <1 cresta en arista, 2,5 lomo redondo |
| `SECTOR` / `ANILLOS` | 12 / 16 | resolución del cuerpo: alrededor por espina y del centro al contorno |
| `ALTO_CUPULA` / `ALTO_CRESTA` | 0,10 / 0,10 | alto del cuerpo y de la cresta de la espina donde nace |
| `VIENTRE` / `VIENTRE_LOBULOS` | 0,17 / 0,07 | profundidad del ápice de abajo y ondulación de sus costillas |
| `OJO_RADIO` / `OJO_Z` | 0,20 / 0,11 | la esfera del ojo: asoma 0,31 |
| `PETALOS` | 6 + 8 | por anillo: cuántos, radios, barrido, ancho, alzado, desfase |
| `PETALO_APOYO` | 0,66 | hasta dónde llega la cúpula en que apoyan los pétalos |
| `PETALO_FESTONES` / `FESTON` | 3 / 0,50 | arcos del borde de fuera del pétalo y cuánto muerde cada uno |

**Texturas**, igual que el Tábano: materiales procedurales que pintan por posición (aquí en polares: radio,
sector de espina y distancia al eje de la espina) y se hornean a cuatro mapas de 1024 en un solo material.

| Dial | Valor | Qué mueve |
|---|---|---|
| `PIEL_OSCURA` / `PIEL_CLARA` | azul petróleo / verde petróleo (0,085 0,34 0,35) | caparazón y punta de la espina. La espina era verde agua (0,26 0,70 0,64) hasta el 30-dic-2026: tan clara competía con sus venas, y lo que tiene que leerse como luz es la vena |
| `VENA` / `LUZ` | cian claro / cian | color de la vena y de lo que emite |
| `VENA_ANCHO` / `VENAS_RAMAS` | 0,0055 / 9 | grosor de la vena central y ramas por unidad (las ramillas van a ×2,3) |
| `RED_CAPARAZON` / `RED_TORCIDO` | 5 / 0,22 | celdas de las venas del caparazón y cuánto las deforma el ruido |
| `CHISPAS` | 24 | densidad de los puntos de luz del caparazón |
| `FIBRAS` | 30 | vetas a lo largo de la espina, por sector |
| `FIBRA_HOJA` / `PETALO_PASO` | 26 / 0,085 | fibras en espiral del caparazón (entero: cierra sin costura) y paso de la espiral |
| `PLIEGUES` | 55 | pliegues del faldón entre espinas, paralelos al contorno |
| `PETALO_SOMBRA` / `PETALO_LUZ` / `PETALO_CONTRASTE` | casi negro / petróleo / 1,4 | degradado de cada pétalo: oscuro donde lo tapa el vecino, claro hacia su borde |
| `PIEL_BORDE` / `FILO_LUZ` | marfil verdoso / 0,30 | canto pálido de pétalos y espinas, y cuánto emite el filo de la espina |
| `TRASLUZ` | 0,05 | luz propia de la espina: finge la translucidez |
| `VENA_HALO` / `RAMA_HALO` / `HALO_LUZ` | 0,050 / 0,30 / 0,70 | resplandor de las venas de la espina: medio ancho del de la vena central, ancho del de las ramas (fracción del hueco entre dos) y cuánto emite |
| `CHISPA_HALO` / `CHISPA_LUZ` | 0,42 / 0,80 | resplandor de cada chispa del caparazón: radio (fracción de su celda) y cuánto emite |
| `PETALO_FILO_LUZ` | 0,55 | cuánto emite el canto de fuera de cada pétalo: dibuja el remolino con luz |
| `APAGAR` | 0,80 | cuánto se oscurece el color base donde hay luz |
| `RED` | 7 | celdas de la red fina de la espina (×2,6) |
| `RELIEVE` | 0,010 | profundidad del mapa de normales |

Medido (4.ª versión): 11 556 tris, caja 1,80 × 1,80 × 0,49 (las espinas en hoz ya no caen sobre los ejes), una
pieza, `validar-modelo.py` **APTO**. En el cliente: `assets/npcs/erizo.glb`
+ `data/npcs/erizo.json`, en el bestiario. En `npc_catalog` desde la migración `2026.12.29.5` (6 en el 1-1, números provisionales).

**La bioluminiscencia a tamaño de juego (30-dic-2026).** El mapa emisivo existía desde la 1.ª versión y en el
juego no se veía: a 180 px el bicho mide ~90 px por unidad, así que la vena (0,0055 de medio ancho) y la chispa
(0,0046 de radio) son de **medio píxel** y el mipmap se las come. Lo que llega al juego es un resplandor ancho y
suave con la misma forma que la línea (los `*_HALO`); la línea fina se queda para la vista de cerca. Y el color
base se apaga donde hay luz (`APAGAR`): pintada de cian claro, la vena la encendía el sol con la emisión a cero y
el pulso no cambiaba nada. Medido en el bestiario (alta): el MOVIMIENTO del Erizo pasó de 0,012–0,038 a 0,055,
y entre los dos fotogramas se ve encenderse y apagarse. Con la espina oscurecida, 0,066.

Norma low-poly (`--type=npc_normal --screen-size 180`): **1 error**, triángulos nunca visibles 32,6 % (el cuerpo
bajo los pétalos y el ojo, y los pétalos solapados), y aviso de triángulos (11 556 contra 2 000–4 000).

Trampas y lo que falta:

- Los pétalos apoyaban en la superficie de la estrella y se caían a cero en los valles: caparazón dentado.
  Apoyan en `cupula()`, que no tiene estrella.
- Las ramas de las venas, sin ruido en la fase, salen equidistantes y parecen un abeto.
- **La pintura va por posición y la malla curva las espinas:** el ángulo se desenrosca en el shader con la misma
  fórmula que `punto()`. Si se cambia una, se cambia la otra, o las venas se salen de la espina.
- **El canto de pétalos y espinas no sale de la posición:** lo marca un atributo de vértice (`borde`) que se borra
  antes de exportar; si saliera como COLOR_0, Godot teñiría el albedo con él.
- **Los pétalos no se leían desde arriba:** láminas finas sobre un caparazón del mismo tono. Lo arregla un
  degradado por pétalo (atributo `hoja`, 0 dentro → 1 en el borde, borrado antes de exportar) más alzado.
- Una red de venas de Voronoi en el caparazón se lee como cristal roto (líneas rectas). Solo funciona con la
  entrada deformada por ruido (`RED_TORCIDO`) y enmascarada a trozos: así se lee como rayo.
- **Lejos del concepto todavía:** la translucidez de la espina y el
  reflejo del ojo son pintura, no material.

## NPC orgánico por código: el Falce-09 (30-dic-2026)

Tercer bicho por código tras el Tábano y el Erizo, y el primero **bilateral** y con extremidades: cabeza de
rapaz con pico en gancho, placas en pluma, dos alas caladas, cola de púas y cuatro patas segmentadas.
Láminas en `source/3d-models/procedural/falce-09/concepto/`.

```bash
blender --background --factory-startup --python tools/falce-volumenes.py -- source/3d-models/procedural/falce-09
#   SIN_TEXTURA=1 -> solo la forma y sus renders (segundos, para afinar la silueta)
```

No hay superficie única como en el Erizo: son **tres primitivas y una lista de piezas**. Solo se describe el
lado derecho; el izquierdo es el espejo.

| primitiva | qué es | para qué |
|---|---|---|
| `hoja()` | lámina en lenteja a lo largo de una Bézier, con quilla arriba y panza abajo | placas, crestas, aletas, ojos, branquias |
| `tubo()` | sección elíptica barrida por una Bézier (transporte paralelo), con radio en diente de sierra | cuerpo, cabeza y pico, cola de púas, patas |
| `ala()` | lámina calada: a cada paso la sección se parte en dos tiras que rodean el óvalo, y luego `solidify` | las dos alas |

La pintura no va por posición (como el Erizo) sino por **cuatro atributos de vértice** que cada primitiva deja
puestos y que se borran antes de exportar: `fu` (a lo largo de la pieza), `fv` (a través, −1..1), `borde`
(canto de la hoja o escalón del segmento) y `tono` (un azar por pieza, para que el cepillado no se repita).

| dial | valor | qué mueve |
|---|---|---|
| `CABEZA` / `CUERPO` / `COLA` (+ `*_RADIO`) | curvas | eje y medio ancho/alto de cada tubo; la cabeza acaba en el gancho del pico |
| `COLA_PUAS` / `COLA_PUA` | 11 / 0,95 | segmentos de la cola y cuánto ensancha cada púa |
| `LOMO` / `LOMO_ALZA` | 6 placas / 0,07 | placas sobre el eje, montadas como tejas, y cuánto sube la punta de cada una |
| `HOJAS` | lista | cada placa lateral, cresta, aleta, ojo y branquia: material, curva, medio ancho, hacia dónde se abre, quilla |
| `ALA` / `ALA_ANCHO` / `ALA_GROSOR` | curva / 0,115 / 0,014 | el ala |
| `ALA_HUECOS` / `ALA_HUECO_U` / `ALA_HUECO_LARGO` / `ALA_HUECO_ALTO` / `ALA_HUECO_CENTRO` | 6 / 0,30–0,90 / 0,40 / 0,46 / −0,05 | los óvalos calados: cuántos, en qué tramo, su medio largo y medio alto, y dónde caen a través del ala |
| `PATAS` / `PATA_GARRA` / `PATA_ESCALON` | 2 por lado / 0,84 / 0,36 | curva, radio y segmentos de cada pata; dónde empieza la garra; cuánto ensancha cada segmento |
| `MARINO` / `AZUL` / `ACERO` / `FILO` | ver script | la placa en sombra, a la luz, la veta del cepillado y su canto |
| `PLATA` / `PLATA_SOMBRA` | ver script | el ala |
| `TURQUESA` / `LUZ` | ver script | la aleta y lo que emite (ojos, branquias, canto de las aletas) |
| `GRANO` / `GRANO_LARGO` | 55 / 0,7 | vetas del cepillado a través de la pieza y cuánto se estiran a lo largo |
| `ALETA_LUZ` / `ALETA_FILO_LUZ` | 0,45 / 0,9 | cuánto emite la franja turquesa de la aleta y su canto |
| `PLACA_METAL` / `PLACA_RUGOSO`, `ALA_METAL` / `ALA_RUGOSO` | 0,20 / 0,60, 0,10 / 0,75 | material |

Medido (2.ª versión, placas más anchas y cresta alta): 7 252 tris, caja 1,08 × 2,02 × 0,87, una pieza, `validar-modelo.py` **APTO**. En el
cliente: `assets/npcs/falce.glb` + `data/npcs/falce.json`, en el bestiario (MOVIMIENTO 0,020). En
`npc_catalog` desde la migración `2026.12.30.1` (4 en el 1-1, números provisionales). Norma low-poly (`--type=npc_normal --screen-size 190`): **1 error**, triángulos nunca visibles
15,6 % (las placas montadas unas sobre otras), y avisos de triángulos (7 252 contra 2 000–4 000) y de piezas.

Trampas, las tres medidas:

- **El cepillado con pocas vetas se lee como madera.** Con `GRANO` 14 el ruido estirado dibujaba curvas de
  nivel; a 55 son rayas finas.
- **Un metal plano parece transparente.** Con `metallic` 0,65 el ala reflejaba el fondo gris del render y se
  confundía con él. Metal bajo (0,20) y rugoso alto.
- **El color se calibra en el bestiario, no en Blender, y lo que falla es la saturación, no el brillo.** El sol
  del juego es cálido y le suma rojo a todo: una textura de media (0,097 0,136 0,216) salía (0,215 0,179 0,201)
  en pantalla, gris rosado. Oscurecerla dos veces no cambió nada. Con el rojo casi a cero y el azul alto
  (`AZUL` 0,006 0,028 0,150; `ACERO` 0,025 0,095 0,380) sale (0,159 0,166 0,234): azul marino.
- **Con las placas anchas, las patas casi no se ven desde arriba.** Asoman por los lados de la cabeza; en la
  lámina se abren más.

## NPC mecánico por código: el Bastión-10 (30-dic-2026)

Cuarto bicho por código y el primero de **superficie dura radial**: chasis de dos discos con ranura de luz,
torre hexagonal con reactor arriba, tres placas de blindaje y seis patas en púa. Láminas en
`source/3d-models/procedural/bastion-10/concepto/`.

```bash
blender --background --factory-startup --python tools/bastion-volumenes.py -- source/3d-models/procedural/bastion-10
#   SIN_TEXTURA=1 -> solo la forma y sus renders (segundos, para afinar la silueta)
```

Tres primitivas, y todo se repite cada 60°: una pata por cara de la torre y, en caras alternas, placa o panel
abierto con dos pistones.

| primitiva | qué es | para qué |
|---|---|---|
| `torno()` | perfil (radio, alto) girado con N lados | discos del chasis (30 lados), torre, collar y reactor (6) |
| `tubo()` | sección barrida entre dos puntos; con 4 lados es una caja que se afila | brazos, púas, rótulas, pistones |
| `placa()` | losa con las esquinas de arriba en chaflán, recostada contra la torre | el blindaje |

La pintura mezcla las dos técnicas anteriores: por **posición** lo que es del cuerpo (juntas del chasis, aspa y
pilotos de cada cara de la torre, hexágonos del reactor) y por **atributos** `fu`/`fv` lo que es de cada pieza
(franjas y rejilla de la placa, dónde empieza el granate de la púa, vástago del pistón).

| dial | valor | qué mueve |
|---|---|---|
| `DISCO_BAJO` / `RANURA` / `DISCO_ALTO` | perfiles | los dos discos del chasis y la ranura de luz entre ellos |
| `TORRE` / `COLLAR` / `REACTOR` | perfiles | la torre hexagonal, el marco granate y el reactor |
| `PLACA_Z` / `PLACA_RADIO` / `PLACA_ANCHO` / `PLACA_CHAFLAN` / `PLACA_GROSOR` | ver script | el blindaje: de dónde a dónde sube, cuánto se recuesta, ancho abajo y arriba |
| `HOMBRO` / `RODILLA` / `PUNTA` | (radio, alto) | las tres articulaciones de cada pata |
| `BRAZO` / `PUA` / `ROTULA` | ver script | grosor del brazo, de la púa y de las rótulas |
| `PISTON` / `PISTON_ABRE` / `PISTON_RADIO` | ver script | los pistones que flanquean cada panel abierto |
| `HIERRO` / `HIERRO_CLARO` / `MARFIL` / `MARFIL_SUCIO` / `GRANATE` / `LUZ` | ver script | la paleta |
| `JUNTAS` | 12 | juntas de panel alrededor del chasis |
| `DESCONCHADO` | 0,70 | umbral de la pintura saltada (con 0,62 se leía como camuflaje) |
| `FRANJAS` | 0,70–0,77 y 0,82–0,89 | las dos franjas granate, a lo alto de la placa y a lo largo del brazo |
| `REACTOR_ANILLOS` / `REACTOR_LUZ` / `RANURA_LUZ` / `PILOTOS_LUZ` | 3 / 1 / 1 / 1 | hexágonos concéntricos del reactor y cuánto emite cada luz |

Medido (1.ª versión): 1 732 tris, caja 1,74 × 2,01 × 1,28, una pieza, `validar-modelo.py` **APTO**. En el
cliente: `assets/npcs/bastion.glb` + `data/npcs/bastion.json`, en el bestiario (MOVIMIENTO 0,020). En
`npc_catalog` desde la migración `2026.12.30.2` (3 en el 1-1, números provisionales). Norma low-poly (`--type=npc_normal --screen-size 180`): **2 errores**, 30 aristas no-manifold
(la ranura de luz es un aro sin tapas) y triángulos nunca visibles 9,6 %; es el único de los cuatro que entra
casi en el rango de triángulos.

Decisión de forma: la lámina de geometría dibuja **seis** placas desde arriba y la de concepto deja el frente
abierto con el panel del aspa. Se siguió el concepto: tres placas alternas con tres paneles abiertos.

## NPC mecánico por código: el Tenaza-11 (30-dic-2026)

Quinto bicho por código y el primero de **superficie dura bilateral**: dos pinzas a proa, casco con seis módulos
blindados de núcleo en rombo, canal de luz central y bloque de motores a popa. Láminas en
`source/3d-models/procedural/tenaza-11/concepto/`.

```bash
blender --background --factory-startup --python tools/tenaza-volumenes.py -- source/3d-models/procedural/tenaza-11
#   SIN_TEXTURA=1 -> solo la forma y sus renders (segundos, para afinar la silueta)
```

Todo sale de **un contorno**, el octágono (un rectángulo con las esquinas en chaflán), usado de dos maneras:

| primitiva | qué es | para qué |
|---|---|---|
| `bloque()` | octágonos horizontales apilados (medio ancho, medio largo, chaflán, z) | módulos, aletas, hombros, canal, raíles, motores, toberas |
| `viga()` | octágonos verticales barridos a lo largo de Y | el casco y las dos pinzas |

La pintura decide por la **normal** de la cara qué es cada cosa (lomo, chaflán o costado) y por los atributos
`fu`/`fv` de cada bloque dónde va el rombo. Así el canto de metal cae solo en los chaflanes, sin UV
a mano.

| dial | valor | qué mueve |
|---|---|---|
| `CASCO` / `PINZA` | secciones (y, x, medio ancho, z abajo, z arriba, chaflán) | el casco y cada pinza; la x de `PINZA` es cuánto se abren, y el salto entre y = 0,60 y 0,62 es su escalón |
| `PINZA_PLACA` / `PINZA_PLACA_POS` | ver script | la placa de blindaje sobre el canto de fuera de cada pinza, hasta el escalón |
| `INCLINA` | −0,9 | cuánto se van a popa al subir las placas de costado y de pinza (de perfil salen en paralelogramo) |
| `MODULO` / `MODULO_X` / `MODULO_Y` | ver script | los seis módulos blindados: perfil, distancia al eje y sus tres posiciones |
| `HOMBRO` / `HOMBRO_POS` | ver script | la placa donde la pinza entra en el casco |
| `ALETA` / `ALETA_X` / `ALETA_Y` | ver script | las tres placas de cada costado |
| `CANAL` / `CANAL_Y` / `RIEL` / `RIEL_X` | ver script | la tira de luz central y los raíles que la flanquean |
| `MOTOR` / `MOTOR_Y` / `TOBERA` / `TOBERA_POS` / `REJA` / `REJA_POS` | ver script | el bloque de popa, sus dos bocas y las rejas de luz de encima |
| `VERDE_SOMBRA` / `VERDE` | (0,006 0,040 0,004) / (0,018 0,120 0,008) | el blindaje |
| `CANTO_SOMBRA` / `CANTO` | (0,018 0,026 0,016) / (0,055 0,072 0,048) | el metal de los chaflanes |
| `PIZARRA` / `PIZARRA_CLARA` | (0,008 0,014 0,022) / (0,022 0,036 0,052) | el lomo del casco y de las pinzas |
| `LUZ` | (0,16 1,00 0,00) | lo que emite |
| `ROCE` | 0,72 | umbral de la pintura rozada (menos = más roce) |
| `ROMBO` / `ROMBO_LUZ` | (0,36 0,62) / 1,0 | medio ancho y medio largo del núcleo, y cuánto emite |
| `REBORDE` / `REBORDE_PUNTA` | 0,66 / 0,90 | lomo de casco y pinzas: desde dónde empieza el reborde de metal a lo ancho, y desde qué avance la punta es toda de metal |
| `JUNTAS` / `JUNTA_ANCHO` / `JUNTA_TONO` | 6,5 / 0,016 / 0,25 | juntas de panel a lo largo de casco y pinzas: cuántas por unidad, grosor y cuánto color queda |
| `MARCO` | (0,58 0,66) | la junta que enmarca el lomo de cada módulo |
| `PLACA_JUNTA` | 0,07 | la junta que parte en dos cada placa de costado, de hombro y de pinza |
| `RENDIJAS` / `RENDIJA_Z` / `RENDIJA_LUZ` | 16 / (−0,050 −0,012) / 0,9 | las rendijas de luz de los costados |

**Calibrado en el bestiario, no en Blender** (la misma trampa del Falce): con la paleta de la lámina el lima
`(0,40 1,00 0,02)` salía **amarillo** en el pico del pulso (×3 satura rojo y verde a la vez), los cantos casi
blancos y la pizarra marrón por el sol cálido. Se bajó el rojo de la luz, se oscurecieron los cantos a menos de
la mitad y la pizarra se llevó hacia el azul.

Segunda pasada (misma fecha): escalón en las pinzas, placa de blindaje sobre cada una, placas de costado
inclinadas y más altas, y cantos a la mitad de claros. El canto pasó a pintarse **solo en las caras inclinadas**:
antes cubría también las verticales de cada bloque (el dial `BISEL`, retirado) y el bicho se leía gris.

Tercera pasada (misma fecha), solo pintura: el lomo de las pinzas va **hundido** (reborde de metal alrededor,
pizarra dentro; el hueco lo pone el mapa de normales, no la malla) y hay juntas de panel. `viga()` pasó a
escribir `fu`/`fv` (ancho del lomo y avance) para poder pintar el reborde. A tamaño de juego se leen el reborde
y el marco de los módulos; las juntas transversales, de 0,016, casi no llegan.

Medido (2.ª y 3.ª versión, misma malla): 1 124 tris, caja 0,99 × 2,01 × 0,30, una pieza, `validar-modelo.py` **APTO**. En el cliente:
`assets/npcs/tenaza.glb` + `data/npcs/tenaza.json`, en el bestiario (MOVIMIENTO 0,030). En
`npc_catalog` desde la migración `2026.12.30.3` (3 en el 1-1, números provisionales). Norma low-poly (`--type=npc_normal --screen-size 190`): **1 error**, triángulos nunca visibles
9,0 % (las bases de los bloques, hundidas en el casco); queda por debajo del rango de triángulos (2 000–4 000).

## NPC mixto por código: el Abisal-12 (30-dic-2026)

Sexto bicho por código y el primero **mitad orgánico, mitad máquina**: un bicho de quitina metido en una coraza.
Cabeza con dos garras y dientes a proa, anillo blindado con cinco módulos y dos aletas, cuello de tendones con
cuatro mangueras, vaina de popa con dos toberas. Láminas en `source/3d-models/procedural/abisal-12/concepto/`.

```bash
blender --background --factory-startup --python tools/abisal-volumenes.py -- source/3d-models/procedural/abisal-12
#   SIN_TEXTURA=1 -> solo la forma y sus renders (segundos, para afinar la silueta)
```

Es un **cuerpo de revolución alrededor del eje Y** (el largo), así que casi todo sale de tres primitivas:

| primitiva | qué es | para qué |
|---|---|---|
| `torno()` | un perfil (y, radio) girado alrededor de Y; admite centro, aplastado, torsión y sección en estrella | anillo, vaina, toberas, cuello, cabeza, ojos |
| `barrido()` | una sección redonda llevada por una curva | mangueras, garras (curva de Bézier), dientes |
| `caja()` / `radial()` | rectángulos apilados sobre una base orientada; `radial` la sienta sobre el cilindro | módulos y ventanas de luz |

Dos puntos del perfil con la misma `y` hacen un **escalón**: así salen las bandas salientes del anillo y de la
vaina y las placas de la cabeza, que se montan una sobre otra.

**Diales de forma** (todos al principio del script):

| dial | qué mueve |
|---|---|
| `ANILLO`, `VAINA` | perfiles de las dos piezas blindadas (`LADOS` = 16, con una cara plana mirando arriba) |
| `CABEZA`, `CABEZA_APLASTA`, `CABEZA_Z` | placas de la cabeza, cuánto se aplasta y a qué altura va |
| `CUELLO`, `CUELLO_ESTRELLA`, `CUELLO_TORSION` | el haz de tendones: perfil, cuánto entran y salen las fibras y cuánto giran |
| `MODULOS`, `MODULO`, `MODULO_LUZ` | dónde va cada módulo (ángulo desde arriba, y) y su tamaño; la ventana de luz |
| `VAINA_LUCES`, `VAINA_LUZ` | las tres ventanas de la vaina |
| `ALETA`, `ALETA_BISEL`, `ALETA_LUZ` | secciones de la aleta (x, borde de ataque, de salida, z, grosor) y su luz |
| `MANGUERAS`, `MANGUERA` | ángulos de las cuatro mangueras y su recorrido (y, radio al eje, radio del tubo) |
| `GARRA`, `GARRA_RADIO`, `GARRA_TRAMOS` | los cuatro puntos de control de la garra y su grosor de raíz a punta |
| `DIENTES`, `DIENTE`, `DIENTE_ABRE` | raíces de los dientes, su largo y cuánto se abren en abanico |
| `TOBERA`, `TOBERA_X`, `FUEGO`, `OJO` | toberas, el tapón de luz de dentro y los ojos |
| `ANTENA`, `ANTENA_RADIO`, `ANTENA_TRAMOS` | la manguera fina de cada lado de la cabeza al borde del anillo |
| `ALMENAS_N`, `ALMENA_ANILLO`, `ALMENA_VAINA` | los bloques sobre la banda de proa del anillo y sobre la de la vaina (y, giro, niveles) |

**Diales de pintura**: `PATINA*` (el verde del blindaje), `CANTO*` (metal de escalones y roce), `OXIDO`,
`QUITINA*` y `QUITINA_FILO` (azul del bicho y el filo claro de cada placa), `TENDON*`, `ACERO*` (mangueras),
`HIERRO`, `HUESO`, `LUZ` (cian), `OJO_COLOR` / `OJO_LUZ`; `LOSAS_Y`, `LOSAS_VUELTA`, `JUNTA`, `JUNTA_TONO` y
`LOSA_TONO` (el despiece en losas, con tono propio por losa), `ALMENAS` / `ALMENA_HUECO` / `BANDA_RADIO` (las
bandas salientes partidas en placas), `ROCE`, `OXIDO_UMBRAL`, `MALLA` (trenzado de las mangueras), `VENTANA` /
`VENTANA_HUECO` (segmentos de cada ventana), `RENDIJAS` / `RENDIJA_Y` (luces alrededor de cada tobera) y
`REMACHES` / `REMACHE_RADIO` / `REMACHE_Y` / `REMACHE_COLOR` (hileras de remaches pintados sobre las bandas).

Las losas se pintan **por la posición**, no por UV: ángulo alrededor del eje (`atan2`) y avance en Y, con media
losa de desfase por fila. El metal de canto va solo en las caras que miran a proa o a popa (`|ny| > 0,9`): con
0,5 los conos de la vaina salían enteros de metal.

**Calibrado en el bestiario** (2 vueltas): la pátina y el cian se leen a la primera. El canto de los módulos
salía tostado y se pasó a un gris verdoso; las mangueras salían cobrizas y se pasaron a acero azulado, y aun
así el sol cálido las deja algo cobrizas.

**2.ª pasada (misma tarde)**: la cabeza sale más (el anillo acaba en y = 0,52 en vez de 0,60 y la cabeza llega a
0,93, más gorda y sin bajar), garras más abiertas, dos **antenas** de manguera de la cabeza al anillo, **almenas**
de geometría (8 sobre la banda de proa del anillo y 8 sobre la de la vaina) y **remaches** pintados en dos
hileras. Los remaches casi no se ven ni en el render: quedan bajo los módulos y las almenas.

**Lo que el retrato no enseña**: el bestiario mira al bicho desde atrás y arriba, y desde ahí el anillo tapa la
cabeza. Tras la 2.ª pasada asoman una franja de la cabeza y las antenas, nada más. La cabeza solo se ve cuando
el bicho gira hacia la cámara; está comprobada en los renders de Blender, no en el juego.

Medido (2.ª versión): 2 808 tris, caja 1,06 × 2,01 × 0,84, una pieza, `validar-modelo.py` **APTO**. En el cliente:
`assets/npcs/abisal.glb` + `data/npcs/abisal.json`, en el bestiario (MOVIMIENTO 0,012). En
`npc_catalog` desde la migración `2026.12.30.4` (3 en el 1-1, números provisionales). Norma low-poly (`--type=npc_normal --screen-size 200`): **1 error**, triángulos nunca visibles
9,7 % (tapas de las piezas enterradas unas en otras); dentro del rango de triángulos (2 000–4 000).

## NPC mixto por código: la Tríada-13 (30-dic-2026)

Séptimo bicho por código y el primero de **simetría triple**: cuerpo de piel verde con un ojo naranja arriba,
tentáculos colgando y un pico, y tres brazos a 120° que acaban en acople de hierro, marco triangular hueco y
dos cañones. Láminas en `source/3d-models/procedural/triada-13/concepto/`.

```bash
blender --background --factory-startup --python tools/triada-volumenes.py -- source/3d-models/procedural/triada-13
#   SIN_TEXTURA=1 -> solo la forma y sus renders (segundos, para afinar la silueta)
```

Unidad = del eje del ojo a la boca de los cañones (radio 1); un brazo hacia +Y.

| primitiva | qué es | para qué |
|---|---|---|
| `cuerpo()` | anillos horizontales con el radio modulado por el ángulo (lóbulos hacia los brazos y bultos) | cuerpo, ojo, párpado |
| `barrido()` | una sección redonda llevada por una curva | brazos, acoples, cañones, tentáculos, pico, púas |
| `marco()` | un contorno hueco con grosor | el marco triangular de cada brazo |

**Diales de forma**: `BRAZOS` (ángulos), `CUERPO` / `CUERPO_LADOS` / `LOBULO` / `BULTO`, `OJO` / `PARPADO` /
`OJO_LADOS`, `PUAS` / `PUA` / `PUA_SUBE`, `BRAZO` / `BRAZO_LADOS`, `ACOPLE` / `ACOPLE_LADOS`, `MARCO_FUERA` /
`MARCO_DENTRO` / `MARCO_GROSOR` / `MARCO_REMACHES`, `CANON` / `CANON_LADOS`, `TENTACULOS` / `TENTACULO` /
`TENTACULO_FIN` / `TENTACULO_ONDA` / `TENTACULO_TRAMOS`, `PICO` / `PICO_RADIO` y `PIVOTE_EN_OJO`.

**Diales de pintura**: `PIEL_SOMBRA` / `PIEL` / `PIEL_CLARA` y `ESCAMAS` (la piel es un Voronoi: cada celda una
escama, clara en el lomo y oscura en el borde), `MOTA` / `MOTA_LUZ` / `MOTAS` / `MOTA_RADIO` (motas amarillas
que emiten), `IRIS_CENTRO` / `IRIS_BORDE` / `IRIS_LUZ` / `IRIS_APAGA` y `PUPILA` (la rendija va a lo largo de
Y), `HIERRO*` / `BRONCE` / `ROCE` (acoples y marcos), `REBAJE` / `REBAJE_TONO` / `LISTON_CLARO` (el panel hundido
de cada listón del marco y el canto claro que lo rodea), `REMACHE_RADIO` / `REMACHE_COLOR` y `ACERO*` (cañones;
la tapa de la punta es la boca, negra).

**El pivote** (`PIVOTE_EN_OJO`): una figura de tres brazos no tiene la caja centrada en su eje. Con el pivote en
el ojo gira sobre el ojo, pero `validar-modelo.py` lo **rechaza** («pivote desviado el 11,8 %»). Se dejó en el
centro de la caja, que es lo que pide el contrato: el ojo queda 0,21 a proa del pivote y al girar se desplaza.
Queda como decisión abierta en `PENDIENTES.md`.

**Calibrado en el bestiario** (2 vueltas): el iris emitía con verde 0,20 y en el pico del pulso se iba a
amarillo; se bajó a 0,11 y el pulso del cliente a un máximo de 2,4. Es la misma trampa del lima del Tenaza.

**2.ª pasada (misma tarde)**: el marco lleva **rebaje** (panel oscuro hundido con canto claro alrededor) y cinco
**remaches** por brazo, pintados por posición sobre sus caras de arriba y de abajo (`marco()` marca `fu` = 0
fuera y 1 dentro, y `borde` = 1). Los **tentáculos** pasan de 10 a 12, más gruesos, más abiertos (hasta radio
0,62) y serpenteando en S (`TENTACULO_ONDA`). Con una Bézier y un giro lineal salían como palos rectos desde
arriba; con la onda a 0,50 y 9 tramos salían en zigzag; quedó en 0,32 y 10 tramos.

Medido (2.ª versión): 3 002 tris, caja 1,81 × 1,61 × 0,77, una pieza, `validar-modelo.py` **APTO**. En el cliente:
`assets/npcs/triada.glb` + `data/npcs/triada.json`, en el bestiario (MOVIMIENTO 0,021). En
`npc_catalog` desde la migración `2026.12.30.5` (3 en el 1-1, números provisionales). Norma low-poly (`--type=npc_normal --screen-size 190`): **1 error**, triángulos nunca visibles
11,2 % (tapas de las piezas enterradas); dentro del rango de triángulos (2 000–4 000).

## NPC orgánico por código: la Anémona-14 (30-dic-2026)

Bicho orgánico radial: una **cúpula** de membrana gris azulada con una **roseta de diez pétalos** alrededor
de la boca, **ocho bulbos** de luz ámbar en tallo y **cuatro tentáculos** con cilios que se arquean y acaban en
gancho. Láminas en `source/3d-models/procedural/anemona-14/concepto/`. Es un NPC.

```bash
blender --background --factory-startup --python tools/anemona-volumenes.py -- source/3d-models/procedural/anemona-14
SIN_TEXTURA=1 ...   # solo la forma, renders en renders-forma/
```

Ejes: alto en Z, simétrica en X y en Y (el pivote cae solo en el eje de la boca). Unidad = del eje a la punta de
los bulbos cardinales. Primitivas: `cuerpo()` (anillos horizontales: la cúpula, con la boca hundida),
`barrido()` (bulbos con su tallo, tentáculos, cilios) y `suave()` (Catmull-Rom por los puntos de paso del
tentáculo). La roseta empezó pintada por posición (ángulo y radio en planta); desde la 2.ª pasada es geometría.

Diales de forma: `CUPULA` / `CUPULA_LADOS`, `BULBO` (perfil distancia–radio) / `BULBO_LADOS` / `BULBOS`
(ángulo y escala de cada uno) / `BULBO_Z`, `TENTACULO` (puntos de paso del primer cuadrante; los otros tres son
su espejo) / `TENTACULO_GROSOR` / `TENTACULO_LADOS` / `TENTACULO_SUAVE`, `CILIOS` (entre qué puntos lleva
cilios) y `CILIO` (largo, grosor, cuánto sube).

Diales de pintura: `MEMBRANA*`, `IRISADO` / `IRISADO_UMBRAL` (manchas violeta), `NERVIO*`, `FALDA` / `FALDA_Z`,
`BOCA` / `BOCA_BORDE` / `BOCA_RADIO`, `VENA_LUZ` / `VENA_ANCHO` (venas doradas de la membrana, emiten),
`PETALOS` / `PETALO_RADIO` / `PETALO_ANCHO` / `PETALO_PANZA` / `NERVIO_GROSOR` (la roseta), `AMBAR*`,
`BULBO_LUZ` / `BULBO_LUZ_BASE` / `BULBO_VENA` / `BULBO_VENA_ANCHO` / `NUCLEO_LUZ` / `NUCLEO` / `TALLO` (los
bulbos) y `PIEL*` / `PUNTA` (tentáculos).

Calibración en el bestiario: con el resplandor del bulbo a (1, 0,33, 0) y las venas a (1, 0,55, 0,04) los
bulbos salían **amarillos** en el juego; quedaron en (1, 0,20, 0) y (1, 0,38, 0,02), y el núcleo en
(1, 0,03, 0). Las venas, a 0,020 y 0,030 de medio ancho, salían como manchas; quedaron en 0,011 y 0,016.

**2.ª pasada (misma tarde)**: la **roseta en volumen**. Cada pétalo es un cordón en gota (`barrido()` de 4
lados) apoyado sobre la piel de la cúpula, cuya altura da `altura_cupula(radio)`. Diales: `ROSETA` (tiene que
coincidir con `PETALOS`) / `ROSETA_RADIO` / `ROSETA_ANCHO` / `ROSETA_PANZA` / `ROSETA_GROSOR` / `ROSETA_SALE` /
`ROSETA_PASOS` / `ROSETA_LADOS` (hoy `ROSETA_CARAS`, ver 3.ª pasada). La franja que antes pintaba el nervio se queda debajo, casi negra
(`NERVIO_SOMBRA`, `NERVIO_GROSOR` 0,034), como sombra de contacto. Y el **núcleo de los bulbos** pasa de una
banda de ruido a una brasa redonda en la cara de arriba y de abajo: distancia a su centro a lo largo (`NUCLEO`,
en `fv`) y hacia los costados (`NUCLEO_CARA`, en 1 − |nz|), con corazón claro (`NUCLEO_BLANCO`) y un cerco
oscuro alrededor (`NUCLEO_HALO`) que es lo que lo marca. Recortado solo por `fv` y por |nz| salía un parche
rectangular.

**3.ª pasada (31-dic-2026)**: los cordones salían angulosos (tubo de 4 lados, 7 pasos por lado). Ahora cada
pétalo es una **media caña** cerrada en lazo (`cordon()`): solo el arco de arriba, sin fondo ni tapas, porque
la mitad de abajo iba enterrada. Con `ROSETA_CARAS` = 4 es tan redonda como un tubo de 8 lados y gasta lo que
uno de 4; lo ahorrado se fue a 9 pasos por lado (`ROSETA_PASOS`). El arco se abre hacia fuera de
`ROSETA_CENTRO_Z` (un punto del eje bajo la cúpula) y su eje va algo hundido (`ROSETA_SALE` negativo) para que
los bordes no floten sobre las facetas de la cúpula. `ROSETA_GROSOR` 0,030.

Medido (3.ª versión): 3 764 tris, caja 2,19 × 2,03 × 0,68, una pieza, `validar-modelo.py` **APTO**. En el
cliente: `assets/npcs/anemona.glb` + `data/npcs/anemona.json`, en el bestiario (MOVIMIENTO 0,033). En
`npc_catalog` desde la migración `2026.12.31.1` (3 en el 1-1, números provisionales). Norma low-poly (`--type=npc_normal --screen-size 200`): **1 error**, triángulos nunca visibles
7,6 % (tapas de las piezas enterradas; bajó de 12,4 % al quitar el fondo de los cordones); dentro del rango de
triángulos (2 000–4 000), con unos 230 de margen.

## NPC mineral por código: el Prisma-15 (31-dic-2026)

Bicho mineral: un **racimo de cristales** de hielo que irradian de un **núcleo** (octaedro azul oscuro con un
rayo cian, arriba y en el centro), un **cristal grande** en diagonal y **tres octaedros satélite** sueltos
alrededor. Láminas en `source/3d-models/procedural/prisma-15/concepto/`. Es un NPC.

```bash
blender --background --factory-startup --python tools/prisma-volumenes.py -- source/3d-models/procedural/prisma-15
SIN_TEXTURA=1 ...   # solo la forma, renders en renders-forma/
```

Ejes: alto en Z. Unidad = del eje del núcleo a la punta de las cuatro agujas cardinales. Primitivas:
`cristal()` (aguja facetada: base, hombro, bisel opcional, punta) y `octaedro()` (núcleo y satélites). Todo con
**sombreado plano**: cada cara con su normal, que es lo que lo hace leerse como cristal. El racimo sale de un
generador con semilla fija: **cambiar `SEMILLA` cambia el racimo entero**.

Diales de forma: `SEMILLA`, `NUCLEO_POS` / `NUCLEO_FORMA`, `PRINCIPALES` / `PRINCIPAL_LARGA` /
`PRINCIPAL_CORTA` / `PRINCIPAL_ANCHO` / `PRINCIPAL_ELEVA` / `PRINCIPAL_LADOS` (las doce del plano; las cuatro
cardinales son las largas), `GRANDE` (acimut, elevación, largo, ancho) / `GRANDE_LADOS`, `RELLENO` /
`RELLENO_ELEVA` / `RELLENO_LARGO` / `RELLENO_LARGO_ARRIBA` / `RELLENO_ANCHO` / `RELLENO_LADOS`, `BARBA` /
`BARBA_ELEVA` / `BARBA_LARGO` (las que cuelgan), `HOMBRO` / `HOMBRO_PRINCIPAL` / `BISEL` / `PLANO` (el perfil
de cada aguja), `ARRANQUE`, `SATELITES` (acimut, radio, altura) y `SATELITE_FORMA`.

Diales de pintura: `HONDO` / `AZUL` / `HIELO` con `FACETA` / `FACETA_RANGO` (cada cara toma su tono según
hacia dónde mira su normal: es lo que separa una faceta de la vecina), `PUNTA_CLARA`, `TONO_PESO`, `IRIS_A/B/C`
/ `IRIS_UMBRAL` / `IRIS_PESO` (vetas irisadas), `FISURA` / `FISURA_ANCHO` / `FISURA_ESCALA`, `CRISTAL_LUZ` /
`CRISTAL_LUZ_HASTA` / `CRISTAL_LUZ_FUERZA` (resplandor azul en la base de cada aguja), `CRISTAL_METAL` /
`CRISTAL_RUGOSO`, `NUCLEO*`, `RAYO` / `RAYO_CENTRO` / `RAYO_ANCHO` / `RAYO_TUERCE` / `RAYO_HALO` y
`SATELITE_HIELO` / `SATELITE_AZUL` / `SATELITE_CORTE`.

Afinado: con el relleno a 0,34–0,70 de largo no asomaba entre las agujas principales y con el hombro a
0,55–0,80 las puntas salían romas; quedó en 0,45–0,88 y el hombro de las principales en 0,28–0,45. Las fisuras
a escala 7 y ancho 0,009 eran garabatos; quedaron en 3,5 y 0,005. En el juego el sol cálido tiñe de crema las
caras que miran arriba: se lee como refracción y se dejó.

**2.ª pasada (misma mañana)**: el **cristal grande** deja de ser una aguja y pasa a `prisma()`: fuste hexagonal
de ancho constante y **punta en cincel** (acaba en una arista). Diales: `GRANDE_PLANO` / `GRANDE_GIRO` /
`GRANDE_FUSTE` / `GRANDE_BASE` / `GRANDE_CINCEL`. Gasta los mismos sorteos del generador que gastaba como aguja,
así que el resto del racimo no cambió. Y las **agujas salen del centro**: `ARRANQUE` de 0,06 a 0,17, base más
estrecha (`RAIZ` 0,30, antes 0,50 fijo) y **sin tapa en la base** (`loft(tapa_base=False)`): nacen bajo el
núcleo, que es quien tapa el centro. Eso bajó los triángulos a 1 984, por debajo del mínimo de la norma
(2 000), y `RELLENO` subió de 78 a 86.

Medido (2.ª versión): 2 128 tris, caja 2,05 × 2,00 × 1,13, una malla, `validar-modelo.py` **APTO**. En el
cliente: `assets/npcs/prisma.glb` + `data/npcs/prisma.json`, en el bestiario (MOVIMIENTO 0,021). En
`npc_catalog` desde la migración `2026.12.31.2` (3 en el 1-1, números provisionales). Norma low-poly (`--type=npc_normal --screen-size 200`): **1 error**, triángulos nunca visibles
**17,1 %** (era 33,6 %): las agujas se siguen cruzando cerca del centro.

## NPC mineral por código: la Geoda-16 (31-dic-2026)

Bicho mineral: una **cáscara de roca** abierta por arriba que deja ver una **cavidad** azul con un **núcleo**
de luz; alrededor de la boca, **placas de roca** blanca en remolino; por fuera, una corona de **agujas de
cristal**, con dos grandes a proa y a popa. Láminas en `source/3d-models/procedural/geoda-16/concepto/`. Es un
NPC.

```bash
blender --background --factory-startup --python tools/geoda-volumenes.py -- source/3d-models/procedural/geoda-16
SIN_TEXTURA=1 ...   # solo la forma, renders en renders-forma/
```

Ejes: alto en Z. **La boca mira arriba (+Z)**: la vista «frontal» de la lámina es la vista de la cámara del
juego; si la boca mirase al frente, desde arriba solo se vería una bola de roca. Las dos agujas grandes van en
±Y; unidad = del eje a su punta. Primitivas: `cuerpo()` (anillos horizontales: cáscara, cavidad, núcleo; con
ruido en el radio para la roca), `cristal()` (aguja facetada sin tapa en la base, como en el Prisma) y
`placa()` (hoja de roca en espiral, sección en rombo, borde mellado). Sombreado plano. Semilla fija
(`SEMILLA`). `orientar_cerradas()` da la vuelta a las piezas cerradas que queden con el volumen negativo (hoy
ninguna: es una guarda).

Diales de forma: `SEMILLA`, `CASCARA` / `CAVIDAD` (perfiles z–radio; comparten el borde) / `LADOS` /
`CASCARA_RUIDO`, `NUCLEO_POS` / `NUCLEO_RADIO` / `NUCLEO_LADOS`, `DIENTES` / `DIENTE` / `DIENTE_SUBE`
(cristales de la pared de la cavidad), `PRINCIPALES` (acimut, largo, ancho de cada aguja principal) /
`PRINCIPAL_LADOS`, `RELLENO` / `RELLENO_ELEVA` / `RELLENO_LARGO` / `RELLENO_ANCHO` / `RELLENO_LADOS`, `HOMBRO`
/ `BISEL` / `PLANO` / `ARRANQUE` / `RAIZ`, `PLACAS` / `PLACA` (acimut de la primera, cuánto gira, radio al
nacer y al acabar, altura al nacer y al acabar) / `PLACA_ANCHO` / `PLACA_GRUESO` / `PLACA_TRAMOS` /
`PLACA_DIENTE` y `TROZO` / `TROZO_ANCHO` / `TROZO_TRAMOS` (los trozos pequeños entre placas).

Diales de pintura: `FACETA` / `FACETA_RANGO`, `ROCA_SOMBRA` / `ROCA` / `ROCA_CLARA` / `ROCA_GRANO` /
`ROCA_RUGOSO` / `CASCARA_TONO`, `HONDO` / `AZUL` / `HIELO` / `PUNTA_CLARA` / `TONO_PESO` / `FISURA*` /
`CRISTAL_*` (el cristal, como en el Prisma), `CAVIDAD_HONDO` / `CAVIDAD_COLOR` / `CAVIDAD_LUZ` /
`CAVIDAD_LUZ_FUERZA` / `CAVIDAD_CERCA` / `CAVIDAD_ALCANCE` (la cavidad emite, más junto al núcleo) y
`NUCLEO_LUZ`.

Afinado de forma: con las placas naciendo a radio 0,64 y 0,13 de medio ancho tapaban casi todas las agujas;
quedaron en 0,52 y 0,105 / 0,08, y las agujas se alargaron (diagonales 0,90, relleno 0,62–0,86).

**La roca blanca sale naranja en la sombra.** La luz ambiente del juego es cálida a propósito
(`lighting.json`: `ambient_color` ff855c a 0,55) y la luz principal es cian: una cara blanca que no mira a la
luz principal se tiñe de salmón. Con la roca a (0,78, 0,82, 0,90) las caras en sombra de las placas salían
naranja vivo; se bajó el rojo en dos pasos hasta `ROCA_CLARA` (0,32, 0,57, 0,92) y quedó en un 2,4 % de
píxeles anaranjados y apagados (medido sobre el recorte del retrato). No es un fallo de normales: se comprobó
(`orientar_cerradas` no dio la vuelta a ninguna pieza y la textura no tiene un solo píxel con más rojo que
verde). Vale para cualquier albedo claro y neutro.

**2.ª pasada (31-dic-2026): placas rotas y cavidad honda.**

- **Placas.** `PLACA_GRUESO` 0,065 → 0,100; el grueso baila ahora igual que el ancho (`PLACA_DIENTE` 0,26) y
  la cresta de la hoja se va a un lado u otro en cada tramo (`PLACA_CRESTA` 0,35, fracción del medio ancho):
  dejan de ser medias lunas limpias. Del canto de fuera salen **astillas** de roca: `ASTILLAS` (por placa,
  por trozo) = (2, 0), `ASTILLA` (largo mínimo y máximo, ancho), `ASTILLA_RUMBO` (cuánto hacia fuera, a lo
  largo de la hoja y arriba). Con 3 por placa, 1 por trozo, `PLACA_CRESTA` 0,55 y `PLACA_DIENTE` 0,34 el
  remolino se deshacía en el juego: a 200 px tanta esquirla se lee como ruido.
- **Cavidad.** Perfil `CAVIDAD` más hondo (fondo de −0,32 a −0,42) y más ancho abajo. Los cristales de la
  pared (`DIENTES` 18 → 22, `DIENTE` más largos y anchos) llevan su color: `DIENTE_COLOR` / `DIENTE_LUZ`, más
  claros que la pared; van marcados con `tono` = 1. La pared emite menos (`CAVIDAD_LUZ_FUERZA` 0,45 → 0,28,
  alcance 0,30 → 0,26) para que el hueco se lea oscuro.
- **El núcleo no puede ir en el fondo.** Con el núcleo a z −0,21 no se veía en el juego: la cámara mira
  inclinada y el borde de la boca lo tapa. Quedó flotando a −0,10 (`NUCLEO_POS`), con `NUCLEO_RADIO` 0,100.
  En los renders cenitales de Blender sí se veía; lo delató el retrato del bestiario.

**3.ª pasada (31-dic-2026): la roca, gris oscura.** Con la roca azulada, placas y agujas tenían casi el
mismo color en el juego y el remolino se perdía. `ROCA_SOMBRA` / `ROCA` / `ROCA_CLARA` bajaron a
(0,06, 0,09, 0,16) / (0,14, 0,20, 0,31) / (0,24, 0,33, 0,48): en el juego se lee gris piedra (la luz del
mundo la aclara mucho) y el remolino se separa del cristal azul. Solo cambia la pintura.

Medido: 2 560 tris, caja 1,84 × 2,00 × 0,83, una malla, `validar-modelo.py` **APTO**. En el cliente:
`assets/npcs/geoda.glb` + `data/npcs/geoda.json`, en el bestiario (MOVIMIENTO 0,025; naranja 2,6 % del
recorte). **En `npc_catalog` desde la migración 2026.12.31.3** (3 en el 1-1 de dev, 5600/4000, números
provisionales). Norma low-poly (`--type=npc_normal --screen-size 200`): **1 error**,
triángulos nunca visibles **25,4 %** (la mitad de abajo de la cáscara, las agujas que apuntan abajo y las
bases bajo las placas).

## NPC mecánico por código: la Égida-17 (31-dic-2026)

Máquina bilateral: **escudo en media luna** a proa (placa blanca con raya roja sobre casco azul marino),
**reactor** de cúpula ámbar en el centro y **dos brazos** largos a popa, articulados con bisagra y pistón, con
un **propulsor** en cada punta. Láminas en `source/3d-models/procedural/egida-17/concepto/`. Es un NPC.

```bash
blender --background --factory-startup --python tools/egida-volumenes.py -- source/3d-models/procedural/egida-17
SIN_TEXTURA=1 ...   # solo la forma, renders en renders-forma/
```

Ejes: escudo hacia +Y, alto en Z, simetría en X; unidad = medio largo (frente del escudo a propulsores).
Superficie dura sobre el octágono, como la Tenaza, con tres primitivas nuevas: `arco()` (octágono barrido por
un arco de círculo: el escudo y su placa), `torno()` (perfil radio–z girado: base, aro y cúpula del reactor)
y `cilindro()` (tubo entre dos puntos: bisagras, horquillas, pistones). `viga()` y `bloque()` son las de la
Tenaza. El atributo `borde` marca la clase de pieza (escudo / brazos) para la pintura.

Diales de forma: `ESCUDO_CENTRO_Y` / `ESCUDO_RADIO` / `ESCUDO_ANGULO` / `ESCUDO_TRAMOS` (el círculo cuyo canto
de fuera pasa por el frente y acaba en los cuernos), `ESCUDO_ANCHO` / `ESCUDO_Z` / `ESCUDO_CHAFLAN` (centro y
cuernos), `PLACA_ANGULO` / `PLACA_ANCHO` / `PLACA_Z` / `PLACA_CHAFLAN` / `PLACA_DENTRO`, `MENTON` / `MENTON_Y`,
`REACTOR`, `BASE` / `ARO` (perfiles de torno), `CUPULA_RADIO` / `CUPULA_Z` / `CUPULA_ALTO` / `CUPULA_ANILLOS`,
`REACTOR_LADOS`, `GRAPA` / `GRAPA_RADIO`, `BRAZO` / `BRAZO_PLACA` (secciones de viga), `PROPULSOR` /
`PROPULSOR_POS`, `BISAGRA` / `BISAGRA_LADOS`, `HORQUILLA`, `PISTON` / `PISTON_FUNDA` / `PISTON_LADOS`.

Diales de pintura: `MARFIL_SOMBRA` / `MARFIL`, `AZUL_SOMBRA` / `AZUL` / `AZUL_CANTO`, `ROJO`, `ACERO_SOMBRA` /
`ACERO`, `ORO`, `OXIDO`, `AMBAR` / `AMBAR_CLARO`, `ROCE`, `RAYA_ESCUDO` / `RAYA_BRAZO` (la raya roja, en
coordenadas de la pieza), `JUNTAS_ESCUDO` / `JUNTAS_BRAZO` / `JUNTA_ANCHO` / `JUNTA_TONO`, `BRANQUIAS` (las
tres rendijas del brazo), `BANDA` (el oro de bisagras y fundas), `CELDAS` / `CELDA_LINEA` / `CUPULA_LUZ` (la
malla de celdas de la cúpula, un Voronoi).

Afinado: las placas blancas se estrecharon (`PLACA_ANCHO` 0,100 → 0,084; las de los brazos de 0,066–0,072 a
0,056–0,060) para que el azul asome desde arriba. Calibrado en el bestiario: el ámbar con verde 0,33 / 0,56
salía **amarillo** en el juego → `AMBAR` (1, 0,20, 0) y `AMBAR_CLARO` (1, 0,36, 0,02); el blanco neutro
salía rosado por la luz ambiente cálida → `MARFIL` (0,45, 0,56, 0,59), con menos rojo.

**2.ª pasada (31-dic-2026): mentón, cuernos, quiebro y boca de propulsor.**

- **Mentón facetado.** `MENTON` pasa a tres niveles que se ensanchan al subir (de frente queda en facetas) y
  se añade `FRONTAL` / `FRONTAL_Y`, la placa blanca del frente del escudo (clase `LISO`: sin raya ni juntas).
  Queda a proa: con la cámara del juego solo se ve cuando el bicho gira.
- **Cuernos anchos.** `ESCUDO_ANCHO` en la punta 0,055 → 0,092 y `ESCUDO_CHAFLAN` 0,022 → 0,030; la placa
  blanca se acorta (`PLACA_ANGULO` 76 → 70) y cada cuerno acaba en un bloque azul.
- **Quiebro en los brazos.** `BRAZO_PLACA` es estrecha junto a la bisagra y se abre en diagonal entre
  y = −0,05 y −0,15. `viga()` reparte ahora `fv` por **distancia** y no por índice de sección: así la raya y
  las rendijas no se mueven al añadir secciones.
- **Boca de propulsor.** El brazo acaba en una caja más alta que él (escalón, tres secciones nuevas en
  `BRAZO`) con la cara de popa en rampa; la luz (`PROPULSOR`) asoma por la rampa, enmarcada en azul, y se ve
  desde arriba y desde atrás.

Medido: 2 188 tris, caja 1,23 × 2,02 × 0,39, una malla, `validar-modelo.py` **APTO**. En el cliente:
`assets/npcs/egida.glb` + `data/npcs/egida.json`, en el bestiario (MOVIMIENTO 0,022). **En `npc_catalog` desde la
migración 2026.12.31.4** (3 en el 1-1 de dev, 4600/5600, números provisionales). Norma low-poly (`--type=npc_normal --screen-size 200`): **1 error**, triángulos nunca visibles
**13,4 %** (lo de abajo del casco y lo que tapan las placas).

## NPC mecánico por código: el Monolito-18 (31-dic-2026)

Un **cubo** de blindaje oscuro en franjas, con ventanas de luz; **esquineras** de marfil con doble raya roja
en las ocho esquinas; **tiras de luz** ámbar en las cuatro aristas verticales; arriba, un **reactor** de
cúpula ámbar con cuatro vigas en aspa; y una **compuerta** por cara, la de proa abierta (el hangar). Láminas
en `source/3d-models/procedural/monolito-18/concepto/`. Es un NPC. **Las Égidas son sus protectoras** (lo dijo
el usuario al encargarlo): es dato de diseño, hoy no hay nada en el server que las ate.

```bash
blender --background --factory-startup --python tools/monolito-volumenes.py -- source/3d-models/procedural/monolito-18
SIN_TEXTURA=1 ...   # solo la forma, renders en renders-forma/
```

Ejes: hangar abierto hacia +Y, alto en Z; unidad = el lado del cubo (de −0,5 a 0,5). Casi todo sale de una
primitiva, `placa()`: octágonos apilados a lo largo de un eje **local** y llevados a su sitio con una matriz
(`en_techo()` para lo que va apoyado en horizontal, con giro y espejo; `en_cara(k)` para lo que va pegado a
una de las cuatro caras). El cubo es **una sola piel en escalera** (franjas que salen y franjas hundidas), sin
tapas interiores. `torno()` hace el reactor. El atributo `tono` vale 1 en la cara de fuera de cada placa: así
la pintura sabe cuál es la cara vista aunque la pieza esté de pie; `borde` da la clase de pieza de marfil.

**El hangar va pintado, no modelado.** La boca abierta es una placa (`BOCA`) con el hueco oscuro, las pistas
de luz y un resplandor de fondo: a tamaño de juego se lee abierto y no cuesta la cavidad.

Diales de forma: `MEDIO` / `HUNDE` / `FRANJAS` / `ALTO` / `ARISTA` (el cubo), `COLUMNA` (parte en dos cada
tira de luz), `ESQUINERA` / `ESQUINERA_POS`, `VIGA` / `VIGA_RADIO`, `PANEL` / `PANEL_RADIO` (los cuatro del
techo), `BASE`, `CUPULA_RADIO` / `CUPULA_Z` / `CUPULA_ALTO` / `CUPULA_ANILLOS`, `REACTOR_LADOS`,
`COMPUERTA_Z`, `MARCO`, `HOJA`, `BOCA`, `DINTEL` / `DINTEL_SUBE`.

Diales de pintura: `CASCO_SOMBRA` / `CASCO` / `CASCO_CANTO`, `PLACAS` (escala del Voronoi de celdas cuadradas
que da un tono por placa), `VENTANAS` / `VENTANA_CUANTAS` / `VENTANA_TAMANO` / `VENTANA_LUZ`, `ARISTA_LUZ`,
`MARFIL_SOMBRA` / `MARFIL`, `ROJO_SOMBRA` / `ROJO`, `ACERO_SOMBRA` / `ACERO`, `OXIDO`, `AMBAR` /
`AMBAR_CLARO`, `ROCE`, `RAYA` (doble raya de las esquineras), `RANURA` (la de las vigas), `HOJA_JUNTA` /
`JUNTA_TONO`, `CELDAS` / `CELDA_LINEA` / `CUPULA_LUZ`, `PISTAS` / `PISTA_ANCHO` / `HANGAR_FONDO` /
`HANGAR_LUZ`. Los colores salen de la calibración de la Égida (ámbar con verde 0,20; marfil con poco rojo).

Afinado: la primera forma daba 1 776 tris (por debajo del mínimo de 2 000 de la norma); se añadieron los
cuatro paneles del techo, dos franjas más y más lados y anillos en la cúpula.

Medido: 2 088 tris, caja 1,14 × 1,14 × 1,19, una malla, `validar-modelo.py` **APTO**. En el cliente:
`assets/npcs/monolito.glb` + `data/npcs/monolito.json` (230 px, el más grande de los hechos por código), en
el bestiario (MOVIMIENTO 0,013). **Sin alta en `npc_catalog`.** Norma low-poly (`--type=npc_normal
--screen-size 230`): **1 error**, triángulos nunca visibles **14,0 %** (la cara de abajo y lo que tapan las
piezas pegadas).

**El bestiario se quedó sin tiempo.** Con 26 especies el tope total de 60 s del modo bestiario
(`timeouts.bestiary_sec` en `data/config/autotest.json` del cliente) saltó justo en el Monolito, el último:
no era el modelo. Subido a 90 s.

### 2.ª pasada del Monolito (31-dic-2026): tiras continuas, antenas y hangar con hueco

Pedida por el usuario. Lo que el primer párrafo de arriba dice del hangar pintado y de `BOCA` ya no vale.

- **Tiras de luz continuas.** Antes eran pintura en el chaflán del cubo y las franjas hundidas las cortaban a
  trazos. Ahora son **piezas**: dos por arista, de arriba abajo, con material propio (`Luz`). Diales `TIRA`
  (sección y alto) y `TIRA_APARTA` (cuánto se apartan de la columna). El chaflán queda oscuro y el dial
  `ARISTA_LUZ` desaparece.
- **Antenas.** Dos grupos de tres a popa del techo. Diales `ANTENA_GRUPOS`, `ANTENAS` (dx, dy, alto de cada
  una) y `ANTENA_GRUESO` (base y punta). El alto tiene techo: con 0,23 la caja medía 1,275 de alto y
  `validar-modelo.py` **rechazaba** («el alto no es la dimensión menor»); con 0,138 no pasan de la cúpula.
- **Hangar con hueco.** `cubo_con_hangar()` resta una caja (`HUECO`: medio ancho, medio alto y hasta qué y
  llega el fondo) al cubo y al marco de proa con un booleano EXACT. Las paredes del hueco salen con el
  material `Hangar`: oscuras, con resplandor que crece hacia el fondo (`HANGAR_FONDO`, boca y fondo) y pistas
  de luz en el suelo (`PISTAS` ahora por unidad de ancho, `PISTA_ANCHO`, `HANGAR_LUZ`).
- **El booleano, una pieza por vez.** Con el cubo y el marco en la misma malla (dos cáscaras solapadas) el
  booleano devolvía el cortador y se comía el cubo: quedaban las piezas sueltas en el aire y la caja crecía.
  `_vaciada()` vacía cada pieza por separado y `cubo_con_hangar()` **falla** si el resultado no tiene casco,
  hueco, el alto del cubo o se sale por proa.
- Los materiales se crean una sola vez (`materiales()`): el cubo y el cortador necesitan las mismas ranuras.

Medido: **2 504 tris**, caja 1,14 × 1,14 × 1,19, **APTO**, bestiario 26 retratos, MOVIMIENTO 0,036. Norma
low-poly: **1 error**, triángulos nunca visibles **20,3 %** (sube desde 14,0 %: las caras del cubo que tapan
las tiras y las paredes del hueco que la cámara no alcanza).

### Alta del Monolito en dev (31-dic-2026)

Migración `2026.12.31.5` de `mex-orbit-data-base`: 7000/3800 (90 s de TTK con el ION-1, el peldaño tras la
Égida), velocidad 120, daño 32, no agresivo, **2** en el 1-1. Números **provisionales** por escalera.
**Sin escolta**: las Égidas aparecen por su cuenta. Autotest completo OK (26 especies, 0 muertes).

## Las especies anteriores viven solo aquí (31-dic-2026)

Pedido por el usuario: vex, vexor, skarn, ferox, skarnox, gravit, mordax, gravon, vorax y aci-01…aci-05
salieron del cliente y del server (migración `2026.12.31.6`). Aquí queda todo lo necesario para volver a
montarlas: el master de cada una en `source/3d-models/<bicho>.glb` y su ficha del cliente, con los diales
calibrados (tamaño, giro, pulso, huesos), en `source/3d-models/fichas-cliente/<bicho>.json`. Los GLB de juego
con esqueleto (vex, vexor, ferox, vorax) no se copiaron: salen del master con `riguear-modelo.py` y los
diales de este README, y siguen en el historial de git del cliente.

## Primera NAVE por código: la Nimbo-03 (31-dic-2026)

La primera nave y la más básica. Un **huevo**: casco bajo (panza negra acanalada, paneles rojos, banda de
aluminio que envuelve la proa), **cúpula** de cristal oscuro encima, **cono** de proa, **un propulsor** a
popa y dos **aletas**. Láminas en `source/3d-models/procedural/nimbo-03/concepto/`.

```bash
blender --background --factory-startup --python tools/nimbo-volumenes.py -- source/3d-models/procedural/nimbo-03
SIN_TEXTURA=1 ...   # solo la forma, renders en renders-forma/
```

Ejes: proa hacia +Y, alto en Z; unidad ≈ la eslora. Lo nuevo frente a los NPCs:

- **Formas curvas por tabla.** Casco y cúpula son un `loft()` de secciones a lo largo de la eslora; cada
  tabla (`CASCO`, `CUPULA`) da pocos puntos de control y `curva()` los interpola (Catmull-Rom). La sección
  es una superelipse (`*_CUADRA`: 1 = elipse, menos = más cuadrada).
- **Las zonas del casco se pintan, no se modelan.** El casco es una sola piel con dos atributos (`fu` =
  altura en la sección, 0 panza … 1 cintura; `fv` = eslora, 0 popa … 1 proa) y el shader decide qué es
  panza, rojo o aluminio.
- **Marcadores para el cliente.** Al exportar se añaden nodos vacíos `tobera_1` (su **escala** es el ancho
  de la boca: el cliente la lee de ahí), `canon_izq` y `canon_der`. Se mueven con el pivote. No hace falta
  `marcar-anclajes.py`: aquí las posiciones se conocen, no se miden.
- `torno()` gira el perfil alrededor del eje **Y** (proa/popa), no del vertical.

Diales de forma: `CASCO` (y, medio ancho, z de panza, z de cintura), `CASCO_ANILLOS` / `CASCO_LADOS` /
`CASCO_CUADRA` / `CASCO_TECHO`, `CUPULA` (y, medio ancho, z de base, alto), `CUPULA_ANILLOS` /
`CUPULA_LADOS` / `CUPULA_CUADRA`, `PROA` / `PROA_ARO` / `PROA_CONO`, `POPA` / `POPA_COLLAR` / `POPA_ARO` /
`POPA_DENTRO`, `TORNO_LADOS`, `ALETA` (raíz y punta), `TOBERA_Y` / `TOBERA_ANCHO`, `CANON`.

Diales de pintura: `ROJO_SOMBRA` / `ROJO`, `ALUMINIO_SOMBRA` / `ALUMINIO`, `PANZA` / `PANZA_CLARA`,
`CRISTAL` / `CRISTAL_BRILLO` (el reflejo va pintado: la textura es opaca), `MARCO`, `ASIENTO`,
`ACERO_SOMBRA` / `ACERO`, `OSCURO_SOMBRA` / `OSCURO`, `AMBAR`, `PANZA_HASTA`, `COSTILLAS`, `ALU_RAMPA` /
`ALU_LINEA` (la línea del aluminio: a popa vale más de 1, o sea que no hay, y baja hacia la proa), `JUNTA`,
`PANEL`, `LUZ_COSTADO`, `BRANQUIAS`, `NERVIO`, `ARO`, `ASIENTO_CAJA`, `LUZ_CABINA`, `ALETA_LUZ`.

Afinado:

- Con el aluminio hasta popa (`ALU_LINEA` 0,80) desde arriba no se veía rojo: solo cúpula y un aro gris. A
  popa ya no hay aluminio.
- El asiento pintado en el cristal salía como un cuadro naranja: más pequeño y oscuro.
- **`view_anchors.tscn` no vale para juzgar color.** Ahí el aluminio salía marrón; pero la Phoenix, que en
  el juego es gris, sale igual de roja en esa escena. Vale para los anclajes y la silueta. Aun así el
  aluminio y el acero se dejaron con poco metal y gris frío (los valores del marfil de la Égida, que sí se
  calibró en el bestiario). **El color de la Nimbo no se ha visto con la luz del juego.**

Medido: **1 732 tris**, caja 0,74 × 1,11 × 0,52, una malla, `validar-modelo.py` **APTO**, marcadores
`tobera_1`, `canon_izq`, `canon_der` (en su sitio en `renders/juego-anclajes.png`). En el cliente:
`assets/ships/nimbo.glb` + `data/ships/nimbo.json`. **Sin alta en `ship_catalog`**: ningún jugador la lleva.
Norma low-poly (`--type=player_ship --screen-size 141`): **2 errores**, 20 aristas no-manifold y 30,8 % de
triángulos nunca visibles (la tapa del casco bajo la cúpula, la base de la cúpula y las tapas de los tornos).

### La Nimbo vuela en dev (31-dic-2026)

Migración `2026.12.31.7` de `mex-orbit-data-base` (números de la Phoenix, provisionales) y las dos cuentas de
dev con la Nimbo activa. Autotest completo OK. Capturas del juego en `renders/juego-cerca.png` y
`renders/juego-vuelo.png`: el rojo se lee, la llama sale de `tobera_1` y la barra de vida queda en su sitio.

Calibrado con esas capturas:

- **Aluminio y acero, aún más fríos** (`ALUMINIO` 0,38 / 0,60 / 0,70): con 0,48 de rojo salían rosados.
- **Interior del propulsor.** Los álabes pintados (`fract` sobre la vuelta) salían como un dibujo de
  laberinto en el juego. Ahora es oscuro con resplandor ámbar que crece hacia el fondo (`TOBERA_LUZ`: cuánto
  emite en la boca y en el fondo).

### 2.ª pasada de la Nimbo (31-dic-2026): máscara de proa, rejillas y turbina

Pedida por el usuario; los números no se tocan.

- **Máscara de aluminio.** En la proa el aluminio ya no baja hasta la panza: la línea se queda a media
  altura (`ALU_LINEA` proa 0,60) y por debajo asoman dos **mejillas rojas**; el aluminio baja solo por el
  centro, hacia el cono (`BRAZO`: desde qué eslora, medio ancho abajo, cuánto abre con la altura y desde qué
  altura).
- **Rejillas** pintadas: tres rendijas en el aluminio del costado (`REJILLA`) y las del nervio de la cúpula
  (`REJILLA_NERVIO`). Se suman a las del panel rojo (`BRANQUIAS`).
- **Turbina modelada.** `ALABES` álabes dentro del propulsor (`ALABE`: radio de dentro, de fuera y fondo;
  `ALABE_CUERDA`: media cuerda y medio grueso; `ALABE_GIRO`), material propio casi negro: se leen a
  contraluz del resplandor del fondo.
- **La boca del propulsor estaba tapada.** `loft()` cierra los dos extremos, y el aro y el interior del
  propulsor acababan en la boca: había un disco plano justo ahí. Era el «dibujo de laberinto» de la primera
  versión y tapaba la turbina. `loft()` y `torno()` llevan ahora `tapas=(primera, última)` y esos dos van
  abiertos. Se vio con un render desde popa (`renders/popa.png`): ninguna de las cinco vistas del script
  mira al propulsor por detrás.

Medido: **1 816 tris**, **APTO**, marcadores en su sitio. Norma low-poly: **1 error**, triángulos nunca visibles 27,7 % (las 20 aristas no-manifold eran las dos tapas de la boca y ya no están). En el juego (capturas `renders/juego-cerca.png` y
`juego-vuelo.png`, cuenta del autotest, autotest completo OK antes de abrir la boca): aluminio plateado,
mejillas, rejillas y luces se leen. **La turbina solo se ha visto en Blender**, no en el juego.

## Segunda nave por código: la Manta-04, una geometría y tres diseños

Pedida el 31-dic-2026: «siempre es la misma base pero con diferente textura». `tools/manta-volumenes.py`
modela UNA malla y la pinta según `DISENO=base|fuego|polar`; cada diseño sale en su carpeta
(`source/3d-models/procedural/manta-04/<diseño>/`) con su GLB, texturas, renders y reporte. Las láminas
están en `concepto/` y la comparativa en `tres-disenos.png`.

```bash
DISENO=fuego blender --background --factory-startup --python tools/manta-volumenes.py -- source/3d-models/procedural/manta-04
```

**Forma** (común a los tres; proa a +Y): cuerpo por secciones (`CUERPO`, `CUERPO_ANILLOS`, `CUERPO_LADOS`,
`CUERPO_CUADRA`), sensor de proa (`SENSOR*`), cúpula octogonal (`CUPULA*`), dos motores elevados (`MOTOR_X`,
`MOTOR`, `MOTOR_TAPA` = desde dónde llevan el color de acento) sobre un pilón (`PILON`) y unidos por tubos
(`TUBOS`, `TUBO`), brazos traseros (`BRAZO`) con rotor (`ROTOR_RADIO`, `ROTOR_ARO`, `ROTOR_DISCO`,
`ROTOR_LADOS`), alas de proa (`ALA`, `ALA_Z`) con góndola (`GONDOLA_X`, `GONDOLA`, `GONDOLA_PLACA`) y dos
cañones (`CANON`, `CANON_APARTA`). Marcadores: `tobera_1/2` en la popa de cada motor, `canon_izq/der` en la
punta de cada góndola.

**Pintura.** Lo único que cambia entre diseños es la tabla `DISENOS`: `casco` (sombra, claro), `acento`,
`cristal` (fondo, faceta, cuánto emite), `luz`, `rotor` (si el aro del rotor y la lámpara del motor emiten) y
`patron`:

| diseño | casco | acento | patrón | emite |
|---|---|---|---|---|
| base | `PLATA` | verde | `franjas` (`FRANJA_CASCO`, `FRANJA_BRAZO`) | solo la lente de proa |
| fuego | `CARBON` | amarillo | `llamas` (`LLAMA`, `LLAMA_ESCALA`, `LLAMA_UMBRAL`, `LLAMA_LUZ`) + `BLOQUE` | llamas, cristal ámbar, rotores |
| polar | `PLATA` | azul marino | `rosas` (`PANEL`, `PANEL_BRAZO`, `ROSA_CASCO`, `ROSA_BRAZO`) | rotores, lámparas y lente, en cian |

Comunes: `PANZA`, `MARCO`, `MAQUINA`, `BRONCE`, los cristales del cuerpo (`VIDRIO`, `VIDRIO_MARCO`, `LOMO`,
`FACETAS`), juntas (`PLACAS`, `PLACA_LINEA`), rotor (`ASPAS`, `ROTOR_LUZ`) y `MOTOR_LAMPARA`. Los cristales
del cuerpo son pintura sobre el casco, no malla aparte.

**Medido** (los tres iguales): 2 236 tris, caja 0,876 × 1,232 × 0,253, **APTO**, cuatro marcadores en su
sitio (`juego-anclajes-<code>.png`). Norma low-poly: **3 errores** — 16 triángulos degenerados, 8 aristas
no-manifold, 13,1 % nunca visibles. En el cliente son tres fichas (`manta`, `manta_fuego`, `manta_polar`),
cada una con su GLB. **No está dada de alta en el server ni se ha visto con la luz del juego**: los colores
son los calibrados con la Nimbo, sin comprobar aquí.

### 2.ª pasada de la Manta (31-dic-2026): base en metales, más detalle en fuego y polar

Pedida por el usuario: «el diseño base dejémoslo sin color, solo metales; a los otros dos les falta más
detalle a los colores, especialmente al de fuego». Solo cambia la pintura; la malla es la misma. **La tabla
de diseños de arriba queda superada por esta:**

| diseño | casco | acento | lo nuevo |
|---|---|---|---|
| base | `PLATA` | acero oscuro (ya no verde) | cristal ahumado, lente blanca fría; nada de color |
| fuego | `CARBON` | amarillo | llamas en **lenguas**, juntas en brasa, filete rojo en los cristales, galones en las tapas, góndolas en degradado |
| polar | `PLATA` | azul marino + segundo tono en manchas | camuflaje, filete claro en cristales y paneles, rosas mayores, banda clara en las tapas, raya de luz en las góndolas |

Claves nuevas de `DISENOS`: `acento2` (segundo tono del acento, en manchas: `CAMO` escala y umbral),
`filete` (color de la línea que bordea cristales y paneles: `FILETE`, `PANEL_FILETE`), `tapa` (`lisa`,
`galon` con `GALON`, `banda` con `BANDA`) y `gondola` (`lisa`, `degradado` con `GONDOLA_FUEGO`, `raya` con
`GONDOLA_RAYA`).

**Las llamas ya no son ruido con umbral** (salían manchas): son lenguas que nacen en un origen —la proa en
el cuerpo, la raíz en los brazos— y llegan hasta un largo que sube y baja en dientes torcidos por ruido.
`LLAMA_CASCO` y `LLAMA_BRAZO` = (largo mínimo, lo que añaden las lenguas, lenguas por unidad de ancho);
`LLAMA_RUIDO` = escala y fuerza de la torsión; `LLAMA_TONOS` = dónde pasa de amarillo a naranja y de naranja
a rojo, del origen a la punta. Se fueron `LLAMA_ESCALA` y `LLAMA_UMBRAL`. Las juntas de chapa del diseño
fuego van encendidas (`BRASA`, `BRASA_LUZ`). `ROSA_CASCO` pasó a (0,135, 0,045, 0,055) —la de antes quedaba
medio tapada por la cúpula— y `ROSA_BRAZO` a radio 0,038.

Medido: los tres **APTO**, 2 236 tris, cuatro marcadores. Sigue **sin verse con la luz del juego**.

### 3.ª pasada de la Manta (31-dic-2026): nitidez

Pedida por el usuario («una pasada donde busquemos más nitidez»). Medido antes de tocar: la textura ya daba
de sobra para el tamaño de juego (el cuerpo ocupa ~190 px de ancho en el atlas y en pantalla la nave entera
mide 141). Lo que empañaba eran tres cosas, y ninguna era la resolución:

- **El punteado era del RENDER, no de la textura.** Con 24 muestras el brillo de la chapa salía moteado y
  se leía como grano; los tubos de bronce, que no llevan relieve, lo tenían igual. `renderizar()` va ahora
  a 160 muestras. Solo afecta a los renders de revisión.
- **Grano del relieve** (`GRANO` 0,03; antes 0,08–0,10 fijo): el ruido fino de la chapa en el normal map
  ensuciaba el dibujo.
- **Horneado con sobremuestreo** (`TEX_SUPER` 2): se hornea a 2048 y se reduce a 1024 promediando bloques,
  así los bordes de llamas, galones, filetes y rosas salen limpios. El mapa final sigue siendo de 1024.
- **Reparto del atlas por orientación** (`TEX_PESO`): cada isla de UV se escala según hacia dónde mira antes
  de empaquetar — arriba 1,0, costado 0,8, panza 0,35.
- JPEG del GLB a calidad 97 (antes 92). Cámaras de revisión más cerca (tres cuartos y ortográficas).

Medido: los tres **APTO**, 2 236 tris, cuatro marcadores. La mejora se ha visto en los renders de Blender;
**sigue sin verse en el juego**, y allí la nitidez depende además del filtrado de texturas del cliente
(mipmaps sin anisotropía configurada en el proyecto), que no se ha tocado ni medido.

### La Manta vuela en dev (31-dic-2026)

Migración `2026.12.31.8` (mex-orbit-data-base): los tres diseños entran como tres naves del catálogo, con
los números de la Phoenix. Las dos cuentas de dev tienen las tres; la del usuario lleva activa la Fuego.
Autotest completo **OK con cada diseño activo** (12 especies, 0 muertes). Capturas con la cámara del juego:
`juego-cerca-<code>.png`, `juego-vuelo-<code>.png`, y las tres juntas en `juego-tres.png` (tamaño real) y
`juego-tres-x4.png` (ampliada 4×).

Lo que se ve con la luz del juego:

- **Nitidez.** La nave mide ~110 px en pantalla. A ese tamaño se leen los galones, las lenguas de fuego, el
  camuflaje, las bandas y los aros de luz; el límite es el tamaño en pantalla, no la textura. No se ve
  emborronado por el filtrado con la cámara inclinada.
- **Las rosas de los vientos casi no se leen** (unos 6 px).
- **La plata sale rosada/crema**, no gris frío: el ambiente cálido le suma rojo, y junto al planeta rojo
  más. Afecta al diseño base («solo metales») y al polar. Sin corregir.
- Las juntas en brasa del diseño fuego no se distinguen a este tamaño.

### 4.ª pasada de la Manta (31-dic-2026): cuerpo más ancho

El usuario la voló y dijo: «se ve bien la nave, solo que se ve como muy aplastada, ocupamos un cuerpo más
ancho». Cambia la malla (común a los tres diseños):

- `CUERPO`: medio ancho máximo **0,235 → 0,330** y lomo **0,080 → 0,104** de alto.
- Lo que cuelga del cuerpo se recolocó: cúpula 0,025 más arriba (`CUPULA_*`), motores, pilón, tubos y
  lámparas 0,02 más arriba (`MOTOR`, `PILON`, `TUBOS`, `MOTOR_LAMPARA`), raíz del brazo más afuera
  (`BRAZO`), alas y góndolas más afuera (`ALA`, `GONDOLA_X` 0,345 → 0,430).
- La pintura que depende del ancho: `VIDRIO` (0,148, 0,350, 0,118, 0,155), `LOMO` 0,040, `FRANJA_CASCO`,
  `ROSA_CASCO` (0,185, 0,060, 0,070 — más grande, ahora cabe) y `LLAMA_CASCO` a 9 lenguas por unidad.

Medido: caja **0,960 × 1,232 × 0,273** (antes 0,876 × 1,232 × 0,253), 2 236 tris, los tres **APTO**, cuatro
marcadores. Norma low-poly igual: 3 errores (16 degenerados, 8 no-manifold, 12,6 % nunca visibles).
Autotest completo **OK** con la Fuego. `juego-antes-despues.png` compara la Fuego en el juego antes y
después; las capturas de juego de base y polar con el cuerpo viejo se borraron y no se han repetido.

### 5.ª pasada de la Manta (31-dic-2026): más ancha aún

Pedida por el usuario tras ver la 4.ª. `CUERPO`: medio ancho máximo **0,330 → 0,400**, lomo 0,104 → 0,110.
Con él: `ALA` y `GONDOLA_X` (0,430 → 0,500) más afuera, raíz de `BRAZO` en (0,185, 0,100), `VIDRIO`
(0,180, 0,350, 0,143, 0,158), `FRANJA_CASCO`, `ROSA_CASCO` (0,225, 0,060, 0,080), `ROSA_BRAZO` recolocada
sobre el brazo y `LLAMA_CASCO` a 7,5 lenguas por unidad. **Los valores de la 4.ª pasada quedan superados.**

Medido: caja **1,100 × 1,233 × 0,273**, 2 236 tris, los tres **APTO**, cuatro marcadores. Autotest completo
**OK** con la Fuego; `juego-antes-despues.png` compara 4.ª y 5.ª en el juego. Base y polar no se capturaron.

## Tercera nave por código: la Ascua, una geometría y tres diseños

Pedida el 31-dic-2026 («esta igual tiene tres diseños»). `tools/ascua-volumenes.py` sigue el patrón de la
Manta: UNA malla y `DISENO=base|fuego|polar`; cada diseño en `source/3d-models/procedural/ascua/<diseño>/`,
láminas en `concepto/`, comparativa en `tres-disenos.png`. El horneado (sobremuestreo, `TEX_PESO`, `GRANO`)
y los renders son los de la Manta.

**Forma** (proa a +Y): fuselaje y cabina por secciones (`FUSELAJE`, `CABINA`), un cañón grande bajo la proa
(`CANON_EN`, `CANON`, `CANON_LENTE`), dos motores (`MOTOR_X`, `MOTOR_EN`, `MOTOR`, `MOTOR_DENTRO`), dos
aletas en V (`ALETA`, `ALETA_X`, `ALETA_ABRE`, `ALETA_GRUESO`), una placa de ala a cada lado (`PLACA`,
`PLACA_Z`, `PLACA_GRUESO`) y las dos **hojas en media luna**: un arco de círculo en planta (`HOJA_CENTRO`,
`HOJA_RADIO`, `HOJA_ARCO`) barrido con una sección de cuatro puntos con la cresta cargada hacia dentro
(`HOJA_ANILLOS`, `HOJA_ANCHO`, `HOJA_GRUESO`, `HOJA_AFILA` = cómo afila hacia la punta, `HOJA_CAIDA` = cuánto
baja la punta). Marcadores: `tobera_1/2` en la boca de cada motor; `canon_izq` y `canon_der` van **los dos en
la boca del único cañón**, a 0,012 del centro.

**Pintura** (tabla `DISENOS`: `casco` = hojas, `fuselaje`, `placa`, `aleta`, `cristal`, `luz`, `patron`):

| diseño | hojas | placas | emite |
|---|---|---|---|
| base | acero claro | carbono | nada (solo metales) |
| fuego | acero oscuro | negras con llamas (`LLAMA_PLACA`) | tira de las hojas, llamas, cabina ámbar, lente y motores |
| polar | plata clara | azul marino con rosa de los vientos (`ROSA`) | tira, lente y motores, en cian |

Comunes: tramos de chapa de la hoja (`HOJA_TRAMOS`, `HOJA_JUNTA`), filo pulido (`HOJA_FILO`), la tira del
canto de dentro (`TIRA`, `TIRA_TRAMOS`; en el base es una ranura oscura), `MAQUINA`, `FACETAS`, `FILETE`
(borde de las aletas en polar), `TOBERA_LUZ`. Los grises van más fríos que los de la Manta, cuya plata salió
rosada con la luz del juego.

**Medido** (los tres iguales): 1 172 tris, caja 1,040 × 1,232 × 0,360, **APTO**, cuatro marcadores en su
sitio (`juego-anclajes-<code>.png`). Norma low-poly: **2 errores** — 10 aristas no-manifold y 12,8 % nunca
visibles. En el cliente son tres fichas (`ascua`, `ascua_fuego`, `ascua_polar`). **Sin alta en el server y
sin ver con la luz del juego.**

### 2.ª pasada de la Ascua (31-dic-2026): hombros, placas escalonadas y costilla

Pedida por el usuario; el server no se toca. Cambia la malla (común a los tres diseños):

- **Fuselaje:** un hombro a cada lado (`HOMBRO_X`, `HOMBRO`), con la cara de delante pintada como toma de
  aire, y un lomo tras la cabina (`LOMO`).
- **Hojas en placas escalonadas:** la hoja ya no es un barrido liso. Va en `HOJA_TRAMOS` placas de
  `HOJA_PASOS` anillos; cada placa arranca más gruesa y algo más ancha (`HOJA_ESCALON`) y se rebaja hasta
  la siguiente, como escamas. El escalón se apaga hacia la punta. Se fue `HOJA_ANILLOS`; `HOJA_TRAMOS` lo
  usan ahora la malla y la pintura, así las juntas pintadas caen en los escalones.
- **Costilla interior:** un forro oscuro con ranuras por el canto de dentro de cada hoja (`COSTILLA` = de
  qué t a qué t, `COSTILLA_PASOS`, `COSTILLA_ANCHO`, `COSTILLA_ALTO`; pintura `COSTILLA_RANURAS`), material
  propio.
- **Remaches** pintados tras cada junta (`REMACHE`).
- **Placas de ala inclinadas** (`PLACA_CAE`): bajan hacia fuera.

Medido: **1 600 tris**, caja 1,042 × 1,232 × 0,360, los tres **APTO**, cuatro marcadores.

### La Ascua vuela en dev (31-dic-2026)

Migración `2026.12.31.9` (mex-orbit-data-base): los tres diseños son tres naves del catálogo, con los números
de la Phoenix. Las dos cuentas de dev tienen las tres; la del usuario lleva activa la Fuego. Autotest completo
**OK con cada diseño activo** (12 especies, 0 muertes). Capturas con la cámara del juego:
`juego-cerca-<code>.png`, `juego-vuelo-<code>.png` y las tres juntas ampliadas 3× en `juego-tres-x3.png`.

Lo que se ve con la luz del juego:

- **Se leen** las placas de las hojas con sus juntas, la tira de luz (naranja y cian), las llamas, las rosas
  de los vientos, la cabina y los hombros. La costilla interior se ve como un borde oscuro.
- **El acero sale pardo por el lado de la luz.** La hoja izquierda se ve marrón/cobre y la derecha plata, en
  los tres diseños: es la luz cálida del mapa, y enfriar más el albedo (ya va más frío que el de la Manta)
  no lo evitó. Es un asunto de la luz del mundo sobre metales claros, no de esta textura. Sin corregir.
- En el diseño base, la ranura oscura de la tira casi no se distingue.
- No se comprobó cómo se leen los dos rayos saliendo del único cañón.

### Manta y Nimbo con la luz nueva (31-dic-2026)

El cliente subió el sol del mundo (`world_light.tilt` 100 → 125, ver su README, «El sol del mundo, más
alto»). Recapturadas las cuatro naves con la cuenta de pruebas, autotest OK en las cuatro:
`manta-04/juego-vuelo-<code>.png`, `juego-cerca-<code>.png`, `nimbo-03/juego-*-nimbo.png` y la tira
`manta-04/juego-luz-nueva.png` (Fuego con la luz de antes, luego Nimbo, Manta base, Fuego y Polar).

- **Manta base y polar:** el casco sale plata fría; el rosado/crema de antes desapareció sin tocar la
  textura (rojo/azul de lo claro: 0,84 y 0,72).
- **Manta fuego:** igual de legible, el naranja algo más amarillo y claro que antes.
- **Nimbo:** la máscara de aluminio y el aro blanco se leen neutros (1,06).

## Cuarta nave por código: la Saeta (31-dic-2026)

`tools/saeta-volumenes.py` · láminas en `source/3d-models/procedural/saeta/concepto/`. Como la Manta y la
Ascua: **una malla y tres pinturas** (`DISENO=base|fuego|polar`, cada una en su carpeta). El script sale
del de la Ascua (mismas primitivas, mismo horneado con `TEX_SUPER`/`TEX_PESO`, misma cola).

```bash
for d in base fuego polar; do DISENO=$d blender --background --factory-startup \
    --python tools/saeta-volumenes.py -- source/3d-models/procedural/saeta; done
```

**Forma** (proa a +Y): fuselaje en flecha con boca y aguja en la proa, mejillas a los lados del morro,
cabina y lomo con torreta; a cada lado un pilón vertical con rejilla, **dos motores apilados** (cuatro en
total) con toma delante y tobera detrás, una placa plana encima y una barquilla con dos cañones.

| Dial | Qué mueve |
|---|---|
| `FUSELAJE`, `CABINA`, `LOMO`, `TORRETA` | secciones (y, medio ancho, z abajo, z arriba, chaflán) del cuerpo central |
| `MEJILLA_X`, `MEJILLA` | el carenado a cada lado del morro |
| `BOCA_EN`, `BOCA`, `AGUJA` | la boca de la proa y su aguja (tornos) |
| `PILON_X`, `PILON` | el bloque vertical entre fuselaje y motores |
| `MOTOR_X`, `MOTOR_Z`, `MOTOR_Y`, `MOTOR_LADOS` | dónde va cada motor (±x, ±z) y sus lados |
| `MOTOR`, `MOTOR_TOMA`, `MOTOR_DENTRO` | perfiles (radio, avance) del cuerpo, de la toma con su cono y del fondo de la tobera |
| `PLACA`, `PLACA_Z`, `PLACA_CAE`, `PLACA_GRUESO` | la placa de encima de los motores |
| `BARQUILLA_X`, `BARQUILLA`, `CANON_X`, `CANON_Z`, `CANON_Y`, `CANON` | barquillas y sus dos cañones |

**Pintura** (tabla `DISENOS`: `casco`, `placa`, `pilon`, `maquina`, `cristal`, `luz`, `patron`):

| Dial | Qué mueve |
|---|---|
| `PLACAS`, `PLACA_LINEA`, `PLACA_LARGUERO` | juntas de chapa **rectas** (el voronoi de las otras naves se leía como piedra agrietada en un casco tan largo) |
| `LLAMA`, `LLAMA_MORRO`, `LLAMA_PLACA`, `LLAMA_RUIDO`, `LLAMA_TONOS`, `LLAMA_LUZ` | fuego: lenguas desde la proa hacia atrás y sobre las placas |
| `FRANJA`, `ROSA_MORRO`, `ROSA_PLACA`, `FILETE` | polar: banda azul del morro y rosas de los vientos |
| `MARCO` | base: el rebaje de las placas |
| `REJILLA` | lamas de la cara de delante de pilones y barquillas |
| `ANILLOS` | anillos de los motores (los cañones van lisos) |
| `TOMA_ARO`, `TOBERA_LUZ` | el aro que emite en la toma y el fondo de la tobera (solo fuego y polar) |
| `OSCURO` | rejillas, ranuras y panza |

Medido: **2 168 tris**, caja 0,900 × 1,270 × 0,353, los tres **APTO**; seis marcadores (`tobera_1..4`,
`canon_izq`, `canon_der`) en su sitio en `view_anchors`. Norma low-poly: 3 errores (4 triángulos
degenerados, 2 aristas no-manifold, 10,1 % nunca visibles). En el cliente como `saeta`, `saeta_fuego` y
`saeta_polar`; **sin alta en el server** y sin ver con la luz del juego.
