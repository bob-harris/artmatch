"""
ArtMatch (versión consola)
Motor de afinidad para una app de citas exclusiva para artistas.

Idea central:
  1) FILTROS DUROS: si no se cumplen, ni siquiera se consideran como candidatos.
  2) PUNTUACIÓN: entre los compatibles, se ordenan por afinidad (0 a 100).
  3) LIKES: si A le da like a B y B a A, hay match.

Solo se recogen los datos que se usan en los filtros o en la puntuación.
"""
from __future__ import annotations

import json
import os
from datetime import date
from enum import Enum
from pathlib import Path
from typing import Iterable, Optional

ARCHIVO = Path("usuarios.json")

HABITOS = ("nunca", "a veces", "frecuente")
QUIERE_HIJOS = ("si", "no", "abierto")
BUSQUEDAS = ("pareja estable", "algo casual", "amistad")
GENEROS = ("mujer", "hombre", "no binario", "otro")
EDAD_MINIMA = 18
EDAD_MAXIMA = 99

# Pesos de la puntuación (suman 100). Puedes cambiarlos a tu gusto.
PESO_DISCIPLINAS = 60
PESO_IDIOMAS = 15
PESO_HABITOS = 15
PESO_CIUDAD = 10


# ----------------------------------------------------------------------
# CLASE USUARIO
# ----------------------------------------------------------------------
def _texto(valor: str, campo: str) -> str:
    """Comprueba que el valor es texto y le quita los espacios sobrantes."""
    if not isinstance(valor, str):
        raise ValueError(f"'{campo}' debe ser un texto.")
    return valor.strip()


def _conjunto_no_vacio(valores: Iterable[str], campo: str) -> set[str]:
    """Normaliza una colección de textos y falla si no es válida o queda vacía."""
    if isinstance(valores, str):
        raise ValueError(f"'{campo}' debe ser una colección de textos, no un texto.")
    try:
        elementos = list(valores)
    except TypeError as error:
        raise ValueError(f"'{campo}' debe ser una colección de textos.") from error
    if not all(isinstance(elemento, str) for elemento in elementos):
        raise ValueError(f"'{campo}' solo admite textos.")
    conjunto = {elemento.strip().lower() for elemento in elementos if elemento.strip()}
    if not conjunto:
        raise ValueError(f"'{campo}' no puede estar vacío.")
    return conjunto


