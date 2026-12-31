"""Monolito-18: NPC mecanico, un CUBO de blindaje oscuro en franjas (esquineras de marfil con doble raya
roja, tiras de luz ambar en las cuatro aristas verticales, reactor de cupula ambar arriba con cuatro vigas
en aspa, y una compuerta por cara: la de proa abierta, el hangar, con su hueco), construido por codigo.

Uso:
    blender --background --factory-startup --python tools/monolito-volumenes.py -- <carpeta de salida>

    SIN_TEXTURA=1   solo la forma: materiales planos y renders (rapido, para afinar la silueta)

Deja en la carpeta: monolito-18-juego.glb (el asset del cliente), texturas/, renders/, reporte.txt.

Ejes (contrato de normalize-model.py): hangar abierto hacia +Y, alto en Z. Unidad = el lado del cubo (va de
-0.5 a 0.5 en los tres ejes; las esquineras y la cupula sobresalen). Medidas de concepto/geometria.webp.

Todo sale de UNA primitiva, placa(): octagonos apilados a lo largo de un eje local y llevados a su sitio
con una matriz (asi la misma pieza vale para el techo y para cualquiera de las cuatro caras), mas torno()
para el reactor.
"""
import bpy
import bmesh
import os
import sys
from math import cos, pi, radians, sin, sqrt
from mathutils import Matrix, Vector

SIN_TEXTURA = os.environ.get("SIN_TEXTURA") == "1"

# ----------------------------------------------------------------- diales de forma
MEDIO = 0.470                       # medio lado del cubo en las franjas que salen
HUNDE = 0.024                       # cuanto se meten las franjas hundidas
FRANJAS = 15                        # franjas horizontales de blindaje (impar: empieza y acaba saliendo)
ALTO = (-0.500, 0.500)
ARISTA = 0.070                      # chaflan de las cuatro aristas verticales: ahi va la luz
# placa: niveles (medio ancho, medio largo, chaflan, altura sobre su base)
COLUMNA = [(0.030, 0.030, 0.012, -0.440), (0.030, 0.030, 0.012, 0.440)]    # la columna de cada arista, entre sus dos tiras
TIRA = [(0.011, 0.017, 0.003, -0.455), (0.011, 0.017, 0.003, 0.455)]        # cada tira de luz: una pieza de arriba abajo
TIRA_APARTA = 0.036                 # cuanto se aparta cada tira del centro de la arista
# las antenas del techo: dos grupos a popa; cada antena (dx, dy, alto) respecto al centro de su grupo
ANTENA_GRUPOS = ((0.300, -0.365), (-0.300, -0.365))
ANTENAS = ((-0.032, 0.000, 0.100), (0.000, 0.022, 0.138), (0.032, -0.004, 0.085))
ANTENA_GRUESO = (0.011, 0.004)      # medio grueso en la base y en la punta (menos de ~0.012 no llega al juego)
ESQUINERA = [(0.115, 0.090, 0.038, 0.385), (0.115, 0.090, 0.038, 0.518), (0.088, 0.064, 0.030, 0.545)]
ESQUINERA_POS = 0.452               # x e y de su centro (las ocho: cuatro arriba y, en espejo, cuatro abajo)
VIGA = [(0.046, 0.165, 0.014, 0.495), (0.046, 0.165, 0.014, 0.548)]         # las cuatro del aspa del techo
VIGA_RADIO = 0.385                  # distancia de su centro al eje
PANEL = [(0.120, 0.070, 0.020, 0.495), (0.120, 0.070, 0.020, 0.516)]        # los cuatro paneles del techo, entre vigas
PANEL_RADIO = 0.345
BASE = [(0.245, 0.495), (0.245, 0.530), (0.205, 0.548), (0.190, 0.500)]    # torno: (radio, z)
CUPULA_RADIO = 0.185
CUPULA_Z = 0.530                    # altura del ecuador
CUPULA_ALTO = 0.60                  # 1 = media esfera
CUPULA_ANILLOS = 6
REACTOR_LADOS = 28
# las compuertas: una por cara, en coordenadas de la cara (ancho, alto, chaflan, cuanto sale del eje)
COMPUERTA_Z = -0.050                # altura de su centro
MARCO = [(0.300, 0.118, 0.055, 0.440), (0.300, 0.118, 0.055, 0.500), (0.282, 0.100, 0.047, 0.506)]
HOJA = [(0.243, 0.068, 0.034, 0.440), (0.243, 0.068, 0.034, 0.518)]         # la hoja cerrada, de marfil
HUECO = (0.236, 0.062, 0.190)       # el hangar: medio ancho, medio alto y hasta que y llega el fondo (se vacia con un booleano)
DINTEL = [(0.205, 0.017, 0.006, 0.440), (0.205, 0.017, 0.006, 0.524)]       # la hoja recogida, sobre la boca
DINTEL_SUBE = 0.092

