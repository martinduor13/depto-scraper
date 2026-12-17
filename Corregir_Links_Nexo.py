"""Corrección local de retornos Link para Nexo EA 3.0 y 3.1.
Guarda el archivo junto a Iniciar.pyw. Apaga Nexo y pulsa Run en VS Code.
No modifica JSON, estados ni diagramas. Conserva el ajuste de paralelos.
Para deshacer, con el panel apagado copia el contenido de la carpeta de
respaldo indicada en pantalla a la raíz de Nexo, respetando las subcarpetas.
"""
import importlib
import os
import sys
from pathlib import Path
from tempfile import mkdtemp, NamedTemporaryFile

RAIZ = Path(__file__).resolve().parent
LINKS = "# Nexo: varios Throw pueden reanudar en el mismo Catch"
GUIA_LINKS = ('5. Para cada retorno interno Link, usa uno o más eventos intermedios '
              'con "subtipo":"Link" y "lanza_o_recibe":"Throw", y un único receptor '
              'con "subtipo":"Link" y "lanza_o_recibe":"Catch". Todos llevan el mismo '
              'nombre literal en el L4 y cada evento conserva su ID propio. '
              'Si varias ramas regresan al mismo punto, conserva cada Throw con su entrada '
              'y reutiliza el Catch con su salida. Ningún Throw lleva salida ni el Catch '
              'entrada de secuencia. No dibujes una flecha entre ellos. Si hay más de un '
              'Catch con igual nombre o falta un extremo, marca «por validar» y consulta '
              'qué destino corresponde. No unas grupos por similitud ni conviertas un '
              'evento simple en Link. Conserva las integraciones IN y OUT documentadas.')
MARCA = "# Nexo: compuertas paralelas sin rótulos obligatorios"
REGLA = """4. Cada flujo es ["origen","destino"] o ["origen","destino","rótulo"]. Para una compuerta + usa "tipo":"gateway", "subtipo":"Parallel". Si no tiene nombre escribe "nombre":"". Respeta las salidas sin rótulo del HTML. No inventes roles, preguntas ni condiciones. Una bifurcación paralela tiene una entrada y dos o más salidas. Una unión paralela tiene dos o más entradas y una salida. Conserva las dos compuertas con IDs diferentes. Para los demás gateways de este piloto se mantiene la exigencia de nombre y dos o más salidas rotuladas de forma distinta."""


def actualizar_paralelos(t):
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


ANTES_REGISTRO = '''                par = enlaces[obj["nombre"]]
                exigir(sentido not in par, f"Evento Link {sentido} repetido en {k}.")
                par[sentido] = k'''
AHORA_REGISTRO = '''                # Nexo: varios Throw pueden reanudar en el mismo Catch
                grupo = enlaces[obj["nombre"]]
                grupo.setdefault(sentido, []).append(k)'''
ANTES_GRAFO = '''    for nombre, par in enlaces.items():
        exigir(set(par) == {"Catch", "Throw"}, f"Falta la pareja Link «{nombre}».")
        a, b = par["Throw"], par["Catch"]
        exigir(not salientes[a] and not entrantes[b], f"Secuencia indebida en Link «{nombre}».")
        # Arista virtual para comprobar continuidad. No se dibuja en EA.
        salientes[a].add(b)
        entrantes[b].add(a)'''
AHORA_GRAFO = '''    for nombre, grupo in enlaces.items():
        emisores = grupo.get("Throw", [])
        receptores = grupo.get("Catch", [])
        exigir(len(receptores) <= 1,
               f"Link «{nombre}» con varios Catch ({', '.join(receptores)}). "
               "Confirma el destino de cada retorno. Cada nombre necesita un único Catch en el L4.")
        exigir(receptores, f"Falta la pareja Link «{nombre}». Se necesita un Catch para {', '.join(emisores)}.")
        receptor = receptores[0]
        exigir(emisores, f"Falta la pareja Link «{nombre}». Se necesita al menos un Throw para {receptor}.")
        exigir(not entrantes[receptor], f"El Catch {receptor} de «{nombre}» tiene una entrada de secuencia.")
        exigir(salientes[receptor], f"El Catch {receptor} de «{nombre}» necesita una salida de secuencia.")
        for emisor in emisores:
            exigir(not salientes[emisor], f"El Throw {emisor} de «{nombre}» tiene una salida de secuencia.")
            exigir(entrantes[emisor], f"El Throw {emisor} de «{nombre}» necesita una entrada de secuencia.")
            # Solo para comprobar la continuidad. No se modifica el modelo ni se dibuja una flecha en EA.
            salientes[emisor].add(receptor)
            entrantes[receptor].add(emisor)'''


def actualizar_codigo(t):
    t = actualizar_paralelos(t)
    if LINKS not in t:
        for antes, despues in ((ANTES_REGISTRO, AHORA_REGISTRO), (ANTES_GRAFO, AHORA_GRAFO)):
            if t.count(antes) != 1:
                raise ValueError("El validador es distinto al del piloto. No se sobrescribió.")
            t = t.replace(antes, despues)
    if AHORA_GRAFO not in t or AHORA_REGISTRO not in t:
        raise ValueError("El código de Link es distinto al previsto. No se sobrescribió.")
    compile(t, "nexo/validacion.py", "exec")
    return t


