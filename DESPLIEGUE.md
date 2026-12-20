# Despliegue gratuito en internet (PC y celular desde cualquier lugar)

## Estado actual (ya configurado)
- **Base de datos en la nube (Neon):** vinculada al proyecto `mute-feather-14003734` (`production`), con el esquema creado y datos históricos cargados.
- **Conexión SSL + Pooling:** el archivo `src/urlpg.py` acepta directamente la variable `DATABASE_URL` estándar de Neon (con TLS activo y `pg8000`).
- **Diseño móvil:** el dashboard es responsivo en celulares (KPIs apilables, gráficos adaptables y filtros en el menú lateral `>`).

---

## Lo que falta para publicarlo en internet (3 pasos cortos)

### Paso 1: Subir este repositorio a GitHub
1. Entra a https://github.com/new y crea un repositorio (por ejemplo `demo-dashboard-pymes`, **sin** marcar README ni `.gitignore`).
2. En una terminal dentro de esta carpeta (`Demo-dashboard`), ejecuta reemplazando `TU-USUARIO`:
   ```powershell
   git remote add origin https://github.com/TU-USUARIO/demo-dashboard-pymes.git
   git push -u origin main
   ```
   *(Nota: `.env`, `.env.local.bak`, `.neon`, `node_modules/` y `.venv/` ya están en `.gitignore`, por lo que tus credenciales NO se suben a GitHub).*

### Paso 2: Publicar la app gratis en Streamlit Community Cloud
1. Entra a https://share.streamlit.io e inicia sesión con tu cuenta de GitHub.
2. Haz clic en **Create app** y selecciona:
   - **Repository:** `TU-USUARIO/demo-dashboard-pymes`
   - **Branch:** `main`
   - **Main file path:** `app.py`
3. Abre **Advanced settings...**:
   - **Python version:** selecciona **3.12**.
   - **Secrets:** abre tu archivo `.env` local, copia el valor de `DATABASE_URL` (lo que está después de `DATABASE_URL=`) y pégalo con este formato TOML:
     ```toml
     [db]
     url = "PEGA_AQUI_TU_DATABASE_URL_DE_NEON"
     ```
4. Haz clic en **Deploy!**. En ~2 minutos tendrás tu enlace público `https://TU-APP.streamlit.app`.

### Paso 3: Verlo en tu celular y activar ventas "en vivo"
- **En el celular:** abre la URL `https://TU-APP.streamlit.app` en Chrome o Safari. Para dejarlo como ícono de app en tu teléfono:
  - **Android (Chrome):** menú `⋮` → *Agregar a la pantalla principal*.
  - **iPhone (Safari):** botón *Compartir* → *Agregar a inicio*.
- **Ventas automáticas cada ~10 min (opcional):** en tu repositorio de GitHub ve a *Settings → Secrets and variables → Actions → New repository secret*, crea el secret `DATABASE_URL` con el mismo valor de Neon. El workflow `.github/workflows/simulador.yml` insertará ventas periódicas gratis, o puedes pulsarlo manualmente en la pestaña *Actions → Simulador de ventas → Run workflow* justo antes de una reunión.
- **Ventas cada 2–5 segundos durante una reunión en vivo:** si estás mostrando la demo a un cliente y quieres que los números cambien frente a sus ojos cada 10 s, ejecuta desde tu PC:
  ```powershell
  .\.venv\Scripts\python db/simulador.py
  ```
  Como tu `.env` ya apunta a Neon, cada venta insertada aparecerá en vivo en el celular del cliente y en cualquier navegador abierto.

---

## Recomendación antes de una demo con clientes
En los planes gratuitos, Streamlit Community Cloud duerme la app tras varias horas sin visitas y Neon suspende el cómputo tras 5 minutos de inactividad. **Abre el enlace desde tu celular 2 a 5 minutos antes de entrar a la reunión** para que cargue de inmediato frente al cliente.
