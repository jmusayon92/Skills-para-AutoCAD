"""Arma E-300.json (puente grua, una sola hoja A3, modo libre) a partir de un plano de referencia."""
import json, sys

S = 0.75                      # escala de insercion de simbolos
H = 7.5 * S                   # medio alto de contacto (pin a +-H)
HB = 22.5 * S                 # pin inferior de VCB11THI / VCB21THI
TB = 1.25 * S                 # borne VT0002
comps, cables, textos = [], [], []


def C(id_, bloque, tag, x, y, **kw):
    comps.append({"id": id_, "bloque": bloque, "tag": tag, "pos": [round(x, 3), round(y, 3)], **kw})


def W(*pts):
    cables.append([list(p) if isinstance(p, tuple) else p for p in pts])


def borne(id_, strip, num, x, y, etiqueta="izq", **kw):
    """Borne redondo con rotulo tipo 'X4' (regleta + numero) a la izquierda, o como se indique."""
    if etiqueta == "izq":
        xn = x - 1.5                                   # numero alineado a la derecha, junto al borne
        kw.setdefault("pin_pos", {"01": [xn, y, "der"]})
        kw.setdefault("tag_pos", [xn - len(str(num)) * 1.6 * 0.95 - 0.1, y, "der"])
    C(id_, "VT0002", f"{strip}:{num}", x, y, **kw)


# ============================================================== FUERZA
# Alimentacion AL: L1 L2 L3 PE
xa = [30, 37.5, 45, 52.5]
for n, x in zip(["L1", "L2", "L3", "PE"], xa):
    kw = {"pin_pos": {"01": [x, 283.3, "centro"]}}
    kw["tag_pos"] = [x - 2.8, 281, "der"] if n == "L1" else [0, 0, "izq"]
    if n != "L1":
        kw["ocultar"] = ["TAGSTRIP"]
    if n == "PE":
        kw["sin_conectar"] = ["01"]
    borne(f"AL{n}", "AL", n, x, 281, etiqueta="no", **kw)
textos.append({"t": "3F - 220V", "pos": [57, 281], "h": 2.2, "al": "izq"})

# Q0 general (3 polos)
yq0 = 262
for i, x in enumerate(xa[:3]):
    pines = {"01": str(2 * i + 1), "02": str(2 * i + 2)}
    if i == 0:
        C("Q0a", "VCB11THI", "-Q0", x, yq0, pines=pines, desc=["GERAL"],
          tag_pos=[49, 265, "izq"], desc_pos=[49, 261, "izq"])
    else:
        C(f"Q0{'abc'[i]}", "VCB21THI", "-Q0", x, yq0, pines=pines, ocultar=["TAG2"])
    W(f"AL{['L1', 'L2', 'L3'][i]}:1", f"Q0{'abc'[i]}:1")

# Barras L1 L2 L3 (horizontales)
yL = {"L1": 230, "L2": 234, "L3": 238}
fin = {"L1": 245, "L2": 252.5, "L3": 229.25}
for i, f in enumerate(["L1", "L2", "L3"]):
    W(f"Q0{'abc'[i]}:2", (xa[i], yL[f]), (fin[f], yL[f]))