M_CASCO, M_MARFIL, M_ROJO, M_METAL, M_REACTOR, M_HANGAR, M_LUZ = range(7)
LISO, ESQUINA, ASPA, PUERTA = 0.0, 1.0, 2.0, 3.0    # atributo "borde" = clase de pieza de marfil (para la pintura)


# ----------------------------------------------------------------- primitivas
def octagono(a, b, c):
    """Las 8 esquinas (da, db) de un rectangulo de medio lado a x b con chaflan c."""
    return [(a - c, b), (-(a - c), b), (-a, b - c), (-a, -(b - c)), (-(a - c), -b), (a - c, -b), (a, -(b - c)), (a, b - c)]


def loft(bm, C, mat, anillos, clase=0.0):
    """anillos: listas de (punto, fu, fv, tono) con el mismo numero de esquinas. Cierra los dos extremos."""
    filas = []
    for anillo in anillos:
        fila = []
        for p, fu, fv, tono in anillo:
            vt = bm.verts.new(p)
            vt[C["fu"]], vt[C["fv"]], vt[C["borde"]], vt[C["tono"]] = fu, fv, clase, tono
            fila.append(vt)
        filas.append(fila)
    n = len(filas[0])
    for j in range(len(filas) - 1):
        for i in range(n):
            i2 = (i + 1) % n
            bm.faces.new((filas[j][i], filas[j][i2], filas[j + 1][i2], filas[j + 1][i])).material_index = mat
    bm.faces.new(filas[0][::-1]).material_index = mat
    bm.faces.new(filas[-1]).material_index = mat


def placa(bm, C, mat, M, niveles, clase=0.0):
    """Octagonos apilados a lo largo del eje z LOCAL, llevados al mundo con la matriz M. fu, fv = posicion
    dentro de la pieza (-1..1 en su base); tono = 0 en el primer nivel y 1 en el ultimo, asi la cara de
    fuera (la tapa del ultimo nivel) es la unica con tono = 1 en toda ella."""
    a0, b0 = niveles[0][0], niveles[0][1]
    n = len(niveles) - 1
    loft(bm, C, mat, [[(M @ Vector((dx, dy, h)), dx / a0, dy / b0, j / n) for dx, dy in octagono(a, b, c)]
                      for j, (a, b, c, h) in enumerate(niveles)], clase)


def torno(bm, C, mat, perfil, lados):
    """perfil: (radio, z) girado alrededor del eje vertical. fu = vuelta (0..1), fv = avance por el perfil."""
    n = len(perfil) - 1
    loft(bm, C, mat, [[(Vector((r * cos(2 * pi * i / lados), r * sin(2 * pi * i / lados), z)), i / lados, j / n, 0.0)
                       for i in range(lados)] for j, (r, z) in enumerate(perfil)])


def en_techo(x, y, grados, espejo=False):
    """Matriz de una pieza apoyada en horizontal: su +Y local mira a `grados` (0 = +Y del mundo, antihorario).
    espejo = boca abajo (para las esquineras de abajo)."""
    M = Matrix.Translation((x, y, 0.0)) @ Matrix.Rotation(radians(grados), 4, "Z")
    return M @ Matrix.Scale(-1.0, 4, (0.0, 0.0, 1.0)) if espejo else M


def en_cara(k, sube=0.0):
    """Matriz de una pieza pegada a la cara k (0 = +Y, 1 = +X, 2 = -Y, 3 = -X): su z local sale de la cara,
    su x local corre en horizontal y su y local es la vertical."""
    a = -pi / 2 * k
    fuera = Vector((sin(-a), cos(a), 0.0))
    lado = Vector((cos(a), -sin(-a), 0.0))
    M = Matrix.Identity(4)
    M.col[0][:3], M.col[1][:3], M.col[2][:3] = lado, (0.0, 0.0, 1.0), fuera
    M.col[3][:3] = (0.0, 0.0, COMPUERTA_Z + sube)
    return M


_mats = []


