# Despliegue gratuito de la demo (acceso desde celular y desde cualquier lugar)

Resultado: una URL pública `https://TU-APP.streamlit.app` que abre en cualquier celular o PC.
El dashboard ya es responsivo: en el celular los KPIs se apilan, los gráficos se ajustan al ancho
y los filtros quedan en el menú lateral (flecha `>` arriba a la izquierda).

Servicios (todos gratis, necesitas crear las cuentas tú): **GitHub**, **Neon** (Postgres) y **Streamlit Community Cloud**.

## 1. Base de datos en Neon
1. Crea cuenta en https://neon.tech → *New project* (región más cercana a Chile: `AWS São Paulo` si aparece, si no `US East`).
2. Copia el *connection string* y conviértelo al formato del proyecto:
   `postgresql+pg8000://USUARIO:CLAVE@HOST/neondb?ssl_context=true`
3. En tu `.env` local cambia temporalmente `DATABASE_URL` por esa URL (guarda la local para volver).
4. Crea el esquema y los datos en la nube (tarda más que en local; 8.000 ventas bastan para la demo):
   ```
   .\.venv\Scripts\python db/init_db.py
   .\.venv\Scripts\python db/seed.py 8000
   ```
5. Vuelve a poner la URL local en `.env` si quieres seguir desarrollando en local.

## 2. Código en GitHub
```
git add .
git commit -m "Dashboard de ventas"
git branch -M main
git remote add origin https://github.com/TU-USUARIO/demo-dashboard.git
git push -u origin main
```
(`.env` y `.venv` están en `.gitignore`: las credenciales no se suben.)

## 3. Publicar en Streamlit Community Cloud
1. https://share.streamlit.io → entra con GitHub → *Create app*.
2. Repo `demo-dashboard`, rama `main`, archivo `app.py`.
3. *Advanced settings*: Python **3.12** y pega en *Secrets* el contenido de `.streamlit/secrets.toml.example` con tu URL real de Neon.
4. *Deploy*. En 2–3 minutos tendrás la URL pública. Ábrela en el celular y guárdala en la pantalla de inicio
   (Chrome → ⋮ → *Agregar a pantalla de inicio*; Safari → Compartir → *Añadir a pantalla de inicio*).

## 4. Ventas "en vivo" y mantenerla despierta
- En GitHub: *Settings → Secrets and variables → Actions → New secret* → `DATABASE_URL` = la URL de Neon.
  El workflow `.github/workflows/simulador.yml` inserta ventas cada ~10 min.
- Límites del plan gratis: Streamlit duerme la app tras ~12 h sin visitas (se despierta con un botón, ~30 s) y Neon suspende
  el cómputo tras 5 min sin uso (el primer cargado puede tardar unos segundos). **Abre la URL 5 minutos antes de cada demo.**
- Si necesitas disponibilidad garantizada para clientes de pago, el siguiente paso es un plan pago (Render/Railway/VPS).

## Seguridad
Es una demo con datos ficticios: no conectes aquí bases reales de clientes. Para clientes reales usa un usuario de solo lectura y SSL.
