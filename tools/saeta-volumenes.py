"""Saeta: NAVE con TRES DISENOS (base, fuego y polar) sobre la MISMA geometria, modelada por codigo.
Fuselaje en flecha con aguja y boca en la proa, mejillas a los lados del morro, cabina facetada y lomo; a
cada lado un pilon vertical con rejilla, DOS motores apilados (cuatro en total) con toma delante y tobera
detras, una placa plana encima y una barquilla con DOS canones.

  DISENO=base  blender --background --factory-startup --python tools/saeta-volumenes.py -- source/3d-models/procedural/saeta
  DISENO=fuego ...      DISENO=polar ...

Cada diseno sale en su carpeta (<salida>/<diseno>/): glb, texturas, renders y reporte. La malla es identica en
los tres: solo cambia la pintura (tabla DISENOS). Ejes: proa hacia +Y, alto en Z. Marcadores para el
cliente: tobera_1..4 (boca de cada motor) y canon_izq / canon_der (entre las dos bocas de cada barquilla).
Diales documentados en el README de arte.
"""
import bpy
import bmesh
import numpy as np
import os
import sys
from math import cos, pi, radians, sin, sqrt
from mathutils import Matrix, Vector

SIN_TEXTURA = os.environ.get("SIN_TEXTURA") == "1"
DISENO = os.environ.get("DISENO", "base")

# ----------------------------------------------------------------- diales de forma
# cajas a lo largo de Y: secciones (y, medio ancho, z de abajo, z de arriba, chaflan)
FUSELAJE = [(0.660, 0.024, -0.034, 0.002, 0.008), (0.560, 0.046, -0.048, 0.016, 0.012),
            (0.250, 0.090, -0.066, 0.046, 0.020), (0.000, 0.115, -0.076, 0.070, 0.024),
            (-0.250, 0.125, -0.076, 0.085, 0.024), (-0.460, 0.100, -0.060, 0.075, 0.020)]
CABINA = [(0.210, 0.030, 0.036, 0.052, 0.008), (0.080, 0.055, 0.060, 0.116, 0.014),
          (-0.060, 0.060, 0.074, 0.136, 0.014), (-0.135, 0.045, 0.080, 0.120, 0.010)]
LOMO = [(-0.125, 0.062, 0.078, 0.124, 0.012), (-0.300, 0.072, 0.080, 0.116, 0.012), (-0.445, 0.052, 0.070, 0.100, 0.010)]
TORRETA = [(-0.190, 0.028, 0.110, 0.142, 0.006), (-0.290, 0.028, 0.110, 0.142, 0.006)]
# las mejillas: el carenado a cada lado del morro, a MEJILLA_X del centro
MEJILLA_X = 0.100
MEJILLA = [(0.440, 0.010, -0.046, -0.010, 0.004), (0.310, 0.030, -0.062, 0.018, 0.008),
           (0.110, 0.036, -0.068, 0.030, 0.008), (0.020, 0.016, -0.056, 0.010, 0.005)]
# la boca de la proa (torno hacia +Y desde (y, z)) y su aguja
BOCA_EN = (0.650, -0.016)
BOCA = [(0.026, 0.000), (0.026, 0.030), (0.019, 0.032), (0.016, 0.010), (0.002, 0.010)]
AGUJA = [(0.005, 0.000), (0.001, 0.110)]
# los pilones: el bloque vertical entre fuselaje y motores; su cara de delante es una rejilla
PILON_X = 0.185
PILON = [(-0.040, 0.034, -0.112, 0.140, 0.012), (-0.075, 0.048, -0.142, 0.172, 0.016),
         (-0.300, 0.048, -0.142, 0.172, 0.016), (-0.345, 0.034, -0.112, 0.140, 0.012)]
