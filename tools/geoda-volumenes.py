"""Geoda-16: NPC mineral. Una cascara de roca abierta por arriba que deja ver una cavidad azul con un
nucleo de luz; alrededor de la boca, placas de roca blanca en remolino; por fuera, agujas de cristal, con
dos grandes a proa y a popa. Construido por codigo.

Uso:
    blender --background --factory-startup --python tools/geoda-volumenes.py -- <carpeta de salida>

    SIN_TEXTURA=1   solo la forma: materiales planos y renders (rapido, para afinar la silueta)

Deja en la carpeta: geoda-16-juego.glb (el asset del cliente), texturas/, renders/, reporte.txt.

Ejes: alto en Z. La boca de la geoda mira ARRIBA (+Z): la vista "frontal" de la lamina es la vista de la
camara del juego. Las dos agujas grandes van en +Y y -Y. Unidad = del eje a la punta de esas dos (radio 1).

Primitivas:
    cuerpo()    anillos horizontales (z, radio): la cascara por fuera, la cavidad por dentro, el nucleo
    cristal()   una aguja facetada: base estrecha, hombro ancho, punta
    placa()     una hoja de roca curva, en espiral hacia la boca
Todo va con sombreado PLANO. El racimo sale de un generador con semilla fija (SEMILLA).
"""
import bpy
import bmesh
import os
import random
import sys
from math import cos, pi, radians, sin
from mathutils import Matrix, Vector

SIN_TEXTURA = os.environ.get("SIN_TEXTURA") == "1"

# ----------------------------------------------------------------- diales de forma
SEMILLA = 16
# la cascara por fuera, de abajo a la boca, y la cavidad, de la boca al fondo: (z, radio). Comparten el borde.
CASCARA = [(-0.520, 0.060), (-0.460, 0.280), (-0.320, 0.460), (-0.140, 0.550), (0.020, 0.540), (0.100, 0.450)]
CAVIDAD = [(0.100, 0.450), (0.040, 0.400), (-0.120, 0.380), (-0.300, 0.300), (-0.420, 0.140)]
LADOS = 12
CASCARA_RUIDO = 0.07                # cuanto baila el radio de cada esquina de la cascara (roca irregular)
NUCLEO_POS = (0.0, 0.0, -0.100)
NUCLEO_RADIO = 0.100
NUCLEO_LADOS = 8
DIENTES = 22                        # cristales pequenos de la pared de la cavidad
DIENTE = (0.340, -0.150, 0.140, 0.230, 0.048)   # radio y altura de donde nacen, largo minimo y maximo, ancho
DIENTE_SUBE = 0.55                  # cuanto apuntan hacia arriba (0 = al eje)
# las agujas principales: (acimut, largo desde el eje, ancho)
PRINCIPALES = ((90.0, 1.000, 0.150), (270.0, 1.000, 0.150), (0.0, 0.920, 0.120), (180.0, 0.920, 0.120),
               (40.0, 0.900, 0.115), (140.0, 0.900, 0.115), (220.0, 0.900, 0.115), (320.0, 0.900, 0.115))
PRINCIPAL_LADOS = 6
RELLENO = 56
RELLENO_ELEVA = (-35.0, 24.0)
RELLENO_LARGO = (0.620, 0.860)      # desde el eje
RELLENO_ANCHO = (0.050, 0.085)
RELLENO_LADOS = 4
HOMBRO = (0.25, 0.45)               # a que fraccion del largo va el hombro (lo mas ancho), al azar
BISEL = (0.60, 0.50)
PLANO = (0.60, 0.90)
ARRANQUE = 0.420                    # a que distancia del eje nace cada aguja: sobre la piel de la cascara
RAIZ = 0.55
# las placas de roca: cinco hojas grandes en remolino y cinco trozos entre ellas
PLACAS = 5
PLACA = (10.0, 95.0, 0.520, 0.210, 0.110, 0.190)     # acimut de la primera, cuanto gira, radio al nacer y al acabar, altura al nacer y al acabar
PLACA_ANCHO = (0.105, 0.080)        # medio ancho de las pares y de las impares
PLACA_GRUESO = 0.100
PLACA_TRAMOS = 8
TROZO = (46.0, 38.0, 0.590, 0.470, 0.050, 0.100)
TROZO_ANCHO = 0.065
TROZO_TRAMOS = 4
PLACA_DIENTE = 0.26                 # cuanto bailan el ancho y el grueso de la hoja de un tramo a otro (roca rota)
PLACA_CRESTA = 0.35                 # cuanto se va la cresta de la hoja hacia un lado u otro (en fraccion del medio ancho)
ASTILLAS = (2, 0)                   # astillas por placa y por trozo
ASTILLA = (0.090, 0.160, 0.034)     # largo minimo y maximo, ancho
ASTILLA_RUMBO = (0.70, 0.55, 0.35)  # hacia donde salen: cuanto hacia fuera, cuanto a lo largo de la hoja, cuanto arriba

