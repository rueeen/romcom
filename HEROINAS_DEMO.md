# Heroínas de la demo · ruta masculina

**Ambientación:** Universidad de Shiomi, en una ciudad costera ficticia de Japón. Año académico desde abril. El protagonista es un chico de primer año (nombre libre). Las cuatro son adultas (19 a 21 años).

Las inspiraciones son solo de arquetipo; nombres, historias y diseños son originales.

## Red de relaciones

- **Akane ↔ Kotone:** roommates. Akane es la hermana mayor protectora; Kotone es la única que la ve llorar.
- **Kotone → Shizuku:** comparten el Club de Arte. Kotone la admira en silencio.
- **Shizuku ↔ Sayo:** se sientan juntas en la biblioteca sin hablar y se entienden perfecto.
- **Sayo ↔ Akane:** chocan ("demasiado ruido" contra "demasiado drama"), pero se respetan.
- Lo que haces con una repercute en su vínculo: hacer llorar a Kotone baja la química con Akane, y viceversa.

## Calendario de la demo (12 semanas, abril a julio)

| Semana | Evento |
|---|---|
| 1 | Ceremonia de ingreso bajo los cerezos (tutorial y creación de personaje) |
| 2 | Feria de clubes: eliges agrupación (Música Ligera, Arte o Literatura) |
| 4 | Golden Week: salida libre de 3 días |
| 6 | Primeros exámenes (prueba de Académico) |
| 8 | Temporada de lluvias: tocata de Rust Halo en Starling |
| 10 | Exposición de estudiantes del Taller de Pintura |
| 12 | Festival de Tanabata (cumpleaños de Akane, yukata) y fin de la demo |

## F_01 · Akane Kurosawa ("Akane")

*Arquetipo: Vocalista punk, independiente y feroz, que esconde un miedo enorme al abandono.*

- **Edad / cumpleaños:** 21 · 7 de julio (Tanabata)
- **Carrera / club:** Música Popular, 3er año · Club de Música Ligera · vocalista de la banda Rust Halo
- **Dónde la conoces:** Club de Música Ligera (`club==musica || (met:F_04 && aff:F_04>=20)`)
- **Apariencia:** Pelo rojo corto y desordenado, ojos rojos, lunar bajo el ojo, piercings en la oreja, chaqueta de cuero con tachas, polera rota y jeans gastados con cadena.

**Historia.** Su madre la dejó con su abuela en un pueblo pesquero de Tohoku cuando tenía 4 años. Creció cantando en el karaoke del bar de su tía, se escapó a los 18 con una guitarra prestada y llegó a Shiomi con lo puesto. Entró a la universidad con una beca de música que puede perder si no aprueba teoría. Vive con Kotone (F_04) desde que se conocieron peleando por el mismo departamento.

- **Lo que muestra:** Segura, ruidosa, provocadora; nunca pide ayuda y le habla a todos como si les estuviera haciendo un favor.
- **Lo que esconde:** Le aterra que la gente que quiere se vaya. Por eso se va ella primero.
- **Cómo demuestra cariño:** Te protege como a su banda: te defiende a gritos, te roba la chaqueta y aparece en tu puerta a las 3 de la mañana con comida de konbini.
- **Qué le molesta:** Que la traten como frágil, las promesas que no se cumplen y que la comparen con su madre.
- **Humor:** Sarcasmo rápido, apodos, y se ríe a carcajadas de sus propios desastres.
- **Voz (para Ink):** Directa, tutea desde el minuto uno, te dice "chico nuevo" hasta el evento de 40. Nunca dice "te quiero": dice "no te vayas".
- **Valora:** Creatividad y Social
- **Citas favoritas:** Live house Starling, karaoke, playa de Shiomi de noche
- **Regalo ideal:** Púas, un llavero de estrella (por Tanabata) · **Regalo que odia:** Flores ("se mueren, como todo")
- **Vínculo:** Roommate de Kotone (F_04): la defiende como hermana mayor. Si haces llorar a Kotone, Akane -10.

**Cómo cambia su forma de hablarte**

| Química | Línea |
|---|---|
| Química 0-20 | ¿Vas a quedarte mirando o vas a cargar el amplificador, chico nuevo? |
| Química 20-40 | No me sigas. ...Bueno, ya que estás aquí, sostenme el micrófono. |
| Química 40-60 | Si te subes a primera fila, canto mejor. No es un cumplido, es un dato. |
| Química 60-80 | No me mires así. Si me tienes lástima, te bajo del escenario. |
| Química 80+ | Prométeme algo. No, mejor no prometas. Solo quédate. |