# Grupos de motor: Q + inversion K/K + borneras + motores
Y_Q, Y_K, Y_XM, Y_M = 205, 160, 118, 97
grupos = [
    dict(x0=30, q="-Q1", ka="K1", kb="K2", xm=["XM1"], m=["M1"], desc=["MOTOR DO GUINCHO (TALHA)", "SOBE / DESCE"]),
    dict(x0=85, q="-Q2", ka="K3", kb="K4", xm=["XM2"], m=["M2"], desc=["MOTOR DO TROLLEY (CARRO)", "ESQUERDA / DIREITA"]),
    dict(x0=140, q="-Q3", ka="K5", kb="K6", xm=["XM3", "XM4"], m=["-M3", "-M4"],
         desc=["MOTORES DO TRILHO (VIGA)", "AVANÇAR / RECUAR"]),
]
for g in grupos:
    x0 = g["x0"]
    px = [x0, x0 + 7.5, x0 + 15]            # Q y K "a"
    pk = [x0 + 25, x0 + 32.5, x0 + 40]       # K "b" (10 mm de separacion para su rotulo)
    q = g["q"]
    for i, x in enumerate(px):
        pines = {"01": str(2 * i + 1), "02": str(2 * i + 2)}
        if i == 0:
            C(f"{q}a", "VCB11THI", q, x, Y_Q, pines=pines, desc=["DISJUNTOR", "MOTOR"],
              tag_pos=[x0 + 19, 208, "izq"], desc_pos=[x0 + 19, 204, "izq"])
        else:
            C(f"{q}{'abc'[i]}", "VCB21THI", q, x, Y_Q, pines=pines, ocultar=["TAG2"])
        f = ["L1", "L2", "L3"][i]
        W((x, yL[f]), f"{q}{'abc'[i]}:1")
    for k, xs in ((g["ka"], px), (g["kb"], pk)):
        for i, x in enumerate(xs):
            kw = {"pines": {"01": str(2 * i + 1), "02": str(2 * i + 2)}}
            if i == 0:
                kw["tag_pos"] = [x - 2.2, Y_K + 1.5, "der"]
            else:
                kw["ocultar"] = ["TAG2"]
            C(f"{k}p{i + 1}", "VCR21", k, x, Y_K, **kw)
    # entradas: Q -> K "a" directo; derivaciones a K "b" (polo n con polo n)
    for i in range(3):
        W(f"{q}{'abc'[i]}:2", f"{g['ka']}p{i + 1}:1")
    for i, yy in zip(range(3), (177, 180.5, 184)):
        W((px[i], yy), (pk[i], yy), f"{g['kb']}p{i + 1}:1")
    # salidas: K "a" -> borneras; K "b" cruzado (L1<->L3)
    xm, m = g["xm"], g["m"]
    pm = [px]
    if len(xm) == 2:
        pm.append([x0 + 45, x0 + 52.5, x0 + 60])
    for j, xs in enumerate(pm):
        for i, (x, n) in enumerate(zip(xs + [xs[2] + 7.5], ["U1", "V1", "W1", "PE"])):
            kw = {"pin_pos": {"01": [x + 0.9, Y_XM - 2.6, "izq"]}}
            if i == 0:
                kw["tag_pos"] = [x - 2.2, Y_XM + 1.6, "der"]
            else:
                kw["ocultar"] = ["TAGSTRIP"]
            borne(f"{xm[j]}{n}", xm[j], n, x, Y_XM, etiqueta="no", **kw)
        xc = xs[1]
        C(f"{m[j]}", "VMO13", m[j], xc, Y_M, tag_pos=[xs[0] + 1, Y_M - 4, "der"])
        W(f"{xm[j]}U1:1", (xs[0], Y_M + 3.9 * S), f"{m[j]}:01")
        W(f"{xm[j]}V1:1", f"{m[j]}:02")
        W(f"{xm[j]}W1:1", (xs[2], Y_M + 3.9 * S), f"{m[j]}:03")
        W(f"{xm[j]}PE:1", (xs[2] + 7.5, Y_M - 10), (xc, Y_M - 10), f"{m[j]}:04")
    for i in range(3):
        W(f"{g['ka']}p{i + 1}:2", f"{xm[0]}{['U1', 'V1', 'W1'][i]}:1")
    for i, (yy, dest) in enumerate(zip((151, 147.5, 144), (2, 1, 0))):
        W(f"{g['kb']}p{i + 1}:2", (pk[i], yy), (px[dest], yy))
    if len(xm) == 2:     # M4 en paralelo con M3, antes de la bornera XM3
        for i, yy in zip((2, 1, 0), (135, 131.5, 128)):
            W((px[i], yy), (pm[1][i], yy), f"{xm[1]}{['U1', 'V1', 'W1'][i]}:1")
    xd = (pm[0][1] + pm[-1][1]) / 2
    C(f"txt{q}", "VT0002", "", 0, 0) if False else None
    textos.append({"t": g["desc"][0], "pos": [xd, Y_M - 14], "h": 2.0, "al": "centro"})
    textos.append({"t": g["desc"][1], "pos": [xd, Y_M - 17.5], "h": 2.0, "al": "centro"})

# Rele de falta de fase con pulsador T
C("T", "VPB11", "T", 218, 214, tag_pos=[215, 215.5, "der"], ocultar=["TERM01", "TERM02"])
W((218, yL["L1"]), "T:1")
C("RFF", "VDV1TF", "RFF", 218, 190, familia="CR", desc=["RELÉ FALTA DE FASE"],
  pines={"02": "L1", "04": "L3", "03": "L2", "01": ""}, sin_conectar=["01"],
  tag_pos=[223.6, 190, "centro"], desc_pos=[223.6, 175, "centro"],
  pin_pos={"02": [218.8, 197.6, "izq"], "04": [228.4, 197.6, "der"], "03": [228.4, 182.4, "der"]})
W("T:2", "RFF:02")
W((229.25, yL["L3"]), "RFF:04")
W((234, yL["L2"]), (234, 178), (229.25, 178), "RFF:03")

