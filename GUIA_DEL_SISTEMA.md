# Guía del sistema · Gestión de citas Blissens (MVP del equipo JavaPues)

Esta guía explica, en palabras sencillas, cómo está hecho el sistema y cómo funciona por dentro.
Está pensada para quien nunca ha programado.

---

## 1. ¿Qué problema resuelve?

Blissens Odontología manejaba sus citas en hojas de Excel y mensajes sueltos de WhatsApp. Este sistema reúne todo en un solo lugar:

- **Agendar** citas sin cruces: el mismo especialista, consultorio o paciente nunca queda en dos citas a la vez.
- **Recordar** a los pacientes por WhatsApp (7 días y 1 día antes), en español o inglés.
- **Hacer seguimiento** a quien no asistió o canceló, para que vuelva.
- Que el **especialista** vea sus pacientes, deje notas clínicas y termine cada cita.
- Que la **administración** vea cómo va cada sede y cada especialista, y maneje usuarios, sedes y precios.

> Todos los datos de la demo son **inventados**: no hay pacientes reales.

---

## 2. Las tres piezas del sistema

El sistema funciona como un restaurante:

| Pieza | En el restaurante | En el sistema | Tecnología | Carpeta |
|---|---|---|---|---|
| **Frontend** | El salón y la carta: lo que ve el cliente | Las pantallas que ves en el navegador | React + Vite (JavaScript) | `frontend/` |
| **Backend** | La cocina: donde se preparan los pedidos y se revisan las reglas | El programa que recibe pedidos y responde | Python + FastAPI | `backend/` |
| **Base de datos** | La despensa: donde se guarda todo | Donde quedan guardadas citas, pacientes, usuarios… | MongoDB | (servicio instalado en tu computador, base `blissens_mvp`) |

```
 Navegador (pantallas)  ──pide──▶  Backend (reglas)  ──lee/guarda──▶  Base de datos
   http://localhost:5173  ◀─responde─  puerto 8000        ◀──────────────  MongoDB :27017
```

**Ejemplo real.** Recepción toca "Confirmar" en una cita:

1. La pantalla (`AccionesCita.jsx`) envía al backend: *"confirma la cita c_0123"*.
2. El backend (`main.py`, función `accion_cita`) revisa varias cosas: que quien lo pide tenga permiso, que la cita exista y que todavía esté "por confirmar".
3. Si todo está bien, cambia el estado en la base de datos y anota quién lo hizo y cuándo.
4. El backend responde con la cita actualizada y la pantalla muestra el aviso *"Asistencia confirmada"*.

**Regla de oro:** las reglas se revisan **en el backend**, aunque la pantalla también las muestre. Así nadie puede saltárselas.

---

## 3. Los roles: quién ve qué

| Rol | Entra con | Qué hace |
|---|---|---|
| **Recepcionista** | recepcionista@blissens.com · 123456 | Citas del día, agenda, pacientes, seguimiento y recordatorios de WhatsApp. **Nunca ve datos clínicos.** |
| **Especialista** | especialista@blissens.com · 123456 | Sus citas, la ficha clínica, terminar la cita con un comentario, su horario y su rendimiento. |
| **Administrador de sede** | liderdesede@blissens.com · 123456 | Todo lo del especialista, además de ver las sedes que tiene asignadas y a sus especialistas. |
| **Administrador de organización** | administrador@blissens.com · 123456 | Todo lo anterior en todas las sedes, más **Oficina**: usuarios, sedes y tratamientos. |
| **Paciente** | Botón "Soy paciente" · cédula 89456123 · celular terminado en 1515 | Ver, confirmar o reagendar sus citas, o pedir cancelarlas. |

---

## 4. Reglas importantes del negocio

- **Sin citas en el pasado.** Las citas que ya pasaron no se modifican.
- **Sin cruces.** Un especialista, un consultorio o un paciente no pueden tener dos citas a la misma hora.
- **El horario manda:**
  - Cada **sede** tiene un horario de atención; fuera de él, la agenda está cerrada.
  - Cada **especialista** elige qué días y franjas atiende, siempre dentro del horario de la sede (en *Mi horario*).
  - El especialista puede **quitar horas o días** de su agenda, como en un calendario.
  - **No puede quitar tiempo donde ya hay una cita**: primero hay que reagendarla.
- **Separación clínica.** Recepción nunca recibe diagnósticos ni notas clínicas. El backend las borra de las respuestas antes de enviarlas.
- **Nada se borra.** Los pacientes no se eliminan y los usuarios se **desactivan**, para conservar el historial.
- **Seguridad del ingreso:**
  - Las claves se guardan cifradas.
  - Si el correo o la clave fallan, el mensaje es siempre el mismo ("Correo o clave incorrectos").
  - Al 5.º intento fallido, la cuenta se bloquea y se avisa a los administradores.