**Eventos de química**

| Knot | Evento | Lugar | Condición extra | Qué pasa |
|---|---|---|---|---|
| `F_01_q20` | El amplificador | Club de Música Ligera | — | Te pide (te ordena) cargar un amplificador a la sala. Si te quejas, se ríe; si no dices nada, te llama "mula" con cariño. |
| `F_01_q40` | Ensayo a puerta cerrada | Sala de ensayo | `stat:creatividad>=30` | Te muestra una canción que escribió sobre su madre y que nunca canta. Te pide que le digas si es basura. Ser honesto sube más que halagar. |
| `F_01_q60` | La beca y la banda | Live house Starling | — | La baterista deja Rust Halo la misma semana en que Akane reprueba teoría. Rompe su guitarra en la vereda. Opción A (Académico): la ayudas a estudiar y salva la beca. Opción B (Creatividad): tocas con ella y salvan la banda. |
| `F_01_q80` | Tanabata en el escenario | Festival de Tanabata | `stat:social>=45` | Canta en el escenario del festival, en su cumpleaños. Su papelito de deseos dice tu nombre. |
| `F_01_final` | La última canción | Azotea de la facultad | `aff:F_01>=90` | Después de su concierto de graduación, salta a abrazarte riendo y llorando: "No te vayas". |
| `F_01_celos` | Desaparece | Departamento | — | Si pasas 4 semanas sin verla, deja de contestar y Kotone te cuenta que no ha salido de su pieza (Kotone -3). |

**Sprites de esta base**

| Tipo | Archivos |
|---|---|
| Expresiones | feliz, triste, enojo, sorpresa, amor, grito, vulnerable |
| Atuendos | casual, playa, invierno, verano, pijama, cita, yukata, escenario |
| Atuendo × expresión | casual, cita, yukata, escenario con las 7 expresiones |
| Poses con actitud | microfono, pulgar, celosa |
| Ilustraciones (CG) | q80 y final |

Total: unas 48 imágenes (~US$1.92).

## F_04 · Kotone Mizuhara ("Koto")

*Arquetipo: Chica callada y de pocas palabras, con autoestima baja, que siempre se compara con sus hermanas y esconde una pasión muy específica.*

- **Edad / cumpleaños:** 19 · 22 de febrero (Día del Gato)
- **Carrera / club:** Diseño e Ilustración, 1er año · Club de Arte · sección manga
- **Dónde la conoces:** Club de Arte o en el departamento de Akane (`club==arte || (met:F_01 && aff:F_01>=20)`)
- **Apariencia:** Bob rubio con flequillo recto, ojos azules, audífonos con orejas de zorro, hoodie pastel enorme con pines, falda plisada.

**Historia.** Es la del medio de trillizas idénticas; sus hermanas son la popular y la brillante, y ella es "la otra". Desde niña se refugió en los yokai del santuario Inari que estaba detrás de su casa: dibuja zorros, espíritus y leyendas en cuadernos que nadie ve. Entró a Diseño en contra de su familia, que quería que estudiara Contabilidad, y vive con Akane porque fue la única que no le preguntó cuál de las tres era.

- **Lo que muestra:** Inexpresiva, habla en voz baja y monótona, contesta con monosílabos y se esconde tras los audífonos.
- **Lo que esconde:** Cree que es la versión fallada de sus hermanas. En su cabeza tiene un mundo enorme de leyendas que se muere por compartir.
- **Cómo demuestra cariño:** No lo dice: lo dibuja. Empieza a aparecer un zorrito que se parece a ti en todos sus cuadernos. Te guarda el último pan de melón.
- **Qué le molesta:** Que la confundan con sus hermanas, que se burlen de los yokai y la gente ruidosa (excepto Akane).
- **Humor:** Seco, inexpresivo; dice cosas muy graciosas sin cambiar la cara.
- **Voz (para Ink):** Frases cortas con pausas ("..."). Usa datos de folclor como forma de hablar de sí misma. Te llama por tu apellido hasta el evento de 60.
- **Valora:** Creatividad y Apariencia (que te arregles para ella le importa más de lo que admite)
- **Citas favoritas:** Santuario Inari, librería de manga, café de gatos
- **Regalo ideal:** Libros de yokai antiguos, soda de yuzu · **Regalo que odia:** Cualquier cosa que también le regalaron a sus hermanas
- **Vínculo:** Roommate de Akane (F_01). Sus hermanas trillizas aparecen como personajes secundarios.

