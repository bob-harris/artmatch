"""Tests de ArtMatch. Ejecutar con:  pytest -v"""
import json
from datetime import date

import pytest

from artmatch import (DatosInvalidos, Plataforma, ResultadoLike, Usuario,
                      afinidad, crear_datos_demo, es_compatible,
                      iniciar_plataforma, jaccard, similitud_habito)


def hacer_usuario(nombre="A", **cambios):
    """Crea un usuario base y permite cambiar solo lo que cada test necesita."""
    datos = dict(
        nombre=nombre, fecha_nacimiento=date(1995, 1, 1), genero="mujer",
        ciudad="Madrid", disciplinas={"pintura"}, idiomas={"español"},
        busca="pareja estable", interesado_en={"hombre"}, edad_min=18, edad_max=99,
    )
    datos.update(cambios)
    return Usuario(**datos)


def pareja_compatible():
    a = hacer_usuario("A", genero="mujer", interesado_en={"hombre"})
    b = hacer_usuario("B", genero="hombre", interesado_en={"mujer"})
    return a, b


def plataforma_con_pareja():
    p = Plataforma()
    a, b = pareja_compatible()
    p.agregar_usuario(a)
    p.agregar_usuario(b)
    return p


# --- jaccard y hábitos -------------------------------------------------
def test_jaccard_conjuntos_iguales():
    assert jaccard({"a", "b"}, {"a", "b"}) == 1.0


def test_jaccard_sin_nada_en_comun():
    assert jaccard({"a"}, {"b"}) == 0.0


def test_jaccard_parcial():
    assert jaccard({"a", "b"}, {"b", "c"}) == pytest.approx(1 / 3)


def test_jaccard_conjuntos_vacios():
    assert jaccard(set(), set()) == 0.0


def test_similitud_habito():
    assert similitud_habito("nunca", "nunca") == 1
    assert similitud_habito("nunca", "frecuente") == 0
    assert similitud_habito("nunca", "a veces") == 0.5


# --- validación del modelo ---------------------------------------------
@pytest.mark.parametrize("cambios", [
    {"busca": "lo que sea"},
    {"genero": "gato"},
    {"quiere_hijos": "quizas"},
    {"bebe": "siempre"},
    {"fuma": "siempre"},
    {"relacion_abierta": "si"},
    {"relacion_abierta": 1},
    {"nombre": "   "},
    {"ciudad": "   "},
    {"disciplinas": set()},
    {"idiomas": set()},
    {"interesado_en": set()},
    {"interesado_en": {"marciano"}},
    {"edad_min": 17},
    {"edad_max": 100},
    {"edad_min": 40, "edad_max": 30},
    {"nombre": 5},
    {"genero": 5},
    {"ciudad": 5},
    {"busca": 5},
    {"quiere_hijos": 5},
    {"bebe": 5},
    {"fuma": 5},
    {"politica": 5},
    {"religion": 5},
    {"edad_min": "18"},
    {"edad_max": 99.5},
    {"disciplinas": "pintura"},
    {"idiomas": "español"},
    {"interesado_en": "hombre"},
])
def test_el_modelo_rechaza_datos_invalidos(cambios):
    with pytest.raises(ValueError):
        hacer_usuario(**cambios)


def test_el_modelo_rechaza_menores_de_edad():
    with pytest.raises(ValueError, match="mayor de edad"):
        hacer_usuario(fecha_nacimiento=date(date.today().year - 17, 1, 1))


def test_el_modelo_rechaza_fechas_futuras():
    with pytest.raises(ValueError, match="mayor de edad"):
        hacer_usuario(fecha_nacimiento=date(date.today().year + 1, 1, 1))


def test_fecha_nacimiento_debe_ser_date():
    with pytest.raises(ValueError, match="objeto date"):
        hacer_usuario(fecha_nacimiento="1995-01-01")


def test_los_textos_se_normalizan():
    usuario = hacer_usuario(genero="MUJER", busca="PAREJA ESTABLE",
                            quiere_hijos="ABIERTO", bebe="NUNCA")
    assert usuario.genero == "mujer"
    assert usuario.busca == "pareja estable"
    assert usuario.quiere_hijos == "abierto"
    assert usuario.bebe == "nunca"


def test_la_ciudad_se_muestra_tal_como_se_escribio():
    usuario = hacer_usuario(ciudad="Buenos Aires")
    assert "Buenos Aires" in str(usuario)


# --- usuario -----------------------------------------------------------
def test_habito_invalido_lanza_error():
    with pytest.raises(ValueError):
        hacer_usuario(bebe="siempre")


