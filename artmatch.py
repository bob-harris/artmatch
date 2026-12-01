"""
ArtMatch (versión consola)
Motor de afinidad para una app de citas exclusiva para artistas.

Idea central:
  1) FILTROS DUROS: si no se cumplen, ni siquiera se consideran como candidatos.
  2) PUNTUACIÓN: entre los compatibles, se ordenan por afinidad (0 a 100).
  3) LIKES: si A le da like a B y B a A, hay match.
"""
import json
from datetime import date
from pathlib import Path

ARCHIVO = Path("usuarios.json")

HABITOS = ("nunca", "a veces", "frecuente")
QUIERE_HIJOS = ("si", "no", "abierto")
BUSQUEDAS = ("pareja estable", "algo casual", "amistad")

# Pesos de la puntuación (suman 100). Puedes cambiarlos a tu gusto.
PESO_DISCIPLINAS = 60
PESO_IDIOMAS = 15
PESO_HABITOS = 15
PESO_CIUDAD = 10


# ----------------------------------------------------------------------
# CLASE USUARIO
# ----------------------------------------------------------------------
class Usuario:
    def __init__(self, nombre, fecha_nacimiento, genero, ciudad, disciplinas,
                 idiomas, busca, interesado_en, edad_min=18, edad_max=99,
                 altura_cm=None, estado_civil="soltero/a", relacion_abierta=False,
                 bebe="nunca", fuma="nunca", drogas="nunca",
                 tiene_hijos=False, quiere_hijos="abierto",
                 politica=None, religion=None):

        for habito in (bebe, fuma, drogas):
            if habito not in HABITOS:
                raise ValueError(f"Hábito inválido '{habito}'. Opciones: {HABITOS}")
        if quiere_hijos not in QUIERE_HIJOS:
            raise ValueError(f"quiere_hijos inválido. Opciones: {QUIERE_HIJOS}")

        # Identidad y perfil
        self.nombre = nombre                      # se usa como identificador único
        self.fecha_nacimiento = fecha_nacimiento  # objeto date
        self.genero = genero.lower()
        self.ciudad = ciudad.lower()
        self.altura_cm = altura_cm
        self.estado_civil = estado_civil
        self.idiomas = {i.lower() for i in idiomas}

        # Intereses (alimentan la puntuación)
        self.disciplinas = {d.lower() for d in disciplinas}

        # Preferencias (alimentan los filtros)
        self.busca = busca.lower()
        self.interesado_en = {g.lower() for g in interesado_en}
        self.edad_min = edad_min
        self.edad_max = edad_max
        self.relacion_abierta = relacion_abierta
        self.tiene_hijos = tiene_hijos
        self.quiere_hijos = quiere_hijos

        # Hábitos
        self.bebe = bebe
        self.fuma = fuma
        self.drogas = drogas

        # Datos sensibles: opcionales y NO se usan en la puntuación
        self.politica = politica
        self.religion = religion

    @property
    def edad(self):
        hoy = date.today()
        nac = self.fecha_nacimiento
        antes_de_cumple = (hoy.month, hoy.day) < (nac.month, nac.day)
        return hoy.year - nac.year - antes_de_cumple

    def to_dict(self):
        datos = self.__dict__.copy()
        datos["fecha_nacimiento"] = self.fecha_nacimiento.isoformat()
        for clave in ("disciplinas", "idiomas", "interesado_en"):
            datos[clave] = sorted(datos[clave])   # JSON no admite sets
        return datos

    @classmethod
    def from_dict(cls, datos):
        datos = dict(datos)
        datos["fecha_nacimiento"] = date.fromisoformat(datos["fecha_nacimiento"])
        return cls(**datos)

    def __str__(self):
        disciplinas = ", ".join(sorted(self.disciplinas))
        return f"{self.nombre} ({self.edad}, {self.ciudad}) - {disciplinas}"


