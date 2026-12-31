"""Egida-17: NPC mecanico bilateral (escudo en media luna a proa, reactor de cupula ambar en el centro
y dos brazos largos a popa, articulados, con un propulsor en cada punta), construido por codigo.

Uso:
    blender --background --factory-startup --python tools/egida-volumenes.py -- <carpeta de salida>

    SIN_TEXTURA=1   solo la forma: materiales planos y renders (rapido, para afinar la silueta)

Deja en la carpeta: egida-17-juego.glb (el asset del cliente), texturas/, renders/, reporte.txt.

Ejes (contrato de normalize-model.py): escudo hacia +Y, alto en Z, simetria en X. Unidad = medio largo
(del frente del escudo, y = +1, a los propulsores, y = -1). Las medidas salen de concepto/geometria.webp.

Superficie dura. Cuatro primitivas, todas sobre el octagono (rectangulo con las esquinas en chaflan):
    arco()      octagono barrido a lo largo de un arco de circulo: el escudo y su placa
    viga()      octagonos verticales barridos a lo largo de Y: los brazos y sus placas
    bloque()    octagonos horizontales apilados: abrazaderas, menton, propulsores
    torno()     perfil (radio, z) girado alrededor de un eje vertical: base, aro y cupula del reactor
    cilindro()  tubo entre dos puntos: bisagras, horquillas y pistones
"""
import bpy
import bmesh
import os
import sys
from math import cos, pi, radians, sin, sqrt
from mathutils import Matrix, Vector

SIN_TEXTURA = os.environ.get("SIN_TEXTURA") == "1"

# ----------------------------------------------------------------- diales de forma
# el escudo: un arco de circulo cuyo canto de fuera pasa por (0, 1) y acaba en los cuernos
ESCUDO_CENTRO_Y = 0.385             # centro del circulo
ESCUDO_RADIO = 0.615                # radio del canto de fuera
ESCUDO_ANGULO = 85.0                # medio arco, en grados (90 = media circunferencia)
ESCUDO_TRAMOS = 20
ESCUDO_ANCHO = (0.125, 0.092)       # medio ancho radial en el centro y en la punta de los cuernos
ESCUDO_Z = (-0.140, -0.080, 0.050)  # z de abajo en el centro, z de abajo en los cuernos, z de arriba
ESCUDO_CHAFLAN = (0.040, 0.030)     # en el centro y en los cuernos
PLACA_ANGULO = 70.0                 # la placa blanca de encima: algo mas corta que el escudo
PLACA_ANCHO = (0.084, 0.034)
PLACA_Z = (0.040, 0.088)
PLACA_CHAFLAN = 0.014
PLACA_DENTRO = 0.012                # cuanto se mete desde el canto de fuera
# bloque: (medio ancho, medio largo, chaflan, z). El menton se ensancha al subir: queda facetado de frente
MENTON = [(0.130, 0.045, 0.035, -0.200), (0.200, 0.075, 0.050, -0.140), (0.230, 0.085, 0.050, -0.080)]
MENTON_Y = 0.905
FRONTAL = [(0.150, 0.020, 0.012, -0.070), (0.150, 0.020, 0.012, 0.045)]     # la placa blanca del frente
FRONTAL_Y = 0.992
# el reactor
REACTOR = (0.0, 0.560)              # centro en planta
BASE = [(0.190, -0.125), (0.228, -0.070), (0.228, 0.030), (0.205, 0.050)]   # torno: (radio, z)
ARO = [(0.205, 0.030), (0.208, 0.078), (0.172, 0.090), (0.158, 0.050)]
CUPULA_RADIO = 0.150
CUPULA_Z = 0.045                    # altura del ecuador
CUPULA_ALTO = 0.95                  # 1 = media esfera
CUPULA_ANILLOS = 5
REACTOR_LADOS = 20
GRAPA = [(0.036, 0.036, 0.010, 0.040), (0.036, 0.036, 0.010, 0.112), (0.026, 0.026, 0.008, 0.122)]
GRAPA_RADIO = 0.186                 # las cuatro abrazaderas del aro, en cruz
# los brazos. viga: secciones (y, centro en x, medio ancho, z de abajo, z de arriba, chaflan)
# el brazo acaba en la CAJA del propulsor: mas alta que el brazo (escalon) y con la boca en rampa
BRAZO = [(0.300, 0.255, 0.058, -0.045, 0.040, 0.020), (0.180, 0.255, 0.086, -0.058, 0.045, 0.026),
         (-0.300, 0.250, 0.086, -0.052, 0.050, 0.026), (-0.800, 0.245, 0.064, -0.036, 0.050, 0.020),
         (-0.860, 0.245, 0.062, -0.040, 0.066, 0.018), (-0.925, 0.245, 0.060, -0.040, 0.066, 0.018),
         (-1.000, 0.245, 0.056, -0.036, 0.016, 0.010)]