def materiales():
    """Los materiales se crean UNA vez: el booleano del hangar necesita las mismas ranuras en el cubo y en
    el cortador para que cada cara conserve su indice."""
    if not _mats:
        for nombre, color, metal, rugoso in (("Casco", (0.035, 0.040, 0.055), 0.3, 0.60),
                                             ("Marfil", (0.62, 0.60, 0.52), 0.0, 0.65),
                                             ("Rojo", (0.55, 0.03, 0.02), 0.0, 0.60),
                                             ("Metal", (0.16, 0.16, 0.17), 0.6, 0.45),
                                             ("Reactor", (1.00, 0.50, 0.02), 0.0, 0.30),
                                             ("Hangar", (0.30, 0.12, 0.01), 0.0, 0.40),
                                             ("Luz", (1.00, 0.50, 0.02), 0.0, 0.30)):
            m = bpy.data.materials.new(nombre)
            m.use_nodes = True
            b = m.node_tree.nodes["Principled BSDF"]
            b.inputs["Base Color"].default_value = (*color, 1.0)
            b.inputs["Metallic"].default_value = metal
            b.inputs["Roughness"].default_value = rugoso
            _mats.append(m)
    return _mats


def _vaciada(armar):
    """Arma UNA pieza cerrada (armar(bm, C)), le resta el hueco del hangar con un booleano y devuelve la
    malla. Una pieza por llamada: con el cubo y el marco solapados en la misma malla el booleano devolvia
    el cortador entero y se comia el cubo."""
    bm = bmesh.new()
    C = {n: bm.verts.layers.float.new(n) for n in ("fu", "fv", "borde", "tono")}
    armar(bm, C)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new("pieza")
    bm.to_mesh(me)
    bm.free()
    corte = bmesh.new()
    for n in ("fu", "fv", "borde", "tono"):
        corte.verts.layers.float.new(n)
    bmesh.ops.create_cube(corte, size=1.0)
    a, b, fondo = HUECO
    for vt in corte.verts:
        vt.co = Vector((vt.co.x * 2 * a, fondo + (vt.co.y + 0.5) * (0.70 - fondo), COMPUERTA_Z + vt.co.z * 2 * b))
    for f in corte.faces:
        f.material_index = M_HANGAR
    bmesh.ops.recalc_face_normals(corte, faces=corte.faces[:])
    me_corte = bpy.data.meshes.new("corte")
    corte.to_mesh(me_corte)
    corte.free()
    col = bpy.context.scene.collection
    obs = []
    for malla in (me, me_corte):
        for m in materiales():
            malla.materials.append(m)
        ob = bpy.data.objects.new(malla.name, malla)
        col.objects.link(ob)
        obs.append(ob)
    mod = obs[0].modifiers.new("hangar", "BOOLEAN")
    mod.operation, mod.object, mod.solver = "DIFFERENCE", obs[1], "EXACT"
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    vaciado = bpy.data.meshes.new_from_object(obs[0].evaluated_get(dg))
    for ob in obs:
        bpy.data.objects.remove(ob)
    return vaciado


def cubo_con_hangar():
    """El cubo (una sola piel en escalera) y el marco de la compuerta de proa, vaciados: el hueco del
    hangar atraviesa el marco y entra en el cubo. Las paredes del hueco salen con el material Hangar (son
    las caras del cortador). Devuelve el bmesh para seguir anadiendo piezas."""
    niveles, paso = [], (ALTO[1] - ALTO[0]) / FRANJAS
    for k in range(FRANJAS):
        m = MEDIO - (HUNDE if k % 2 else 0.0)
        niveles += [(m, m, ARISTA, ALTO[0] + paso * k), (m, m, ARISTA, ALTO[0] + paso * (k + 1))]
    bm = bmesh.new()
    bm.from_mesh(_vaciada(lambda b, C: placa(b, C, M_CASCO, Matrix.Identity(4), niveles)))
    bm.from_mesh(_vaciada(lambda b, C: placa(b, C, M_ROJO, en_cara(0), MARCO)))
    cuenta = [sum(1 for f in bm.faces if f.material_index == k) for k in (M_CASCO, M_ROJO, M_HANGAR)]
    alto = max(v.co.z for v in bm.verts) - min(v.co.z for v in bm.verts)
    largo = max(v.co.y for v in bm.verts)
    print("hangar: caras de casco, marco y hueco", cuenta, "alto", round(alto, 3), "y max", round(largo, 3))
    if cuenta[0] < 100 or cuenta[2] < 4 or alto < 0.99 or largo > 0.52:
        raise RuntimeError("el booleano del hangar ha salido mal: %s" % cuenta)
    C = {n: bm.verts.layers.float.get(n) or bm.verts.layers.float.new(n) for n in ("fu", "fv", "borde", "tono")}
    return bm, C


