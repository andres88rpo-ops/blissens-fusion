# Cómo ejecutar la app en tu computador (Python + MongoDB + React, con VS Code)

Esta guía te lleva desde cero hasta ver la app de citas de Blissens funcionando en tu computador, como programador. La primera vez toma unos 20 a 30 minutos.

**Vas a poner a funcionar tres piezas:**

| Pieza | Qué es | Dónde corre |
|---|---|---|
| **MongoDB** | La base de datos donde se guardan sedes, usuarios, pacientes y citas | Servicio en tu computador · puerto **27017** |
| **Backend** | Python + FastAPI: las reglas del sistema | Terminal 1 · puerto **8000** |
| **Frontend** | React + Vite: las pantallas | Terminal 2 · puerto **5173** |

```
Navegador ──▶ Frontend (5173) ──▶ Backend (8000) ──▶ MongoDB (27017)
```

---

## Paso 1 · Instala las herramientas (solo la primera vez)

Instala cada programa con sus opciones por defecto:

1. **Visual Studio Code:** https://code.visualstudio.com
2. **Python 3.12 o más nuevo:** https://www.python.org/downloads/
   - ⚠️ En Windows, en la primera pantalla del instalador marca **"Add python.exe to PATH"** antes de *Install Now*.
3. **Node.js** (versión **LTS**): https://nodejs.org

MongoDB tiene su propio paso, el siguiente.

---

## Paso 2 · Instala y enciende MongoDB (solo la primera vez)

### En Windows

1. Entra a https://www.mongodb.com/try/download/community.
2. Elige **Version:** la más reciente, **Platform:** Windows, **Package:** `msi`. Dale **Download**.
3. Abre el instalador y elige **Complete**.
4. En la pantalla **Service Configuration**, deja marcado **"Install MongoD as a Service"** con las opciones que vienen por defecto: *Run service as Network Service user*.
   Esto hace que MongoDB se encienda solo cada vez que prendes el computador.
5. Deja marcada la casilla **"Install MongoDB Compass"**. Compass es un programa para **ver los datos** de la base con ventanas.
6. Termina la instalación.

**Para comprobar que está encendido:**
1. Presiona la tecla Windows, escribe **Servicios** y ábrelo.
2. Busca **MongoDB Server (MongoDB)**: su estado debe decir **En ejecución** (*Running*).
3. Si está detenido, haz clic derecho y elige **Iniciar**.

### En Mac (con Homebrew)

Si no tienes Homebrew, instálalo desde https://brew.sh. Después, en la Terminal:
```
brew tap mongodb/brew
brew install mongodb-community
brew services start mongodb-community
```
Para ver los datos con ventanas, instala **MongoDB Compass**: https://www.mongodb.com/try/download/compass.

### Comprueba la conexión con Compass

1. Abre **MongoDB Compass**.
2. En la dirección de conexión deja `mongodb://localhost:27017` y dale **Connect**.
3. Si conecta, MongoDB está listo ✅. Por ahora no verás la base de Blissens: la crearemos en el paso 5.

---

## Paso 3 · Descarga y abre el proyecto en VS Code

1. Descarga el archivo del enlace que te compartieron.
2. Si es un `.zip`, haz clic derecho y elige **Extraer todo…**. Guárdalo en una carpeta fácil, por ejemplo `Documentos\Blissens`.
3. En **VS Code** ve a **File → Open Folder…** y elige la carpeta **`03-MVP`**, la que contiene `backend` y `frontend`.
4. Si VS Code pregunta *"Do you trust the authors?"*, responde **Yes, I trust the authors**.
5. Abre una terminal: menú **Terminal → New Terminal**.

Comprueba que tienes las herramientas (escribe cada línea y presiona **Enter**):
```
python --version
```
```
node --version
```
Si `python` falla en Windows, prueba `py --version`. Si eso funciona, usa `py` en lugar de `python` en los comandos que siguen.

---

## Paso 4 · Prepara el backend de Python (solo la primera vez)

En la terminal, escribe una línea a la vez y espera a que termine cada una:

**Windows:**
```
cd backend
```
```
python -m venv .venv
```
```
.\.venv\Scripts\python -m pip install -r requirements.txt
```

**Mac o Linux:**
```
cd backend
python3 -m venv .venv
./.venv/bin/python -m pip install -r requirements.txt
```

- `venv` crea un **entorno virtual**: una carpeta `.venv` con un Python solo para este proyecto.
- `pip install -r requirements.txt` instala las librerías que el proyecto necesita:
  - **fastapi** y **uvicorn**: el servidor del backend.
  - **pymongo**: la librería con la que Python habla con MongoDB.

---

## Paso 5 · Carga los datos de demostración en MongoDB

Sigue en la terminal, dentro de `backend`:

**Windows:**
```
.\.venv\Scripts\python -m app.seed
```
**Mac o Linux:**
```
./.venv/bin/python -m app.seed
```

✅ Funcionó si ves algo como:
```
{'pacientes': 220, 'citas': 1320, 'seguimientos': 45, 'ahora': '2026-11-27T17:41'}
```

Este comando ejecuta `backend/app/seed.py`, que **borra y vuelve a crear** la base de datos **`blissens_mvp`** con datos inventados: 2 sedes, consultorios, especialistas, recepcionistas, 220 pacientes y sus citas.