# la placa lleva un QUIEBRO: estrecha junto a la bisagra, se abre en diagonal entre y = -0.05 y -0.15
BRAZO_PLACA = [(0.230, 0.272, 0.040, 0.036, 0.072, 0.012), (-0.050, 0.270, 0.042, 0.038, 0.076, 0.012),
               (-0.150, 0.257, 0.064, 0.040, 0.082, 0.012), (-0.550, 0.253, 0.060, 0.042, 0.080, 0.012),
               (-0.740, 0.250, 0.046, 0.042, 0.074, 0.010), (-0.840, 0.248, 0.026, 0.042, 0.062, 0.008)]
PROPULSOR = [(0.040, 0.050, 0.008, -0.018), (0.040, 0.050, 0.008, 0.046)]    # la luz: asoma por la rampa de la boca
PROPULSOR_POS = (0.245, -0.955)
BISAGRA = (0.165, 0.335, 0.300, 0.000, 0.078)       # x de dentro, x de fuera, y, z, radio
BISAGRA_LADOS = 14
HORQUILLA = ((0.110, 0.430, 0.000), (0.215, 0.315, 0.000), 0.034)     # del reactor a la bisagra: p0, p1, radio
PISTON = ((0.160, 0.240, -0.008), (0.160, -0.150, -0.008), 0.020)     # la barra, por la cara de dentro del brazo
PISTON_FUNDA = ((0.160, 0.130, -0.008), (0.160, -0.030, -0.008), 0.033)
PISTON_LADOS = 8

M_AZUL, M_BLANCO, M_METAL, M_REACTOR, M_LUZ = range(5)
ESCUDO, BRAZOS, LISO = 0.0, 1.0, 2.0     # atributo "borde" = de que pieza es la cara (para la pintura)


# ----------------------------------------------------------------- primitivas
_cuenta = [0]


def _tono():
    _cuenta[0] += 1
    return (_cuenta[0] * 0.618034) % 1.0


def octagono(a, b, c):
    """Las 8 esquinas (da, db) de un rectangulo de medio lado a x b con chaflan c."""
    return [(a - c, b), (-(a - c), b), (-a, b - c), (-a, -(b - c)), (-(a - c), -b), (a - c, -b), (a, -(b - c)), (a, b - c)]


def loft(bm, C, mat, anillos, clase=0.0, tapas=True):
    """anillos: listas de (punto, fu, fv) con el mismo numero de esquinas. Cierra los dos extremos."""
    tono = _tono()
    filas = []
    for anillo in anillos:
        fila = []
        for p, fu, fv in anillo:
            vt = bm.verts.new(p)
            vt[C["fu"]], vt[C["fv"]], vt[C["borde"]], vt[C["tono"]] = fu, fv, clase, tono
            fila.append(vt)
        filas.append(fila)
    n = len(filas[0])
    for j in range(len(filas) - 1):
        for i in range(n):
            i2 = (i + 1) % n
            bm.faces.new((filas[j][i], filas[j][i2], filas[j + 1][i2], filas[j + 1][i])).material_index = mat
    if tapas:
        bm.faces.new(filas[0][::-1]).material_index = mat
        bm.faces.new(filas[-1]).material_index = mat


def bloque(bm, C, mat, cx, cy, niveles, clase=0.0):
    """Octagonos horizontales apilados. fu, fv = posicion dentro del bloque (-1..1 en su base)."""
    a0, b0 = niveles[0][0], niveles[0][1]
    loft(bm, C, mat, [[(Vector((cx + dx, cy + dy, z)), dx / a0, dy / b0) for dx, dy in octagono(a, b, c)]
                      for a, b, c, z in niveles], clase)