- **Seguimiento automático.** Si un paciente no asiste o cancela, se abre un caso para que recepción lo contacte.

---

## 5. Recorrido por las carpetas

```
03-MVP/
├── backend/                 ← la "cocina" (Python)
│   ├── app/
│   │   ├── main.py          ← TODAS las rutas de la API y las reglas (empieza leyendo su guía al inicio)
│   │   ├── db.py            ← conexión a MongoDB (pymongo)
│   │   ├── seed.py          ← crea los datos de demostración (sedes, especialistas, 220 pacientes, citas)
│   │   ├── plantillas.py    ← textos de WhatsApp en español e inglés
│   │   └── seguridad.py     ← cifrado de claves y sesiones
│   ├── tests/               ← pruebas automáticas que confirman que las reglas se cumplen
│   └── requirements.txt     ← lista de librerías de Python que hay que instalar
│
├── frontend/                ← el "salón" (lo que se ve)
│   ├── src/
│   │   ├── main.jsx         ← punto de arranque
│   │   ├── App.jsx          ← esqueleto: menú, barra superior y qué página se ve
│   │   ├── api.js           ← el "teléfono" para hablar con el backend
│   │   ├── pages/           ← una página por cada opción del menú (Citas, Agenda, Pacientes…)
│   │   ├── components/      ← piezas reutilizables (ventana de cita, línea de tiempo, filtros…)
│   │   └── *.css            ← estilos: colores, tamaños y espacios
│   ├── package.json         ← lista de librerías de JavaScript que hay que instalar
│   └── vite.config.js       ← configura el servidor de la pantalla y lo conecta con el backend
│
├── README.md                ← resumen técnico
├── DECISIONES.md            ← por qué se tomó cada decisión de diseño
├── GUIA_DEL_SISTEMA.md      ← este documento
└── COMO_EJECUTAR.md         ← paso a paso para correr la app en tu computador
```

Cada archivo empieza con un comentario que explica qué hace. Empieza por:

1. `backend/app/main.py`, que trae la guía de la API.
2. `frontend/src/App.jsx`, que explica los conceptos básicos de React.

---

## 6. El viaje de una cita, de principio a fin

1. **Se agenda.** Recepción toca **Nueva cita**:
   - Elige al paciente y al especialista.
   - El sistema muestra los próximos 30 días con espacio y una mini agenda del día elegido.
   - Recepción toca un espacio libre.
   - El backend revisa todas las reglas y guarda la cita como **Por confirmar**.
2. **Se recuerda.** Siete días antes y un día antes aparece un mensaje listo en **Comunicación**:
   - El mensaje sale en el idioma del paciente, con la dirección, el horario y el WhatsApp de su sede.
   - Recepción lo envía por WhatsApp.
3. **Se confirma.** El paciente responde, o confirma desde el portal, y la cita pasa a **Confirmada**.
4. **El paciente llega.** Recepción marca **Llega a la cita**:
   - La cita queda **En sala**.
   - El especialista recibe un aviso.
5. **Se atiende.** El especialista toca **Comenzar cita**:
   - Registra el procedimiento y su comentario.
   - Toca **Guardar y terminar cita**, y la cita queda **Atendida**.
6. **Si algo sale mal.** Si el paciente no llega o cancela, se abre un caso en **Seguimiento** para recuperarlo.
7. **Se mide.** Todo eso alimenta **Rendimiento**: atendidos, ocupación, asistencia y tratamientos realizados.

---

## 7. Palabras que vas a encontrar

| Palabra | Qué significa |
|---|---|
| **API** | La lista de "direcciones" que el backend atiende, por ejemplo `/api/citas`. |
| **Ruta** | Una de esas direcciones. En el frontend también hay rutas para cada página (`/agenda`, `/pacientes`). |
| **Componente** | En React, una pieza de pantalla escrita como función (un botón, una ventana, una página). |
| **Estado (useState)** | Un dato que puede cambiar y hace que la pantalla se vuelva a dibujar. |
| **Token** | Una contraseña temporal que se crea al iniciar sesión y viaja en cada pedido. |
| **Seed** | El archivo que llena la base de datos con datos de prueba. |
| **Colección / documento** | En MongoDB, una colección es como una carpeta (`citas`, `pacientes`) y un documento es una ficha dentro de ella (una cita). Puedes verlas con MongoDB Compass. |
| **Terminal** | La ventana donde se escriben comandos (en VS Code: menú *Terminal → New Terminal*). |
