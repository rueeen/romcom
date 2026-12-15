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

## Normalizar assets gratuitos

Instala las dependencias con `python -m pip install requests pillow numpy`. En el entorno de nube preparado, activa primero `source /workspace/romcom-env/bin/activate` desde el repositorio. Solo la generación real necesita `GEMINI_API_KEY` en el entorno o en `.env`.

Descomprime cada pack en `assets_crudos/<pack>/` sin cambiar sus subcarpetas. Coloca entre uno y tres sprites aprobados en `estilo_referencia/personaje_*.png`. Puedes añadir hasta dos fondos en `estilo_referencia/fondo_*.png`.

1. Ejecuta `python normalizar.py inventario`. Edita `normalizar/inventario.json`. Revisa las poses y deja una sola entrada con `canonica` e `incluir` en true por pose. Asigna un `id_destino` distinto a cada una, por ejemplo `F_09`. Si lo dejas vacío se usa `<personaje>_<pose>`. Las caras default se componen automáticamente aunque estén excluidas como salidas. Regenerar el inventario con `--rehacer` reemplaza tus cambios.
2. Prueba `python normalizar.py sprites --limit 2` y luego `python normalizar.py revisar`. Compara los pares en `normalizar/revision/` y las alturas en `todos_juntos.png`. Ajusta `normalizar/prompt_sprite.txt` si hace falta. Para repetir solo un ejemplo usa `python normalizar.py sprites --ids F_09 --rehacer`.
3. Ejecuta `python normalizar.py sprites` y vuelve a ejecutar `python normalizar.py revisar`. Por defecto se usa `--altura 1200 --lienzo 900 1350 --workers 1`. Tras aprobar los resultados, `python normalizar.py sprites --copiar-a-bases` también copia las salidas existentes a `bases/`. Sin `--rehacer` conserva los PNG de destino existentes.
4. Ejecuta `python normalizar.py fondos --limit 2`, después `python normalizar.py revisar` y finalmente `python normalizar.py fondos`. El prompt está en `normalizar/prompt_fondo.txt`. Mantén incluida la variante `Train_Day` para usarla como referencia de las demás variantes del mismo lugar. Los fondos salen a 1920×1080.
5. Ejecuta `python normalizar.py creditos`. Revisa los textos y permisos en `normalizar/CREDITOS.md` antes de distribuir los assets. La detección de licencias es orientativa.

Todos los comandos admiten `--dry-run` para simular sin escribir ni llamar a Gemini. Los lotes de generación estiman US$0,039 por imagen pendiente y piden confirmación salvo con `--si`. Al repetir, se omiten imágenes ya guardadas en `normalizar/salida/` salvo con `--rehacer`. Consulta `normalizar/log.csv` para ver el resultado por imagen. Las hojas de revisión se regeneran en cada revisión.

Ejecuta `python -B -m unittest -v test_normalizar` para probar el flujo con imágenes temporales y una API simulada sin usar créditos.