M_ROCA, M_CRISTAL, M_CAVIDAD, M_NUCLEO = range(4)


# ----------------------------------------------------------------- primitivas
def loft(bm, C, mat, anillos, tono=0.0, borde=0.0, tapa_base=True, tapa_punta=True):
    """anillos: listas de (punto, fu, fv) con el mismo numero de esquinas."""
    filas = []
    for anillo in anillos:
        fila = []
        for p, fu, fv in anillo:
            vt = bm.verts.new(p)
            vt[C["fu"]], vt[C["fv"]], vt[C["borde"]], vt[C["tono"]] = fu, fv, borde, tono
            fila.append(vt)
        filas.append(fila)
    n = len(filas[0])
    for j in range(len(filas) - 1):
        for i in range(n):
            i2 = (i + 1) % n
            bm.faces.new((filas[j][i], filas[j][i2], filas[j + 1][i2], filas[j + 1][i])).material_index = mat
    if tapa_base:
        bm.faces.new(filas[0][::-1]).material_index = mat
    if tapa_punta:
        bm.faces.new(filas[-1]).material_index = mat


def cuerpo(bm, C, mat, perfil, lados, az=None, ruido=0.0, centro=(0.0, 0.0, 0.0), **tapas):
    """Anillos horizontales (z, radio). Con ruido, cada esquina de los anillos intermedios baila en radio."""
    n = len(perfil) - 1
    c = Vector(centro)
    anillos = []
    for j, (z, r) in enumerate(perfil):
        anillo = []
        for i in range(lados):
            k = 1.0 + (az.uniform(-ruido, ruido) if az and 0 < j < n else 0.0)
            a = 2 * pi * i / lados
            anillo.append((c + Vector((r * k * cos(a), r * k * sin(a), z)), i / lados, j / n))
        anillos.append(anillo)
    loft(bm, C, mat, anillos, **tapas)


def cristal(bm, C, mat, origen, direccion, largo, ancho, lados, hombro, plano, giro, tono, bisel=False, borde=0.0):
    """Aguja facetada, sin tapa en la base. fv = avance (0 base, 1 punta)."""
    D = Vector(direccion).normalized()
    N = Matrix.Rotation(giro, 3, D) @ D.orthogonal().normalized()
    B = D.cross(N)
    O = Vector(origen)
    tramos = [(0.0, RAIZ), (hombro, 1.0)]
    if bisel:
        tramos.append((hombro + (1.0 - hombro) * BISEL[0], BISEL[1]))
    tramos.append((1.0, 0.03))
    anillos = [[(O + D * (largo * t) + (N * cos(2 * pi * i / lados) + B * sin(2 * pi * i / lados) * plano) * (ancho * k),
                 i / lados, t) for i in range(lados)] for t, k in tramos]
    loft(bm, C, mat, anillos, tono=tono, borde=borde, tapa_base=False)


def placa(bm, C, mat, az, acimut, gira, r0, r1, z0, z1, ancho, grueso, tramos, astillas=0):
    """Hoja de roca en espiral: nace en (acimut, r0, z0) y acaba en punta, `gira` grados mas alla, en (r1, z1).
    Seccion en rombo, mas ancha que gruesa; ancho, grueso y cresta bailan de un tramo a otro (roca rota).
    Del canto de fuera le salen `astillas` esquirlas de roca."""
    pts = []
    for j in range(tramos + 1):
        t = j / tramos
        a = radians(acimut + gira * t)
        r = r0 + (r1 - r0) * t
        pts.append(Vector((r * cos(a), r * sin(a), z0 + (z1 - z0) * t)))
    arriba = Vector((0.0, 0.0, 1.0))
    anillos, cantos = [], []
    for j, p in enumerate(pts):
        t = j / tramos
        T = (pts[min(j + 1, tramos)] - pts[max(j - 1, 0)]).normalized()
        lado = T.cross(arriba).normalized()
        w = max(ancho * sin(pi * (0.08 + 0.92 * t) ** 0.75) ** 0.7, 0.006) * (1.0 + az.uniform(-PLACA_DIENTE, PLACA_DIENTE))
        g = max(grueso * sin(pi * (0.10 + 0.90 * t) ** 0.75) ** 0.5, 0.005) * (1.0 + az.uniform(-PLACA_DIENTE, PLACA_DIENTE))
        if j == tramos:
            w, g = 0.006, 0.005
        cresta = lado * (w * az.uniform(-PLACA_CRESTA, PLACA_CRESTA))
        anillos.append([(p + lado * w, 0.0, t), (p + arriba * g + cresta, 0.25, t), (p - lado * w, 0.5, t),
                        (p - arriba * g * 0.6, 0.75, t)])
        fuera = lado if (p + lado).xy.length > (p - lado).xy.length else -lado
        cantos.append((p + fuera * w * 0.7, fuera, T))
    loft(bm, C, mat, anillos, borde=1.0)
    for k in range(astillas):
        j = min(tramos - 1, max(1, round(tramos * (0.2 + 0.6 * (k + az.uniform(0.0, 0.8)) / astillas))))
        nace, fuera, T = cantos[j]
        cristal(bm, C, mat, nace, fuera * ASTILLA_RUMBO[0] + T * ASTILLA_RUMBO[1] * az.choice((-1, 1)) + arriba * ASTILLA_RUMBO[2],
                az.uniform(ASTILLA[0], ASTILLA[1]), ASTILLA[2], 3, 0.35, 0.8, az.uniform(0.0, pi), 0.0, borde=1.0)