def construir():
    # atributos para la pintura (se borran antes de exportar). fu, fv = posicion dentro de cada pieza;
    # "borde" = clase de pieza de marfil; "tono" = 1 en la cara de fuera de cada placa.
    bm, C = cubo_con_hangar()
    centro = MEDIO - ARISTA / 2
    for k in range(4):
        g = 45.0 + 90.0 * k
        sx, sy = -sin(radians(g)), cos(radians(g))          # hacia donde mira el +Y local de la pieza
        ex, ey = (1 if sx > 0 else -1), (1 if sy > 0 else -1)
        placa(bm, C, M_METAL, en_techo(ex * centro, ey * centro, g), COLUMNA)
        for t in (-1, 1):       # las dos tiras de luz, a los lados de la columna (el x local de la pieza)
            placa(bm, C, M_LUZ, en_techo(ex * centro + t * TIRA_APARTA * cos(radians(g)),
                                         ey * centro + t * TIRA_APARTA * sin(radians(g)), g), TIRA)
        for espejo in (False, True):
            placa(bm, C, M_MARFIL, en_techo(ex * ESQUINERA_POS, ey * ESQUINERA_POS, g, espejo), ESQUINERA, ESQUINA)
        placa(bm, C, M_MARFIL, en_techo(sx * VIGA_RADIO, sy * VIGA_RADIO, g), VIGA, ASPA)
        placa(bm, C, M_CASCO, en_techo(-sin(radians(90.0 * k)) * PANEL_RADIO, cos(radians(90.0 * k)) * PANEL_RADIO, 90.0 * k), PANEL)
        # las compuertas: la de proa (k = 0) abierta
        if k == 0:              # su marco ya va en el cubo, vaciado
            placa(bm, C, M_MARFIL, en_cara(k, DINTEL_SUBE), DINTEL, LISO)
        else:
            placa(bm, C, M_ROJO, en_cara(k), MARCO)
            placa(bm, C, M_MARFIL, en_cara(k), HOJA, PUERTA)
    # el reactor del techo
    torno(bm, C, M_METAL, BASE, REACTOR_LADOS)
    torno(bm, C, M_REACTOR, [(CUPULA_RADIO * cos(f), CUPULA_Z + CUPULA_RADIO * CUPULA_ALTO * sin(f))
                             for f in (radians(88.0) * k / CUPULA_ANILLOS for k in range(CUPULA_ANILLOS + 1))],
          REACTOR_LADOS)
    for gx, gy in ANTENA_GRUPOS:
        for dx, dy, alto in ANTENAS:
            placa(bm, C, M_METAL, en_techo(gx + dx, gy + dy, 0.0),
                  [(ANTENA_GRUESO[0], ANTENA_GRUESO[0], ANTENA_GRUESO[0] * 0.4, ALTO[1] - 0.005),
                   (ANTENA_GRUESO[1], ANTENA_GRUESO[1], ANTENA_GRUESO[1] * 0.4, ALTO[1] + alto)])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.normal_update()
    me = bpy.data.meshes.new("Monolito")
    bm.to_mesh(me)
    bm.free()
    for m in materiales():
        me.materials.append(m)
    for p in me.polygons:
        p.use_smooth = True
    me.set_sharp_from_angle(angle=radians(25.0))
    ob = bpy.data.objects.new("Monolito", me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


# ----------------------------------------------------------------- texturas
# Los colores se calibran en el BESTIARIO: la luz ambiente del juego es calida y le suma rojo a todo.
TEX_LADO = 1024
TEX_MUESTRAS = 8
TEX_MARGEN = 3
TEX_ISLA = 0.004
RELIEVE = 0.006

CASCO_SOMBRA = (0.006, 0.008, 0.014)    # el blindaje: placas de casi negro a pizarra
CASCO = (0.040, 0.050, 0.075)
CASCO_CANTO = (0.075, 0.090, 0.125)     # el canto de las franjas (las caras que miran arriba o abajo)
PLACAS = (7.0, 7.0, 16.0)               # escala de las placas en x, y, z: mas en z = placas apaisadas
VENTANAS = (11.0, 11.0, 38.0)           # escala de la rejilla de ventanas
VENTANA_CUANTAS = 0.84                  # umbral: mas alto = menos ventanas encendidas
VENTANA_TAMANO = 0.30                   # medio tamano de la ventana dentro de su celda
VENTANA_LUZ = 0.9
MARFIL_SOMBRA = (0.230, 0.290, 0.300)
MARFIL = (0.460, 0.540, 0.530)
ROJO_SOMBRA = (0.250, 0.008, 0.006)
ROJO = (0.560, 0.022, 0.012)
ACERO_SOMBRA = (0.030, 0.032, 0.038)
ACERO = (0.130, 0.135, 0.150)
OXIDO = (0.200, 0.075, 0.020)
AMBAR = (1.000, 0.200, 0.000)           # lo que emite (con mas verde, en el juego sale amarillo)
AMBAR_CLARO = (1.000, 0.360, 0.020)
ROCE = 0.76
RAYA = (0.14, 0.40, 0.62)               # la doble raya de las esquineras: de donde a donde (|fu|) y hasta donde (|fv|)
RANURA = (0.38, -0.55, 0.20)            # la ranura oscura de las vigas del aspa: medio ancho (|fu|) y de donde a donde (fv)
HOJA_JUNTA = (0.025, 0.10)              # juntas de la hoja de la compuerta: medio grosor de la vertical (fu) y de la horizontal (fv)
JUNTA_TONO = 0.22
CELDAS = 30.0                           # la malla de celdas de la cupula
CELDA_LINEA = 0.06
CUPULA_LUZ = (0.70, 1.00)
PISTAS = 12.0                           # pistas de luz del suelo del hangar, por unidad a lo ancho
PISTA_ANCHO = (0.36, 0.64)
HANGAR_FONDO = (0.10, 0.55)             # cuanto emiten las paredes del hueco: en la boca y en el fondo
HANGAR_LUZ = 1.0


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

    def celdas(vector, escala):
        """Voronoi de celdas CUADRADAS (distancia de Chebychev): devuelve (un valor al azar por celda,
        distancia al centro de la celda)."""
        m = N.new("ShaderNodeVectorMath")
        m.operation = "MULTIPLY"
        L.new(vector, m.inputs[0])
        m.inputs[1].default_value = escala
        n = N.new("ShaderNodeTexVoronoi")
        n.feature = "F1"
        n.distance = "CHEBYCHEV"
        L.new(m.outputs[0], n.inputs["Vector"])
        n.inputs["Scale"].default_value = 1.0
        sep = N.new("ShaderNodeSeparateColor")
        L.new(n.outputs["Color"], sep.inputs[0])
        return sep.outputs[0], n.outputs["Distance"]

    u, v, clase, fuera = atributo("fu"), atributo("fv"), atributo("borde"), mate("GREATER_THAN", atributo("tono"), 0.98)
    au, av = mate("ABSOLUTE", u), mate("ABSOLUTE", v)
    geo = N.new("ShaderNodeNewGeometry")
    pos, normal = geo.outputs["Position"], geo.outputs["True Normal"]
    nxyz = N.new("ShaderNodeSeparateXYZ")
    L.new(normal, nxyz.inputs[0])
    nx, ny, nz = nxyz.outputs
    anx, any_, anz = mate("ABSOLUTE", nx), mate("ABSOLUTE", ny), mate("ABSOLUTE", nz)
    negro = (0.0, 0.0, 0.0)
    emite, metal, rug, altura = negro, 0.1, 0.62, 0.0
    mugre = rampa(ruido(pos, 7.0, 4.0), 0.30, 0.80)
    grano = ruido(pos, 70.0, 2.0)
    roce = mate("GREATER_THAN", ruido(pos, 30.0, 3.0), ROCE)

    def es(k):
        return entre(clase, k - 0.5, k + 0.5)

    if mat.name == "Casco":
        tono, _ = celdas(pos, PLACAS)
        base = mezcla(mate("MULTIPLY", tono, mate("MULTIPLY_ADD", mugre, 0.5, 0.5)), CASCO_SOMBRA, CASCO)
        canto = mate("GREATER_THAN", anz, 0.5)              # techo, suelo y los escalones entre franjas
        base = mezcla(y_(canto, mate("LESS_THAN", anz, 2.0)), base, mezcla(tono, CASCO, CASCO_CANTO))
        pared = mate("LESS_THAN", anz, 0.3)
        arista = y_(pared, mate("GREATER_THAN", anx, 0.3), mate("GREATER_THAN", any_, 0.3))
        azar, lejos = celdas(pos, VENTANAS)
        ventana = y_(pared, no(arista), mate("GREATER_THAN", azar, VENTANA_CUANTAS), mate("LESS_THAN", lejos, VENTANA_TAMANO))
        base = mezcla(arista, base, CASCO_SOMBRA)           # el fondo de la arista, oscuro: la luz son las tiras
        base = mezcla(ventana, base, (0.050, 0.014, 0.000))  # donde emite, el color base va apagado
        emite = mezcla(mate("MULTIPLY", ventana, VENTANA_LUZ), negro, AMBAR)
        metal = 0.3
        altura = mate("SUBTRACT", mate("ADD", mate("MULTIPLY", tono, 0.8), mate("MULTIPLY", grano, 0.15)), ventana)
    elif mat.name == "Marfil":
        base = mezcla(mugre, MARFIL_SOMBRA, MARFIL)
        raya = y_(es(ESQUINA), fuera, entre(au, RAYA[0], RAYA[1]), mate("LESS_THAN", av, RAYA[2]))
        ranura = y_(es(ASPA), fuera, mate("LESS_THAN", au, RANURA[0]), entre(v, RANURA[1], RANURA[2]))
        junta = y_(es(PUERTA), fuera, o_(mate("LESS_THAN", au, HOJA_JUNTA[0]), mate("LESS_THAN", av, HOJA_JUNTA[1])))
        base = mezcla(y_(roce, no(raya)), base, OXIDO)
        base = mezcla(raya, base, ROJO)
        base = mezcla(junta, base, [c * JUNTA_TONO for c in MARFIL_SOMBRA])
        base = mezcla(ranura, base, CASCO_SOMBRA)
        rug = 0.68
        altura = mate("SUBTRACT", mate("MULTIPLY", grano, 0.15), mate("ADD", junta, ranura))
    elif mat.name == "Rojo":
        base = mezcla(mugre, ROJO_SOMBRA, ROJO)
        base = mezcla(roce, base, OXIDO)
        altura = mate("MULTIPLY", grano, 0.2)
    elif mat.name == "Metal":
        base = mezcla(mate("MULTIPLY", mugre, mate("MULTIPLY_ADD", grano, 0.5, 0.5)), ACERO_SOMBRA, ACERO)
        metal, rug = 0.6, 0.42
        altura = mate("MULTIPLY", grano, 0.2)
    elif mat.name == "Reactor":
        malla = N.new("ShaderNodeTexVoronoi")
        malla.feature = "DISTANCE_TO_EDGE"
        L.new(pos, malla.inputs["Vector"])
        malla.inputs["Scale"].default_value = CELDAS
        linea = mate("LESS_THAN", malla.outputs["Distance"], CELDA_LINEA)
        base = (0.060, 0.016, 0.000)
        emite = mezcla(linea, [c * CUPULA_LUZ[0] for c in AMBAR], [c * CUPULA_LUZ[1] for c in AMBAR_CLARO])
        rug = 0.25
        altura = mate("MULTIPLY", linea, 0.5)
    elif mat.name == "Hangar":      # las paredes del hueco: oscuras, con resplandor hacia el fondo y pistas en el suelo
        pxyz = N.new("ShaderNodeSeparateXYZ")
        L.new(pos, pxyz.inputs[0])
        hondo = mate("DIVIDE", mate("SUBTRACT", MEDIO, pxyz.outputs[1]), MEDIO - HUECO[2], 0.0, True)
        pista = y_(mate("GREATER_THAN", nz, 0.5),
                   entre(mate("FRACT", mate("MULTIPLY_ADD", pxyz.outputs[0], PISTAS, 8.5)), PISTA_ANCHO[0], PISTA_ANCHO[1]))
        fondo = mate("MULTIPLY_ADD", hondo, HANGAR_FONDO[1] - HANGAR_FONDO[0], HANGAR_FONDO[0])
        base = (0.030, 0.009, 0.000)
        emite = mezcla(mate("MAXIMUM", mate("MULTIPLY", pista, HANGAR_LUZ), fondo), negro, AMBAR)
        rug = 0.4
    else:   # Luz: las tiras de las aristas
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

    final = bpy.data.materials.new("Monolito")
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
        bpy.ops.export_scene.gltf(filepath=os.path.join(salida, "monolito-18-juego.glb"),
                                  use_selection=True, export_apply=True,
                                  export_image_format="JPEG", export_image_quality=92)
    print(reporte)
    with open(os.path.join(salida, "reporte.txt"), "w") as f:
        f.write(reporte)
    renderizar(os.path.join(salida, "renders-forma" if SIN_TEXTURA else "renders"))


main()