**Cómo cambia su forma de hablarte**

| Química | Línea |
|---|---|
| Química 0-20 | ...¿Sí? No, no soy la de Contabilidad. Esa es mi hermana. |
| Química 20-40 | Los kitsune tienen hasta nueve colas. Yo... tengo una. Metafóricamente. |
| Química 40-60 | ...Te hice un dibujo. No lo mires todavía. Ahora sí. No, espera. |
| Química 60-80 | Mis hermanas son mejores en todo. ...¿Por qué me miras a mí? |
| Química 80+ | Si tú me reconoces entre las tres... entonces existo un poquito más. |

**Eventos de química**

| Knot | Evento | Lugar | Condición extra | Qué pasa |
|---|---|---|---|---|
| `F_04_q20` | ¿Cuál de las tres? | Patio de la facultad | — | La confundes con una de sus hermanas. Si al día siguiente la reconoces por el dibujo de zorro de su cuaderno, se queda mirándote en silencio diez segundos. |
| `F_04_q40` | El santuario Inari | Santuario Inari | `stat:creatividad>=30` | Te muestra el santuario de su infancia y te cuenta la leyenda del zorro que eligió a una humana. Habla durante una hora sin parar y luego se muere de vergüenza. |
| `F_04_q60` | Las trillizas | Visita familiar | — | Sus hermanas vienen a Shiomi y su madre insiste en que se cambie a Contabilidad. Opción A (Apariencia/Social): te presentas a su familia y la defiendes. Opción B (Creatividad): la ayudas a terminar su cómic para el concurso como prueba. |
| `F_04_q80` | El cómic | Feria de manga | `stat:creatividad>=50` | Su cómic sobre un zorro que busca a quien lo reconozca gana el premio. El protagonista del cómic eres tú. |
| `F_04_final` | El zorro y la lámpara | Santuario Inari de noche | `aff:F_04>=90` | Entre los torii iluminados se quita los audífonos y te dice lo que siente con su propia voz. |
| `F_04_celos` | Huelga de silencio | Departamento | — | Si la ignoras 4 semanas, se pone los audífonos y no te habla. Akane te encara (Akane -5). |

**Sprites de esta base**

| Tipo | Archivos |
|---|---|
| Expresiones | feliz, triste, enojo, sorpresa, amor, inexpresiva, orgullo |
| Atuendos | casual, playa, invierno, verano, pijama, cita, yukata, santuario |
| Atuendo × expresión | casual, cita, yukata, santuario con las 7 expresiones |
| Poses con actitud | audifonos, cuaderno, zorro |
| Ilustraciones (CG) | q80 y final |

Total: unas 48 imágenes (~US$1.92).

## F_07 · Shizuku Amane ("Shizuku")

*Arquetipo: Chica misteriosa, distante y casi sin emociones, que obedece lo que le piden y no sabe qué quiere ella misma.*

- **Edad / cumpleaños:** 20 · 30 de marzo
- **Carrera / club:** Bellas Artes (pintura), 2do año · Taller de Pintura
- **Dónde la conoces:** Taller de Pintura (Club de Arte) (`club==arte && stat:creatividad>=15`)
- **Apariencia:** Pelo rubio pálido con raya al medio y dos trenzas largas, ojos verdes, piel muy clara, camisa de lino con manchas de pintura, overol, lápiz tras la oreja.

**Historia.** Hija única del pintor Kenji Amane, famoso por retratar siempre a la misma modelo: ella. Desde los 6 años posó horas sin moverse y aprendió a pintar copiando sus cuadros. Su padre decide qué estudia, qué pinta y a quién ve. Los profesores dicen que su técnica es perfecta y que sus cuadros están "vacíos". Ella no entiende qué significa eso.

