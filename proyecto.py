
"""
fat_simulacion.py

Simulación de un sistema de archivos FAT (con login básico) — consola.
Cumple: crear, listar, papelera, abrir, modificar, eliminar, recuperar, permisos.
"""
import os
import json
import uuid
from datetime import datetime
from getpass import getpass

BASE_DIR = "FAT"
TABLAS_DIR = os.path.join(BASE_DIR, "tablas")
BLOQUES_DIR = os.path.join(BASE_DIR, "bloques")
USERS_FILE = os.path.join(BASE_DIR, "users.json")
BLOCK_SIZE = 20 

def ensure_dirs():
    os.makedirs(TABLAS_DIR, exist_ok=True)
    os.makedirs(BLOQUES_DIR, exist_ok=True)
    if not os.path.exists(USERS_FILE):
        default = {
            "admin": {
                "password": "admin",  
                "role": "admin"
            }
        }
        save_json(USERS_FILE, default)

def now_iso():
    return datetime.now().isoformat(timespec='seconds')

def save_json(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)

def load_json(path):
    if not os.path.exists(path):
        return None
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

def tabla_path(filename):
    
    safe = filename.replace(os.sep, "_")
    return os.path.join(TABLAS_DIR, f"{safe}_FAT.json")

def crear_nombre_bloque():
    return os.path.join(BLOQUES_DIR, f"blk_{uuid.uuid4().hex}.json")

def escribir_bloques_contenido(contenido):
    """
    Divide contenido en bloques de BLOCK_SIZE y crea archivos de bloque.
    Retorna lista de rutas de bloques en orden.
    Cada bloque: {"datos": "...", "siguiente": <ruta o None>, "eof": bool}
    """
    bloques = []
    for i in range(0, len(contenido), BLOCK_SIZE):
        datos = contenido[i:i+BLOCK_SIZE]
        ruta_bloque = crear_nombre_bloque()
        bloques.append((ruta_bloque, datos))

    rutas = []
    for idx, (ruta, datos) in enumerate(bloques):
        siguiente = bloques[idx+1][0] if idx+1 < len(bloques) else None
        obj = {
            "datos": datos,
            "siguiente": siguiente,
            "eof": siguiente is None
        }
        save_json(ruta, obj)
        rutas.append(ruta)
    return rutas

def leer_contenido_desde_bloque(inicio_ruta):
    contenido = ""
    ruta = inicio_ruta
    seen = set()
    while ruta:
        if ruta in seen:
            
            break
        seen.add(ruta)
        b = load_json(ruta)
        if not b:
            break
        contenido += b.get("datos","")
        ruta = b.get("siguiente")
    return contenido

def eliminar_bloques(rutas):
    for r in rutas:
        try:
            os.remove(r)
        except FileNotFoundError:
            pass

def crear_entrada_tabla(nombre, owner, rutas_bloques, tamaño):
    ahora = now_iso()
    entrada = {
        "nombre": nombre,
        "ruta_datos": rutas_bloques[0] if rutas_bloques else None,
        "papelera": False,
        "tamaño": tamaño,
        "fecha_creacion": ahora,
        "fecha_modificacion": ahora,
        "fecha_eliminacion": None,
        "owner": owner,
        
        "permisos": {
            owner: {"read": True, "write": True}
        },

        "bloques": rutas_bloques
    }
    path = tabla_path(nombre)
    save_json(path, entrada)
    return path

def cargar_tabla(nombre):
    path = tabla_path(nombre)
    return load_json(path), path

def listar_tablas(excluir_papelera=True):
    archivos = []
    for fn in os.listdir(TABLAS_DIR):
        if fn.endswith("_FAT.json"):
            full = os.path.join(TABLAS_DIR, fn)
            data = load_json(full)
            if not data: continue
            if excluir_papelera and data.get("papelera"):
                continue
            archivos.append(data)
    return archivos

def listar_papelera():
    archivos = []
    for fn in os.listdir(TABLAS_DIR):
        if fn.endswith("_FAT.json"):
            full = os.path.join(TABLAS_DIR, fn)
            data = load_json(full)
            if data and data.get("papelera"):
                archivos.append(data)
    return archivos

def guardar_tabla_por_path(path, data):
    save_json(path, data)

def registrar_usuario(username, password):
    users = load_json(USERS_FILE) or {}
    if username in users:
        return False, "Usuario ya existe."
    users[username] = {"password": password, "role": "user"}
    save_json(USERS_FILE, users)
    return True, "Usuario creado."