# ----------------------------------------------------------------------
# LÓGICA DE EMPAREJAMIENTO
# ----------------------------------------------------------------------
def es_compatible(a, b):
    """Filtros duros. Todos deben cumplirse, y en ambas direcciones."""
    if a.nombre == b.nombre:
        return False
    # Cada uno debe estar interesado en el género del otro
    if b.genero not in a.interesado_en or a.genero not in b.interesado_en:
        return False
    # Cada uno debe estar dentro del rango de edad del otro
    if not (a.edad_min <= b.edad <= a.edad_max):
        return False
    if not (b.edad_min <= a.edad <= b.edad_max):
        return False
    # Tienen que buscar lo mismo
    if a.busca != b.busca:
        return False
    # Misma postura sobre relaciones abiertas
    if a.relacion_abierta != b.relacion_abierta:
        return False
    # Uno quiere hijos y el otro no: incompatible
    if {a.quiere_hijos, b.quiere_hijos} == {"si", "no"}:
        return False
    # Al menos un idioma en común
    if not (a.idiomas & b.idiomas):
        return False
    return True


def jaccard(conjunto_a, conjunto_b):
    """Compartidos / total distintos. Da un número entre 0 y 1."""
    if not conjunto_a and not conjunto_b:
        return 0.0
    return len(conjunto_a & conjunto_b) / len(conjunto_a | conjunto_b)


def similitud_habito(x, y):
    """1 si son iguales, 0 si están en extremos opuestos."""
    distancia = abs(HABITOS.index(x) - HABITOS.index(y))
    return 1 - distancia / (len(HABITOS) - 1)


def afinidad(a, b):
    """Puntuación de 0 a 100 entre dos usuarios ya compatibles."""
    habitos = (similitud_habito(a.bebe, b.bebe) +
               similitud_habito(a.fuma, b.fuma)) / 2
    puntos = (PESO_DISCIPLINAS * jaccard(a.disciplinas, b.disciplinas)
              + PESO_IDIOMAS * jaccard(a.idiomas, b.idiomas)
              + PESO_HABITOS * habitos
              + PESO_CIUDAD * (a.ciudad == b.ciudad))
    return round(puntos)


# ----------------------------------------------------------------------
# PLATAFORMA (guarda usuarios, likes y matches)
# ----------------------------------------------------------------------
class Plataforma:
    def __init__(self):
        self.usuarios = {}   # nombre -> Usuario
        self.likes = set()   # pares (quien_da_like, quien_lo_recibe)

    def agregar_usuario(self, usuario):
        if usuario.nombre in self.usuarios:
            print(f"Ya existe un usuario llamado {usuario.nombre}.")
            return False
        self.usuarios[usuario.nombre] = usuario
        return True

    def sugerencias(self, nombre, cantidad=5):
        yo = self.usuarios[nombre]
        candidatos = [(afinidad(yo, otro), otro)
                      for otro in self.usuarios.values()
                      if es_compatible(yo, otro)]
        candidatos.sort(key=lambda par: par[0], reverse=True)
        return candidatos[:cantidad]

    def dar_like(self, de, a):
        """Devuelve True si hay match (like mutuo)."""
        if de not in self.usuarios or a not in self.usuarios:
            print("Usuario no encontrado.")
            return False
        if not es_compatible(self.usuarios[de], self.usuarios[a]):
            print("Estos perfiles no son compatibles.")
            return False
        self.likes.add((de, a))
        return (a, de) in self.likes

    def matches_de(self, nombre):
        return sorted(a for (de, a) in self.likes
                      if de == nombre and (a, de) in self.likes)

    def guardar(self, ruta=ARCHIVO):
        datos = {
            "usuarios": [u.to_dict() for u in self.usuarios.values()],
            "likes": [list(par) for par in sorted(self.likes)],
        }
        ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=2),
                        encoding="utf-8")

    @classmethod
    def cargar(cls, ruta=ARCHIVO):
        datos = json.loads(ruta.read_text(encoding="utf-8"))
        plataforma = cls()
        for d in datos["usuarios"]:
            plataforma.agregar_usuario(Usuario.from_dict(d))
        plataforma.likes = {tuple(par) for par in datos["likes"]}
        return plataforma


