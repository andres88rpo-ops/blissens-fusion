# 03-MVP · Blissens · Rol Recepcionista

Gestor de citas para Blissens Odontología: Python (FastAPI) + MongoDB + React (Vite).
Decisiones de producto: [DECISIONES.md](DECISIONES.md). Solo usa datos sintéticos.

- **¿Primera vez? Paso a paso para principiantes:** [COMO_EJECUTAR.md](COMO_EJECUTAR.md)
- **Cómo funciona por dentro (explicado fácil):** [GUIA_DEL_SISTEMA.md](GUIA_DEL_SISTEMA.md)
- Requiere MongoDB encendido en `mongodb://localhost:27017` (base `blissens_mvp`). Si la base está vacía, el backend carga los datos de demostración al encender.

## Qué hace (rol Recepcionista)
| Módulo | Qué puede hacer recepción |
|---|---|
| **Inicio** | Citas de hoy con acciones (Llega a sala, Confirmar, No asiste, Cancelar), indicadores del día, seguimientos prioritarios y avance de recordatorios |
| **Agenda** | Vistas día (columna por especialista), semana y mes; filtros; clic en un espacio libre para agendar; mover, cancelar, ver historial |
| **Pacientes** | Buscar, registrar y editar (nunca eliminar); ficha con historial de citas, comunicaciones, seguimientos y notas administrativas |
| **Seguimiento** | Pacientes que no asistieron o cancelaron; escribir por WhatsApp, registrar gestiones, reprogramar (cierra el caso) |
| **Comunicación** | Recordatorios de 7 días y 1 día antes con los guiones; editar; "Enviar pendientes" abre WhatsApp con el mensaje escrito |

Reglas que valida el backend: sin citas en el pasado; sin cruces de especialista, consultorio ni paciente; dentro del horario del especialista en esa sede; citas pasadas no se modifican; recepción nunca recibe datos clínicos.

## Requisitos (ya instalados en el computador de Jason)
- Python 3.12 o superior
- Node.js 20 o superior
- MongoDB Community Server (servicio de Windows "MongoDB", puerto 27017)

## Primera vez
```powershell
cd "03-MVP\backend"
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m app.seed
cd ..\frontend
npm install
```

## Arrancar (dos terminales)
Terminal 1 · backend:
```powershell
cd "03-MVP\backend"
.\.venv\Scripts\python -m uvicorn app.main:app --port 8000 --reload
```
Terminal 2 · frontend:
```powershell
cd "03-MVP\frontend"
npm run dev
```
Abrir http://localhost:5173 y entrar como **Penélope Díaz · El Poblado**.

## Antes de la demo
Las citas de demo se generan alrededor del día en que se cargan. La mañana de la presentación, recarga los datos:
```powershell
cd "03-MVP\backend"
.\.venv\Scripts\python -m app.seed
```
Mejor hacerlo **antes de la hora de las primeras citas** (8:00) para que haya citas por llegar; las que ya pasaron quedan como atendidas o "No asistió".

## Compartir un enlace temporal desde VS Code
1. Con las dos terminales corriendo, abre la pestaña **Puertos** del panel inferior de VS Code (Ctrl+Shift+P → "Ports: Focus on Ports View").
2. **Reenviar un puerto** → escribe `5173` (solo ese: el frontend reenvía `/api` al backend).
3. Inicia sesión con GitHub o Microsoft si VS Code lo pide.
4. Clic derecho en el puerto → **Visibilidad del puerto → Pública** si quieres que entren sin cuenta, o déjalo **Privado** para que solo entre quien inicie sesión con tu cuenta.
5. Copia la dirección (termina en `devtunnels.ms`). Funciona mientras VS Code y las terminales estén abiertos.

Ojo: con el enlace público cualquiera que lo tenga puede usar la app. Contiene solo datos sintéticos, pero ciérralo al terminar (clic derecho → Dejar de reenviar).

## Pruebas
```powershell
cd "03-MVP\backend"
.\.venv\Scripts\python -m pytest -q
```
13 pruebas de reglas (cruces, pasado, horario por sede, acciones de la cita, separación clínica, pacientes sin eliminar, recordatorios, seguimiento).

## Estructura
```
03-MVP/
  backend/app/main.py        API y reglas
  backend/app/seed.py        datos sintéticos (2 sedes, 7 consultorios, 5 especialistas, 2 recepcionistas, 220 pacientes)
  backend/app/plantillas.py  mensajes de WhatsApp (sin información clínica)
  backend/tests/             pruebas
  frontend/src/pages/        Inicio, Agenda, Pacientes, Ficha, Seguimiento, Comunicación
  frontend/src/components/   formulario de cita y de paciente, acciones de la cita
```

## Siguiente fase
- Recuperar clave por correo (hoy la cambia un administrador desde "Cambiar clave de usuario")
- Horarios de cada especialista editables desde Oficina
- Plan Plus: API de WhatsApp Business para envío automático

## Accesos de demostración
| Quién | Cómo entra |
|---|---|
| Recepcionista | recepcionista@blissens.com · clave 123456 |
| Especialista | especialista@blissens.com · clave 123456 (Dra. Laura Mejía) |
| Administrador de organización | administrador@blissens.com · clave 123456 (Dr. Juan Vélez: también atiende, en El Poblado y Laureles) |
| Administrador de sede | liderdesede@blissens.com · clave 123456 (Dr. Santiago Gil: también atiende; administra El Poblado y Laureles) |
| Paciente de prueba | "Soy paciente" → cédula 89456123 · últimos 4 del celular 1515 |

> Al 5.º intento fallido una cuenta se bloquea. Para la demo: "Cambiar clave de usuario" desde un administrador, o recargar los datos con `.\.venv\Scripts\python -m app.seed`.
