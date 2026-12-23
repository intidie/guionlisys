# Guionlisys

Le pasas algo que viste en internet, en texto o en imagen, y te da ideas para guiones de reels: gancho, giro, detalle
técnico y la opinión que pone a la gente a discutir.

[![Descargar Guionlisys.exe](https://img.shields.io/badge/Descargar-Guionlisys.exe-2f6feb?style=for-the-badge&logo=windows)](https://github.com/intidie/guionlisys/releases/latest/download/Guionlisys.exe)

![La ventana de Guionlisys con tres ideas](assets/captura.png)

## Empezar

1. Descarga `Guionlisys.exe` y ábrelo. Es un solo archivo para Windows 10/11 de 64 bits; no hay que instalar nada. Si sale
   *SmartScreen*: **Más información → Ejecutar de todas formas** (el programa no está firmado).
2. En **Ajustes**, pega una clave de [Gemini](https://aistudio.google.com/apikey) o de
   [Groq](https://console.groq.com/keys). Las dos tienen nivel gratuito, con límite de uso. **Probar** te dice si sirve.
3. Escribe lo que viste, o arrastra, elige o pega (Ctrl+V) una imagen, y pulsa **Dame ideas**.

**Copiar prompt** deja la idea lista para la skill `reel-guionista` de Claude, que investiga y escribe el guion. Está en
[`skill/`](skill/).

"De memoria de la IA" significa que el hecho no estaba en lo que pasaste: puede ser falso. Compruébalo antes de publicar.

## Que aprenda de tus resultados

En **Resultados** calificas del 1 al 5 cómo le fue a cada reel. Ahí aparece solo cada idea a la que le copies el prompt, y
puedes añadir reels que ya tenías. La IA recibe los 6 mejores y los 4 peores, con tu nota de por qué, cada vez que pides
ideas. Con unos 10 calificados se empieza a ver un patrón; antes, los toma solo como pista.

## Tus claves y tus datos

Se guardan solo en tu PC, en `%USERPROFILE%\.guionlisys`, fuera de la carpeta del programa y del código:

- `.env`: las claves, en texto sin cifrar. No compartas ese archivo.
- `data/`: las ideas que te han salido, tus puntajes y las capturas que pegaste.
- `criterio.md`: tu criterio, si lo editas.

Los textos, las imágenes y los reels calificados se envían a Gemini o a Groq, que es quien responde. Las imágenes van reducidas y sin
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

1. Buscar ideas en Reddit.
2. En deiLafe, el programa que hace los videos: escuchar el guion dentro de la herramienta.
3. En deiLafe: diccionario de pronunciación para Loquendo (se muestra "Facebook", se lee "féisbuk").
4. Más ejemplos en la skill.
5. Buscar en X con la API de Grok, si Reddit se queda corto.
6. En deiLafe: estética propia para los videos.