# Q4 (2 polos) + transformador 220/24 V
C("Q4a", "VCB11THI", "-Q4", 245, 205, pines={"01": "1", "02": "2"}, tag_pos=[243.5, 214, "der"])
C("Q4b", "VCB21THI", "-Q4", 252.5, 205, pines={"01": "3", "02": "4"}, ocultar=["TAG2"])
W((245, yL["L1"]), "Q4a:1")
W((252.5, yL["L2"]), "Q4b:1")
C("T1", "VXF1", "-T1", 245, 176, desc=["220/24V"], pines={"01": "1", "02": "2", "03": "3", "04": "4"},
  sin_conectar=["05", "06"], tag_pos=[242.5, 172, "der"], desc_pos=[242.5, 168.5, "der"],
  pin_pos={"01": [243.8, 177.5, "der"], "02": [253.5, 177.5, "izq"], "03": [243.8, 163.2, "der"], "04": [253.5, 166.5, "izq"]})
W("Q4a:2", "T1:01")
W("Q4b:2", "T1:02")

# ============================================================== MANDO 24 V
Y_TOP24, Y_0VSUP, Y_RAIL0 = 278, 284, 90
XR = 398                                   # bajada del retorno 0 V a la derecha
W("T1:04", (252.5, 160), (256, 160), (256, Y_TOP24))          # 24 V (pin 4)
W("T1:03", (245, Y_RAIL0), (XR, Y_RAIL0))                      # 0 V (pin 3): riel de bobinas

# Sirena: contactos NA 13-14 de K1..K6 en paralelo
xs_s = [140, 152, 164, 176, 188, 200]
for i, x in enumerate(xs_s):
    C(f"S{i + 1}", "VCR21", f"K{i + 1}", x, 262, pines={"01": "13", "02": "14"}, tag_pos=[x - 2.2, 263.5, "der"])
W("S1:1", (140, 272), (200, 272), (200, Y_TOP24), (280.5, Y_TOP24), "RFFc:01")
for i, x in enumerate(xs_s[1:], 2):
    W(f"S{i}:1", (x, 272))
C("SIR", "VAN1S", "S", 100, 262, desc=["SIRENE", "PONTE EM OPERAÇÃO"], tag_pos=[91.5, 262, "der"],
  desc_pos=[103, 262.5, "izq"])
W("SIR:01", (100, Y_0VSUP), (XR, Y_0VSUP), (XR, Y_RAIL0))
W("SIR:02", (100, 252), (200, 252), "S6:2")
for i, x in enumerate(xs_s[:-1], 1):
    W(f"S{i}:2", (x, 252))

# RFF conmutado (C arriba, NA abajo, NF a la derecha) -> lampara FF
# VCR23R girado 180: C arriba, NA abajo, NF abajo a la derecha. Sin espejo: AutoCAD deja mal
# los pines de un bloque insertado con escala X negativa.
C("RFFc", "VCR23R", "RFF", 280.5, 264, rot=180, pines={"01": "C", "02": "NA", "03": "NF"},
  tag_pos=[277.5, 265.5, "der"], pin_pos={"01": [281.6, 268.2, "izq"], "02": [279.4, 259.6, "der"], "03": [285.3, 259.6, "izq"]})
xl = {"FF": 298, "CMD": 319, "DJM1": 340, "DJM2": 361, "DJM3": 382}
W((280.5, 272), (xl["DJM3"], 272))                              # riel de lamparas
lamp_desc = {"FF": ["FALTA", "FASE"], "CMD": ["COMANDO", "ENERGIZADO"], "DJM1": ["FALHA", "M. GUINCHO"],
             "DJM2": ["FALHA", "M. TROLLEY"], "DJM3": ["FALHA", "M. TRILHO"]}
lamp_col = {"FF": "rojo", "CMD": "blanco", "DJM1": "amarillo", "DJM2": "amarillo", "DJM3": "amarillo"}
Y_LAMP, Y_RET = 245, 232
for k, x in xl.items():
    kw = dict(desc=lamp_desc[k], color=lamp_col[k], tag_pos=[x - 3, Y_LAMP, "der"], desc_pos=[x, 228, "centro"],
              pines={"01": "X1", "02": "X2"})
    if k not in ("DJM2", "DJM3"):
        kw["ocultar"] = ["TERM01", "TERM02"]
    C(f"H{k}", "VLT1A", k, x, Y_LAMP, **kw)
    if k == "FF":
        W("RFFc:03", (284.25, 255), (x, 255), f"H{k}:01")
        W(f"H{k}:02", (x, Y_RET), (XR, Y_RET))
    else:
        W(f"H{k}:02", (x, Y_RET))
        if k == "CMD":
            W((x, 272), f"H{k}:01")
        else:
            q = "-Q" + k[-1]
            C(f"{q}nc", "VCB22", q, x, 262, pines={"01": "11", "02": "12"}, tag_pos=[x - 2.2, 263.5, "der"])
            W((x, 272), f"{q}nc:01")
            W(f"{q}nc:02", f"H{k}:01")