def orientar_cerradas(bm):
    """recalc_face_normals deja del reves algunas piezas finas (las placas): en el juego esas caras se
    descartan y se ve el fondo a traves. Una pieza cerrada mira hacia fuera si su volumen sale positivo."""
    vistas, vueltas = set(), 0
    for f0 in bm.faces:
        if f0 in vistas:
            continue
        isla, pila = [f0], [f0]
        vistas.add(f0)
        while pila:
            for e in pila.pop().edges:
                for g in e.link_faces:
                    if g not in vistas:
                        vistas.add(g)
                        isla.append(g)
                        pila.append(g)
        if any(len(e.link_faces) != 2 for f in isla for e in f.edges):
            continue                        # abierta (agujas, cascara, cavidad): se queda como esta
        volumen = sum(f.verts[0].co.dot(f.verts[i].co.cross(f.verts[i + 1].co))
                      for f in isla for i in range(1, len(f.verts) - 1))
        if volumen < 0:
            bmesh.ops.reverse_faces(bm, faces=isla)
            vueltas += 1
    print("piezas cerradas dadas la vuelta", vueltas)


def construir():
    az = random.Random(SEMILLA)
    bm = bmesh.new()
    # atributos para la pintura (se borran antes de exportar)
    C = {n: bm.verts.layers.float.new(n) for n in ("fu", "fv", "borde", "tono")}

    def rumbo(acimut, eleva):
        a, e = radians(acimut), radians(eleva)
        return Vector((cos(a) * cos(e), sin(a) * cos(e), sin(e)))

    def aguja(acimut, eleva, largo, ancho, lados, bisel=False):
        D = rumbo(acimut, eleva)
        cristal(bm, C, M_CRISTAL, D * ARRANQUE, D, largo - ARRANQUE, ancho, lados, az.uniform(*HOMBRO),
                az.uniform(*PLANO), az.uniform(0.0, pi), az.random(), bisel)

    cuerpo(bm, C, M_ROCA, CASCARA, LADOS, az, CASCARA_RUIDO, tapa_punta=False)
    cuerpo(bm, C, M_CAVIDAD, CAVIDAD, LADOS, tapa_base=False)
    r = NUCLEO_RADIO
    cuerpo(bm, C, M_NUCLEO, [(-r, r * 0.05), (-r * 0.6, r * 0.8), (r * 0.6, r * 0.8), (r, r * 0.05)], NUCLEO_LADOS,
           centro=NUCLEO_POS)
    for k in range(DIENTES):
        a = 2 * pi * (k + az.uniform(-0.3, 0.3)) / DIENTES
        nace = Vector((DIENTE[0] * cos(a), DIENTE[0] * sin(a), DIENTE[1] + az.uniform(-0.09, 0.12)))
        cristal(bm, C, M_CAVIDAD, nace, (-cos(a), -sin(a), DIENTE_SUBE + az.uniform(-0.2, 0.3)),
                az.uniform(DIENTE[2], DIENTE[3]), DIENTE[4], 3, 0.3, 1.0, az.uniform(0.0, pi), 1.0)

    for acimut, largo, ancho in PRINCIPALES:
        aguja(acimut, 0.0, largo, ancho, PRINCIPAL_LADOS, bisel=True)
    for _ in range(RELLENO):
        aguja(az.uniform(0.0, 360.0), az.uniform(*RELLENO_ELEVA), az.uniform(*RELLENO_LARGO),
              az.uniform(*RELLENO_ANCHO), RELLENO_LADOS)

    paso = 360.0 / PLACAS
    for k in range(PLACAS):
        placa(bm, C, M_ROCA, az, PLACA[0] + paso * k, PLACA[1], PLACA[2], PLACA[3], PLACA[4], PLACA[5],
              PLACA_ANCHO[k % 2], PLACA_GRUESO, PLACA_TRAMOS, ASTILLAS[0])
        placa(bm, C, M_ROCA, az, TROZO[0] + paso * k, TROZO[1], TROZO[2], TROZO[3], TROZO[4], TROZO[5],
              TROZO_ANCHO, PLACA_GRUESO * 0.8, TROZO_TRAMOS, ASTILLAS[1])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    orientar_cerradas(bm)
    bm.normal_update()
    me = bpy.data.meshes.new("Geoda")
    bm.to_mesh(me)
    bm.free()
    for nombre, color, metal, rugoso in (("Roca", (0.70, 0.75, 0.85), 0.0, 0.75),
                                         ("Cristal", (0.30, 0.55, 0.95), 0.3, 0.15),
                                         ("Cavidad", (0.02, 0.06, 0.50), 0.2, 0.20),
                                         ("Nucleo", (0.80, 0.90, 1.00), 0.0, 0.30)):
        m = bpy.data.materials.new(nombre)
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (*color, 1.0)
        b.inputs["Metallic"].default_value = metal
        b.inputs["Roughness"].default_value = rugoso
        me.materials.append(m)
    for p in me.polygons:
        p.use_smooth = False            # facetado: cada cara con su normal
    ob = bpy.data.objects.new("Geoda", me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


# ----------------------------------------------------------------- texturas
# Los colores se calibran en el BESTIARIO: el sol del juego es calido y le suma rojo a todo.
TEX_LADO = 1024
TEX_MUESTRAS = 8
TEX_MARGEN = 3
TEX_ISLA = 0.004
RELIEVE = 0.010

FACETA = (0.45, 0.35, 0.50)         # hacia donde "mira la luz" pintada: cada cara toma su tono segun su normal
FACETA_RANGO = (-0.25, 0.50)
ROCA_SOMBRA = (0.060, 0.090, 0.160)     # la roca: gris azulado oscuro (el juego la aclara)
ROCA = (0.140, 0.200, 0.310)
ROCA_CLARA = (0.240, 0.330, 0.480)
ROCA_GRANO = 22.0
ROCA_RUGOSO = 0.80
CASCARA_TONO = 0.70                 # la cascara de abajo va mas oscura que las placas (1 = igual)
HONDO = (0.012, 0.060, 0.320)       # el cristal: la base de cada aguja y las caras en sombra
AZUL = (0.060, 0.300, 0.850)
HIELO = (0.400, 0.680, 1.000)
PUNTA_CLARA = (0.60, 1.00)
TONO_PESO = 0.35
FISURA = (0.800, 0.900, 1.000)
FISURA_ANCHO = 0.005
FISURA_ESCALA = 3.5
CRISTAL_LUZ = (0.020, 0.300, 1.000)     # el resplandor del interior, en la base de cada aguja
CRISTAL_LUZ_HASTA = 0.50
CRISTAL_LUZ_FUERZA = 0.60
CRISTAL_METAL = 0.30
CRISTAL_RUGOSO = 0.14
CAVIDAD_HONDO = (0.004, 0.012, 0.150)
CAVIDAD_COLOR = (0.015, 0.070, 0.600)
CAVIDAD_LUZ = (0.020, 0.100, 1.000)     # lo que emite la cavidad entera
CAVIDAD_LUZ_FUERZA = 0.28
CAVIDAD_CERCA = (0.250, 0.550, 1.000)   # lo que emite junto al nucleo
CAVIDAD_ALCANCE = (0.090, 0.260)    # de que distancia a que distancia del nucleo se apaga ese resplandor
DIENTE_COLOR = (0.150, 0.400, 1.000)        # los cristales de la pared: mas claros que la pared, para que se lean
DIENTE_LUZ = (0.080, 0.300, 1.000)
NUCLEO_LUZ = (0.700, 0.850, 1.000)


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

    def no(f):
        return mate("SUBTRACT", 1.0, f)

    def separa(vector):
        n = N.new("ShaderNodeSeparateXYZ")
        L.new(vector, n.inputs[0])
        return n.outputs

    v = atributo("fv")
    geo = N.new("ShaderNodeNewGeometry")
    pos = geo.outputs["Position"]
    x, y, z = separa(pos)
    nx, ny, nz = separa(geo.outputs["True Normal"])
    negro = (0.0, 0.0, 0.0)
    # cada cara toma su tono segun hacia donde mira: es lo que separa una faceta de la de al lado
    faceta = rampa(mate("ADD", mate("ADD", mate("MULTIPLY", nx, FACETA[0]), mate("MULTIPLY", ny, FACETA[1])),
                        mate("MULTIPLY", nz, FACETA[2])), FACETA_RANGO[0], FACETA_RANGO[1])
    fisura = mate("LESS_THAN", mate("ABSOLUTE", mate("SUBTRACT", ruido(pos, FISURA_ESCALA, 1.0), 0.5)), FISURA_ANCHO)
    emite, metal = negro, 0.0

    if mat.name == "Roca":
        grano = ruido(pos, ROCA_GRANO, 4.0)
        claro = mate("ADD", mate("MULTIPLY", faceta, 0.75), mate("MULTIPLY", grano, 0.35), tope=True)
        base = mezcla(rampa(claro, 0.0, 0.5), ROCA_SOMBRA, ROCA)
        base = mezcla(rampa(claro, 0.45, 1.0), base, ROCA_CLARA)
        cascara = no(atributo("borde"))             # las placas llevan borde = 1
        base = mezcla(mate("MULTIPLY", cascara, 1.0 - CASCARA_TONO), base, ROCA_SOMBRA)
        rug = ROCA_RUGOSO
        altura = grano
    elif mat.name == "Cristal":
        tono = mate("MULTIPLY", mate("SUBTRACT", atributo("tono"), 0.5), TONO_PESO)
        claro = mate("ADD", mate("MAXIMUM", faceta, rampa(v, PUNTA_CLARA[0], PUNTA_CLARA[1])), tono, tope=True)
        base = mezcla(rampa(claro, 0.0, 0.5), HONDO, AZUL)
        base = mezcla(rampa(claro, 0.45, 1.0), base, HIELO)
        base = mezcla(fisura, base, FISURA)
        dentro = mate("MULTIPLY", no(rampa(v, 0.0, CRISTAL_LUZ_HASTA)), CRISTAL_LUZ_FUERZA)
        emite = mezcla(dentro, negro, CRISTAL_LUZ)
        base = mezcla(mate("MULTIPLY", dentro, 0.8), base, HONDO)     # oscuro donde emite
        metal, rug = CRISTAL_METAL, CRISTAL_RUGOSO
        altura = fisura
    elif mat.name == "Cavidad":
        dx, dy, dz = (mate("SUBTRACT", e, c) for e, c in zip((x, y, z), NUCLEO_POS))
        dist = mate("SQRT", mate("ADD", mate("ADD", mate("MULTIPLY", dx, dx), mate("MULTIPLY", dy, dy)),
                                 mate("MULTIPLY", dz, dz)))
        cerca = no(rampa(dist, CAVIDAD_ALCANCE[0], CAVIDAD_ALCANCE[1]))
        base = mezcla(faceta, CAVIDAD_HONDO, CAVIDAD_COLOR)
        luz = mezcla(faceta, [c * CAVIDAD_LUZ_FUERZA * 0.4 for c in CAVIDAD_LUZ], [c * CAVIDAD_LUZ_FUERZA for c in CAVIDAD_LUZ])
        emite = mezcla(cerca, luz, CAVIDAD_CERCA)
        base = mezcla(cerca, base, CAVIDAD_HONDO)
        diente = mate("MULTIPLY", mate("GREATER_THAN", atributo("tono"), 0.5), rampa(v, 0.15, 0.6))   # los dientes llevan tono = 1
        base = mezcla(diente, base, DIENTE_COLOR)
        emite = mezcla(diente, emite, DIENTE_LUZ)
        metal, rug = 0.20, 0.18
        altura = mate("MULTIPLY", fisura, 0.5)
    else:   # Nucleo
        base = (0.10, 0.14, 0.25)
        emite = NUCLEO_LUZ
        rug = 0.30
        altura = 0.0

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

    final = bpy.data.materials.new("Geoda")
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
        bpy.ops.export_scene.gltf(filepath=os.path.join(salida, "geoda-16-juego.glb"),
                                  use_selection=True, export_apply=True,
                                  export_image_format="JPEG", export_image_quality=92)
    print(reporte)
    with open(os.path.join(salida, "reporte.txt"), "w") as f:
        f.write(reporte)
    renderizar(os.path.join(salida, "renders-forma" if SIN_TEXTURA else "renders"))


main()
