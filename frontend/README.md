# Palma — portal web de la Biblioteca URP (Next.js)

Portal de la biblioteca con el agente Palma en un panel lateral. Consume la API FastAPI de `../backend`.

## Desarrollo local

```bash
# 1. Backend (otra terminal)
cd ../backend
uvicorn api:app --reload --port 8000

# 2. Frontend
npm install
copy .env.example .env.local     # Linux/macOS: cp .env.example .env.local
npm run dev                      # http://localhost:3000
```

## Variables de entorno

| Variable | Descripción |
|---|---|
| `NEXT_PUBLIC_API_URL` | URL del backend (local: `http://localhost:8000`). Se inserta en el JS **al compilar**: si la cambias en Vercel, vuelve a desplegar. |

## Despliegue en Vercel

1. Despliega primero el backend en un servicio que mantenga el proceso activo (Render, Railway, etc.):
   la memoria de conversación vive en RAM y FAISS necesita los archivos de `data/`.
2. En Vercel: importa el repositorio, define **Root Directory = `frontend`** y agrega la variable
   `NEXT_PUBLIC_API_URL` con la URL pública del backend.
3. En el backend, agrega la URL de Vercel a `CORS_ORIGINS`
   (ej. `CORS_ORIGINS=http://localhost:3000,https://tu-app.vercel.app`).

## Archivos

| Archivo | Función |
|---|---|
| `app/components/App.tsx` | Une el portal y el panel de Palma; decide a qué parte del portal llevar al usuario |
| `app/components/Portal.tsx` | Portal de la biblioteca: horarios, reglamento, catálogo en vivo y métricas del agente |
| `app/components/PanelAgente.tsx` | Panel de Palma: conversación, historial guardado, traza de tools y fuentes |
| `app/components/RedAgente.tsx` | Red de herramientas del agente (radial y en fila) |
| `app/components/herramientas.tsx` | Las 6 tools con su nombre, ejemplo e ícono |
| `app/lib/palma.ts` | Llamadas a la API y estado del agente (`usePalma`) |
| `app/globals.css` | Colores URP (claro/oscuro), animaciones y formato del markdown |

**El agente actúa sobre el portal:** cuando Palma encuentra materiales, el catálogo se filtra y los
resalta; cuando cita un reglamento u horario, esa sección se marca con "Palma consultó esto" y la
página se desplaza hasta ella.
