"""Tests de ArtMatch. Ejecutar con:  pytest -v"""
from datetime import date

import pytest

from artmatch import (Plataforma, Usuario, afinidad, es_compatible, jaccard,
                      similitud_habito)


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


# --- usuario -----------------------------------------------------------
def test_habito_invalido_lanza_error():
    with pytest.raises(ValueError):
        hacer_usuario(bebe="siempre")


def test_ida_y_vuelta_a_diccionario():
    original = hacer_usuario("A", disciplinas={"pintura", "danza"}, altura_cm=170)
    copia = Usuario.from_dict(original.to_dict())
    assert copia.to_dict() == original.to_dict()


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


# --- plataforma --------------------------------------------------------
def plataforma_con_pareja():
    p = Plataforma()
    a, b = pareja_compatible()
    p.agregar_usuario(a)
    p.agregar_usuario(b)
    return p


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


def test_like_unilateral_no_es_match():
    p = plataforma_con_pareja()
    assert p.dar_like("A", "B") is False
    assert p.matches_de("A") == []


def test_like_mutuo_es_match():
    p = plataforma_con_pareja()
    p.dar_like("A", "B")
    assert p.dar_like("B", "A") is True
    assert p.matches_de("A") == ["B"]
    assert p.matches_de("B") == ["A"]


def test_no_se_puede_dar_like_a_incompatible():
    p = plataforma_con_pareja()
    p.usuarios["B"].busca = "amistad"
    assert p.dar_like("A", "B") is False
    assert ("A", "B") not in p.likes


def test_guardar_y_cargar(tmp_path):
    p = plataforma_con_pareja()
    p.dar_like("A", "B")
    ruta = tmp_path / "datos.json"
    p.guardar(ruta)

    q = Plataforma.cargar(ruta)
    assert set(q.usuarios) == {"A", "B"}
    assert q.likes == {("A", "B")}
    assert q.usuarios["A"].disciplinas == {"pintura"}
