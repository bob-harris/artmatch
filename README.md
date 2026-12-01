# ArtMatch (versión consola)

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

## Qué practica este proyecto

Programación orientada a objetos (`Usuario`, `Plataforma`), conjuntos y
diccionarios, filtrado y ordenación, validación de entradas, persistencia en
JSON y tests automáticos con `pytest`.

## Cómo ejecutarlo

```bash
python artmatch.py
```

La primera vez carga 8 perfiles ficticios. Al salir se guarda `usuarios.json`
y en las siguientes ejecuciones se carga ese archivo. Desde el menú se pueden
crear perfiles nuevos, ver sugerencias, dar like y consultar los matches.

## Tests

```bash
pip install -r requirements.txt
pytest -v
```

## Privacidad

Todos los perfiles son ficticios. La orientación política, la religiosa y el
consumo de drogas son datos especialmente sensibles: son opcionales y **no se
usan en la puntuación**. Si la app se publicara con personas reales habría que
cumplir el RGPD (consentimiento explícito, derecho de borrado, etc.).

## Próximas fases

- Control de versiones con Git y GitHub.
- Base de datos SQL en lugar de un archivo JSON.
- Servidor con Django y autenticación de usuarios.
- Interfaz web (HTML, CSS y JavaScript).
- Chat entre matches, denuncias y bloqueo de perfiles.
- Distancia real entre ciudades en lugar de comparar nombres.