def test_ida_y_vuelta_a_diccionario():
    original = hacer_usuario("A", disciplinas={"pintura", "danza"},
                             politica="verde")
    copia = Usuario.from_dict(original.to_dict())
    assert copia.to_dict() == original.to_dict()


def test_el_diccionario_no_guarda_datos_que_no_se_usan():
    claves = set(hacer_usuario().to_dict())
    assert claves == {
        "nombre", "fecha_nacimiento", "genero", "ciudad", "idiomas",
        "disciplinas", "busca", "interesado_en", "edad_min", "edad_max",
        "relacion_abierta", "quiere_hijos", "bebe", "fuma",
        "politica", "religion",
    }


# --- filtros duros -----------------------------------------------------
def test_pareja_base_es_compatible():
    a, b = pareja_compatible()
    assert es_compatible(a, b) and es_compatible(b, a)


def test_no_es_compatible_consigo_mismo():
    a, _ = pareja_compatible()
    assert not es_compatible(a, a)


def test_genero_no_deseado():
    a, b = pareja_compatible()
    b.interesado_en = {"hombre"}   # B ya no está interesado en mujeres
    assert not es_compatible(a, b)


def test_fuera_de_rango_de_edad():
    a, b = pareja_compatible()
    a.edad_max = 20
    assert not es_compatible(a, b)


def test_los_limites_de_edad_son_inclusivos():
    a, b = pareja_compatible()
    a.edad_min = a.edad_max = b.edad
    b.edad_min = b.edad_max = a.edad
    assert es_compatible(a, b)


def test_distinta_busqueda():
    a, b = pareja_compatible()
    b.busca = "algo casual"
    assert not es_compatible(a, b)


def test_hijos_incompatibles():
    a, b = pareja_compatible()
    a.quiere_hijos, b.quiere_hijos = "si", "no"
    assert not es_compatible(a, b)


def test_hijos_abierto_es_compatible():
    a, b = pareja_compatible()
    a.quiere_hijos, b.quiere_hijos = "si", "abierto"
    assert es_compatible(a, b)


def test_sin_idioma_en_comun():
    a, b = pareja_compatible()
    b.idiomas = {"francés"}
    assert not es_compatible(a, b)


def test_distinta_postura_relacion_abierta():
    a, b = pareja_compatible()
    b.relacion_abierta = True
    assert not es_compatible(a, b)


# --- puntuación --------------------------------------------------------
def test_afinidad_dentro_de_rango():
    a, b = pareja_compatible()
    assert 0 <= afinidad(a, b) <= 100


def test_afinidad_es_simetrica():
    a, b = pareja_compatible()
    assert afinidad(a, b) == afinidad(b, a)


def test_mas_disciplinas_comunes_mas_puntos():
    a = hacer_usuario("A", disciplinas={"pintura", "danza"})
    poco = hacer_usuario("B", genero="hombre", disciplinas={"pintura", "cine"})
    mucho = hacer_usuario("C", genero="hombre", disciplinas={"pintura", "danza"})
    assert afinidad(a, mucho) > afinidad(a, poco)


def test_los_datos_sensibles_no_cambian_la_puntuacion():
    a, b = pareja_compatible()
    antes = afinidad(a, b)
    a.politica, b.politica = "izquierda", "derecha"
    a.religion, b.religion = "atea", "católica"
    assert afinidad(a, b) == antes


def test_la_ciudad_no_distingue_mayusculas_al_puntuar():
    a, b = pareja_compatible()
    a.ciudad = "MADRID"
    assert afinidad(a, b) == 100


# --- plataforma --------------------------------------------------------
def test_no_se_permiten_nombres_repetidos():
    p = plataforma_con_pareja()
    assert p.agregar_usuario(hacer_usuario("A")) is False
    assert len(p.usuarios) == 2


def test_sugerencias_ordenadas_de_mayor_a_menor():
    p = Plataforma()
    p.agregar_usuario(hacer_usuario("A", disciplinas={"pintura", "danza"}))
    p.agregar_usuario(hacer_usuario("B", genero="hombre",
                                    interesado_en={"mujer"},
                                    disciplinas={"pintura"}))
    p.agregar_usuario(hacer_usuario("C", genero="hombre",
                                    interesado_en={"mujer"},
                                    disciplinas={"pintura", "danza"}))
    nombres = [otro.nombre for _, otro in p.sugerencias("A")]
    assert nombres == ["C", "B"]


def test_sugerencias_de_usuario_inexistente():
    with pytest.raises(KeyError):
        Plataforma().sugerencias("Nadie")


def test_like_unilateral_no_es_match():
    p = plataforma_con_pareja()
    assert p.dar_like("A", "B") is ResultadoLike.LIKE
    assert p.matches_de("A") == []


