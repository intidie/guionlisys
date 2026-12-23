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

En **Resultados** calificas del 1 al 5 cómo le fue a cada reel. Ahí aparece solo cada idea a la que le copies el prompt, y
puedes añadir reels que ya tenías. La IA recibe los 6 mejores y los 4 peores, con tu nota de por qué, cada vez que pides
ideas. Con unos 10 calificados se empieza a ver un patrón; antes, los toma solo como pista.

## Tus claves y tus datos

Se guardan solo en tu PC, en `%USERPROFILE%\.guionlisys`, fuera de la carpeta del programa y del código:

- `.env`: las claves, en texto sin cifrar. No compartas ese archivo.
- `data/`: las ideas que te han salido, tus puntajes y las capturas que pegaste.
- `criterio.md`: tu criterio, si lo editas.

Los textos, las imágenes, los artículos encontrados y los reels calificados se envían a Gemini o a Groq, que es quien responde. Las imágenes van reducidas y sin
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