# los motores: dos apilados a cada lado, a (MOTOR_X, +-MOTOR_Z); tornos hacia popa desde MOTOR_Y
MOTOR_X = 0.315
MOTOR_Z = 0.078
MOTOR_Y = -0.020
MOTOR_LADOS = 12
MOTOR = [(0.052, 0.000), (0.070, 0.016), (0.072, 0.200), (0.078, 0.214), (0.078, 0.400), (0.068, 0.468), (0.058, 0.480)]
MOTOR_TOMA = [(0.052, 0.000), (0.047, 0.040), (0.024, 0.040), (0.003, -0.012)]     # pared, fondo y cono
MOTOR_DENTRO = [(0.058, 0.480), (0.050, 0.400), (0.003, 0.400)]
# la placa plana de encima de los motores: esquinas (x, y), altura en el canto de dentro, caida y grueso
PLACA = [(0.195, 0.020), (0.330, 0.062), (0.440, 0.000), (0.440, -0.330), (0.330, -0.402), (0.195, -0.330)]
PLACA_Z = 0.186
PLACA_CAE = 0.12
PLACA_GRUESO = 0.022
# las barquillas de los canones, por fuera de los motores, y sus dos canones (a +-CANON_Z)
BARQUILLA_X = 0.415
BARQUILLA = [(-0.100, 0.024, -0.058, 0.058, 0.008), (-0.150, 0.035, -0.074, 0.074, 0.010),
             (-0.330, 0.035, -0.074, 0.074, 0.010), (-0.372, 0.024, -0.058, 0.058, 0.008)]
CANON_X = 0.425
CANON_Z = 0.034
CANON_Y = -0.120
CANON = [(0.016, 0.000), (0.016, 0.100), (0.011, 0.110), (0.011, 0.330), (0.015, 0.335), (0.015, 0.370), (0.009, 0.372)]

M_FUS, M_CRISTAL, M_MEJILLA, M_PILON, M_ACERO, M_PLACA, M_TOMA, M_TOBERA = range(8)


# ----------------------------------------------------------------- primitivas
def octagono(a, b, c):
    """Las 8 esquinas (da, db) de un rectangulo de medio lado a x b con chaflan c."""
    return [(a - c, b), (-(a - c), b), (-a, b - c), (-a, -(b - c)), (-(a - c), -b), (a - c, -b), (a, -(b - c)), (a, b - c)]


def loft(bm, C, mat, anillos, tapas=(True, True)):
    """anillos: listas de (punto, fu, fv) con el mismo numero de esquinas. tapas = si cierra cada extremo."""
    filas = []
    for anillo in anillos:
        fila = []
        for p, fu, fv in anillo:
            vt = bm.verts.new(p)
            vt[C["fu"]], vt[C["fv"]] = fu, fv
            fila.append(vt)
        filas.append(fila)
    n = len(filas[0])
    for j in range(len(filas) - 1):
        for i in range(n):
            i2 = (i + 1) % n
            bm.faces.new((filas[j][i], filas[j][i2], filas[j + 1][i2], filas[j + 1][i])).material_index = mat
    if tapas[0]:
        bm.faces.new(filas[0][::-1]).material_index = mat
    if tapas[1]:
        bm.faces.new(filas[-1]).material_index = mat


def torno_y(bm, C, mat, centro, sentido, perfil, lados, tapas=(True, True)):
    """perfil (radio, avance) girado alrededor de un eje paralelo a Y. centro = (x, y, z)."""
    n = len(perfil) - 1
    loft(bm, C, mat, [[(Vector((centro[0] + r * cos(2 * pi * i / lados), centro[1] + sentido * d,
                                centro[2] + r * sin(2 * pi * i / lados))), i / lados, j / n)
                       for i in range(lados)] for j, (r, d) in enumerate(perfil)], tapas)


def caja_y(bm, C, mat, cx, secciones):
    """Caja a lo largo de Y. fu = posicion a lo ancho (-1..1), fv = 0..1 a lo largo."""
    n = len(secciones) - 1
    loft(bm, C, mat, [[(Vector((cx + dx, y, (z0 + z1) / 2 + dz)), dx / a, j / n)
                       for dx, dz in octagono(a, (z1 - z0) / 2, c)] for j, (y, a, z0, z1, c) in enumerate(secciones)])


def prisma(bm, C, mat, puntos, grueso):
    """Placa plana: un poligono de puntos coplanares con grueso."""
    n = (puntos[1] - puntos[0]).cross(puntos[2] - puntos[0]).normalized() * (grueso / 2)
    loft(bm, C, mat, [[(p + n, 0.0, 0.0) for p in puntos], [(p - n, 0.0, 1.0) for p in puntos]])


