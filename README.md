# Guionlisys

Busca historias reales y de nicho (conspiraciones con documentos, privacidad, submundos, misterios, repos), escribe el guion del reel con su pie de Instagram y aprende de cómo
les fue a los que ya publicaste. También trabaja con un texto o una imagen que le pases.

[![Descargar Guionlisys.exe](https://img.shields.io/badge/Descargar-Guionlisys.exe-2f6feb?style=for-the-badge&logo=windows)](https://github.com/intidie/guionlisys/releases/latest/download/Guionlisys.exe)

![La ventana de Guionlisys con dos ideas](assets/captura.png)

## Empezar

1. Descarga `Guionlisys.exe` y ábrelo. Es un solo archivo para Windows 10/11 de 64 bits; no hay que instalar nada. Si sale
   *SmartScreen*: **Más información → Ejecutar de todas formas** (el programa no está firmado).
2. En **Ajustes**, pega una clave de [Gemini](https://aistudio.google.com/apikey) o de
   [Groq](https://console.groq.com/keys). Las dos tienen nivel gratuito, con límite de uso. **Probar** te dice si sirve.
3. Pulsa **Búscame temas** (tarda hasta un minuto). O escribe algo que viste, arrastra o pega (Ctrl+V) una imagen, y
   pulsa **Dame ideas**.
4. Pulsa **Crear guion** en la idea que te guste, o **Escribir el guion** para ir directo desde tu texto o imagen.

El menú de la izquierda sigue el orden del trabajo: **Crear** (Ideas, Tier lists, En persona, Guiones), **Medir** (En vivo, Reels, Estadísticas, Pronóstico) y **Mejorar**
(Estrategias, Lo aprendido).

## Los guiones

Crear uno tarda de medio minuto a dos, según lo cargadas que estén las IA gratuitas. El programa:

1. **Investiga**: lee el artículo de la idea y busca en la web (con la clave de Groq; si falla, con la de Claude).
2. **Escribe** tres versiones a la vez y se queda con la mejor, según [`guion.md`](guion.md): cerca de un minuto (o menos de 30 segundos, si lo eliges), gancho de 10, voz de parcero con malicia y groserías, pistas visuales entre
   `[ ]`, pregunta que divide y pie con palabras de búsqueda. Le pasa también tus mejores y peores reels.
3. **Revisa** con reglas fijas (duración, gancho, cifras que no están en las fuentes, frases de robot, hashtags, cebo que
   Instagram castiga) y con otra IA, que busca afirmaciones sin respaldo. Lo que falla se corrige hasta dos veces.

Con **Tono de los guiones** eliges Humor, Grosero, Serio o Ultra serio. En Auto lo decide la IA según el tema. Grosero es Humor sin pelos en la lengua (en deiLafe
se abre como Humor), y es el que usan siempre las ideas de Vendehumos, salvo que elijas Ultra serio. La marca solo
se nombra con las frases de "Firma de la marca" de `guion.md`: si la IA escribe otra, el programa la cambia.

En **Guiones** queda cada uno con sus fuentes, otros ganchos (con **Usar** cambias el del guion) y qué dicen tus números sobre reels parecidos. Eso es
una pista sacada de lo que ya publicaste, no una garantía. Cuando lo publiques, Guionlisys sabrá con qué gancho lo grabaste y
cuánta gente retuvo. Lo que no se pudo corregir sale como "Revisa": **lee el guion y sus
fuentes antes de grabarlo**.

Al terminar se abre deiLafe (el programa que hace los videos) con el guion puesto, si está instalado (busca su acceso directo). Se
puede apagar en **Guiones**. Con **Ajustes → Editar mi voz** cambias cómo escribe.

### Mito y realidad

En Privacidad y en Repos el gancho exagera a propósito («Con esto cualquiera desbloquea su celular») y el guion cuenta la realidad antes de la mitad. Otra IA revisa
que el mito quede aclarado. Esos guiones no entran en la estrategia que se esté probando, porque no podrían cumplirla.

### Tier lists

En **Tier lists** eliges un tema o escribes el tuyo. El programa busca casos reales en la web y en Wikipedia, lee la fuente de cada uno y escribe el guion con
cinco, de D a S. En **Guiones** sale con su tablero. De las personas se critica lo que hicieron, con fuente; nunca su cuerpo ni su salud.

Al abrirlo en deiLafe (o con **Copiar guion**) lleva una marca al terminar cada caso, como `[tier: D nombre]`. Ahí el video saca el tablero dos segundos y la imagen
de ese caso cae en su puesto.

### En persona

Ideas para los videos que grabas tú, hablando a la cámara: qué decir, dónde pararte, qué prueba mostrar y qué preparar antes. Donde falta un dato tuyo deja el hueco para que lo
pongas: no inventa lo que te pasó ni a quién le pasó.

### Marcas para deiLafe

Los demás guiones llevan `[golpe: palabra]` detrás de dos a cuatro palabras fuertes: ahí deiLafe las pone enormes, a toda la pantalla.

**Generar más temas** suma otros a la lista, sin quitar los que ya están. **☆ Premiar** sube un tema y hace que los próximos se le parezcan; **Eliminar** lo quita y hace que
la IA evite ese estilo (justo después sale **Deshacer eliminar**). También cuentan los temas con los que ya hiciste guion.

**Copiar prompt** es la alternativa: deja la idea lista para la skill `reel-guionista` de Claude, que está en [`skill/`](skill/).

## Cómo aprende

No se entrena ningún modelo: antes de cada guion, la IA lee una libreta de lecciones que sale de cinco sitios.

- **Lo que corriges en deiLafe**: compara el guion que te dio con el que usaste y saca la regla.
- **Lo que le dices**: en cada guion, "¿Qué no te gustó?". Queda como regla fija y manda sobre las demás.
- **Los guiones que te encantaron**: con **☆ Me encantó**, en Guiones, la IA lo lee antes de escribir los siguientes para llevar la historia igual.
- **Los fallos que repite** en sus primeros borradores.
- **Tus números de Instagram**: qué parte falló en cada reel, frente a lo normal tuyo. El gancho (cuántos pasan de los 3 segundos), la
  historia (cuánto ven los que se quedaron) o el tema (cuántos lo comparten o guardan).

En **Lo aprendido** ves las reglas, añades y borras.

### Ideas premiadas

Con **☆ Premiar** una idea se queda anclada arriba y las próximas búsquedas traen más de ese estilo. **Desanclar** la baja sin olvidar el premio.

### Qué reel salió de cada guion

Lo reconoce solo. Mientras haya guiones sin publicar, mira cada 15 minutos si subiste un reel, escucha lo que dice y lo compara con el guion, aunque le
cambies el pie. Para eso Groq pasa a texto el video ya publicado (gratis, con la misma clave). Sin clave de Groq se guía por el pie. Si se
equivoca, sepáralo en **Reels** (**No es este reel**) y no lo vuelve a unir.

### En vivo y patrones

Con el programa abierto, los reels de los últimos 3 días se leen cada 15 minutos (los demás, cada 12 horas). **En vivo** dice cuántas vistas suman por
hora, si el gancho y la historia funcionan y, cuando haya con qué comparar, cómo va frente a otros a su misma edad. Un reel que ya va mejor que lo
normal enseña desde el primer día; uno flojo espera una semana, porque aún puede subir.

**Lo que hacen tus mejores reels**, en **Estrategias**, compara los extremos, propone patrones y los comprueba con todos los reels: la IA marca cuáles los cumplen sin ver
los números, y la cuenta la hace el programa. Se repite solo cuando entra uno nuevo entre los mejores, y la IA lo lee antes de buscar ideas y de
escribir.

### De los reels a la tienda

**Estadísticas** muestra cuánta gente toca el enlace de tu perfil cada semana, frente a la anterior, y qué publicaste los mejores días. Instagram no dice desde qué reel llegó cada
toque ni si compró.

### Avance y estrategias

**En vivo** compara arriba tus últimos 10 reels con los 10 anteriores y dice qué parte falla más. En **Estrategias** pones una en
prueba: trae seis y puedes escribir la tuya. La llevan 2 de cada 3 guiones, así que ya cuenta en los nuevos, y el tercero sirve para comparar. Desde 8 reels
con ella y 4 sin ella dice si funciona, si no o si todavía puede ser casualidad.

Con **Poner en fila** eliges las que siguen. Cuando la que está en prueba se decide, entra sola la siguiente; si la anterior funcionó, queda puesta en
todos los guiones. **Probar ya** se salta la fila.

Se juzga por la retención: cuánta gente se va en 3 segundos. Pasado el primer día casi no cambia, así que cada reel cuenta a los 2 días, y varía menos
que las vistas. Las estrategias para la historia se juzgan por los segundos vistos, y las del tema, por cuánto lo comparten o guardan. Pide más margen
de lo normal porque el resultado se mira muchas veces, y a los 45 reels sin diferencia clara te dice que pruebes otra cosa.

### Reels de prueba

Instagram le enseña un [reel de prueba](https://creators.instagram.com/blog/instagram-trial-reels) primero a gente que no te sigue, y no sale en tu perfil. Sirve para comparar dos ganchos de la misma historia:

1. En **Guiones**, pulsa **Crear versión B**. Es el mismo guion con otra primera frase: si uno lleva la estrategia en prueba, el otro no. Solo aparece
   con las estrategias del gancho.
2. Haz los dos videos y pulsa **Subir como prueba…** en cada uno, el mismo día. Antes de subir te enseña el archivo y el pie, y pide confirmación.
3. Cuando cada uno tenga 24 horas y 200 vistas, dice cuál retuvo más. Desde 4 parejas, **Estrategias** las usa para decidir: comparar la misma
   historia pide menos videos que comparar historias distintas.

Las pruebas no entran en tus puntajes, estadísticas ni pronóstico, porque las ve otro público. Para enseñarle la ganadora a todos, compártela desde la
app de Instagram (Meta no deja hacerlo desde un programa) y pulsa aquí **Ya la ven todos**, porque Meta tampoco avisa. Tras subir la primera, mira en Instagram que
salga como prueba: la documentación de Meta solo muestra el modo de prueba con videos que ya están en internet, no con archivos del PC. Instagram enseña menos los videos repetidos, así que haz una sola pareja por historia, con ganchos
bien distintos.

Hace falta una cuenta profesional pública y los permisos para publicar de [Conectar Instagram](#conectar-instagram). Instagram decide a qué cuentas les
da los reels de prueba.

## Si Gemini y Groq se quedan sin cupo

En **Ajustes** puedes activar dos respaldos. Solo entran cuando las gratuitas no contestan, en este orden:

- **Claude**, con una [clave de la API](https://platform.claude.com/settings/keys). Es de pago por uso y aparte de la suscripción
  a Claude: calcula entre 10 y 50 centavos de dólar por guion (es una estimación). También investiga en la web.
- **Un modelo en tu PC**, con [Ollama](https://ollama.com) o LM Studio. Gratis y sin internet, pero escribe peor, no busca en la
  web y sin una buena gráfica tarda varios minutos. Para empezar: instala Ollama, escribe `ollama pull gemma3:4b` en una
  terminal (unos 3 GB) y pulsa **Buscar** en Ajustes.

Si tienes otro programa que recibe un texto y responde con otro, puedes usarlo antes que esos dos: escríbelo en `data/ajustes.json`
como `"comando": {"nombre": "Mi IA", "escribir": ["C:/mi-ia.exe"]}`. En Ajustes puedes marcar que escriba antes que
las gratuitas.

### Cuota disponible

En **Guiones**, arriba a la izquierda, cada IA tiene una barra con lo que le queda y en cuánto se recarga. Mirarla no gasta nada:

- **Groq** dice cuántos pedidos le quedan cada vez que contesta. También tiene un tope de tokens al día (200.000 por modelo en el plan gratuito) que no informa, y que suele acabarse antes:
  Guionlisys los cuenta, y la barra enseña lo que se vaya a acabar primero. Si usas esa clave en otro programa, esa parte no la ve hasta que Groq avise.
  Buscar en la web es lo que más gasta (de 20.000 a 90.000 tokens cada vez): **Búscame temas** usa otro modelo, con su propio cupo, para no quitárselo a los guiones.
- **Gemini** no da la cifra: sale *disponible*, o cuántos de sus modelos siguen contestando.
- Lo que deiLafe gasta con las mismas claves también cuenta.
- **Tu propio programa**, si le pones `"cuota": ["C:/mi-ia.exe", "--cuota"]` dentro de `"comando"`: un comando que diga lo que queda, sin gastarlo, en líneas como
  `Current session: 10% used · resets Dec 25, 8pm`. Se lee cada 5 minutos mientras miras esa pantalla.

## De dónde salen los temas

**Búscame temas** busca en doce vetas. Elige una o déjalo en **De todo un poco**: la mitad de las historias son de Colombia si hay con qué, y siempre trae Teorías y Privacidad si encuentra algo bueno. Lo que ya contó
todo el mundo se descarta, y en todas se busca el hilo: quién sabía, quién ganó y qué se borró. Los secretos de poder tienen que
haberle pasado a América Latina o poder pasarle al que mira, y solo una de cada tres historias puede ser de Estados Unidos o del Reino Unido.

- **Colombia**: secretos de acá escondidos a plena vista, como el restaurante de Bogotá que era una fachada del Ejército. De Vorágine, Cuestión Pública, Verdad Abierta,
  070, CasaMacondo, La Silla Vacía, La Liga Contra el Silencio, Wikipedia y la web.
- **Teorías**: conspiraciones con papeles: empresas de fachada, contratos secretos, archivos borrados. De The Black Vault (documentos desclasificados), Declassified UK,
  IntelNews, SpyTalk, All-Source Intelligence, Zero Day, Wikipedia y la web. La ficha separa lo documentado de la teoría, y el guion la cuenta como
  teoría, sin decir si es verdad o mentira. Si la investigación encuentra algo en contra, te lo avisa a ti.
- **Privacidad**: cómo te rastrean y cómo volverte un fantasma. De la EFF, R3D, Citizen Lab, The Markup, Schneier, The Guardian y la web.
- **Submundos**: comunidades reales con ideales raros o prohibidos. Se cuenta quiénes son y qué les costó, nunca cómo se hace lo que hacen.
- **Investigación**: lo que un poderoso hizo o tapó. De Vorágine, Cuestión Pública, Verdad Abierta, Connectas, CIPER, Armando.info, OCCRP, ICIJ, Bellingcat, los reportajes
  largos de The Guardian y Wikipedia en español e inglés.
- **Misterios**: casos documentados sin explicación. De Wikipedia, Damn Interesting y BBC Mundo.
- **Fraudes**: estafas, robos, impostores y hackeos con personaje y truco. De OCCRP, The Record, BleepingComputer, Sixth Tone y Wikipedia.
- **Historia**: venganzas, traiciones y estupideces que cambiaron un imperio, contadas como chisme.
- **Repos**: proyectos de GitHub que dan miedo por lo que permiten. Más de la mitad, nacidos en los últimos dos años.
- **IA**: de la base de incidentes de IA, 404 Media, Futurism, Rest of World, Wired y Hacker News.
- **Vendehumos**: aparatos, trucos, cursos y apps «de hacker» que son puro humo. Uno de vez en cuando. Los busca en la web en el momento (con la clave de Groq), y en
  Colombiacheck, Maldita, Chequeado y Snopes.
- **Relatos**: cosas que le pasaron a alguien, contadas como si te pasaran a ti. Solo las que tienen una explicación que le da la vuelta a todo. De Radio Ambulante, la serie
  «Experience» de The Guardian y los hilos de Reddit que recogió BuzzFeed. Reddit no deja que un programa lo lea directamente; si ves una buena ahí, pega el texto en
  **O parte de algo que viste**. Lo que nadie comprobó se cuenta como testimonio.

La IA elige las mejores y propone otras que conoce; esas también se buscan en Wikipedia, así que ninguna sale de memoria. **☆ Premiar** y **Aburrida**
le enseñan tu gusto. También aprende sola de lo que haces: qué ideas volviste guion y cuáles dejaste pasar.

**Temas repetidos** decide qué hacer con las historias que ya contaste o que ya te salieron:

- **Permitir**: solo se evitan los enlaces que ya salieron.
- **Evitar** (así viene): la IA ve la lista de lo ya contado antes de elegir, y el programa descarta después lo que se parezca, aunque venga de otra fuente
  o con otro título. Compara las palabras raras que comparten y el protagonista; no gasta IA.
- **Variar más**: además le pide cambiar el tipo de culpable, de víctima y de daño.

Si aun así una idea se parece a otra, la tarjeta dice a cuál y cuántas vistas tuvo. Esto cambia qué temas se eligen, no cómo se escribe el guion.

Cada idea lleva el enlace a su fuente: **léela antes de publicar**. Si una cifra o el giro no aparecen en el artículo, o si
solo se pudieron leer comentarios, sale el aviso "Revisa". Que no salga no garantiza que todo sea exacto.

En las ideas sacadas de tu texto o imagen, "De memoria de la IA" significa que el hecho no estaba en lo que pasaste: puede ser falso. Compruébalo antes de publicar.

## Que aprenda de tus resultados

En **Reels** está cada uno con un puntaje del 1 al 5. Hay dos formas de llenarlo:

- **Con Instagram conectado**, solo. Lee tus últimos 60 reels al abrir el programa (los nuevos, cada 15 minutos) o cuando pulses el botón.
- **A mano**: aparece cada idea a la que le copies el prompt, y puedes añadir reels que ya tenías.

El puntaje automático dice cuántas veces lo normal rindió el reel, comparado con la mediana de los tuyos: vistas y cuánto lo comparten
(pesan el doble: compartido es como llega la gente de tu nicho), gente que pasa de los 3 primeros segundos, segundos vistos y porcentaje de compartidos y guardados.

| Rindió | Puntaje |
|---|---|
| 1,8 veces lo normal o más | 5, extraordinario |
| de 1,25 a 1,8 | 4 |
| de 0,8 a 1,25 | 3 |
| de 0,56 a 0,8 | 2 |
| menos de 0,56 | 1, fracasó |

Hacen falta 5 reels con más de 7 días. Los más nuevos llevan un puntaje provisional, del que la IA todavía no aprende. Si
cambias un número, el tuyo manda.

Cada vez que pides ideas, la IA recibe los extraordinarios, los que fracasaron y sus cifras, para acercarse a unos y huir de
los otros. Cuando publicas una idea de aquí, el programa intenta reconocer su reel por el pie; si no lo logra, elígelo en
"¿Cuál reel es?".

### Estadísticas

Usa los reels con más de 7 días (al menos 10). Arriba eliges la medida: vistas, cuánta gente se va en 3 segundos, segundos vistos o cuánto lo comparten.

- **Mejores horas para subir**: las dos horas, separadas por 7 o más, con más seguidores tuyos conectados según Instagram (promedio de 14 días, en la hora de tu
  PC). También dice si en tus propios reels la hora se ha notado. Instagram lo da desde 100 seguidores.
- **Lo que dicen tus números**: las conclusiones en frases, solo las que no parecen casualidad.
- **Reel por reel**: cada punto es un reel; la línea es la mediana de los últimos 10. Pasa el mouse para ver cuál es y púlsalo para abrirlo.
- **Cómo se reparten**: cuántos reels hay en cada tramo. Las vistas van de doble en doble, porque un viral aplastaría al resto.
- **Según cómo entras y de qué hablas**: por enfoque, por tema y por cuántos publicaste ese día.
- **Qué va con las vistas**: correlación de Spearman con su margen del 95%. Dice qué cosas van juntas, no cuál causa la otra.

Lo que es claro se le pasa a la IA.

### Pronóstico

![La pantalla de pronóstico, con datos inventados](assets/pronostico.png)

- **Tu próximo reel**: un rango en el que deberían caer 8 de cada 10. El ancho sale de los errores que el mismo método habría cometido con tus reels
  anteriores, usando solo lo que se sabía ese día, y la gráfica enseña cuáles acertó y cuáles no.
- **Los de esta semana**: con cuántas vistas llegaría cada uno a los 7 días, según el ritmo al que sube y cuánta gente se va en 3 segundos. Cada pronóstico
  se guarda y se compara después con lo que pasó.
- **Si mejoras el gancho**: las vistas que van con cada porcentaje de gente que se va.
- **Hacia dónde vas**: si tus vistas suben o bajan al mes (pendiente de Theil-Sen).

Hacen falta unos 25 reels con más de 7 días. No adivina virales: dice qué esperar si todo sigue igual.

### Conectar Instagram

Necesitas una cuenta profesional y una app propia en [Meta for Developers](https://developers.facebook.com/apps/), que puede
quedarse sin publicar:

1. Crea la app con el caso de uso de la API de Instagram. En **Permisos y funciones**, añade `instagram_manage_insights`. Para subir reels de prueba,
   añade también `instagram_content_publish` y `pages_read_engagement`.
2. En **Roles de la aplicación**, añade tu cuenta como evaluador de Instagram y acepta la invitación
   [en Instagram](https://www.instagram.com/accounts/manage_access/).
3. En **API setup with Unified login**, crea la configuración, añádele los mismos permisos y genera el token.
4. Pégalo en **Ajustes → Instagram**. Solo publica cuando pulsas **Subir como prueba…** y confirmas; lo demás es leer.

## Tus claves y tus datos

Se guardan solo en tu PC, en `%USERPROFILE%\.guionlisys`, fuera de la carpeta del programa y del código:

- `.env`: las claves y el token de Instagram, en texto sin cifrar. No compartas ese archivo.
- `data/`: las ideas que te han salido, tus guiones y puntajes, las cifras de tus reels y las capturas que pegaste.
- `criterio.md` y `guion.md`: tu criterio y tu voz, si los editas.

Los textos, las imágenes, los artículos encontrados y los reels calificados (el pie y sus cifras) se envían a Gemini o a Groq, que es quien responde (o a Claude, si pusiste su clave). El modelo local no
envía nada, pero antes se prueba con las demás que tengas puestas. Las imágenes van reducidas y sin
metadatos. El video de un reel de prueba va directo a Instagram.

## Cambiar el criterio

La IA elige las ideas según [`criterio.md`](criterio.md): qué engancha, qué aburre y qué no se debe hacer. Con
**Ajustes → Editar mi criterio** haces tu propia versión.

## Desde el código

Con Python 3.12:

```powershell
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
.\.venv\Scripts\python ventana.py      # la ventana, o doble clic en «Guionlisys (ventana).bat»
.\guionlisys                           # lo mismo en la terminal; «.\guionlisys --help» para más
.\.venv\Scripts\python -m unittest     # las pruebas
```

**Publicar una versión:** cambia `__version__` en `guionlisys.py` y sube una etiqueta igual (`git tag v1.0.1`,
`git push origin v1.0.1`). GitHub pasa las pruebas, compila el `.exe`, comprueba que abre y lo pone en el botón.

## Pendiente

1. Publicar en Instagram los reels normales desde aquí (los de prueba ya se puede).
2. Buscar también en Reddit (bloquea a los programas sin cuenta).
3. En deiLafe, el programa que hace los videos: escuchar el guion dentro de la herramienta.
4. En deiLafe: diccionario de pronunciación para Loquendo (se muestra "Facebook", se lee "féisbuk").
5. Más ejemplos en la skill.
6. Buscar en X con la API de Grok, si Reddit se queda corto.
7. En deiLafe: estética propia para los videos.