# Permiso comun: RFF NA -> XE1 -> BE -> XE2 -> barra
borne("XE1", "XE", "1", 280.5, 253)
C("BE", "VPB12ML", "BE", 280.5, 244, pines={"01": "11", "02": "12"}, tag_pos=[273.5, 245, "der"])
borne("XE2", "XE", "2", 280.5, 233.5)
W("RFFc:02", "XE1:1")
W("XE1:1", "BE:01")
W("BE:02", "XE2:1")
Y_BUS = 219
pares = [(270, 291, "-Q1", "X", 1), (312, 333, "-Q2", "X", 2), (354, 375, "-Q3", "X", 3)]
W("XE2:1", (280.5, Y_BUS), (364.5, Y_BUS))
ramas = [
    # (columna, pulsador, txt, NC cruzado, borne, K NC, borne, FC, borne, bobina)
    (270, "B1", "SUBIR", "B2", 4, "K2", 5, "FC1", 6, "K1"),
    (291, "B2", "DESCER", "B1", 7, "K1", None, None, None, "K2"),
    (312, "B3", "DIREITA", "B4", 8, "K4", 9, "FC2", 10, "K3"),
    (333, "B4", "ESQUERDA", "B3", 11, "K3", 12, "FC3", 13, "K4"),
    (354, "B5", "AVANÇAR", "B6", 14, "K6", 15, "FC4", 16, "K5"),
    (375, "B6", "RECUAR", "B5", 17, "K5", 18, "FC5", 19, "K6"),
]
for xa_, xb_, q, _, n in pares:
    xc = (xa_ + xb_) / 2
    C(f"{q}na", "VCB21", q, xc, 211, pines={"01": "13", "02": "14"}, tag_pos=[xc - 2.2, 212.5, "der"])
    W((xc, Y_BUS), f"{q}na:01")
    borne(f"X{n}", "X", str(n), xc, 201)
    W(f"{q}na:02", "X" + str(n) + ":1")
    W(f"X{n}:1", (xc, 197), (xa_, 197))
    W((xc, 197), (xb_, 197))
Y = dict(B=189, BC=173.5, X1=162.5, K=151.5, X2=140.5, FC=129.5, X3=118.5, BOB=107.5)
for (x, b, txt, bc, x1, knc, x2, fc, x3, bob) in ramas:
    C(f"{b}na", "VPB11", b, x, Y["B"], pines={"01": "3", "02": "4"}, desc=[txt],
      tag_pos=[x - 5.6, Y["B"] + 1.2, "der"], desc_pos=[x - 1.6, Y["B"] - 4.6, "der"])
    W((x, 197), f"{b}na:01")
    C(f"{bc}nc_{b}", "VPB22", bc, x, Y["BC"], pines={"01": "1", "02": "2"}, tag_pos=[x - 2.2, Y["BC"] + 1.5, "der"])
    W(f"{b}na:02", f"{bc}nc_{b}:01")
    borne(f"X{x1}", "X", str(x1), x, Y["X1"])
    W(f"{bc}nc_{b}:02", f"X{x1}:1")
    C(f"{knc}nc_{b}", "VCR22", knc, x, Y["K"], pines={"01": "11", "02": "12"}, tag_pos=[x - 2.2, Y["K"] + 1.5, "der"])
    W(f"X{x1}:1", f"{knc}nc_{b}:01")
    C(f"{bob}", "VCR1", bob, x, Y["BOB"], pines={"01": "A1", "02": "A2"}, tag_pos=[x - 4.6, Y["BOB"] + 1.2, "der"])
    if fc:
        borne(f"X{x2}", "X", str(x2), x, Y["X2"])
        W(f"{knc}nc_{b}:02", f"X{x2}:1")
        C(fc, "VLS12", fc, x, Y["FC"], pines={"01": "11", "02": "12"}, tag_pos=[x - 4.4, Y["FC"] + 1.5, "der"])
        W(f"X{x2}:1", f"{fc}:01")
        borne(f"X{x3}", "X", str(x3), x, Y["X3"])
        W(f"{fc}:02", f"X{x3}:1")
        W(f"X{x3}:1", f"{bob}:01")
    else:
        W(f"{knc}nc_{b}:02", f"{bob}:01")
    W(f"{bob}:02", (x, Y_RAIL0))

doc = {
    "modo": "libre", "clave": "E-300", "titulo": "PONTE ROLANTE - FORCA, COMANDO E SINALIZACAO",
    # "referencia": "plano_original.png",  # imagen del plano a replicar (opcional)
    "hoja": {"libreria": "IEC-60617", "escala": S, "marco": [15, 60, 410, 290],
             "texto": {"tag": 2.5, "desc": 2.0, "pin": 1.6, "dx": 3.0}},
    "componentes": comps, "cables": cables, "textos": textos,
}
json.dump(doc, open(sys.argv[1], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(len(comps), "componentes,", len(cables), "cables")