**Míralo en Compass:**
1. Dale **Refresh**.
2. Abre la base **`blissens_mvp`**. Verás las colecciones: `citas`, `pacientes`, `usuarios`, `sedes`, `seguimientos`, `mensajes`, `bloqueos`…
3. Cada documento es una "ficha" en formato parecido a JSON.

> Si el backend se enciende y encuentra la base vacía, carga estos datos automáticamente. Aun así, es buena práctica correr el seed: con él **reinicias** los datos cuando quieras.

---

## Paso 6 · Enciende el backend (terminal 1)

Sigue en la misma terminal, dentro de `backend`:

**Windows:**
```
.\.venv\Scripts\python -m uvicorn app.main:app --port 8000 --reload
```
**Mac o Linux:**
```
./.venv/bin/python -m uvicorn app.main:app --port 8000 --reload
```

✅ Funcionó si ves `Uvicorn running on http://127.0.0.1:8000`.

- **Documentación automática de la API:** abre http://localhost:8000/docs en el navegador. Ahí FastAPI muestra todas las rutas (`/api/citas`, `/api/pacientes`…) y puedes probarlas.
- `--reload` vuelve a cargar el backend solo cada vez que guardas un cambio en el código.
- **Si sale el mensaje "No me pude conectar a MongoDB":** MongoDB está apagado. Vuelve al paso 2, en "Para comprobar que está encendido".

⚠️ **Deja esta terminal abierta.** Si la cierras, el backend se apaga.

---

## Paso 7 · Enciende el frontend (terminal 2)

Abre una **segunda terminal** (menú **Terminal → New Terminal**, o el **+** del panel) y escribe:

```
cd frontend
```
```
npm install
```
```
npm run dev
```

- `npm install` solo se hace la primera vez. Instala React, Vite y las demás librerías de la pantalla.
- ✅ Funcionó si ves `➜  Local:   http://localhost:5173/`.
- **Si en Windows aparece "la ejecución de scripts está deshabilitada"** (*running scripts is disabled*):
  1. En el panel de terminales, usa la flecha **˅** junto al **+** y elige **Command Prompt**.
  2. Repite `cd frontend`, `npm install` y `npm run dev`.

---

## Paso 8 · Abre la app

Abre **http://localhost:5173** y entra con una cuenta de demostración:

| Quiero ver… | Correo | Clave |
|---|---|---|
| Recepción | recepcionista@blissens.com | 123456 |
| Especialista | especialista@blissens.com | 123456 |
| Administrador de sede | liderdesede@blissens.com | 123456 |
| Administrador de organización | administrador@blissens.com | 123456 |
| Portal del paciente | botón **"Soy paciente"** · cédula **89456123** · celular terminado en **1515** | — |

**Prueba que todo está conectado:**
1. Entra como recepción y agenda una cita con **Nueva cita**.
2. En Compass, abre la colección `citas` y busca por el nombre del paciente. Vas a ver la cita nueva guardada en MongoDB.

Después de 4 intentos fallidos, el 5.º bloquea la cuenta. Para desbloquearla, vuelve a correr el seed del paso 5.

---

## Paso 9 · El día a día

- **Apagar:** haz clic en cada terminal y presiona **Ctrl + C**. MongoDB sigue encendido como servicio y tus datos quedan guardados.
- **Volver a encender otro día:**
  1. Abre `03-MVP` en VS Code.
  2. **Terminal 1:** `cd backend` y el comando del **paso 6**.
  3. **Terminal 2:** `cd frontend` y `npm run dev`.
- **Reiniciar los datos de demostración:** corre otra vez el comando del **paso 5**. Las citas se crean alrededor del día en que lo corres, así que siempre habrá citas de "hoy".
- **Correr las pruebas automáticas** (dentro de `backend`):
  - Windows: `.\.venv\Scripts\python -m pytest -q`
  - Mac o Linux: `./.venv/bin/python -m pytest -q`

  Las pruebas usan una base temporal en memoria, así que no tocan tus datos de MongoDB.

---

## Problemas comunes

| Lo que ves | Qué hacer |
|---|---|
| `No me pude conectar a MongoDB` | MongoDB está apagado. En Windows: **Servicios → MongoDB Server → Iniciar**. En Mac: `brew services start mongodb-community`. |
| `ServerSelectionTimeoutError` al correr el seed | Es el mismo caso: enciende MongoDB y repite. |
| `python` no se reconoce | Reinstala Python marcando **"Add python.exe to PATH"**, o usa `py`. |
| `npm` no se reconoce | Instala Node.js (LTS), cierra VS Code y vuelve a abrirlo. |
| La página dice "Cargando…" o no deja entrar | El backend (terminal 1) está apagado o falló: revisa el mensaje que salió ahí. |
| `Address already in use` | Ya hay otra copia encendida. Cierra las terminales viejas (**Ctrl + C**) o reinicia VS Code. |
| `No such file or directory: requirements.txt` | No estás dentro de `backend`. Escribe `cd backend`. |
| `Could not read package.json` | No estás dentro de `frontend`. Escribe `cd frontend`. |

---

## ¿Quieres entender el código?

- Lee **`GUIA_DEL_SISTEMA.md`** en esta misma carpeta.
- Cada archivo del código empieza con un comentario que explica qué hace.
- Buenos puntos de partida:
  - `backend/app/main.py`: la API y sus reglas.
  - `backend/app/db.py`: la conexión a MongoDB.
  - `frontend/src/App.jsx`: la estructura de las pantallas.
