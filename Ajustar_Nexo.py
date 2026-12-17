"""Ajuste local de Nexo EA 3.0 y 3.1. Colocar junto a Iniciar.pyw y cerrar el panel.
Ejecutar con python Ajustar_Nexo.py. No se conecta a EA. Conserva los originales.
Para revertir, con el panel cerrado, copiar desde el respaldo los archivos a su ruta
relativa dentro de Nexo. No restaurar una ficha que ya se haya exportado o movido.
"""
import importlib
import os
from pathlib import Path
import sys
from tempfile import mkdtemp, NamedTemporaryFile
from copy import deepcopy

RAIZ = Path(__file__).resolve().parent
MARCA = "# Nexo: compuertas paralelas sin rótulos obligatorios"
REGLA = """4. Cada flujo es ["origen","destino"] o ["origen","destino","rótulo"]. Para una compuerta + usa "tipo":"gateway", "subtipo":"Parallel". Si no tiene nombre escribe "nombre":"". Respeta las salidas sin rótulo del HTML. No inventes roles, preguntas ni condiciones. Una bifurcación paralela tiene una entrada y dos o más salidas. Una unión paralela tiene dos o más entradas y una salida. Conserva las dos compuertas con IDs diferentes. Para los demás gateways de este piloto se mantiene la exigencia de nombre y dos o más salidas rotuladas de forma distinta."""
SALTO = """ Si se confirma un salto de retorno, ubica el Throw tras la actividad de origen y el Catch antes de la actividad de reanudación. Asigna IDs distintos y el mismo nombre literal a ambos. Si el documento solo muestra un evento ambiguo o falta un extremo, indica «por validar» y pide confirmación. No deduzcas un salto a partir de un evento simple ni agregues una flecha entre ambos eventos."""


def actualizar_codigo(t):
    if MARCA in t:
        return t
    def cambiar(antes, despues):
        nonlocal t
        if t.count(antes) != 1:
            raise ValueError("El validador de esta copia es distinto. No se sobrescribió.")
        t = t.replace(antes, despues)
    cambiar('def _grafo(m, por_id, avisos):', MARCA + '''
def _paralelo(o):
    return o.get("tipo") == "gateway" and o.get("subtipo") == "Parallel"


def _grafo(m, por_id, avisos):''')
    cambiar('if por_id[a]["tipo"] == "gateway":',
            'if por_id[a]["tipo"] == "gateway" and not _paralelo(por_id[a]):')
    cambiar('''        elif tipo == "gateway":
            exigir(len(rotulos[k])''','''        elif tipo == "gateway" and _paralelo(obj):
            ne, ns = len(entrantes[k]), len(salientes[k])
            exigir(ne >= 1 and ns >= 1 and (ne >= 2 or ns >= 2),
                   f"Parallel {k} con {ne} entradas y {ns} salidas. Revisa la bifurcación o unión.")
        elif tipo == "gateway":
            exigir(len(rotulos[k])''')
    cambiar('''        exigir(o.get("lane") in lanes and t in (*EVENTOS, "actividad", "gateway")
               and texto(o.get("nombre")), f"Revisa lane, tipo y nombre de {k}.")''','''        # Normalizar solo el objeto del índice que usan la vista y el generador.
        if t == "gateway" and isinstance(o.get("tags", {}), dict):
            gt = o.get("tags", {}).get("gatewayType")
            sub = o.get("subtipo")
            if any(isinstance(v, str) and clave(v) == "parallel" for v in (gt, sub)):
                exigir(all(isinstance(v, str) and clave(v) == "parallel"
                           for v in (gt, sub) if v is not None),
                       f"Subtipo y gatewayType contradictorios en {k}.")
                o = dict(o, subtipo="Parallel", tags=dict(o.get("tags", {}), gatewayType="Parallel"))
                if o.get("nombre") is None or (isinstance(o["nombre"], str) and not o["nombre"].strip()):
                    o["nombre"] = ""
        exigir(o.get("lane") in lanes and t in (*EVENTOS, "actividad", "gateway")
               and (texto(o.get("nombre")) or (_paralelo(o) and o.get("nombre") == "")),
               f"Revisa lane, tipo y nombre de {k}.")''')
    compile(t, "nexo/validacion.py", "exec")
    return t


def actualizar_guia(t):
    lineas = t.splitlines(keepends=True)
    for i, linea in enumerate(lineas):
        if linea.startswith("4. En cada decisión utiliza la pregunta, el subtipo del diagrama,"):
            lineas[i] = REGLA + "\n"
        elif linea.startswith("5. Para un salto interno de tipo Link") and SALTO not in linea:
            lineas[i] = linea.rstrip() + SALTO + "\n"
    return "".join(lineas)