def viga(bm, C, mat, secciones, sx=1, clase=0.0):
    """Octagonos verticales barridos a lo largo de Y. fu = posicion a lo ancho del LOMO (-1..1 en la cara
    de arriba), fv = avance a lo largo, por distancia (0 en la primera seccion, 1 en la ultima)."""
    ya, yb = secciones[0][0], secciones[-1][0]
    loft(bm, C, mat, [[(Vector((sx * cx + dx, y, (z0 + z1) / 2 + dz)), dx / (a - c), (y - ya) / (yb - ya))
                       for dx, dz in octagono(a, (z1 - z0) / 2, c)]
                      for j, (y, cx, a, z0, z1, c) in enumerate(secciones)], clase)


def arco(bm, C, mat, angulo, tramos, seccion, clase=0.0):
    """Octagono (radial x alto) barrido por un arco centrado en (0, ESCUDO_CENTRO_Y). seccion(t) con t = 0
    en el centro y 1 en la punta da (medio ancho, z de abajo, z de arriba, chaflan, cuanto se mete desde el
    canto de fuera). fu = posicion a lo ancho del lomo (+1 = canto de fuera), fv = -1..1 de cuerno a cuerno."""
    anillos = []
    for j in range(tramos + 1):
        t = -1.0 + 2.0 * j / tramos
        a = radians(angulo) * t
        hw, z0, z1, c, dentro = seccion(abs(t))
        rc = ESCUDO_RADIO - dentro - hw
        anillos.append([(Vector(((rc + dr) * sin(a), ESCUDO_CENTRO_Y + (rc + dr) * cos(a), (z0 + z1) / 2 + dz)),
                         dr / (hw - c), t) for dr, dz in octagono(hw, (z1 - z0) / 2, c)])
    loft(bm, C, mat, anillos, clase)


def torno(bm, C, mat, centro, perfil, lados, tapas=True):
    """perfil: (radio, z) de abajo arriba, girado alrededor de la vertical por `centro`. fu = vuelta (0..1),
    fv = avance por el perfil (0..1)."""
    n = len(perfil) - 1
    loft(bm, C, mat, [[(Vector((centro[0] + r * cos(2 * pi * i / lados), centro[1] + r * sin(2 * pi * i / lados), z)),
                        i / lados, j / n) for i in range(lados)]
                      for j, (r, z) in enumerate(perfil)], 0.0, tapas)


def cilindro(bm, C, mat, p0, p1, radio, lados, clase=0.0):
    """Tubo de p0 a p1. fu = vuelta (0..1), fv = 0 en p0 y 1 en p1."""
    p0, p1 = Vector(p0), Vector(p1)
    eje = (p1 - p0).normalized()
    e1 = eje.cross(Vector((0.0, 0.0, 1.0)))
    if e1.length < 1e-4:
        e1 = Vector((1.0, 0.0, 0.0))
    e1.normalize()
    e2 = eje.cross(e1)
    loft(bm, C, mat, [[(p + (e1 * cos(2 * pi * i / lados) + e2 * sin(2 * pi * i / lados)) * radio, i / lados, fv)
                       for i in range(lados)] for p, fv in ((p0, 0.0), (p1, 1.0))], clase)


def _mezcla(a, b, t):
    return a + (b - a) * t