def autenticar(username, password):
    users = load_json(USERS_FILE) or {}
    u = users.get(username)
    if not u:
        return False
    return u.get("password") == password

def crear_archivo_interactivo(usuario):
    nombre = input("Nombre del archivo: ").strip()
    if not nombre:
        print("Nombre inválido.")
        return
    contenido = input("Contenido del archivo (puedes escribir varias líneas, terminar con Enter):\n")
    rutas = escribir_bloques_contenido(contenido)
    path = crear_entrada_tabla(nombre, usuario, rutas, len(contenido))
    print(f"Archivo '{nombre}' creado. Tabla FAT guardada en: {path}")

def listar_archivos_interactivo():
    archivos = listar_tablas(excluir_papelera=True)
    if not archivos:
        print("No hay archivos activos.")
        return
    print("Archivos activos:")
    for a in archivos:
        print(f"- {a['nombre']} (owner: {a['owner']}, tamaño: {a['tamaño']}, mod: {a['fecha_modificacion']})")

def mostrar_papelera_interactivo():
    pap = listar_papelera()
    if not pap:
        print("Papelera vacía.")
        return
    print("Archivos en papelera:")
    for a in pap:
        print(f"- {a['nombre']} (owner: {a['owner']}, eliminado: {a['fecha_eliminacion']})")

def abrir_archivo_interactivo(usuario):
    nombre = input("Nombre del archivo a abrir: ").strip()
    tabla, path = cargar_tabla(nombre)
    if not tabla:
        print("Archivo no existe.")
        return
    if tabla.get("papelera"):
        print("Archivo está en papelera. Recupéralo primero.")
        return

    p = tabla.get("permisos", {}).get(usuario)
    if p is None or not p.get("read"):
        print("No tienes permiso de lectura para este archivo.")
        return
    contenido = ""
    if tabla.get("ruta_datos"):
        contenido = leer_contenido_desde_bloque(tabla["ruta_datos"])
    print("=== METADATOS ===")
    for k in ("nombre","owner","tamaño","fecha_creacion","fecha_modificacion"):
        print(f"{k}: {tabla.get(k)}")
    print("=== CONTENIDO ===")
    print(contenido or "[vacío]")

def modificar_archivo_interactivo(usuario):
    nombre = input("Nombre del archivo a modificar: ").strip()
    tabla, path = cargar_tabla(nombre)
    if not tabla:
        print("Archivo no existe.")
        return
    if tabla.get("papelera"):
        print("Archivo está en papelera. Recupéralo primero.")
        return
    p = tabla.get("permisos", {}).get(usuario)
    if p is None or not p.get("write"):
        print("No tienes permiso de escritura para este archivo.")
        return

    contenido_actual = leer_contenido_desde_bloque(tabla["ruta_datos"]) if tabla.get("ruta_datos") else ""
    print("Contenido actual:")
    print(contenido_actual or "[vacío]")
    nuevo = input("Nuevo contenido:\n")

    nuevas_rutas = escribir_bloques_contenido(nuevo)

    antiguos = tabla.get("bloques", []) or []
    eliminar_bloques(antiguos)

    tabla["ruta_datos"] = nuevas_rutas[0] if nuevas_rutas else None
    tabla["bloques"] = nuevas_rutas
    tabla["tamaño"] = len(nuevo)
    tabla["fecha_modificacion"] = now_iso()
    guardar_tabla_por_path(path, tabla)
    print("Archivo modificado correctamente.")

def eliminar_archivo_interactivo(usuario):
    nombre = input("Nombre del archivo a eliminar (mover a papelera): ").strip()
    tabla, path = cargar_tabla(nombre)
    if not tabla:
        print("Archivo no existe.")
        return
    if tabla.get("papelera"):
        print("Ya está en papelera.")
        return
    
    p = tabla.get("permisos", {}).get(usuario)
    if usuario != tabla.get("owner") and (p is None or not p.get("write")):
        print("No tienes permiso para eliminar este archivo.")
        return
    tabla["papelera"] = True
    tabla["fecha_eliminacion"] = now_iso()
    guardar_tabla_por_path(path, tabla)
    print("Archivo movido a papelera.")