class Usuario:
    """Perfil de una persona. Valida todos los datos al construirse."""

    def __init__(self, nombre: str, fecha_nacimiento: date, genero: str,
                 ciudad: str, disciplinas: Iterable[str], idiomas: Iterable[str],
                 busca: str, interesado_en: Iterable[str],
                 edad_min: int = EDAD_MINIMA, edad_max: int = EDAD_MAXIMA,
                 relacion_abierta: bool = False, bebe: str = "nunca",
                 fuma: str = "nunca", quiere_hijos: str = "abierto",
                 politica: Optional[str] = None,
                 religion: Optional[str] = None) -> None:

        nombre = _texto(nombre, "nombre")
        if not nombre:
            raise ValueError("El nombre es obligatorio.")

        if not isinstance(fecha_nacimiento, date):
            raise ValueError("fecha_nacimiento debe ser un objeto date.")

        genero = _texto(genero, "genero").lower()
        if genero not in GENEROS:
            raise ValueError(f"Género inválido '{genero}'. Opciones: {GENEROS}")

        ciudad = _texto(ciudad, "ciudad")
        if not ciudad:
            raise ValueError("La ciudad es obligatoria.")

        disciplinas = _conjunto_no_vacio(disciplinas, "disciplinas")
        idiomas = _conjunto_no_vacio(idiomas, "idiomas")

        interesado_en = _conjunto_no_vacio(interesado_en, "interesado_en")
        generos_desconocidos = interesado_en - set(GENEROS)
        if generos_desconocidos:
            raise ValueError(
                f"Géneros no válidos en interesado_en: {sorted(generos_desconocidos)}. "
                f"Opciones: {GENEROS}"
            )

        busca = _texto(busca, "busca").lower()
        if busca not in BUSQUEDAS:
            raise ValueError(f"busca inválida '{busca}'. Opciones: {BUSQUEDAS}")

        quiere_hijos = _texto(quiere_hijos, "quiere_hijos").lower()
        if quiere_hijos not in QUIERE_HIJOS:
            raise ValueError(f"quiere_hijos inválido. Opciones: {QUIERE_HIJOS}")

        bebe = _texto(bebe, "bebe").lower()
        fuma = _texto(fuma, "fuma").lower()
        for habito in (bebe, fuma):
            if habito not in HABITOS:
                raise ValueError(f"Hábito inválido '{habito}'. Opciones: {HABITOS}")

        if not isinstance(relacion_abierta, bool):
            raise ValueError("relacion_abierta debe ser True o False.")

        for campo, valor in (("politica", politica), ("religion", religion)):
            if valor is not None and not isinstance(valor, str):
                raise ValueError(f"'{campo}' debe ser un texto o None.")

        if not isinstance(edad_min, int) or not isinstance(edad_max, int):
            raise ValueError("Las edades mínima y máxima deben ser números enteros.")

        if not (EDAD_MINIMA <= edad_min <= edad_max <= EDAD_MAXIMA):
            raise ValueError(
                f"Rango de edad inválido ({edad_min}-{edad_max}): debe cumplir "
                f"{EDAD_MINIMA} <= edad_min <= edad_max <= {EDAD_MAXIMA}."
            )

        # Identidad y perfil
        self.nombre = nombre                      # se usa como identificador único
        self.fecha_nacimiento = fecha_nacimiento  # objeto date
        self.genero = genero
        self.ciudad = ciudad                      # se muestra tal cual se escribe
        self.idiomas = idiomas

        # Intereses (alimentan la puntuación)
        self.disciplinas = disciplinas

        # Preferencias (alimentan los filtros)
        self.busca = busca
        self.interesado_en = interesado_en
        self.edad_min = edad_min
        self.edad_max = edad_max
        self.relacion_abierta = relacion_abierta
        self.quiere_hijos = quiere_hijos

        # Hábitos
        self.bebe = bebe
        self.fuma = fuma

        # Datos sensibles: opcionales y NO se usan en la puntuación
        self.politica = politica
        self.religion = religion

        if self.edad < EDAD_MINIMA:
            raise ValueError(
                f"{nombre} no es mayor de edad: la plataforma es solo para adultos."
            )

    @property
    def edad(self) -> int:
        hoy = date.today()
        nac = self.fecha_nacimiento
        antes_de_cumple = (hoy.month, hoy.day) < (nac.month, nac.day)
        return hoy.year - nac.year - antes_de_cumple

    def to_dict(self) -> dict:
        datos = self.__dict__.copy()
        datos["fecha_nacimiento"] = self.fecha_nacimiento.isoformat()
        for clave in ("disciplinas", "idiomas", "interesado_en"):
            datos[clave] = sorted(datos[clave])   # JSON no admite sets
        return datos

    @classmethod
    def from_dict(cls, datos: dict) -> Usuario:
        datos = dict(datos)
        datos["fecha_nacimiento"] = date.fromisoformat(datos["fecha_nacimiento"])
        return cls(**datos)

    def __str__(self) -> str:
        disciplinas = ", ".join(sorted(self.disciplinas))
        return f"{self.nombre} ({self.edad}, {self.ciudad}) - {disciplinas}"


# ----------------------------------------------------------------------
# LÓGICA DE EMPAREJAMIENTO
# ----------------------------------------------------------------------
def es_compatible(a: Usuario, b: Usuario) -> bool:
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


def jaccard(conjunto_a: set[str], conjunto_b: set[str]) -> float:
    """Compartidos / total distintos. Da un número entre 0 y 1."""
    if not conjunto_a and not conjunto_b:
        return 0.0
    return len(conjunto_a & conjunto_b) / len(conjunto_a | conjunto_b)