def actualizar_guia(t):
    lineas = t.splitlines(keepends=True)
    for i, linea in enumerate(lineas):
        if linea.startswith("4. En cada decisión utiliza la pregunta, el subtipo del diagrama,"):
            lineas[i] = REGLA + "\n"
        if linea.startswith("5. Para un salto interno de tipo Link usa dos eventos "):
            lineas[i] = GUIA_LINKS + "\n"
    if GUIA_LINKS not in "".join(lineas):
        print("Guía personalizada. Revisa la instrucción sobre retornos compartidos.")
    return "".join(lineas)


def probar(validar):
    # Modelo en memoria, nunca entra en la cola.
    objetos = []
    for k, tipo, n, sub in [
            ("i","inicio","Caso abierto",""),
            ("g","gateway","¿Qué origen?","Exclusive"),
            ("l1","intermedio","Continuar revisión","Throw"),
            ("l2c","intermedio","Continuar revisión","Throw"),
            ("c","intermedio","Continuar revisión","Catch"),
            ("f","fin","Caso revisado","")]:
        o = dict(id=k, tipo=tipo, nombre=n, lane="Rol", col=len(objetos), fila=0)
        if tipo == "intermedio":
            o.update(subtipo="Link", lanza_o_recibe=sub)
        elif sub:
            o["subtipo"] = sub
        objetos.append(o)
    m = dict(nombre="Comprobación interna", pool="Local", objetivo="Comprobar retornos",
             mapa_padre={"nombre":"Mapa"}, lanes=["Rol"], objetos=objetos,
             flujos=[["i","g"],["g","l1","A"],["g","l2c","B"],["c","f"]])
    validar(m)
    objetos[3].update(lanza_o_recibe="Catch")
    try:
        validar(m)
    except ValueError as err:
        if "varios Catch" in str(err):
            return
        raise
    raise RuntimeError("El validador aceptó un destino ambiguo.")


def reemplazar(ruta, antes, despues):
    if ruta.resolve() != ruta or ruta.read_bytes() != antes:
        raise ValueError(f"El archivo cambió durante el ajuste. Revisa {ruta}.")
    with NamedTemporaryFile(dir=ruta.parent, delete=False) as f:
        tmp = Path(f.name)
        f.write(despues)
    try:
        tmp.chmod(ruta.stat().st_mode & 0o777)
        os.replace(tmp, ruta)
    finally:
        tmp.unlink(missing_ok=True)


def ejecutar():
    if not all((RAIZ / k).is_file() for k in ("Iniciar.pyw", "main.py", "nexo/validacion.py")):
        raise ValueError("Guarda este archivo junto a Iniciar.pyw y vuelve a pulsar Run.")
    from main import instancia
    from nexo.config import DATOS
    import nexo.validacion as reglas
    if Path(reglas.__file__).resolve() != RAIZ/"nexo"/"validacion.py":
        raise ValueError("No se pudo identificar la instalación local.")
    with instancia(DATOS):
        cambios = []
        for rel, funcion in (("nexo/validacion.py", actualizar_codigo), ("guias/PROMPT_IA.md", actualizar_guia)):
            ruta = RAIZ/rel
            if not ruta.is_file() and rel.endswith(".md"):
                continue
            anterior = ruta.read_bytes()
            codec = "utf-8-sig" if anterior.startswith(b"\xef\xbb\xbf") else "utf-8"
            texto = anterior.decode(codec).replace("\r\n", "\n")
            nuevo = funcion(texto)
            if nuevo != texto:
                if b"\r\n" in anterior:
                    nuevo = nuevo.replace("\n", "\r\n")
                cambios.append((ruta, anterior, nuevo.encode(codec)))
        if not cambios:
            probar(reglas.validar)
            print("El ajuste ya estaba instalado.")
            return
        raiz = DATOS/"respaldos"
        raiz.mkdir(parents=True, exist_ok=True)
        respaldo = Path(mkdtemp(prefix="links_", dir=raiz))
        for ruta, anterior, nuevo in cambios:
            copia = respaldo/ruta.relative_to(RAIZ)
            copia.parent.mkdir(parents=True, exist_ok=True)
            copia.write_bytes(anterior)
        print("Respaldo en", respaldo)
        guardados = []
        try:
            for ruta, anterior, nuevo in cambios:
                reemplazar(ruta, anterior, nuevo)
                guardados.append((ruta, anterior, nuevo))
            importlib.invalidate_caches()
            importlib.reload(reglas)
            probar(reglas.validar)
        except BaseException:
            for ruta, anterior, nuevo in reversed(guardados):
                reemplazar(ruta, nuevo, anterior)
            raise
        for ruta, _, _ in guardados:
            print("Actualizado", ruta.relative_to(RAIZ))


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    try:
        ejecutar()
    except Exception as error:
        print("No se completó la instalación.", error)
        sys.exit(1)
    print("Listo. Varios Throw pueden volver al mismo Catch. Abre Iniciar.pyw.")
    print("Tus JSON y fichas siguen intactos. No se escribió en EA.")