def recuperar_archivo_interactivo(usuario):
    nombre = input("Nombre del archivo a recuperar: ").strip()
    tabla, path = cargar_tabla(nombre)
    if not tabla:
        print("Archivo no existe.")
        return
    if not tabla.get("papelera"):
        print("Archivo no está en papelera.")
        return
    
    if usuario != tabla.get("owner"):
        users = load_json(USERS_FILE) or {}
        role = users.get(usuario, {}).get("role")
        if role != "admin":
            p = tabla.get("permisos", {}).get(usuario)
            if p is None or not p.get("write"):
                print("No tienes permiso para recuperar este archivo.")
                return
    tabla["papelera"] = False
    tabla["fecha_eliminacion"] = None
    tabla["fecha_modificacion"] = now_iso()
    guardar_tabla_por_path(path, tabla)
    print("Archivo recuperado de la papelera.")

def gestionar_permisos_interactivo(usuario):
    nombre = input("Nombre del archivo para gestionar permisos: ").strip()
    tabla, path = cargar_tabla(nombre)
    if not tabla:
        print("Archivo no existe.")
        return
    if usuario != tabla.get("owner"):
        print("Solo el owner puede asignar o revocar permisos.")
        return
    print("Usuario actual con permisos:", list(tabla.get("permisos", {}).keys()))
    accion = input("Acción (asignar/revocar/ver): ").strip().lower()
    if accion == "ver":
        for u, perms in tabla.get("permisos", {}).items():
            print(f"- {u}: read={perms.get('read')} write={perms.get('write')}")
        return
    target = input("Usuario objetivo: ").strip()
    if accion == "asignar":
        r = input("Permitir lectura? (s/n): ").strip().lower() == "s"
        w = input("Permitir escritura? (s/n): ").strip().lower() == "s"
        perms = tabla.setdefault("permisos", {})
        perms[target] = {"read": bool(r), "write": bool(w)}
        guardar_tabla_por_path(path, tabla)
        print(f"Permisos asignados a {target}.")
    elif accion == "revocar":
        perms = tabla.get("permisos", {})
        if target in perms:
            del perms[target]
            guardar_tabla_por_path(path, tabla)
            print(f"Permisos revocados a {target}.")
        else:
            print("Usuario no tiene permisos asignados.")
    else:
        print("Acción no reconocida.")

def menu_principal(usuario):
    while True:
        print("\n=== MENÚ FAT ===")
        print(f"Usuario: {usuario}")
        print("1) Crear archivo")
        print("2) Listar archivos")
        print("3) Mostrar papelera")
        print("4) Abrir archivo")
        print("5) Modificar archivo")
        print("6) Eliminar archivo (mover a papelera)")
        print("7) Recuperar archivo desde papelera")
        print("8) Gestionar permisos (solo owner)")
        print("9) Registrar nuevo usuario")
        print("0) Cerrar sesión / Salir")
        opt = input("Opción: ").strip()
        if opt == "1":
            crear_archivo_interactivo(usuario)
        elif opt == "2":
            listar_archivos_interactivo()
        elif opt == "3":
            mostrar_papelera_interactivo()
        elif opt == "4":
            abrir_archivo_interactivo(usuario)
        elif opt == "5":
            modificar_archivo_interactivo(usuario)
        elif opt == "6":
            eliminar_archivo_interactivo(usuario)
        elif opt == "7":
            recuperar_archivo_interactivo(usuario)
        elif opt == "8":
            gestionar_permisos_interactivo(usuario)
        elif opt == "9":
            u = input("Nuevo usuario - nombre: ").strip()
            p = getpass("Contraseña: ")
            ok, msg = registrar_usuario(u, p)
            print(msg)
        elif opt == "0":
            break
        else:
            print("Opción inválida.")

def inicio():
    ensure_dirs()
    print("=== Simulación FAT (con login básico) ===")
    while True:
        print("\n1) Iniciar sesión")
        print("2) Registrar usuario nuevo")
        print("0) Salir")
        opt = input("Opción: ").strip()
        if opt == "1":
            user = input("Usuario: ").strip()
            pwd = getpass("Contraseña: ")
            if autenticar(user, pwd):
                print(f"Bienvenido, {user}")
                menu_principal(user)
            else:
                print("Usuario o contraseña incorrectos.")
        elif opt == "2":
            u = input("Usuario nuevo: ").strip()
            p = getpass("Contraseña: ")
            ok, msg = registrar_usuario(u, p)
            print(msg)
        elif opt == "0":
            print("Saliendo...")
            break
        else:
            print("Opción inválida.")

if __name__ == "__main__":
    inicio()