def similitud_habito(x: str, y: str) -> float:
    """1 si son iguales, 0 si están en extremos opuestos."""
    distancia = abs(HABITOS.index(x) - HABITOS.index(y))
    return 1 - distancia / (len(HABITOS) - 1)


def afinidad(a: Usuario, b: Usuario) -> int:
    """Puntuación de 0 a 100 entre dos usuarios ya compatibles."""
    habitos = (similitud_habito(a.bebe, b.bebe) +
               similitud_habito(a.fuma, b.fuma)) / 2
    misma_ciudad = a.ciudad.casefold() == b.ciudad.casefold()
    puntos = (PESO_DISCIPLINAS * jaccard(a.disciplinas, b.disciplinas)
              + PESO_IDIOMAS * jaccard(a.idiomas, b.idiomas)
              + PESO_HABITOS * habitos
              + PESO_CIUDAD * misma_ciudad)
    return round(puntos)


# ----------------------------------------------------------------------
# PLATAFORMA (guarda usuarios, likes y matches)
# ----------------------------------------------------------------------
class DatosInvalidos(Exception):
    """El archivo no existe, no es JSON válido o no tiene el esquema esperado."""


class ResultadoLike(Enum):
    """Resultado de intentar dar un like."""
    MATCH = "match"
    LIKE = "like"
    INCOMPATIBLE = "incompatible"
    NO_EXISTE = "no existe"


class Plataforma:
    def __init__(self) -> None:
        self.usuarios: dict[str, Usuario] = {}    # nombre -> Usuario
        self.likes: set[tuple[str, str]] = set()  # (quien_da_like, quien_lo_recibe)

    def agregar_usuario(self, usuario: Usuario) -> bool:
        if usuario.nombre in self.usuarios:
            print(f"Ya existe un usuario llamado {usuario.nombre}.")
            return False
        self.usuarios[usuario.nombre] = usuario
        return True

    def sugerencias(self, nombre: str,
                    cantidad: int = 5) -> list[tuple[int, Usuario]]:
        if nombre not in self.usuarios:
            raise KeyError(f"No existe el usuario {nombre!r}")
        yo = self.usuarios[nombre]
        candidatos = [(afinidad(yo, otro), otro)
                      for otro in self.usuarios.values()
                      if es_compatible(yo, otro)]
        candidatos.sort(key=lambda par: par[0], reverse=True)
        return candidatos[:cantidad]

    def dar_like(self, de: str, a: str) -> ResultadoLike:
        """Registra el like y dice qué ha pasado (match, like, error)."""
        if de not in self.usuarios or a not in self.usuarios:
            return ResultadoLike.NO_EXISTE
        if not es_compatible(self.usuarios[de], self.usuarios[a]):
            return ResultadoLike.INCOMPATIBLE
        self.likes.add((de, a))
        if (a, de) in self.likes:
            return ResultadoLike.MATCH
        return ResultadoLike.LIKE

    def matches_de(self, nombre: str) -> list[str]:
        return sorted(a for (de, a) in self.likes
                      if de == nombre and (a, de) in self.likes)

    def guardar(self, ruta: Path = ARCHIVO) -> None:
        """Escribe primero a un temporal y luego lo renombra: nunca deja un JSON a medias."""
        datos = {
            "usuarios": [u.to_dict() for u in self.usuarios.values()],
            "likes": [list(par) for par in sorted(self.likes)],
        }
        ruta = Path(ruta)
        temporal = ruta.with_name(ruta.name + ".tmp")
        contenido = json.dumps(datos, ensure_ascii=False, indent=2) + "\n"
        temporal.write_text(contenido, encoding="utf-8")
        os.replace(temporal, ruta)

    @classmethod
    def cargar(cls, ruta: Path = ARCHIVO) -> Plataforma:
        """Carga y valida el archivo. Si algo no cuadra, lanza DatosInvalidos."""
        ruta = Path(ruta)
        try:
            texto = ruta.read_text(encoding="utf-8")
        except OSError as error:
            raise DatosInvalidos(f"No se pudo leer {ruta}: {error}") from error
        except UnicodeDecodeError as error:
            raise DatosInvalidos(f"{ruta} no está codificado en UTF-8: {error}") from error

        try:
            datos = json.loads(texto)
        except json.JSONDecodeError as error:
            raise DatosInvalidos(f"{ruta} no contiene JSON válido: {error}") from error

        if not isinstance(datos, dict):
            raise DatosInvalidos(f"{ruta} debe contener un objeto JSON.")
        faltan = {"usuarios", "likes"} - set(datos)
        if faltan:
            raise DatosInvalidos(f"Faltan claves en {ruta}: {sorted(faltan)}")

        usuarios = datos["usuarios"]
        likes = datos["likes"]
        if not isinstance(usuarios, list) or not isinstance(likes, list):
            raise DatosInvalidos("'usuarios' y 'likes' deben ser listas.")

        plataforma = cls()
        for posicion, perfil in enumerate(usuarios):
            if not isinstance(perfil, dict):
                raise DatosInvalidos(
                    f"El usuario en la posición {posicion} no es un objeto."
                )
            try:
                usuario = Usuario.from_dict(perfil)
            except (TypeError, ValueError, KeyError) as error:
                raise DatosInvalidos(
                    f"Usuario inválido en la posición {posicion}: {error}"
                ) from error
            if usuario.nombre in plataforma.usuarios:
                raise DatosInvalidos(
                    f"Nombre repetido en la posición {posicion}: {usuario.nombre!r}"
                )
            plataforma.agregar_usuario(usuario)

        for posicion, par in enumerate(likes):
            if (not isinstance(par, (list, tuple)) or len(par) != 2
                    or not all(isinstance(nombre, str) for nombre in par)):
                raise DatosInvalidos(f"Like inválido en la posición {posicion}: {par!r}")
            de, a = par
            if de not in plataforma.usuarios or a not in plataforma.usuarios:
                raise DatosInvalidos(
                    f"El like {par!r} apunta a un usuario que no existe."
                )
            plataforma.likes.add((de, a))
        return plataforma