# ----------------------------------------------------------------------
# DATOS DE PRUEBA (todos ficticios)
# ----------------------------------------------------------------------
def crear_datos_demo():
    p = Plataforma()
    perfiles = [
        Usuario("Lucía", date(1995, 4, 12), "mujer", "Madrid",
                {"pintura", "ilustración", "fotografía"}, {"español", "inglés"},
                "pareja estable", {"hombre"}, 28, 40, altura_cm=165),
        Usuario("Mateo", date(1993, 9, 3), "hombre", "Madrid",
                {"pintura", "escultura", "fotografía"},
                {"español", "inglés", "francés"},
                "pareja estable", {"mujer"}, 26, 38, bebe="a veces"),
        Usuario("Hugo", date(1997, 1, 20), "hombre", "Madrid",
                {"ilustración", "pintura", "cómic"}, {"español", "inglés"},
                "pareja estable", {"mujer"}, 22, 35),
        Usuario("Iván", date(1990, 6, 8), "hombre", "Sevilla",
                {"música", "producción musical", "cine"}, {"español"},
                "pareja estable", {"mujer"}, 25, 40, fuma="a veces"),
        Usuario("Noa", date(1998, 11, 30), "no binario", "Barcelona",
                {"danza", "teatro", "performance"}, {"español", "catalán", "inglés"},
                "algo casual", {"mujer", "hombre", "no binario"}, 22, 35),
        Usuario("Sara", date(1996, 2, 14), "mujer", "Barcelona",
                {"danza", "teatro", "música"}, {"español", "catalán"},
                "algo casual", {"mujer", "hombre", "no binario"}, 22, 35),
        Usuario("Dani", date(1994, 5, 25), "hombre", "Valencia",
                {"cine", "fotografía", "guion"}, {"español", "inglés"},
                "pareja estable", {"mujer"}, 25, 38, quiere_hijos="no"),
        Usuario("Elena", date(1992, 8, 17), "mujer", "Valencia",
                {"cine", "guion", "teatro"}, {"español", "inglés"},
                "pareja estable", {"hombre"}, 28, 40, quiere_hijos="si"),
    ]
    for perfil in perfiles:
        p.agregar_usuario(perfil)
    return p


# ----------------------------------------------------------------------
# ENTRADA DE DATOS POR CONSOLA
# ----------------------------------------------------------------------
def pedir_texto(mensaje, obligatorio=True):
    while True:
        valor = input(mensaje).strip()
        if valor or not obligatorio:
            return valor
        print("Este dato es obligatorio.")


def pedir_opcion(mensaje, opciones):
    while True:
        valor = input(f"{mensaje} ({' / '.join(opciones)}): ").strip().lower()
        valor = valor.replace("í", "i")   # acepta "sí" como "si"
        if valor in opciones:
            return valor
        print(f"Elige una de estas opciones: {', '.join(opciones)}")


def pedir_si_no(mensaje):
    return pedir_opcion(mensaje, ("si", "no")) == "si"


def pedir_numero(mensaje, minimo, maximo):
    while True:
        try:
            valor = int(input(mensaje))
        except ValueError:
            print("Escribe un número entero.")
            continue
        if minimo <= valor <= maximo:
            return valor
        print(f"Debe estar entre {minimo} y {maximo}.")


def pedir_fecha(mensaje):
    while True:
        try:
            return date.fromisoformat(input(f"{mensaje} (AAAA-MM-DD): ").strip())
        except ValueError:
            print("Formato no válido. Ejemplo: 1995-04-12")


def pedir_lista(mensaje):
    while True:
        elementos = [x.strip() for x in
                     input(f"{mensaje} (separados por comas): ").split(",")
                     if x.strip()]
        if elementos:
            return elementos
        print("Escribe al menos un elemento.")


