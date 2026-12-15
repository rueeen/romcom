# Semana 3 · Contenido de la demo

**Alcance de la demo:** primer semestre (12 semanas, abril a julio) en la Universidad de Shiomi (Japón ficticio), ruta masculina, 4 heroínas y 3 agrupaciones (Música Ligera, Arte, Literatura).

| ID | Nombre | Arquetipo | Dónde se conoce | Condición |
|---|---|---|---|---|
| F_01 | Akane Kurosawa | Vocalista punk que teme el abandono | Club de Música Ligera | `club==musica \|\| (met:F_04 && aff:F_04>=20)` |
| F_04 | Kotone Mizuhara | Callada, trilliza "del medio", ama los yokai | Club de Arte o departamento de Akane | `club==arte \|\| (met:F_01 && aff:F_01>=20)` |
| F_07 | Shizuku Amane | Pintora distante que no sabe qué quiere | Taller de Pintura | `club==arte && stat:creatividad>=15` |
| F_08 | Sayo Kurokawa | Gótica sarcástica que reprime sus emociones | Club de Literatura | `club==literatura` |

Las fichas completas (historia, voz por nivel de química, eventos y sprites) están en **HEROINAS_DEMO.md**, y los eventos listos para importar en **eventos_demo.json**.

## Calendario de la demo
| Semana | Evento |
|---|---|
| 1 | Ceremonia de ingreso bajo los cerezos (tutorial) |
| 2 | Feria de clubes |
| 4 | Golden Week |
| 6 | Primeros exámenes |
| 8 | Tocata de Rust Halo en el live house Starling |
| 10 | Exposición del Taller de Pintura |
| 12 | Festival de Tanabata (cumpleaños de Akane) y fin de la demo |

Cada heroína tiene: presentación, eventos de química q20, q40 y q60 (los q80 y final quedan para el juego completo), evento de celos y una escena de cierre de semestre según su química.

## Fichas de voz
Usa la sección de cada heroína en **HEROINAS_DEMO.md** (cómo habla, frases de muestra, gesto, qué teme y qué quiere). Es la referencia para escribir y para pedir borradores.

## Prompt para generar borradores de diálogo (Claude, Gemini o Grok)
```
Escribe en formato Ink, siguiendo esta convención: [pega la sección "Convención de Ink" de semana2_dialogos.md].
Personaje: [ficha de voz]. Escena: [knot y situación]. Semana: [n]. Afinidad requerida: [x].
Requisitos: 15-25 líneas, 2 momentos de elección con 2-3 opciones cada uno que muevan la afinidad entre -2 y +5,
tags de expresión en cada cambio emocional, español de Chile neutro, el protagonista sin género fijo (usa [g:raiz] cuando haga falta),
coqueteo sutil solo si la afinidad es >= 40, contenido apto para todo público adulto, sin escenas sexuales.
```
Revisa y reescribe cada borrador con tu voz. La IA te da la estructura; el tono final lo pones tú.

---

## Prompt 3.1 · Datos de la demo (Codex)
```
Lee AGENTS.md, semana3_contenido.md y HEROINAS_DEMO.md. Crea los assets en Data/: los 4 CharacterData de la tabla (romanceables con protagonista Hombre por ahora), 
los EventData del calendario (con semanas, condiciones e inkKnot) y los eventos de afinidad de cada personaje (aff:ID>=20/40/60).
Crea Ink/demo.ink, que incluya un archivo .ink por personaje y uno de eventos generales, con knots vacíos que solo tengan un TODO y la línea de presentación.
Valida que todos los inkKnot referenciados existan en el .ink compilado (un test EditMode que recorra todos los EventData y CharacterData).
```

## Prompt 3.2 · Explorar y citas
```
Lee AGENTS.md. Agrega al bloque de fin de semana:
- Explorar: el jugador elige un lugar (Plaza, Biblioteca, Playa, Centro); cada lugar tiene una lista de encuentros posibles con condición, y se reproduce uno al azar entre los válidos.
- Cita: solo con personajes conocidos con afinidad >= 30; el jugador elige lugar y personaje, y el resultado depende de si el lugar coincide con los gustos del personaje (lista de lugares favoritos en CharacterData). Reproduce el knot {ID}_cita_{lugar} o uno genérico.
Tests de selección de encuentros y del resultado de una cita.
```

## Prompt 3.3 · Química, celos y red de amistades (Codex)
```
Lee AGENTS.md, HEROINAS_DEMO.md, IDENTIDADES.md (sección "Sistema de química") y eventos_demo.json.
- Crea un importador de editor (menú Campus/Importar eventos) que lea eventos_demo.json y cree o actualice los EventData en Data/Events (id, condición, semana_min, semana_max, inkKnot, único, cg).
- Agrega a CharacterData un campo "vinculoId" (el personaje amigo) y complétalo según IDENTIDADES.md.
- En Scripts/Social crea SocialService: registra la última semana de interacción con cada personaje conocido; al cerrar la semana activa la bandera {ID}_olvidado si pasaron 4 semanas sin interactuar, y la limpia al volver a verlo.
- Función externa de Ink aff_vinculo(id, delta): aplica el delta a la química del vínculo de ese personaje.
- Si un EventData tiene cg, la escena Dialogue lo muestra a pantalla completa con la tag "# cg:{nombre}" (carga desde Resources/CG/).
Tests: activación y limpieza de _olvidado, importación de 2 eventos de ejemplo y aff_vinculo.
```