def guardar(ruta, original, contenido, respaldo):
    if ruta.resolve() != ruta or ruta.read_bytes() != original:
        raise ValueError(f"Se detectó un cambio de archivo. Revisa {ruta}.")
    copia = respaldo / ruta.relative_to(RAIZ)
    copia.parent.mkdir(parents=True, exist_ok=True)
    with copia.open("xb") as f:
        f.write(original)
    with NamedTemporaryFile(dir=ruta.parent, delete=False) as f:
        tmp = Path(f.name)
        f.write(contenido)
    try:
        os.replace(tmp, ruta)
    finally:
        tmp.unlink(missing_ok=True)


def candidatos(m):
    """Solo proponer eventos sin pareja, con una entrada y una salida inequívocas."""
    os_ = m.get("objetos", [])
    fs = m.get("flujos", [])
    if not isinstance(os_, list) or not isinstance(fs, list):
        return
    if not all(isinstance(x, dict) and isinstance(x.get("id"), str) for x in os_):
        return
    indice = {x["id"]:x for x in os_}
    if len(indice) != len(os_) or not all(isinstance(f,list) and len(f) in (2,3)
            and all(isinstance(i,str) and i in indice for i in f[:2]) for f in fs):
        return
    for o in os_:
        if o.get("tipo") != "intermedio" or not isinstance(o.get("nombre"), str) or not o["nombre"].strip():
            continue
        tags = o.get("tags", {})
        if not isinstance(tags, dict) or o.get("link") or o.get("link_guid"):
            continue
        if any(x not in (None,"","None","Link") for x in (o.get("subtipo"),tags.get("eventDefinition"))):
            continue
        if any(x not in (None,"","Catch") for x in (o.get("lanza_o_recibe"),tags.get("catchOrThrow"))):
            continue
        if any(x is not o and x.get("tipo")=="intermedio" and x.get("nombre")==o["nombre"] for x in os_):
            continue
        inc = [f for f in fs if f[1]==o["id"]]
        sal = [f for f in fs if f[0]==o["id"]]
        if len(inc)==len(sal)==1 and inc[0][0]!=o["id"] and sal[0][1]!=o["id"]:
            yield o, indice[inc[0][0]], indice[sal[0][1]]


def convertir(m, id_evento):
    nuevo = deepcopy(m)
    opcion = next((x for x in candidatos(nuevo) if x[0]["id"]==id_evento), None)
    if not opcion:
        raise ValueError("Se necesita un evento simple o Catch sin par con una entrada y una salida.")
    receptor, origen, destino = opcion
    if any(id_evento in r["anclar_en"] for r in nuevo.get("requisitos", [])):
        raise ValueError("El evento tiene anclas. Confirma manualmente si corresponden al Throw o al Catch.")
    objetos = nuevo["objetos"]
    ids = {o["id"] for o in objetos}
    ident = id_evento + "_throw"
    while ident in ids:
        ident += "_2"
    if any(type(o.get("col")) is not int or type(o.get("fila",0)) is not int
           or not isinstance(o.get("lane"),str) for o in objetos):
        raise ValueError("Revisa las posiciones del L4 antes de crear el salto.")
    usadas = {(o["lane"],o["col"],o.get("fila",0)) for o in objetos if o is not receptor}
    def posicion(vecino, paso):
        # Propuesta local en la misma lane del extremo, sin desplazar otras figuras.
        lane, col, fila = vecino["lane"], vecino["col"], vecino.get("fila",0)
        for c in (col+paso, col):
            if 0 <= c <= 100:
                for f in sorted(range(101), key=lambda f: (abs(f-fila), f<fila)):
                    if (lane,c,f) not in usadas:
                        usadas.add((lane,c,f))
                        return dict(lane=lane,col=c,fila=f)
        raise ValueError("No hay una celda cercana libre para el par.")
    emisor = dict(id=ident, tipo="intermedio", nombre=receptor["nombre"],
                  subtipo="Link", lanza_o_recibe="Throw", **posicion(origen,1))
    receptor.update(subtipo="Link",lanza_o_recibe="Catch", **posicion(destino,-1))
    for k,v in (("eventDefinition","Link"),("catchOrThrow","Catch")):
        if k in receptor.get("tags",{}):
            receptor["tags"][k] = v
    objetos.insert(objetos.index(receptor), emisor)
    for f in nuevo["flujos"]:
        if f[1]==id_evento:
            f[1] = ident
    return nuevo, emisor, receptor