def construir():
    bm = bmesh.new()
    C = {n: bm.verts.layers.float.new(n) for n in ("fu", "fv")}     # para la pintura; se borran al exportar
    caja_y(bm, C, M_FUS, 0.0, FUSELAJE)
    caja_y(bm, C, M_CRISTAL, 0.0, CABINA)
    caja_y(bm, C, M_FUS, 0.0, LOMO)
    caja_y(bm, C, M_PILON, 0.0, TORRETA)
    torno_y(bm, C, M_ACERO, (0.0, BOCA_EN[0], BOCA_EN[1]), 1, BOCA, 8)
    torno_y(bm, C, M_ACERO, (0.0, BOCA_EN[0] + 0.010, BOCA_EN[1]), 1, AGUJA, 4)
    for lado in (1, -1):
        caja_y(bm, C, M_MEJILLA, lado * MEJILLA_X, MEJILLA)
        caja_y(bm, C, M_PILON, lado * PILON_X, PILON)
        caja_y(bm, C, M_PILON, lado * BARQUILLA_X, BARQUILLA)
        prisma(bm, C, M_PLACA, [Vector((lado * x, y, PLACA_Z - (x - PLACA[0][0]) * PLACA_CAE)) for x, y in PLACA],
               PLACA_GRUESO)
        for alto in (1, -1):
            motor = (lado * MOTOR_X, MOTOR_Y, alto * MOTOR_Z)
            torno_y(bm, C, M_ACERO, motor, -1, MOTOR, MOTOR_LADOS, (False, False))
            torno_y(bm, C, M_TOMA, motor, -1, MOTOR_TOMA, MOTOR_LADOS, (False, True))
            torno_y(bm, C, M_TOBERA, motor, -1, MOTOR_DENTRO, MOTOR_LADOS, (False, True))
            torno_y(bm, C, M_ACERO, (lado * CANON_X, CANON_Y, alto * CANON_Z), 1, CANON, 6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.normal_update()
    me = bpy.data.meshes.new("Saeta")
    bm.to_mesh(me)
    bm.free()
    for nombre, color in (("Fuselaje", (0.25, 0.27, 0.30)), ("Cristal", (0.02, 0.03, 0.05)), ("Mejilla", (0.35, 0.37, 0.40)),
                          ("Pilon", (0.10, 0.10, 0.11)), ("Acero", (0.15, 0.15, 0.16)), ("Placa", (0.30, 0.32, 0.35)),
                          ("Toma", (0.05, 0.05, 0.06)), ("Tobera", (0.03, 0.03, 0.03))):
        m = bpy.data.materials.new(nombre)
        m.use_nodes = True
        m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*color, 1.0)
        me.materials.append(m)
    for p in me.polygons:
        p.use_smooth = True
    me.set_sharp_from_angle(angle=radians(38.0))
    ob = bpy.data.objects.new("Saeta", me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def marcadores():
    """(nombre, posicion, ancho) de los nodos vacios que lee el cliente."""
    y = MOTOR_Y - MOTOR[-1][1]
    boca = CANON_Y + CANON[-1][1]
    ms = [("tobera_%d" % (k + 1), (x * MOTOR_X, y, z * MOTOR_Z), 2 * MOTOR_DENTRO[0][0])
          for k, (x, z) in enumerate(((-1, 1), (-1, -1), (1, 1), (1, -1)))]
    return ms + [("canon_izq", (-CANON_X, boca, 0.0), 0.03), ("canon_der", (CANON_X, boca, 0.0), 0.03)]


# ----------------------------------------------------------------- texturas
# Los colores se calibran con la luz del JUEGO: el ambiente es calido y le suma rojo a todo (la plata de la
# Manta salio rosada), y el metal alto se apaga. Por eso los grises van MUY frios y con poco metal.
TEX_LADO = 1024
TEX_SUPER = 2               # se hornea a TEX_LADO x TEX_SUPER y se reduce promediando
TEX_MUESTRAS = 8
TEX_MARGEN = 3
TEX_ISLA = 0.004
TEX_PESO = ((0.30, 1.00), (-0.30, 0.80), (-9.0, 0.35))   # (normal z minima de la isla, escala de su UV)
RELIEVE = 0.006
GRANO = 0.03

# Lo UNICO que cambia entre disenos. casco = fuselaje, lomo y mejillas; placa = las placas de encima;
# pilon = pilones, barquillas y torreta; maquina = motores y canones; cristal = (fondo, faceta, cuanto
# emite); luz = color de lo que emite (None = nada emite); patron = dibujo del morro y de las placas.
DISENOS = {
    "base": dict(casco=((0.160, 0.240, 0.290), (0.320, 0.460, 0.540)), placa=((0.130, 0.200, 0.240), (0.270, 0.390, 0.460)),
                 pilon=((0.060, 0.090, 0.110), (0.150, 0.215, 0.255)), maquina=((0.070, 0.100, 0.120), (0.200, 0.290, 0.340)),
                 cristal=((0.010, 0.018, 0.028), (0.045, 0.075, 0.105), 0.0), luz=None, patron=None),
    "fuego": dict(casco=((0.022, 0.030, 0.038), (0.072, 0.098, 0.118)), placa=((0.012, 0.014, 0.018), (0.040, 0.048, 0.058)),
                  pilon=((0.030, 0.040, 0.050), (0.090, 0.120, 0.145)), maquina=((0.012, 0.016, 0.020), (0.055, 0.070, 0.085)),
                  cristal=((0.160, 0.070, 0.000), (0.480, 0.260, 0.010), 0.30), luz=(1.000, 0.250, 0.000), patron="llamas"),
    "polar": dict(casco=((0.220, 0.370, 0.450), (0.420, 0.620, 0.740)), placa=((0.005, 0.028, 0.130), (0.012, 0.060, 0.250)),
                  pilon=((0.130, 0.220, 0.280), (0.260, 0.400, 0.490)), maquina=((0.140, 0.230, 0.290), (0.300, 0.450, 0.540)),
                  cristal=((0.012, 0.050, 0.170), (0.070, 0.200, 0.420), 0.0), luz=(0.000, 0.700, 1.000), patron="rosas"),
}
D = DISENOS[DISENO]
MAQUINA = D["maquina"]
OSCURO = (0.012, 0.016, 0.020)          # rejillas, ranuras y fondos
PLACAS = 6.0                            # juntas de chapa por unidad de largo
PLACA_LINEA = 0.006                     # grueso de la junta
PLACA_LARGUERO = 0.048                  # a cuanto del centro corren los dos largueros
LLAMA = ((0.550, 0.020, 0.000), (0.900, 0.230, 0.000), (0.950, 0.620, 0.020))   # rojo, naranja, amarillo
LLAMA_MORRO = (0.260, 0.300, 9.0)       # lenguas del morro: largo minimo, lo que anaden, lenguas por unidad
LLAMA_PLACA = (0.200, 0.200, 9.0)       # lenguas de las placas de encima
LLAMA_RUIDO = (5.0, 1.2)
LLAMA_TONOS = (0.30, 0.55, 0.70, 0.95)
LLAMA_LUZ = 0.30
FRANJA = (0.080, 0.560, 0.55)           # polar: la banda azul del morro: y de..a y fraccion del ancho
ROSA_MORRO = (0.000, 0.400, 0.055)      # polar: rosa de los vientos del morro: centro (|x|, y) y radio
ROSA_PLACA = (0.318, -0.170, 0.085)     # polar: la de cada placa
FILETE = (0.800, 0.920, 1.000)          # polar: el blanco de las rosas
MARCO = (0.030, 0.018)                  # el rebaje de la placa: a cuanto del borde y su grueso (aprox., en x e y)
REJILLA = (40.0, 0.62)                  # lamas de la rejilla del pilon por unidad de alto y fraccion del ancho
ANILLOS = 40.0                          # anillos de motores y canones por unidad de largo
TOMA_ARO = (0.10, 0.42)                 # el aro que emite dentro de la toma: fv de..a
FACETAS = 14.0
TOBERA_LUZ = 0.6                        # cuanto del color de luz emite el fondo del motor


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

    def ruido(vector, escala, detalle=3.0, estira=None):
        n = N.new("ShaderNodeTexNoise")
        if estira:
            m = N.new("ShaderNodeVectorMath")
            m.operation = "MULTIPLY"
            L.new(vector, m.inputs[0])
            m.inputs[1].default_value = estira
            vector = m.outputs[0]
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

    def borde_voronoi(vector, escala):
        n = N.new("ShaderNodeTexVoronoi")
        n.feature = "DISTANCE_TO_EDGE"
        L.new(vector, n.inputs["Vector"])
        n.inputs["Scale"].default_value = escala
        return n.outputs["Distance"]

    def color_voronoi(vector, escala):
        n = N.new("ShaderNodeTexVoronoi")
        L.new(vector, n.inputs["Vector"])
        n.inputs["Scale"].default_value = escala
        sep = N.new("ShaderNodeSeparateColor")
        L.new(n.outputs["Color"], sep.inputs[0])
        return sep.outputs[0]

    u, v = atributo("fu"), atributo("fv")
    au = mate("ABSOLUTE", u)
    geo = N.new("ShaderNodeNewGeometry")
    pos, normal = geo.outputs["Position"], geo.outputs["True Normal"]
    pxyz = N.new("ShaderNodeSeparateXYZ")
    L.new(pos, pxyz.inputs[0])
    px, py, pz = pxyz.outputs
    apx = mate("ABSOLUTE", px)
    nxyz = N.new("ShaderNodeSeparateXYZ")
    L.new(normal, nxyz.inputs[0])
    nx, ny, nz = nxyz.outputs
    negro = (0.0, 0.0, 0.0)
    emite, metal, rug, altura = negro, 0.15, 0.5, 0.0
    mugre = rampa(ruido(pos, 6.0, 3.0), 0.25, 0.80)
    grano = ruido(pos, 70.0, 2.0)
    arriba = mate("GREATER_THAN", nz, 0.15)
    casco = mezcla(mate("MULTIPLY_ADD", mugre, 0.7, 0.3), D["casco"][0], D["casco"][1])
    # juntas de chapa rectas: una cada 1/PLACAS a lo largo y dos largueros a PLACA_LARGUERO del centro
    junta = o_(mate("LESS_THAN", mate("FRACT", mate("MULTIPLY", py, PLACAS)), PLACA_LINEA * PLACAS),
               y_(arriba, mate("LESS_THAN", mate("ABSOLUTE", mate("SUBTRACT", apx, PLACA_LARGUERO)), PLACA_LINEA / 2)))

    def llamas(s, a, d):
        """(mascara, color) de las lenguas de fuego. s = distancia al origen, a = coordenada a lo ancho."""
        tuerce = mate("MULTIPLY", ruido(pos, LLAMA_RUIDO[0], 2.0), LLAMA_RUIDO[1])
        onda = mate("MULTIPLY", mate("ABSOLUTE", mate("SUBTRACT", mate("FRACT", mate("MULTIPLY_ADD", a, d[2], tuerce)), 0.5)), 2.0)
        r = mate("DIVIDE", s, mate("MULTIPLY_ADD", onda, d[1], d[0]))
        t = LLAMA_TONOS
        color = mezcla(rampa(r, t[2], t[3]), mezcla(rampa(r, t[0], t[1]), LLAMA[2], LLAMA[1]), LLAMA[0])
        return mate("LESS_THAN", r, 1.0), color

    def rosa(cx, cy, radio):
        """Rosa de los vientos: dos estrellas de cuatro puntas (astroides), la segunda girada 45 y menor,
        y un aro. Reflejada a los dos lados (usa |x|)."""
        sx, sy = mate("SUBTRACT", apx, cx), mate("SUBTRACT", py, cy)
        a1 = mate("ADD", mate("SQRT", mate("ABSOLUTE", sx)), mate("SQRT", mate("ABSOLUTE", sy)))
        d1 = mate("MULTIPLY", mate("ABSOLUTE", mate("ADD", sx, sy)), 0.7071)
        d2 = mate("MULTIPLY", mate("ABSOLUTE", mate("SUBTRACT", sx, sy)), 0.7071)
        a2 = mate("ADD", mate("SQRT", d1), mate("SQRT", d2))
        lejos = mate("SQRT", mate("ADD", mate("MULTIPLY", sx, sx), mate("MULTIPLY", sy, sy)))
        aro = mate("LESS_THAN", mate("ABSOLUTE", mate("SUBTRACT", lejos, radio * 0.78)), radio * 0.05)
        return o_(mate("LESS_THAN", a1, sqrt(radio)), mate("LESS_THAN", a2, sqrt(radio * 0.5)), aro)

    def dos(par):
        return mezcla(mate("MULTIPLY_ADD", mugre, 0.7, 0.3), par[0], par[1])

    def luz(mascara, fuerza=1.0):
        """Enciende la mascara con el color de luz del diseno (si lo tiene) y apaga ahi el albedo."""
        nonlocal base, emite
        if D["luz"]:
            base = mezcla(mascara, base, [c * 0.06 for c in D["luz"]])
            emite = mezcla(mate("MULTIPLY", mascara, fuerza), emite, D["luz"])
        else:
            base = mezcla(mascara, base, OSCURO)

    if mat.name == "Fuselaje":
        base = mezcla(junta, dos(D["casco"]), D["casco"][0])
        if D["patron"] == "llamas":
            fuego, color = llamas(mate("SUBTRACT", FUSELAJE[0][0], py), px, LLAMA_MORRO)
            fuego = y_(mate("GREATER_THAN", nz, -0.15), fuego)
            base = mezcla(fuego, base, color)
            emite = mezcla(mate("MULTIPLY", fuego, LLAMA_LUZ), negro, color)
        elif D["patron"] == "rosas":
            franja = y_(mate("GREATER_THAN", nz, 0.5), entre(py, FRANJA[0], FRANJA[1]), mate("LESS_THAN", au, FRANJA[2]))
            base = mezcla(franja, base, dos(D["placa"]))
            base = mezcla(y_(mate("GREATER_THAN", nz, 0.5), rosa(*ROSA_MORRO)), base, FILETE)
        base = mezcla(mate("LESS_THAN", nz, -0.15), base, OSCURO)
        altura = mate("SUBTRACT", mate("MULTIPLY", grano, GRANO), junta)
    elif mat.name == "Mejilla":
        base = mezcla(mate("MULTIPLY_ADD", mugre, 0.5, 0.5), D["casco"][0], D["casco"][1])
        if D["patron"] == "llamas":
            base = mezcla(rampa(v, 0.15, 0.85), LLAMA[2], LLAMA[1])
        ranura = y_(mate("GREATER_THAN", mate("ABSOLUTE", nx), 0.6), entre(v, 0.38, 0.66), entre(pz, -0.040, -0.016))
        base = mezcla(ranura, base, OSCURO)
        base = mezcla(mate("LESS_THAN", nz, -0.15), base, OSCURO)
        altura = mate("SUBTRACT", mate("MULTIPLY", grano, GRANO), ranura)
    elif mat.name == "Cristal":
        marco = o_(mate("GREATER_THAN", au, 0.80), mate("LESS_THAN", v, 0.06), mate("GREATER_THAN", v, 0.94))
        vidrio = mezcla(color_voronoi(pos, FACETAS), D["cristal"][0], D["cristal"][1])
        base = mezcla(marco, vidrio, D["casco"][0])
        if D["cristal"][2] > 0.0:
            emite = mezcla(mate("MULTIPLY", no(marco), D["cristal"][2]), negro, vidrio)
        rug = 0.18
        altura = mate("MULTIPLY", marco, 0.5)
    elif mat.name == "Pilon":           # pilones, barquillas y torreta; la cara de delante es rejilla
        base = dos(D["pilon"])
        lama = y_(mate("GREATER_THAN", ny, 0.45), mate("LESS_THAN", au, REJILLA[1]),
                  mate("GREATER_THAN", mate("FRACT", mate("MULTIPLY", pz, REJILLA[0])), 0.45))
        base = mezcla(lama, base, OSCURO)
        altura = mate("SUBTRACT", mate("MULTIPLY", grano, GRANO), lama)
    elif mat.name == "Acero":           # motores, canones y boca: anillos
        anillo = mate("GREATER_THAN", mate("FRACT", mate("MULTIPLY", py, ANILLOS)), 0.5)
        canon = y_(mate("GREATER_THAN", apx, CANON_X - 0.03), mate("GREATER_THAN", py, CANON_Y))       # los canones van lisos
        anillo = y_(anillo, no(canon))
        base = mezcla(anillo, MAQUINA[0], MAQUINA[1])
        base = mezcla(y_(canon, mate("GREATER_THAN", py, CANON_Y + CANON[4][1])), base, MAQUINA[0])
        metal, rug = 0.3, 0.45
        altura = mate("MULTIPLY", anillo, 0.5)
    elif mat.name == "Placa":
        base = dos(D["placa"])
        cara = mate("GREATER_THAN", nz, 0.5)
        dentro = y_(entre(apx, PLACA[0][0] + MARCO[0], PLACA[2][0] - MARCO[0]), entre(py, PLACA[5][1] + MARCO[0], PLACA[0][1] - MARCO[0] * 0.3))
        menos = y_(entre(apx, PLACA[0][0] + MARCO[0] + MARCO[1], PLACA[2][0] - MARCO[0] - MARCO[1]),
                   entre(py, PLACA[5][1] + MARCO[0] + MARCO[1], PLACA[0][1] - MARCO[0] * 0.3 - MARCO[1]))
        ranura = y_(cara, dentro, no(menos))
        if D["patron"] == "llamas":
            fuego, color = llamas(mate("SUBTRACT", PLACA[1][1], py), apx, LLAMA_PLACA)
            fuego = y_(cara, fuego)
            base = mezcla(fuego, base, color)
            emite = mezcla(mate("MULTIPLY", fuego, LLAMA_LUZ), negro, color)
        elif D["patron"] == "rosas":
            base = mezcla(y_(cara, rosa(*ROSA_PLACA)), base, FILETE)
        else:
            base = mezcla(ranura, base, D["placa"][0])
        altura = mate("SUBTRACT", mate("MULTIPLY", grano, GRANO), ranura)
    elif mat.name == "Toma":            # el interior de la toma: pared con aro de luz, fondo y cono
        base = mezcla(mate("GREATER_THAN", v, 0.70), OSCURO, MAQUINA[1])
        luz(entre(v, TOMA_ARO[0], TOMA_ARO[1]))
        metal, rug = 0.3, 0.4
    else:   # Tobera: el fondo de los motores
        base = OSCURO
        luz(1.0, TOBERA_LUZ)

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
    # cada isla se escala segun hacia donde mira (TEX_PESO) ANTES de empaquetar
    bm = bmesh.from_edit_mesh(ob.data)
    uv = bm.loops.layers.uv.verify()
    padre = list(range(len(bm.faces)))

    def raiz(i):
        while padre[i] != i:
            padre[i] = padre[padre[i]]
            i = padre[i]
        return i

    visto = {}
    for f in bm.faces:
        for l in f.loops:
            clave = (l.vert.index, round(l[uv].uv.x, 5), round(l[uv].uv.y, 5))
            if clave in visto:
                padre[raiz(f.index)] = raiz(visto[clave])
            else:
                visto[clave] = f.index
    islas = {}
    for f in bm.faces:
        islas.setdefault(raiz(f.index), []).append(f)
    for caras in islas.values():
        area = sum(f.calc_area() for f in caras) or 1.0
        nz = sum(f.normal.z * f.calc_area() for f in caras) / area
        escala = next(e for minimo, e in TEX_PESO if nz >= minimo)
        lazos = [l for f in caras for l in f.loops]
        centro = sum((l[uv].uv for l in lazos), Vector((0.0, 0.0))) / len(lazos)
        for l in lazos:
            l[uv].uv = centro + (l[uv].uv - centro) * escala
    bmesh.update_edit_mesh(ob.data)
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
        img = bpy.data.images.new(pase, TEX_LADO * TEX_SUPER, TEX_LADO * TEX_SUPER, alpha=False)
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
            bpy.ops.object.bake(type="NORMAL", normal_space="TANGENT", margin=TEX_MARGEN * TEX_SUPER, use_clear=False)
        else:
            bpy.ops.object.bake(type="EMIT", margin=TEX_MARGEN * TEX_SUPER, use_clear=False)
        if TEX_SUPER > 1:
            lado = TEX_LADO * TEX_SUPER
            px = np.empty(lado * lado * 4, dtype=np.float32)
            img.pixels.foreach_get(px)
            px = px.reshape(TEX_LADO, TEX_SUPER, TEX_LADO, TEX_SUPER, 4).mean(axis=(1, 3))
            img.scale(TEX_LADO, TEX_LADO)
            img.pixels.foreach_set(px.astype(np.float32).ravel())
        # el exportador glTF nombra la imagen por su ARCHIVO y Godot la extrae como <glb>_<archivo>
        img.filepath_raw = os.path.join(salida, "texturas", "%s.png" % pase)
        img.file_format = "PNG"
        os.makedirs(os.path.dirname(img.filepath_raw), exist_ok=True)
        img.save()
        print("horneado", pase)

    final = bpy.data.materials.new("Saeta")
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
    sc.cycles.samples = 160      # con 24 el brillo de la chapa salia punteado y parecia grano de la textura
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
    p34 = Vector((1.30, 1.90, 1.55))
    for nombre, cam, (rx, ry) in (
            ("tres-cuartos", camara("C34", p34, c - p34, (0, 0, 1), lente=50.0), (1200, 900)),
            ("superior", camara("CSup", (0, 0, 5), (0, 0, -1), (0, 1, 0), orto=1.5), (800, 800)),
            ("inferior", camara("CInf", (0, 0, -5), (0, 0, 1), (0, 1, 0), orto=1.5), (800, 800)),
            ("lateral", camara("CLat", (5, 0, 0), (-1, 0, 0), (0, 0, 1), orto=1.5), (1000, 600)),
            ("frontal", camara("CFro", (0, 5, 0), (0, -1, 0), (0, 0, 1), orto=1.5), (1000, 600))):
        sc.camera = cam
        sc.render.resolution_x, sc.render.resolution_y = rx, ry
        sc.render.filepath = os.path.join(carpeta, nombre + ".png")
        bpy.ops.render.render(write_still=True)


# ----------------------------------------------------------------- principal
def main():
    # relativa = sitio fantasma en Blender. Cada diseno, en su carpeta
    salida = os.path.join(os.path.abspath(sys.argv[sys.argv.index("--") + 1]), DISENO)
    os.makedirs(salida, exist_ok=True)
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    ob = construir()
    me = ob.data
    tris = sum(len(p.vertices) - 2 for p in me.polygons)
    caja = [max(v.co[i] for v in me.vertices) - min(v.co[i] for v in me.vertices) for i in range(3)]
    reporte = "diseno     %s\ntriangulos %d\ncaja       X %.3f  Y %.3f  Z %.3f\n" % (DISENO, tris, *caja)
    if not SIN_TEXTURA:
        texturizar(ob, salida)
        for nombre in ("fu", "fv"):     # si salen como COLOR_0, Godot tine el albedo con ellos
            me.attributes.remove(me.attributes[nombre])
        # el pivote va al centro de la caja (el giro del cliente es sobre el origen); se mueve
        # DESPUES de hornear, y los marcadores con el
        centro = Vector([(max(v.co[i] for v in me.vertices) + min(v.co[i] for v in me.vertices)) / 2
                         for i in range(3)])
        for v in me.vertices:
            v.co -= centro
        marcas = []
        for nombre, p, ancho in marcadores():
            m = bpy.data.objects.new(nombre, None)
            m.location = Vector(p) - centro
            m.scale = (ancho, ancho, ancho)     # el cliente lee el ancho de la boca de la escala del nodo
            bpy.context.scene.collection.objects.link(m)
            marcas.append(m)
        for o in bpy.data.objects:
            o.select_set(o is ob or o in marcas)
        nombre = "saeta-juego.glb" if DISENO == "base" else "saeta-%s-juego.glb" % DISENO
        bpy.ops.export_scene.gltf(filepath=os.path.join(salida, nombre),
                                  use_selection=True, export_apply=True,
                                  export_image_format="JPEG", export_image_quality=97)
        for m in marcas:
            bpy.data.objects.remove(m)
    print(reporte)
    with open(os.path.join(salida, "reporte.txt"), "w") as f:
        f.write(reporte)
    renderizar(os.path.join(salida, "renders-forma" if SIN_TEXTURA else "renders"))


main()