def test_like_mutuo_es_match():
    p = plataforma_con_pareja()
    p.dar_like("A", "B")
    assert p.dar_like("B", "A") is ResultadoLike.MATCH
    assert p.matches_de("A") == ["B"]
    assert p.matches_de("B") == ["A"]


def test_like_a_usuario_inexistente():
    p = plataforma_con_pareja()
    assert p.dar_like("A", "Z") is ResultadoLike.NO_EXISTE


def test_like_incompatible_no_se_registra():
    p = plataforma_con_pareja()
    p.usuarios["B"].busca = "amistad"
    assert p.dar_like("A", "B") is ResultadoLike.INCOMPATIBLE
    assert ("A", "B") not in p.likes


# --- persistencia ------------------------------------------------------
def test_guardar_y_cargar(tmp_path):
    p = plataforma_con_pareja()
    p.dar_like("A", "B")
    ruta = tmp_path / "datos.json"
    p.guardar(ruta)

    q = Plataforma.cargar(ruta)
    assert set(q.usuarios) == {"A", "B"}
    assert q.likes == {("A", "B")}
    assert q.usuarios["A"].disciplinas == {"pintura"}


def test_guardar_no_deja_archivos_temporales(tmp_path):
    p = plataforma_con_pareja()
    ruta = tmp_path / "datos.json"
    p.guardar(ruta)
    assert sorted(archivo.name for archivo in tmp_path.iterdir()) == ["datos.json"]


def test_guardar_sobrescribe_sin_corromper_el_archivo(tmp_path):
    ruta = tmp_path / "datos.json"
    p = plataforma_con_pareja()
    p.guardar(ruta)
    p.agregar_usuario(hacer_usuario("C"))
    p.guardar(ruta)
    assert set(Plataforma.cargar(ruta).usuarios) == {"A", "B", "C"}


def test_cargar_json_corrupto(tmp_path):
    ruta = tmp_path / "datos.json"
    ruta.write_text("{esto no es json", encoding="utf-8")
    with pytest.raises(DatosInvalidos):
        Plataforma.cargar(ruta)


def test_cargar_archivo_inexistente(tmp_path):
    with pytest.raises(DatosInvalidos):
        Plataforma.cargar(tmp_path / "no-existe.json")


def test_cargar_esquema_incompleto(tmp_path):
    ruta = tmp_path / "datos.json"
    ruta.write_text('{"usuarios": []}', encoding="utf-8")
    with pytest.raises(DatosInvalidos):
        Plataforma.cargar(ruta)


def test_cargar_usuario_invalido(tmp_path):
    ruta = tmp_path / "datos.json"
    datos = {"usuarios": [{"nombre": "A"}], "likes": []}
    ruta.write_text(json.dumps(datos), encoding="utf-8")
    with pytest.raises(DatosInvalidos):
        Plataforma.cargar(ruta)


def test_cargar_perfil_con_datos_invalidos(tmp_path):
    perfil = hacer_usuario().to_dict()
    perfil["genero"] = "gato"
    ruta = tmp_path / "datos.json"
    ruta.write_text(json.dumps({"usuarios": [perfil], "likes": []}), encoding="utf-8")
    with pytest.raises(DatosInvalidos):
        Plataforma.cargar(ruta)


def test_cargar_like_a_usuario_inexistente(tmp_path):
    ruta = tmp_path / "datos.json"
    p = plataforma_con_pareja()
    p.guardar(ruta)
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    datos["likes"].append(["A", "Z"])
    ruta.write_text(json.dumps(datos), encoding="utf-8")
    with pytest.raises(DatosInvalidos):
        Plataforma.cargar(ruta)


def test_iniciar_plataforma_sin_archivo_usa_la_demo(tmp_path):
    p = iniciar_plataforma(tmp_path / "no-existe.json")
    assert len(p.usuarios) == len(crear_datos_demo().usuarios)


def test_iniciar_plataforma_carga_los_datos_guardados(tmp_path):
    ruta = tmp_path / "usuarios.json"
    plataforma_con_pareja().guardar(ruta)
    assert set(iniciar_plataforma(ruta).usuarios) == {"A", "B"}


def test_iniciar_plataforma_aparta_un_archivo_danado(tmp_path, capsys):
    ruta = tmp_path / "usuarios.json"
    ruta.write_text("{roto", encoding="utf-8")

    p = iniciar_plataforma(ruta)

    assert len(p.usuarios) == 8
    assert not ruta.exists()
    assert (tmp_path / "usuarios.corrupto.json").exists()
    assert "Aviso" in capsys.readouterr().out