- **Lo que muestra:** Callada, literal, sin expresión. Responde preguntas con otras preguntas y se queda mirando cosas durante minutos.
- **Lo que esconde:** Nunca le preguntaron qué quería, así que no sabe si quiere algo. Cuando siente algo, no tiene palabras para nombrarlo.
- **Cómo demuestra cariño:** Te observa. Empieza a pintarte sin que se lo pidan; es la primera cosa que hace por decisión propia. Su primera sonrisa es para ti.
- **Qué le molesta:** No se molesta... hasta que alguien toca sus cuadros. Ahí descubre que puede enojarse.
- **Humor:** Involuntario: toma todo literal ("¿Romper el hielo? No hay hielo.").
- **Voz (para Ink):** Muy pocas palabras, sin exclamaciones, preguntas sobre emociones como si fueran fenómenos científicos. Usa "usted" hasta el evento de 60.
- **Valora:** Creatividad (y que le preguntes su opinión: cada vez que lo haces, +2)
- **Citas favoritas:** Playa de Shiomi al amanecer, museo de arte, acuario
- **Regalo ideal:** Pinceles, un color de pintura que ella no tenga · **Regalo que odia:** Cosas que "le quedarían bien" según otros
- **Vínculo:** Su padre controla su vida. Comparte taller con Kotone (F_04), que la admira en silencio.

**Cómo cambia su forma de hablarte**

| Química | Línea |
|---|---|
| Química 0-20 | Mi padre dice que hoy pinto naturaleza muerta. Así que pinto naturaleza muerta. |
| Química 20-40 | ¿Por qué sonríe cuando me ve? ...No es una queja. Es una pregunta. |
| Química 40-60 | Hoy no pinté lo que él dijo. Pinté el mar. No sé por qué. |
| Química 60-80 | Cuando usted se va, el taller se ve más grande. ¿Eso es extrañar? |
| Química 80+ | Creo que esto es... estar feliz. Quiero recordarlo. ¿Puedo pintarlo? |

**Eventos de química**

| Knot | Evento | Lugar | Condición extra | Qué pasa |
|---|---|---|---|---|
| `F_07_q20` | Naturaleza muerta | Taller de Pintura | — | La ves pintar una manzana durante tres horas. Le preguntas si le gusta pintar. Se queda en silencio y dice: "Nadie me lo había preguntado". |
| `F_07_q40` | El mar a las 5 a.m. | Playa de Shiomi | `stat:creatividad>=35` | Te pide que la acompañes a ver el amanecer porque "quiere ver un color". Es la primera vez que dice "quiero". |
| `F_07_q60` | El cuadro de su padre | Exposición de Kenji Amane | — | Su padre expone un cuadro de ella sin permiso y le prohíbe verte. Opción A (Social): la animas a hablar con él. Opción B (Creatividad): la ayudas a pintar su propio cuadro para la muestra de estudiantes. |
| `F_07_q80` | Su primer cuadro | Muestra de estudiantes | `stat:creatividad>=50` | Expone su primer cuadro hecho por decisión propia: eres tú en la playa al amanecer. Sonríe por primera vez frente a todos. |
| `F_07_final` | Pintar la felicidad | Taller al atardecer | `aff:F_07>=90` | Te pinta la mejilla con el dedo, se ríe en voz alta por primera vez y te abraza. |
| `F_07_celos` | Vuelve a ser modelo | Taller | — | Si la descuidas, vuelve a posar para su padre y dice "usted" otra vez (química -5). |

**Sprites de esta base**

| Tipo | Archivos |
|---|---|
| Expresiones | feliz, triste, enojo, sorpresa, amor, vacia, primera_sonrisa |
| Atuendos | casual, playa, invierno, verano, pijama, cita, yukata, modelo |
| Atuendo × expresión | casual, cita, yukata, modelo con las 7 expresiones |
| Poses con actitud | marco, pincel, sonrisa |
| Ilustraciones (CG) | q80 y final |

Total: unas 48 imágenes (~US$1.92).

## F_08 · Sayo Kurokawa ("Sayo")

*Arquetipo: Gótica sarcástica e inexpresiva que reprime sus emociones porque teme lo que pasaría si las suelta, con un lado tierno secreto.*

- **Edad / cumpleaños:** 21 · 13 de noviembre
- **Carrera / club:** Literatura, 3er año · Club de Literatura · club de lectura de terror
- **Dónde la conoces:** Club de Literatura (`club==literatura`)
- **Apariencia:** Bob plateado con flequillo, ojos rojos, piel muy pálida, blusa negra de encaje con cuello alto, corsé negro, gargantillas, joyas de luna y rosas, labial ciruela, cárdigan negro con capucha.

**Historia.** Su padre es un líder carismático y violento del que ella y su madre huyeron cuando tenía 12 años. Desde entonces cree que lleva "algo de él" dentro: cuando se enoja de verdad, rompe cosas sin darse cuenta. Medita cada mañana en el templo de su abuela y escribe historias de terror para sacar lo oscuro. Su secreto mejor guardado: colecciona peluches de una serie de chicas mágicas para niñas.

