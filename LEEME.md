# Sets de personaje con Gemini

## Preparación
1. `pip install requests pillow numpy`
2. Solo para generar con Gemini, configura `GEMINI_API_KEY` en el entorno o en un archivo local `.env`.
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

## Biblioteca de poses

Los packs de `assets_crudos/personajes/` solo sirven de referencia para la postura. Los personajes del juego salen de `bases/`. Usa IDs como `F_01` o `M_123`. El programa ignora imágenes con otros nombres y pide escribir el total al superar 300 imágenes, incluso con `--si`. Solo `--sin-tope` omite esa comprobación.

1. Ejecuta `python normalizar.py poses-extraer`. Es local y gratuito. Revisa [la hoja numerada](referencias_poses/hoja.png) y [el índice](referencias_poses/indice.md). Las copias miden como máximo 768 px de alto. Borra las referencias que descartes y, cuando termines la revisión, borra manualmente `assets_crudos/personajes/`. Volver a extraer mientras conservas los packs restaura las copias que hayas quitado.
2. En `personajes.json`, añade las referencias elegidas a las poses de cada personaje. Puedes combinar descripciones de texto y objetos como en este fragmento.

```json
{
  "poses": {
    "pulgar": "pointing at herself with her thumb, cocky grin",
    "manos_cadera": {
      "desc": "confident, slight smile",
      "ref": "referencias_poses/Abigail_hand-on-hip.png"
    }
  }
}
```

3. Ejecuta `python personaje.py poses --listar-refs` para comprobar qué archivos se usan. Con `ref`, Gemini edita la primera imagen (la postura) y reemplaza a la persona por el personaje de la segunda imagen (atuendo casual o base).
   Así se evita que los brazos de la postura original se dupliquen al aplicar la nueva. Si falta una referencia configurada, se omite esa pose. Prueba dos imágenes y revisa `salida/F_01/poses/` antes de enviar las demás.

```bash
python personaje.py poses --chars F_01 --limit 2
python personaje.py poses --chars F_01 --batch
```

Si una pose ya existe puedes repetirla con `--pose manos_cadera --rehacer`. Usa `--dry-run` para consultar las pendientes sin gastar créditos.

## Fondos locales y créditos

4. Ejecuta estos comandos para probar cinco fondos, comparar los originales y procesar el resto sin usar Gemini.

```bash
python normalizar.py fondos --local --limit 5
python normalizar.py revisar
python normalizar.py fondos --local
python normalizar.py revisar
```

El filtro lee `assets_crudos/fondos/<pack>/`, omite los fondos transparentes y guarda los PNG a 1920×1080 en `normalizar/salida/fondos/<pack>/`. Revisa `normalizar/revision/fondos.png`. Para cambiar el tratamiento ajusta `normalizar/filtro_fondo.json` y repite con `--rehacer`. OpenCV es opcional. El filtro también funciona con Pillow y NumPy.

Al añadir packs, actualiza el inventario de fondos con `python normalizar.py inventario --rehacer --resumen`. Se reemplazan las selecciones manuales de `normalizar/inventario.json`. Para redibujar fondos con Gemini, omite `--local`. Ambos modos comparten destinos y conservan las salidas existentes salvo con `--rehacer`.

Los [créditos de fondos](normalizar/CREDITOS.md) se regeneran con `python normalizar.py creditos --rehacer`. Incluye la atribución a Noraneko Games y comprueba las condiciones de los packs sin licencia adjunta antes de distribuir el juego.

## Modo batch (mitad de precio)

Conviene para lotes grandes que pueden esperar. Para probar un prompt con `--limit 2`, usa el modo normal. Como referencia, una imagen cuesta US$0,0195 en batch y US$0,039 en modo normal. El resumen estima el gasto por imágenes correctas. La tarifa efectiva depende del modelo y de la facturación de Google.

Para comprobar y recoger las poses enviadas, usa los siguientes comandos. Repite `estado` hasta que aparezca «listo».

```bash
python batch.py estado
python batch.py recoger
```

Para generar las dos fases de personajes y recoger sus resultados automáticamente, usa este comando.

```bash
python personaje.py todo --chars F_01 F_04 --batch --esperar
```

- Primero se generan expresiones y atuendos. Después se generan combinaciones, poses, eventos y finales con sus referencias disponibles. Cada modelo distinto necesita su propio trabajo. Para las hojas y el ZIP, ejecuta `python personaje.py revisar` y `python personaje.py zip`.
- `python normalizar.py fondos --batch --esperar` genera primero los fondos independientes y las versiones de día. Las variantes usan el resultado de día normalizado.
- Sin `--esperar`, recoge la primera fase y repite el comando sin `--rehacer` para enviar la segunda. Si faltan referencias, revisa los avisos y recupera las imágenes pendientes.
- `--esperar` consulta cada 60 segundos. Cambia la frecuencia con `--intervalo 120`. Ctrl+C interrumpe la espera local y puedes recoger más tarde. El trabajo puede tardar hasta 24 h, normalmente menos. **Recoge los resultados antes de 48 h**, porque los archivos de Gemini caducan.
- `--dry-run` calcula el costo de la fase sin subir archivos. `--si` evita la confirmación. En batch se ignoran `--workers` y `--pausa`. Se excluyen destinos pendientes, en curso o listos para recoger.
- Usa `python batch.py estado ID` o `python batch.py recoger ID` para un solo trabajo. Sin ID, `recoger` equivale a `recoger --todos`. Repetirlo conserva las salidas y los logs. `--rehacer` permite reemplazar archivos.
- `python batch.py reintentar ID` envía solo las solicitudes fallidas que siguen pendientes de resolver. Consulta `normalizar/log.csv` o `log_generacion.csv`. Conserva las imágenes de entrada para poder reconstruir las solicitudes.
- `python batch.py cancelar ID` solicita la cancelación en Google. Comprueba después el estado.
- Conserva la carpeta local `batch/` para gestionar los trabajos desde el mismo equipo. No se versiona. `python batch.py limpiar` vacía los PNG preparados y elimina del historial los trabajos descargados hace más de siete días.

Para probar ambos modos sin créditos, ejecuta `python -B -m unittest -v test_normalizar test_batch`.
