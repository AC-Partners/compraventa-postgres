# Artículos del blog de Pymemarket

Cada archivo `AAAA-MM-DD-slug.json` de esta carpeta es un artículo. Al desplegar la web,
los artículos cuyo slug aún no se ha importado se copian a la base de datos **una sola vez**.
A partir de ahí manda el panel `/admin/blog`: lo que se edite o borre allí no se pisa ni se recrea.

Campos:

| Campo | Obligatorio | Qué es |
|---|---|---|
| `title` | sí | Título (H1) |
| `slug` | sí | URL: `/blog/<slug>` |
| `content` | sí | HTML del artículo (sin `<h1>`) |
| `estado` | sí | `programado` (sale solo en `publish_at`) o `borrador` (no sale hasta marcar "Publicar" en el panel) |
| `publish_at` | sí | Fecha y hora con zona, p. ej. `2026-12-03T09:00:00+01:00` |
| `seo_title` | sí | Título SEO (≤ 65 caracteres) |
| `seo_description` | sí | Metadescripción (120-155 caracteres) |
| `featured_image` | no | Ruta de la imagen en el repo, p. ej. `static/blog/<slug>.png` (se genera con `scripts/portada_blog.py`, que crea también `static/blog/<slug>-400.webp` … `-2400.webp`; súbelas junto al PNG para que el blog sirva la imagen nítida) |
| `author` | no | Por defecto "Pyme Market" |
| `semana` | no | Semana del calendario editorial (solo informativo) |

Para parar un artículo programado: panel → Editar → desmarcar "Publicar" → Guardar.
