# Guionlisys

Le pasas un texto o una imagen y te da ideas de guion con tu criterio. Eliges una y copia el prompt para la skill
`reel-guionista`.

```
lo que viste → Guionlisys → eliges → reel-guionista → Excel → deiLafe
```

## Uso

Doble clic en `guionlisys.bat`, o en la terminal `.\guionlisys`. Dentro:

| Escribes | Qué hace |
|---|---|
| cualquier texto | Ideas a partir de él |
| una imagen arrastrada a la ventana | Ideas a partir de ella |
| `pegar` | Usa lo que copiaste: imagen, captura o texto largo |
| `3` | Copia el prompt de la idea 3 |
| `más` | Otras ideas de lo mismo |
| `ver` · `ayuda` · `salir` | |

Sin entrar: `.\guionlisys texto "..."`, `.\guionlisys imagen foto.jpg`, `.\guionlisys pegar`, `.\guionlisys prompt 3`.
Con `-n 8` delante salen 8 ideas en vez de 5.

## Claves

Usa Gemini y, si falla, Groq (los niveles gratuitos tienen límite de uso). Para copiar las claves de deiLafe:

```powershell
.\guionlisys claves "C:\ruta\a\deiLafe-tool-pipeline\.env"
```

Solo copia `GEMINI_API_KEY` y `GROQ_API_KEY`. Los textos y las imágenes que pases se envían a esos servicios; las
imágenes van reducidas y sin metadatos.

## Archivos

- `criterio.md`: qué ideas te gustan y cuáles no. Edítalo cuando cambies de opinión: es lo que lee la IA.
- `data/historial.jsonl`: todas las ideas que han salido.
- `skill/`: la skill `reel-guionista` nueva (`.skill`, para subirla a claude.ai) y la anterior.

"De memoria de la IA" en una idea significa que el hecho no estaba en lo que pasaste. El prompt le pide a la skill que
lo confirme antes de escribir.

## Instalar en otro PC

```powershell
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
```

## Pendiente

1. `cazar`: ideas de Reddit.
2. En deiLafe: escuchar el guion con un reproductor dentro de la herramienta.
3. En deiLafe: diccionario de pronunciación para Loquendo (se muestra "Facebook", se lee "féisbuk").
4. Más ejemplos en la skill, con los guiones de Grok que te gusten.
5. X con la API de Grok, si Reddit se queda corto.
6. En deiLafe: estética propia y bien marcada, cuando los guiones ya funcionen.