- **Lo que muestra:** Fría, sarcástica, inexpresiva; contesta con ironía y mira a todos como si fueran ruido.
- **Lo que esconde:** Siente todo muy fuerte. Teme que, si se abre, se convierta en su padre.
- **Cómo demuestra cariño:** Te deja leer lo que escribe, se sienta a tu lado en silencio y, cuando confía del todo, te muestra su colección de peluches.
- **Qué le molesta:** El ruido, la gente que finge alegría, las preguntas sobre su familia y que la llamen "dark" como moda.
- **Humor:** Muy negro y muy seco. Se ríe por dentro ("eso fue gracioso. Me estoy riendo. Por dentro").
- **Voz (para Ink):** Frases cortas, sin exclamaciones, tono plano. Cuando se emociona, se queda callada y cambia de tema.
- **Valora:** Académico (y la honestidad: mentirle es -5 aunque sea para ser amable)
- **Citas favoritas:** Librería de viejo, cine de terror, templo de su abuela al amanecer
- **Regalo ideal:** Novelas de terror, una vela negra, (en secreto) un peluche de chica mágica · **Regalo que odia:** Cosas rosadas en público
- **Vínculo:** Comparte biblioteca con Shizuku (F_07): las dos se entienden sin hablar.

**Cómo cambia su forma de hablarte**

| Química | Línea |
|---|---|
| Química 0-20 | No. ...Eso era la respuesta a lo que ibas a preguntar. |
| Química 20-40 | Tu presencia es tolerable. No lo arruines. |
| Química 40-60 | Escribí un cuento. Muere todo el mundo. Te gustará. |
| Química 60-80 | Si me ves perder el control... no te acerques. Por favor. |
| Química 80+ | Me haces sentir cosas. Es muy molesto. No te vayas. |

**Eventos de química**

| Knot | Evento | Lugar | Condición extra | Qué pasa |
|---|---|---|---|---|
| `F_08_q20` | Lectura obligatoria | Club de Literatura | — | Te asigna una novela de terror "para ver si sirves". Si la terminas y le das tu opinión honesta, te aprueba con un "aceptable". |
| `F_08_q40` | Cine de terror | Cine | `stat:academico>=30` | Se ríe en las escenas de miedo y te toma la mano en las románticas. Niega ambas cosas. |
| `F_08_q60` | El regreso del padre | Templo de su abuela | — | Su padre aparece en Shiomi. Pierde el control y rompe una lámpara del templo. Opción A (Académico): la ayudas a escribir lo que siente en vez de reprimirlo. Opción B (Social): te quedas a su lado sin decir nada mientras medita. |
| `F_08_q80` | Lectura en voz alta | Feria del libro | `stat:academico>=50` | Lee en público su cuento más personal y te busca con la mirada antes de cada página. |
| `F_08_final` | La colección secreta | Su departamento de noche | `aff:F_08>=90` | Te muestra su colección de peluches, se ríe de verdad por primera vez y te abraza por la espalda. |
| `F_08_celos` | Subrayados | Club de Literatura | — | Si la descuidas, te presta un libro con frases sobre traición subrayadas y te dice "aceptable" en vez de tu nombre (química -5). |

**Sprites de esta base**

| Tipo | Archivos |
|---|---|
| Expresiones | feliz, triste, enojo, sorpresa, amor, sarcasmo, descontrol |
| Atuendos | casual, playa, invierno, verano, pijama, cita, yukata, templo |
| Atuendo × expresión | casual, cita, yukata, templo con las 7 expresiones |
| Poses con actitud | libro, capucha, meditacion |
| Ilustraciones (CG) | q80 y final |

Total: unas 48 imágenes (~US$1.92).

## Orden de generación recomendado (por heroína)

```
python personaje.py expresiones --chars F_01
python personaje.py atuendos --chars F_01
python personaje.py revisar          (corrige lo malo antes de seguir)
python personaje.py combinar --chars F_01
python personaje.py poses --chars F_01
python personaje.py eventos --chars F_01
python personaje.py final --chars F_01
```

Las cuatro completas son unas 192 imágenes (~US$8). Si el presupuesto es corto, haz primero expresiones, atuendos y poses de las cuatro (~US$3) y deja combinar y las CG para después.