def ejecutar():
    if not (RAIZ/"Iniciar.pyw").is_file() or not (RAIZ/"nexo/validacion.py").is_file():
        raise ValueError("Coloca Ajustar_Nexo.py junto a Iniciar.pyw en la carpeta de Nexo.")
    from main import instancia
    from nexo.entrada import decodificar
    from nexo.cola import serializar
    from nexo.config import DATOS
    import nexo.validacion as reglas
    with instancia(DATOS):
        raiz = DATOS/"respaldos"
        respaldo = None
        def aplicar(ruta, anterior, nuevo):
            nonlocal respaldo
            if respaldo is None:
                raiz.mkdir(parents=True, exist_ok=True)
                respaldo = Path(mkdtemp(prefix="paralelos_",dir=raiz))
                print("Respaldo local en", respaldo)
            guardar(ruta, anterior, nuevo, respaldo)

        for rel, funcion in (("nexo/validacion.py",actualizar_codigo),("guias/PROMPT_IA.md",actualizar_guia)):
            ruta = RAIZ/rel
            if not ruta.is_file() and rel.endswith(".md"):
                print("Guía ausente. Se mantiene la actualización del validador.")
                continue
            raw = ruta.read_bytes()
            txt = raw.decode("utf-8-sig").replace("\r\n","\n")
            nuevo = funcion(txt)
            if nuevo != txt:
                if b"\r\n" in raw:
                    nuevo = nuevo.replace("\n","\r\n")
                aplicar(ruta,raw,nuevo.encode("utf-8-sig" if raw.startswith(b"\xef\xbb\xbf") else "utf-8"))
                print("Actualizado", rel)
            if rel.endswith(".md") and REGLA not in nuevo:
                print("Guía personalizada. Revisa manualmente su regla sobre Parallel.")
        importlib.reload(reglas)
        print("Regla Parallel activa. Los demás gateways conservan sus validaciones.")
        lista = []
        for ruta in sorted((DATOS/"cola").glob("*/l4.json")):
            try:
                estado = decodificar((ruta.parent/"estado.json").read_text(encoding="utf-8-sig"))
                if estado.get("estado")!="pendiente" or estado.get("id")!=ruta.parent.name:
                    continue
                raw = ruta.read_bytes()
                m = decodificar(raw.decode("utf-8-sig"))
                if not isinstance(m,dict):
                    continue
                try:
                    reglas.validar(m)
                except ValueError as error:
                    print("Por revisar en",m.get("nombre"),"-",error)
                for o, origen, destino in candidatos(m):
                    lista.append((ruta,raw,m,o["id"]))
                    print(f'\n{len(lista)}. {m.get("nombre")} | {o["nombre"]} [{o["id"]}]')
                    print("   Desde",origen.get("nombre") or origen["id"])
                    print("   Hacia",destino.get("nombre") or destino["id"])
            except (OSError,ValueError,AttributeError,TypeError,KeyError):
                print("Ficha omitida. Revisa", ruta.parent.name)
        if not lista:
            print("Sin eventos simples candidatos en la cola. Los pares existentes se conservan.")
            return
        print("\nOpcional. Convierte solo un salto que hayas confirmado. No elijas una integración.")
        sel = input("Número del evento para crear Throw y Catch, o Enter para dejar la cola intacta > ").strip()
        if not sel:
            return
        if not sel.isdecimal() or not 1<=int(sel)<=len(lista):
            raise ValueError("Opción inválida. Se conserva la cola.")
        ruta,raw,m,ident = lista[int(sel)-1]
        nuevo, emisor, receptor = convertir(m, ident)
        reglas.validar(nuevo)
        from nexo.vista import diagrama
        diagrama(nuevo)
        print("Solo se ajustará",m["nombre"])
        for o in (emisor,receptor):
            print(o["lanza_o_recibe"],o["nombre"],"|",o["lane"],"| columna",o["col"],"fila",o["fila"])
        print("Se conserva el ID anterior en el Catch. Las posiciones son propuestas. Revisa el resultado.")
        if input("Escribe SI para guardar el salto en esta ficha > ").strip().upper()=="SI":
            aplicar(ruta,raw,serializar(nuevo))
            print("Par guardado. Se conservaron las notas por validar del JSON original.")
        else:
            print("La ficha se conserva sin cambios.")


if __name__=="__main__":
    sys.dont_write_bytecode = True
    if hasattr(sys.stdout,"reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    try:
        ejecutar()
    except (KeyboardInterrupt,EOFError):
        print("Interrumpido. Los cambios ya guardados permanecen.")
    except Exception as exc:
        print("Se detuvo el ajuste.", exc)
        sys.exit(1)
    print("Puedes volver a abrir Iniciar.pyw. No se ha escrito en EA.")