def crear_usuario_interactivo(plataforma):
    """Pregunta todos los datos por consola y añade el perfil a la plataforma."""
    print("\n--- Crear perfil ---")
    nombre = pedir_texto("Nombre (será tu identificador): ")
    if nombre in plataforma.usuarios:
        print("Ya existe un usuario con ese nombre.")
        return None

    fecha = pedir_fecha("Fecha de nacimiento")
    genero = pedir_texto("Género con el que te identificas: ")
    ciudad = pedir_texto("Ciudad: ")
    disciplinas = pedir_lista("Disciplinas artísticas que te interesan")
    idiomas = pedir_lista("Idiomas que hablas")
    busca = pedir_opcion("¿Qué buscas?", BUSQUEDAS)
    interesado_en = pedir_lista("Géneros en los que estás interesado/a")
    edad_min = pedir_numero("Edad mínima de tus matches: ", 18, 99)
    edad_max = pedir_numero("Edad máxima de tus matches: ", edad_min, 99)
    relacion_abierta = pedir_si_no("¿Buscas una relación abierta?")
    tiene_hijos = pedir_si_no("¿Tienes hijos?")
    quiere_hijos = pedir_opcion("¿Quieres tener hijos?", QUIERE_HIJOS)
    bebe = pedir_opcion("¿Bebes alcohol?", HABITOS)
    fuma = pedir_opcion("¿Fumas?", HABITOS)
    drogas = pedir_opcion("¿Consumes drogas?", HABITOS)
    altura = pedir_numero("Altura en cm (0 para no indicarla): ", 0, 250) or None
    estado_civil = pedir_texto("Estado civil: ")

    print("Los siguientes datos son opcionales (Enter para saltarlos).")
    politica = pedir_texto("Orientación política: ", obligatorio=False) or None
    religion = pedir_texto("Orientación religiosa: ", obligatorio=False) or None

    usuario = Usuario(nombre, fecha, genero, ciudad, disciplinas, idiomas, busca,
                      interesado_en, edad_min, edad_max, altura, estado_civil,
                      relacion_abierta, bebe, fuma, drogas, tiene_hijos,
                      quiere_hijos, politica, religion)

    if usuario.edad < 18:
        print("Hay que ser mayor de edad para registrarse.")
        return None

    plataforma.agregar_usuario(usuario)
    print(f"Perfil de {nombre} creado.")
    return usuario


# ----------------------------------------------------------------------
# MENÚS DE CONSOLA
# ----------------------------------------------------------------------
def menu_usuario(plataforma, yo):
    while True:
        print(f"\n[{yo}] 1) Ver sugerencias  2) Dar like  3) Ver matches  0) Volver")
        opcion = input("> ").strip()

        if opcion == "1":
            sugerencias = plataforma.sugerencias(yo)
            if not sugerencias:
                print("No hay candidatos compatibles por ahora.")
            for puntos, otro in sugerencias:
                print(f"  {puntos:>3} pts  {otro}")
        elif opcion == "2":
            objetivo = input("¿A quién das like? ").strip()
            if objetivo not in plataforma.usuarios:
                print("Ese usuario no existe.")
            elif plataforma.dar_like(yo, objetivo):
                print(f"¡Match con {objetivo}!")
            else:
                print("Like registrado." if (yo, objetivo) in plataforma.likes
                      else "No se pudo registrar el like.")
        elif opcion == "3":
            matches = plataforma.matches_de(yo)
            print("Tus matches:", ", ".join(matches) if matches else "ninguno aún")
        elif opcion == "0":
            break
        else:
            print("Opción no válida.")


def menu_principal(plataforma):
    while True:
        print("\n=== ArtMatch ===")
        print("1) Entrar como usuario  2) Crear perfil  3) Listar usuarios  "
              "4) Guardar  0) Guardar y salir")
        opcion = input("> ").strip()

        if opcion == "1":
            nombre = input("¿Quién eres? ").strip()
            if nombre in plataforma.usuarios:
                menu_usuario(plataforma, nombre)
            else:
                print("Ese usuario no existe.")
        elif opcion == "2":
            crear_usuario_interactivo(plataforma)
        elif opcion == "3":
            for usuario in plataforma.usuarios.values():
                print(" ", usuario)
        elif opcion == "4":
            plataforma.guardar()
            print(f"Guardado en {ARCHIVO}")
        elif opcion == "0":
            plataforma.guardar()
            print(f"Guardado en {ARCHIVO}. ¡Hasta pronto!")
            break
        else:
            print("Opción no válida.")


def main():
    plataforma = Plataforma.cargar() if ARCHIVO.exists() else crear_datos_demo()
    menu_principal(plataforma)


if __name__ == "__main__":
    main()
