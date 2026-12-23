# Guionlisys

Busca historias reales y raras de tecnología e internet y te las da como ideas para guiones de reels: gancho, giro,
detalle técnico y la opinión que pone a la gente a discutir. También saca ideas de un texto o una imagen que le pases.

[![Descargar Guionlisys.exe](https://img.shields.io/badge/Descargar-Guionlisys.exe-2f6feb?style=for-the-badge&logo=windows)](https://github.com/intidie/guionlisys/releases/latest/download/Guionlisys.exe)

![La ventana de Guionlisys con dos ideas](assets/captura.png)

## Empezar

1. Descarga `Guionlisys.exe` y ábrelo. Es un solo archivo para Windows 10/11 de 64 bits; no hay que instalar nada. Si sale
   *SmartScreen*: **Más información → Ejecutar de todas formas** (el programa no está firmado).
2. En **Ajustes**, pega una clave de [Gemini](https://aistudio.google.com/apikey) o de
   [Groq](https://console.groq.com/keys). Las dos tienen nivel gratuito, con límite de uso. **Probar** te dice si sirve.
3. Pulsa **Búscame temas** (tarda hasta un minuto). O escribe algo que viste, arrastra o pega (Ctrl+V) una imagen, y
   pulsa **Dame ideas**.

**Copiar prompt** deja la idea lista para la skill `reel-guionista` de Claude, que investiga y escribe el guion. Está en
[`skill/`](skill/).

## De dónde salen los temas

**Búscame temas** junta unos 110 titulares: del archivo de Hacker News desde 2010, con palabras y fechas al azar, y de
404 Media, The Register, Tom's Hardware, BleepingComputer y Futurism. La IA elige los que cumplen el criterio, el programa
lee cada artículo y con eso se escribe la idea. Los que ya se usaron no vuelven a salir.

Cada idea lleva el enlace a su fuente: **léela antes de publicar**. Si una cifra o el giro no aparecen en el artículo, o si
solo se pudieron leer comentarios, sale el aviso "Revisa". Que no salga no garantiza que todo sea exacto.

En las ideas sacadas de tu texto o imagen, "De memoria de la IA" significa que el hecho no estaba en lo que pasaste: puede ser falso. Compruébalo antes de publicar.

## Que aprenda de tus resultados

En **Resultados** está cada reel con un puntaje del 1 al 5. Hay dos formas de llenarlo:

- **Con Instagram conectado**, solo. Lee tus últimos 60 reels al abrir el programa (cada 12 horas) o cuando pulses el botón.
- **A mano**: aparece cada idea a la que le copies el prompt, y puedes añadir reels que ya tenías.

El puntaje automático dice cuántas veces lo normal rindió el reel, comparado con la mediana de los tuyos: vistas (pesan el
doble), gente que pasa de los 3 primeros segundos, segundos vistos y porcentaje de compartidos y guardados.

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

### Conectar Instagram

Necesitas una cuenta profesional y una app propia en [Meta for Developers](https://developers.facebook.com/apps/), que puede
quedarse sin publicar:

1. Crea la app con el caso de uso de la API de Instagram. En **Permisos y funciones**, añade `instagram_manage_insights`.
2. En **Roles de la aplicación**, añade tu cuenta como evaluador de Instagram y acepta la invitación
   [en Instagram](https://www.instagram.com/accounts/manage_access/).
3. En **API setup with Unified login**, crea la configuración, añádele `instagram_manage_insights` y genera el token.
4. Pégalo en **Ajustes → Instagram**. El programa solo lee; no publica ni cambia nada.

## Tus claves y tus datos

Se guardan solo en tu PC, en `%USERPROFILE%\.guionlisys`, fuera de la carpeta del programa y del código:

- `.env`: las claves y el token de Instagram, en texto sin cifrar. No compartas ese archivo.
- `data/`: las ideas que te han salido, tus puntajes, las cifras de tus reels y las capturas que pegaste.
- `criterio.md`: tu criterio, si lo editas.

Los textos, las imágenes, los artículos encontrados y los reels calificados (el pie y sus cifras) se envían a Gemini o a Groq, que es quien responde. Las imágenes van reducidas y sin
metadatos.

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

1. Buscar también en Reddit (bloquea a los programas sin cuenta).
2. En deiLafe, el programa que hace los videos: escuchar el guion dentro de la herramienta.
3. En deiLafe: diccionario de pronunciación para Loquendo (se muestra "Facebook", se lee "féisbuk").
4. Más ejemplos en la skill.
5. Buscar en X con la API de Grok, si Reddit se queda corto.
6. En deiLafe: estética propia para los videos.