def construir():
    bm = bmesh.new()
    # atributos para la pintura (se borran antes de exportar). fu, fv = posicion dentro de cada pieza;
    # "borde" = clase de pieza (ESCUDO / BRAZOS); "tono" no se usa, se deja por compartir el horneado.
    C = {n: bm.verts.layers.float.new(n) for n in ("fu", "fv", "borde", "tono")}
    # el escudo y su placa: se afinan hacia los cuernos (t al cuadrado: el centro se queda ancho)
    arco(bm, C, M_AZUL, ESCUDO_ANGULO, ESCUDO_TRAMOS,
         lambda t: (_mezcla(ESCUDO_ANCHO[0], ESCUDO_ANCHO[1], t * t), _mezcla(ESCUDO_Z[0], ESCUDO_Z[1], t * t),
                    ESCUDO_Z[2], _mezcla(ESCUDO_CHAFLAN[0], ESCUDO_CHAFLAN[1], t * t), 0.0), ESCUDO)
    arco(bm, C, M_BLANCO, PLACA_ANGULO, ESCUDO_TRAMOS,
         lambda t: (_mezcla(PLACA_ANCHO[0], PLACA_ANCHO[1], t * t), PLACA_Z[0], PLACA_Z[1], PLACA_CHAFLAN,
                    PLACA_DENTRO), ESCUDO)
    bloque(bm, C, M_AZUL, 0.0, MENTON_Y, MENTON)
    bloque(bm, C, M_BLANCO, 0.0, FRONTAL_Y, FRONTAL, LISO)
    # el reactor
    torno(bm, C, M_AZUL, REACTOR, BASE, REACTOR_LADOS)
    torno(bm, C, M_METAL, REACTOR, ARO, REACTOR_LADOS)
    cupula = [(CUPULA_RADIO * cos(f), CUPULA_Z + CUPULA_RADIO * CUPULA_ALTO * sin(f))
              for f in (radians(88.0) * k / CUPULA_ANILLOS for k in range(CUPULA_ANILLOS + 1))]
    torno(bm, C, M_REACTOR, REACTOR, cupula, REACTOR_LADOS)
    for k in range(4):
        a = pi / 2 * k
        bloque(bm, C, M_METAL, REACTOR[0] + GRAPA_RADIO * cos(a), REACTOR[1] + GRAPA_RADIO * sin(a), GRAPA)
    # los brazos
    for sx in (1, -1):
        def lado(p):
            return (sx * p[0], p[1], p[2])
        viga(bm, C, M_AZUL, BRAZO, sx, BRAZOS)
        viga(bm, C, M_BLANCO, BRAZO_PLACA, sx, BRAZOS)
        bloque(bm, C, M_LUZ, sx * PROPULSOR_POS[0], PROPULSOR_POS[1], PROPULSOR)
        x0, x1, y, z, r = BISAGRA
        cilindro(bm, C, M_METAL, (sx * x0, y, z), (sx * x1, y, z), r, BISAGRA_LADOS, 1.0)
        cilindro(bm, C, M_METAL, lado(HORQUILLA[0]), lado(HORQUILLA[1]), HORQUILLA[2], PISTON_LADOS)
        cilindro(bm, C, M_METAL, lado(PISTON[0]), lado(PISTON[1]), PISTON[2], PISTON_LADOS)
        cilindro(bm, C, M_METAL, lado(PISTON_FUNDA[0]), lado(PISTON_FUNDA[1]), PISTON_FUNDA[2], PISTON_LADOS, 1.0)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.normal_update()
    me = bpy.data.meshes.new("Egida")
    bm.to_mesh(me)
    bm.free()
    for nombre, color, metal, rugoso in (("Azul", (0.03, 0.045, 0.10), 0.2, 0.60),
                                         ("Blanco", (0.62, 0.62, 0.58), 0.0, 0.65),
                                         ("Metal", (0.25, 0.25, 0.26), 0.6, 0.45),
                                         ("Reactor", (1.00, 0.50, 0.02), 0.0, 0.30),
                                         ("Luz", (1.00, 0.50, 0.02), 0.0, 0.30)):
        m = bpy.data.materials.new(nombre)
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (*color, 1.0)
        b.inputs["Metallic"].default_value = metal
        b.inputs["Roughness"].default_value = rugoso
        me.materials.append(m)
    for p in me.polygons:
        p.use_smooth = True
    me.set_sharp_from_angle(angle=radians(25.0))
    ob = bpy.data.objects.new("Egida", me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


# ----------------------------------------------------------------- texturas
# Los colores se calibran en el BESTIARIO: la luz ambiente del juego es calida y le suma rojo a todo.
TEX_LADO = 1024
TEX_MUESTRAS = 8
TEX_MARGEN = 3
TEX_ISLA = 0.004
RELIEVE = 0.006

MARFIL_SOMBRA = (0.220, 0.300, 0.340)   # las placas blancas
MARFIL = (0.450, 0.560, 0.590)
AZUL_SOMBRA = (0.008, 0.014, 0.040)     # el casco
AZUL = (0.022, 0.038, 0.100)
AZUL_CANTO = (0.050, 0.075, 0.160)      # sus chaflanes, mas claros
ROJO = (0.550, 0.020, 0.012)            # la raya
ACERO_SOMBRA = (0.060, 0.062, 0.068)    # reactor, bisagras y pistones
ACERO = (0.240, 0.245, 0.255)
ORO = (0.450, 0.280, 0.040)             # las bandas de bisagras y fundas
OXIDO = (0.200, 0.075, 0.020)           # los desconchones
AMBAR = (1.000, 0.200, 0.000)           # lo que emite (con mas verde, en el juego sale amarillo)
AMBAR_CLARO = (1.000, 0.360, 0.020)     # la malla de celdas de la cupula
ROCE = 0.74                 # umbral del ruido: menos = mas desconchones
RAYA_ESCUDO = (-0.25, 0.26, 0.86)   # centro (en fu), medio ancho (en fu) y hasta donde llega (|fv|)
RAYA_BRAZO = (-0.05, 0.24, 0.06, 0.62)  # centro, medio ancho, y de donde a donde (fv)
JUNTAS_ESCUDO = 3.5         # juntas de panel a lo largo del escudo (por unidad de fv)
JUNTAS_BRAZO = 4.0
JUNTA_ANCHO = 0.06          # fraccion del paso que ocupa la junta
JUNTA_TONO = 0.22           # cuanto queda del color en la junta
BRANQUIAS = (0.72, 0.86, 3.0, 0.55)     # las tres rendijas del brazo: de donde a donde (fv), cuantas, medio ancho (fu)
BANDA = (0.40, 0.60)        # la banda de oro de bisagras y fundas (fv)
CELDAS = 34.0               # escala de las celdas de la cupula
CELDA_LINEA = 0.06          # grosor de la malla
CUPULA_LUZ = (0.70, 1.00)   # cuanto emite la celda y cuanto la malla


def _arbol(mat):
    N, L = mat.node_tree.nodes, mat.node_tree.links
    N.clear()

    def pon(entrada, v):
        if isinstance(v, bpy.types.NodeSocket):
            L.new(v, entrada)
        else:
            entrada.default_value = v

    def mate(op, a, b=0.0, c=0.0, tope=False):
        n = N.new("ShaderNodeMath")
        n.operation = op
        n.use_clamp = tope
        for entrada, v in zip(n.inputs, (a, b, c)):
            pon(entrada, v)
        return n.outputs[0]

    def rgba(c):
        return (c[0], c[1], c[2], 1.0)

    def mezcla(f, a, b):
        n = N.new("ShaderNodeMix")
        n.data_type = "RGBA"
        pon(n.inputs[0], f)
        pon(n.inputs[6], a if isinstance(a, bpy.types.NodeSocket) else rgba(a))
        pon(n.inputs[7], b if isinstance(b, bpy.types.NodeSocket) else rgba(b))
        return n.outputs[2]

    def ruido(vector, escala, detalle=3.0):
        n = N.new("ShaderNodeTexNoise")
        L.new(vector, n.inputs["Vector"])
        n.inputs["Scale"].default_value = escala
        n.inputs["Detail"].default_value = detalle
        return n.outputs[0]

    def rampa(v, a, b):
        n = N.new("ShaderNodeMapRange")
        n.interpolation_type = "SMOOTHSTEP"
        pon(n.inputs[0], v)
        n.inputs[1].default_value, n.inputs[2].default_value = a, b
        return n.outputs[0]

    def atributo(nombre):
        n = N.new("ShaderNodeAttribute")
        n.attribute_name = nombre
        return n.outputs["Fac"]

    def entre(v, a, b):
        return mate("MULTIPLY", mate("GREATER_THAN", v, a), mate("LESS_THAN", v, b))

    def y_(*fs):
        r = fs[0]
        for f in fs[1:]:
            r = mate("MULTIPLY", r, f)
        return r

    def o_(*fs):
        r = fs[0]
        for f in fs[1:]:
            r = mate("MAXIMUM", r, f)
        return r

    def no(f):
        return mate("SUBTRACT", 1.0, f)

    u, v, clase = atributo("fu"), atributo("fv"), atributo("borde")
    geo = N.new("ShaderNodeNewGeometry")
    pos, normal = geo.outputs["Position"], geo.outputs["True Normal"]
    nxyz = N.new("ShaderNodeSeparateXYZ")
    L.new(normal, nxyz.inputs[0])
    nx, ny, nz = nxyz.outputs
    negro = (0.0, 0.0, 0.0)
    emite, metal, rug, altura = negro, 0.1, 0.62, 0.0
    mugre = rampa(ruido(pos, 7.0, 4.0), 0.30, 0.80)
    grano = ruido(pos, 70.0, 2.0)
    roce = mate("GREATER_THAN", ruido(pos, 30.0, 3.0), ROCE)
    lomo = mate("GREATER_THAN", nz, 0.92)
    chaflan = entre(nz, 0.25, 0.92)
    brazo = entre(clase, 0.5, 1.5)
    escudo = mate("LESS_THAN", clase, 0.5)

    if mat.name == "Blanco":
        base = mezcla(mugre, MARFIL_SOMBRA, MARFIL)
        raya = y_(lomo, o_(y_(escudo, mate("LESS_THAN", mate("ABSOLUTE", mate("SUBTRACT", u, RAYA_ESCUDO[0])), RAYA_ESCUDO[1]),
                              mate("LESS_THAN", mate("ABSOLUTE", v), RAYA_ESCUDO[2])),
                           y_(brazo, mate("LESS_THAN", mate("ABSOLUTE", mate("SUBTRACT", u, RAYA_BRAZO[0])), RAYA_BRAZO[1]),
                              entre(v, RAYA_BRAZO[2], RAYA_BRAZO[3]))))
        paso = mate("ADD", y_(escudo, mate("MULTIPLY_ADD", v, JUNTAS_ESCUDO, 0.5)), y_(brazo, mate("MULTIPLY", v, JUNTAS_BRAZO)))
        junta = y_(mate("LESS_THAN", mate("FRACT", mate("ADD", paso, 8.0)), JUNTA_ANCHO), no(raya), o_(escudo, brazo))
        branquia = y_(brazo, lomo, entre(v, BRANQUIAS[0], BRANQUIAS[1]), mate("LESS_THAN", mate("ABSOLUTE", u), BRANQUIAS[3]),
                      mate("LESS_THAN", mate("FRACT", mate("MULTIPLY", mate("SUBTRACT", v, BRANQUIAS[0]),
                                                           BRANQUIAS[2] / (BRANQUIAS[1] - BRANQUIAS[0]))), 0.5))
        base = mezcla(y_(roce, no(raya)), base, OXIDO)
        base = mezcla(raya, base, ROJO)
        base = mezcla(junta, base, [c * JUNTA_TONO for c in MARFIL_SOMBRA])
        base = mezcla(branquia, base, [c * 0.3 for c in AZUL_SOMBRA])
        rug = 0.68
        altura = mate("SUBTRACT", mate("MULTIPLY", grano, 0.15), mate("ADD", mate("ADD", junta, branquia), mate("MULTIPLY", raya, 0.5)))
    elif mat.name == "Azul":
        base = mezcla(mugre, AZUL_SOMBRA, AZUL)
        base = mezcla(chaflan, base, AZUL_CANTO)
        base = mezcla(y_(roce, no(lomo)), base, OXIDO)
        metal = mate("MULTIPLY_ADD", chaflan, 0.25, 0.15)
        altura = mate("MULTIPLY", grano, 0.2)
    elif mat.name == "Metal":
        base = mezcla(mate("MULTIPLY", mugre, mate("MULTIPLY_ADD", grano, 0.5, 0.5)), ACERO_SOMBRA, ACERO)
        banda = y_(brazo, entre(v, BANDA[0], BANDA[1]))
        base = mezcla(banda, base, ORO)
        base = mezcla(y_(roce, no(banda)), base, OXIDO)
        metal, rug = 0.6, 0.42
        altura = mate("ADD", mate("MULTIPLY", grano, 0.2), mate("MULTIPLY", banda, 0.6))
    elif mat.name == "Reactor":
        celdas = N.new("ShaderNodeTexVoronoi")
        celdas.feature = "DISTANCE_TO_EDGE"
        L.new(pos, celdas.inputs["Vector"])
        celdas.inputs["Scale"].default_value = CELDAS
        linea = mate("LESS_THAN", celdas.outputs["Distance"], CELDA_LINEA)
        base = (0.060, 0.016, 0.000)                        # donde emite, el color base va apagado
        emite = mezcla(linea, [c * CUPULA_LUZ[0] for c in AMBAR], [c * CUPULA_LUZ[1] for c in AMBAR_CLARO])
        rug = 0.25
        altura = mate("MULTIPLY", linea, 0.5)
    else:   # Luz: los propulsores
        base = (0.060, 0.016, 0.000)
        emite = AMBAR
        rug = 0.3

    mr = N.new("ShaderNodeCombineColor")
    mr.inputs[0].default_value = 1.0
    pon(mr.inputs[1], rug)
    pon(mr.inputs[2], metal)
    relieve = N.new("ShaderNodeBump")
    relieve.inputs["Strength"].default_value = 1.0
    relieve.inputs["Distance"].default_value = RELIEVE
    pon(relieve.inputs["Height"], altura)
    bsdf = N.new("ShaderNodeBsdfPrincipled")
    L.new(relieve.outputs[0], bsdf.inputs["Normal"])
    emision = N.new("ShaderNodeEmission")
    salida = N.new("ShaderNodeOutputMaterial")
    imagen = N.new("ShaderNodeTexImage")
    N.active = imagen
    return {"base_color": base, "metallic_roughness": mr.outputs[0], "emissive": emite,
            "_emision": emision, "_bsdf": bsdf, "_salida": salida, "_imagen": imagen,
            "_links": L, "_rgba": rgba}


def texturizar(ob, salida):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = TEX_MUESTRAS
    sc.cycles.use_denoising = False
    for o in bpy.data.objects:
        o.select_set(o is ob)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=radians(66.0), island_margin=0.0)
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(rotate=True, rotate_method="ANY", margin=TEX_ISLA, shape_method="CONCAVE")
    bpy.ops.object.mode_set(mode="OBJECT")

    arboles = [_arbol(m) for m in ob.data.materials]
    imagenes = {}
    for pase, tipo, espacio, relleno in (
            ("base_color", "EMIT", "sRGB", (0.03, 0.05, 0.03, 1.0)),
            ("metallic_roughness", "EMIT", "Non-Color", (1.0, 0.4, 0.0, 1.0)),
            ("emissive", "EMIT", "sRGB", (0.0, 0.0, 0.0, 1.0)),
            ("normal", "NORMAL", "Non-Color", (0.5, 0.5, 1.0, 1.0))):
        img = bpy.data.images.new(pase, TEX_LADO, TEX_LADO, alpha=False)
        img.generated_color = relleno
        img.colorspace_settings.name = espacio
        imagenes[pase] = img
        for a in arboles:
            L = a["_links"]
            a["_imagen"].image = img
            if tipo == "NORMAL":
                L.new(a["_bsdf"].outputs[0], a["_salida"].inputs[0])
                continue
            entrada = a["_emision"].inputs[0]
            for viejo in list(entrada.links):
                L.remove(viejo)
            if isinstance(a[pase], bpy.types.NodeSocket):
                L.new(a[pase], entrada)
            else:
                entrada.default_value = a["_rgba"](a[pase])
            L.new(a["_emision"].outputs[0], a["_salida"].inputs[0])
        if tipo == "NORMAL":
            bpy.ops.object.bake(type="NORMAL", normal_space="TANGENT", margin=TEX_MARGEN, use_clear=False)
        else:
            bpy.ops.object.bake(type="EMIT", margin=TEX_MARGEN, use_clear=False)
        # el exportador glTF nombra la imagen por su ARCHIVO y Godot la extrae como <glb>_<archivo>
        img.filepath_raw = os.path.join(salida, "texturas", "%s.png" % pase)
        img.file_format = "PNG"
        os.makedirs(os.path.dirname(img.filepath_raw), exist_ok=True)
        img.save()
        print("horneado", pase)

    final = bpy.data.materials.new("Egida")
    final.use_nodes = True
    N, L = final.node_tree.nodes, final.node_tree.links
    bsdf = N["Principled BSDF"]

    def mapa(pase):
        n = N.new("ShaderNodeTexImage")
        n.image = imagenes[pase]
        return n

    L.new(mapa("base_color").outputs[0], bsdf.inputs["Base Color"])
    separar = N.new("ShaderNodeSeparateColor")
    L.new(mapa("metallic_roughness").outputs[0], separar.inputs[0])
    L.new(separar.outputs[1], bsdf.inputs["Roughness"])
    L.new(separar.outputs[2], bsdf.inputs["Metallic"])
    normal = N.new("ShaderNodeNormalMap")
    L.new(mapa("normal").outputs[0], normal.inputs["Color"])
    L.new(normal.outputs[0], bsdf.inputs["Normal"])
    L.new(mapa("emissive").outputs[0], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 1.0
    for p in ob.data.polygons:
        p.material_index = 0
    ob.data.materials.clear()
    ob.data.materials.append(final)


# ----------------------------------------------------------------- renders
def camara(nombre, pos, adelante, arriba, orto=None, lente=50.0):
    cam = bpy.data.cameras.new(nombre)
    if orto:
        cam.type = "ORTHO"
        cam.ortho_scale = orto
    else:
        cam.lens = lente
    ob = bpy.data.objects.new(nombre, cam)
    f = Vector(adelante).normalized()
    r = f.cross(Vector(arriba)).normalized()
    u = r.cross(f)
    m = Matrix((r, u, -f)).transposed().to_4x4()
    m.translation = Vector(pos)
    ob.matrix_world = m
    bpy.context.scene.collection.objects.link(ob)
    return ob


def renderizar(carpeta):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"          # EEVEE se cae en --background sin GPU a mano
    sc.cycles.device = "CPU"
    sc.cycles.samples = 24
    sc.cycles.use_denoising = False
    sc.view_settings.view_transform = "Standard"
    w = bpy.data.worlds.new("Mundo")
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.80, 0.79, 0.77, 1.0)
    bg.inputs[1].default_value = 0.6
    sc.world = w
    for nombre, rot, fuerza in (("Sol", (50, 0, 150), 2.2), ("Relleno", (60, 0, -40), 0.6)):
        luz = bpy.data.lights.new(nombre, "SUN")
        luz.energy = fuerza
        o = bpy.data.objects.new(nombre, luz)
        o.rotation_euler = [radians(g) for g in rot]
        sc.collection.objects.link(o)
    os.makedirs(carpeta, exist_ok=True)
    c = Vector((0, 0, 0))
    p34 = Vector((2.1, 3.1, 3.0))
    for nombre, cam, (rx, ry) in (
            ("tres-cuartos", camara("C34", p34, c - p34, (0, 0, 1), lente=50.0), (1200, 900)),
            ("superior", camara("CSup", (0, 0, 5), (0, 0, -1), (0, 1, 0), orto=2.3), (800, 800)),
            ("inferior", camara("CInf", (0, 0, -5), (0, 0, 1), (0, 1, 0), orto=2.3), (800, 800)),
            ("lateral", camara("CLat", (5, 0, 0), (-1, 0, 0), (0, 0, 1), orto=2.3), (1000, 600)),
            ("frontal", camara("CFro", (0, 5, 0), (0, -1, 0), (0, 0, 1), orto=2.3), (1000, 600))):
        sc.camera = cam
        sc.render.resolution_x, sc.render.resolution_y = rx, ry
        sc.render.filepath = os.path.join(carpeta, nombre + ".png")
        bpy.ops.render.render(write_still=True)


