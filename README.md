# ArtMatch (versión consola)

[![tests](https://github.com/bob-harris/artmatch/actions/workflows/tests.yml/badge.svg)](https://github.com/bob-harris/artmatch/actions/workflows/tests.yml)

Motor de afinidad para una app de citas **exclusiva para artistas**: las personas
hacen match según las disciplinas artísticas que comparten y sus preferencias
personales. Esta primera fase es un programa de consola escrito solo con Python;
la interfaz web llegará en una fase posterior.

## Cómo funciona

El emparejamiento tiene tres pasos:

1. **Filtros duros.** Un perfil solo se considera candidato si se cumplen, en
   ambas direcciones: interés mutuo por el género del otro, rangos de edad,
   mismo tipo de búsqueda, misma postura sobre relaciones abiertas, hijos no
   incompatibles y al menos un idioma en común.
2. **Puntuación de afinidad (0-100).** Entre los candidatos compatibles se
   puntúan las disciplinas compartidas (60), los idiomas (15), los hábitos de
   beber y fumar (15) y la ciudad (10). Las disciplinas e idiomas se miden con el
   índice de Jaccard: elementos compartidos entre elementos distintos en total.
3. **Likes y matches.** Si A le da like a B y B a A, hay match.

## Ejemplo de uso

```text
$ python artmatch.py

=== ArtMatch ===
1) Entrar como usuario  2) Crear perfil  3) Listar usuarios  4) Guardar  0) Guardar y salir
> 1
¿Quién eres? Lucía
[Lucía] 1) Ver sugerencias  2) Dar like  3) Ver matches  0) Volver
> 1
   70 pts  Hugo (29, Madrid) - cómic, ilustración, pintura
   61 pts  Mateo (33, Madrid) - escultura, fotografía, pintura
   42 pts  Dani (32, Valencia) - cine, fotografía, guion
   19 pts  Iván (36, Sevilla) - cine, música, producción musical
```

(Salida real con los datos de ejemplo en diciembre de 2026; las edades cambian
con el tiempo.)

## Qué practica este proyecto

Programación orientada a objetos (`Usuario`, `Plataforma`), conjuntos y
diccionarios, filtrado y ordenación, **validación en el modelo** (no solo en el
menú), persistencia en JSON con escritura atómica, tests automáticos con
`pytest` e integración continua con GitHub Actions.

## Estructura

| Archivo | Contenido |
| --- | --- |
| `artmatch.py` | Modelo de datos, lógica de afinidad, persistencia y consola |
| `test_artmatch.py` | Tests de la lógica, validación y persistencia |
| `pyproject.toml` | Metadatos del paquete y configuración de `pytest` |
| `requirements.txt` | Dependencias de desarrollo (`pytest`) |
| `LICENSE` | Licencia MIT |
| `.github/workflows/tests.yml` | CI: ejecuta los tests en Python 3.10, 3.11 y 3.12 |

## Cómo ejecutarlo

Requiere Python 3.10 o superior.

```bash
python artmatch.py
```

La primera vez carga 8 perfiles ficticios. Al salir se guarda `usuarios.json`
y en las siguientes ejecuciones se carga ese archivo. Desde el menú se pueden
crear perfiles nuevos, ver sugerencias, dar like y consultar los matches.

Si `usuarios.json` está dañado o no tiene el formato esperado, el programa lo
aparta como `usuarios.corrupto.json`, avisa y arranca con los datos de ejemplo
para no bloquearse.

## Tests

```bash
pip install -r requirements.txt
pytest -v
```

La integración continua ejecuta la misma orden en cada `push` y en cada pull
request.

## Privacidad

Todos los perfiles son ficticios. **Solo se recogen los datos que se usan** en
los filtros o en la puntuación: no se piden altura, estado civil ni consumo de
drogas. La orientación política y la religiosa son opcionales y **no se usan en
la puntuación**. `usuarios.json` está en `.gitignore`, así que los datos locales
nunca se suben al repositorio. Si la app se publicara con personas reales habría
que cumplir el RGPD (consentimiento explícito, derecho de borrado, etc.).

## Decisiones de diseño

- Los filtros duros son **simétricos**: si cualquiera de los dos perfiles no
  encaja, no hay candidato.
- `dar_like` devuelve un `ResultadoLike` (`MATCH`, `LIKE`, `INCOMPATIBLE` o
  `NO_EXISTE`) en lugar de un booleano, para no confundir un error con "like
  registrado sin match".
- `guardar` escribe primero en un archivo temporal y luego lo renombra con
  `os.replace`: un corte a mitad de escritura no deja el JSON truncado.
- `cargar` valida el esquema completo (claves, tipos, perfiles y que los likes
  apunten a usuarios existentes) y lanza `DatosInvalidos` si algo no cuadra.

## Próximas fases

- Base de datos SQL en lugar de un archivo JSON.
- Servidor con Django y autenticación de usuarios.
- Interfaz web (HTML, CSS y JavaScript).
- Chat entre matches, denuncias y bloqueo de perfiles.
- Distancia real entre ciudades en lugar de comparar nombres.
- Recuperar "¿tienes hijos?" como preferencia mutua si el producto la necesita.

## Licencia

Distribuido bajo la licencia MIT. Consulta el archivo [`LICENSE`](LICENSE).
