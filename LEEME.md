# Sets de personaje con Gemini

## Preparación
1. `pip install requests pillow`
2. `copy .env.ejemplo .env` y pega tu key de aistudio.google.com/apikey en `GEMINI_API_KEY`.
3. Pon una imagen base por personaje en `bases/` (por ejemplo `F_08.png`). El nombre del archivo es su ID.
4. Opcional: en `personajes.json`, el `estilo` adapta la ropa al estilo del personaje y `escena_final` cambia la escena de la ilustración final.

## Qué genera (por personaje)
| Etapa | Comando | Resultado |
|---|---|---|
| 1 | `python personaje.py expresiones` | 5 expresiones: feliz, triste, enojo, sorpresa y amor |
| 2 | `python personaje.py atuendos` | 6 atuendos: casual, playa, invierno, verano, pijama y cita |
| 3 | `python personaje.py combinar` | cada atuendo con cada expresión (30), más el neutral de cada atuendo |
| 4 | `python personaje.py final` | una ilustración 16:9 del evento final, en la graduación bajo el árbol |
| — | `python personaje.py revisar` | una hoja de contacto por personaje en `revision/` |
| — | `python personaje.py zip` | el archivo `sprites_gemini.zip` |

Para correr todo de una vez: `python personaje.py todo`. Antes de cada etapa te muestra el costo y te pide confirmar.

**Costo:** unas 42 imágenes por personaje, cerca de US$1,7. Los 4 protagonistas salen unos US$7.

## Flujo recomendado
1. `python personaje.py expresiones --chars F_08` y revisa el resultado. Si alguna expresión no sirve, bórrala y vuelve a correr.
2. `python personaje.py atuendos --chars F_08` y revisa.
3. Corrige lo que salga mal **antes** de `combinar`, porque esa etapa usa las expresiones y atuendos como referencia.
4. `python personaje.py combinar --chars F_08`
5. `python personaje.py final --chars F_08`

## Opciones
- `--chars F_08 M_02`: procesa solo esos personajes.
- `--expr feliz amor`: solo esas expresiones.
- `--ropa playa cita`: solo esos atuendos.
- `--rehacer`: vuelve a generar aunque el archivo exista.
- `--limit 3`: hace como máximo 3 imágenes.
- `--dry-run`: muestra qué haría y cuánto costaría, sin gastar.
- `--workers 2`: hace llamadas en paralelo. Déjalo en 1 si tu cuota es baja.

Si una ejecución se corta, vuelve a correr el mismo comando: el script continúa donde quedó. Los errores quedan en `log_generacion.csv`.

## Archivos para Unity
```
salida/F_08/sprites/F_08_playa_enojo.png
salida/F_08/cg/F_08_final.png
```