# ----------------------------------------------------------------- principal
def main():
    salida = os.path.abspath(sys.argv[sys.argv.index("--") + 1])   # relativa = sitio fantasma en Blender
    os.makedirs(salida, exist_ok=True)
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    ob = construir()
    me = ob.data
    tris = sum(len(p.vertices) - 2 for p in me.polygons)
    caja = [max(v.co[i] for v in me.vertices) - min(v.co[i] for v in me.vertices) for i in range(3)]
    reporte = "triangulos %d\ncaja       X %.3f  Y %.3f  Z %.3f\n" % (tris, *caja)
    if not SIN_TEXTURA:
        texturizar(ob, salida)
        for nombre in ("fu", "fv", "borde", "tono"):    # si salen como COLOR_0, Godot tine el albedo con ellos
            me.attributes.remove(me.attributes[nombre])
        # el pivote va al centro de la caja (el giro del cliente es sobre el origen); se mueve
        # DESPUES de hornear
        centro = Vector([(max(v.co[i] for v in me.vertices) + min(v.co[i] for v in me.vertices)) / 2
                         for i in range(3)])
        for v in me.vertices:
            v.co -= centro
        for o in bpy.data.objects:
            o.select_set(o is ob)
        bpy.ops.export_scene.gltf(filepath=os.path.join(salida, "egida-17-juego.glb"),
                                  use_selection=True, export_apply=True,
                                  export_image_format="JPEG", export_image_quality=92)
    print(reporte)
    with open(os.path.join(salida, "reporte.txt"), "w") as f:
        f.write(reporte)
    renderizar(os.path.join(salida, "renders-forma" if SIN_TEXTURA else "renders"))


main()