# ----------------------------------------------------------------------
# DATOS DE PRUEBA (todos ficticios)
# ----------------------------------------------------------------------
def crear_datos_demo() -> Plataforma:
    p = Plataforma()
    perfiles = [
        Usuario("Lucía", date(1995, 4, 12), "mujer", "Madrid",
                {"pintura", "ilustración", "fotografía"}, {"español", "inglés"},
                "pareja estable", {"hombre"}, 28, 40),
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
def pedir_texto(mensaje: str, obligatorio: bool = True) -> str:
    while True:
        valor = input(mensaje).strip()
        if valor or not obligatorio:
            return valor
        print("Este dato es obligatorio.")


def pedir_opcion(mensaje: str, opciones: tuple[str, ...]) -> str:
    while True:
        valor = input(f"{mensaje} ({' / '.join(opciones)}): ").strip().lower()
        valor = valor.replace("í", "i")   # acepta "sí" como "si"
        if valor in opciones:
            return valor
        print(f"Elige una de estas opciones: {', '.join(opciones)}")


def pedir_si_no(mensaje: str) -> bool:
    return pedir_opcion(mensaje, ("si", "no")) == "si"


def pedir_numero(mensaje: str, minimo: int, maximo: int) -> int:
    while True:
        try:
            valor = int(input(mensaje))
        except ValueError:
            print("Escribe un número entero.")
            continue
        if minimo <= valor <= maximo:
            return valor
        print(f"Debe estar entre {minimo} y {maximo}.")


def pedir_fecha(mensaje: str) -> date:
    while True:
        try:
            return date.fromisoformat(input(f"{mensaje} (AAAA-MM-DD): ").strip())
        except ValueError:
            print("Formato no válido. Ejemplo: 1995-04-12")


def pedir_lista(mensaje: str) -> list[str]:
    while True:
        elementos = [x.strip() for x in
                     input(f"{mensaje} (separados por comas): ").split(",")
                     if x.strip()]
        if elementos:
            return elementos
        print("Escribe al menos un elemento.")


def crear_usuario_interactivo(plataforma: Plataforma) -> Optional[Usuario]:
    """Pregunta todos los datos por consola y añade el perfil a la plataforma."""
    print("\n--- Crear perfil ---")
    nombre = pedir_texto("Nombre (será tu identificador): ")
    if nombre in plataforma.usuarios:
        print("Ya existe un usuario con ese nombre.")
        return None

    fecha = pedir_fecha("Fecha de nacimiento")
    genero = pedir_opcion("Género con el que te identificas", GENEROS)
    ciudad = pedir_texto("Ciudad: ")
    disciplinas = pedir_lista("Disciplinas artísticas que te interesan")
    idiomas = pedir_lista("Idiomas que hablas")
    busca = pedir_opcion("¿Qué buscas?", BUSQUEDAS)
    interesado_en = pedir_lista("Géneros en los que estás interesado/a")
    edad_min = pedir_numero("Edad mínima de tus matches: ", EDAD_MINIMA, EDAD_MAXIMA)
    edad_max = pedir_numero("Edad máxima de tus matches: ", edad_min, EDAD_MAXIMA)
    relacion_abierta = pedir_si_no("¿Buscas una relación abierta?")
    quiere_hijos = pedir_opcion("¿Quieres tener hijos?", QUIERE_HIJOS)
    bebe = pedir_opcion("¿Bebes alcohol?", HABITOS)
    fuma = pedir_opcion("¿Fumas?", HABITOS)

    print("Los siguientes datos son opcionales (Enter para saltarlos).")
    politica = pedir_texto("Orientación política: ", obligatorio=False) or None
    religion = pedir_texto("Orientación religiosa: ", obligatorio=False) or None

    try:
        usuario = Usuario(
            nombre=nombre, fecha_nacimiento=fecha, genero=genero, ciudad=ciudad,
            disciplinas=disciplinas, idiomas=idiomas, busca=busca,
            interesado_en=interesado_en, edad_min=edad_min, edad_max=edad_max,
            relacion_abierta=relacion_abierta, bebe=bebe, fuma=fuma,
            quiere_hijos=quiere_hijos, politica=politica, religion=religion,
        )
    except ValueError as error:
        print(f"No se pudo crear el perfil: {error}")
        return None

    plataforma.agregar_usuario(usuario)
    print(f"Perfil de {nombre} creado.")
    return usuario


# ----------------------------------------------------------------------
# MENÚS DE CONSOLA
# ----------------------------------------------------------------------
def menu_usuario(plataforma: Plataforma, yo: str) -> None:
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
            resultado = plataforma.dar_like(yo, objetivo)
            if resultado is ResultadoLike.MATCH:
                print(f"¡Match con {objetivo}!")
            elif resultado is ResultadoLike.LIKE:
                print("Like registrado.")
            elif resultado is ResultadoLike.INCOMPATIBLE:
                print("Estos perfiles no son compatibles.")
            else:
                print("Ese usuario no existe.")
        elif opcion == "3":
            matches = plataforma.matches_de(yo)
            print("Tus matches:", ", ".join(matches) if matches else "ninguno aún")
        elif opcion == "0":
            break
        else:
            print("Opción no válida.")


def menu_principal(plataforma: Plataforma) -> None:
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


def iniciar_plataforma(ruta: Path = ARCHIVO) -> Plataforma:
    """Carga los datos guardados o, si faltan o están dañados, arranca con la demo."""
    ruta = Path(ruta)
    if not ruta.exists():
        return crear_datos_demo()
    try:
        return Plataforma.cargar(ruta)
    except DatosInvalidos as error:
        respaldo = ruta.with_name(f"{ruta.stem}.corrupto{ruta.suffix}")
        try:
            os.replace(ruta, respaldo)
            detalle = f"Se ha guardado una copia en {respaldo}."
        except OSError:
            detalle = "No se pudo apartar el archivo dañado."
        print(f"\nAviso: {error}\n{detalle} Se empieza con los datos de ejemplo.")
        return crear_datos_demo()


def main() -> None:
    plataforma = iniciar_plataforma()
    menu_principal(plataforma)


if __name__ == "__main__":
    main()
