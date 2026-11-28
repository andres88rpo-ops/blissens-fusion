# 03-MVP · Decisiones del rol Recepcionista

Acordadas con Jason el 2026-11-27. Este archivo manda sobre `01 Contexto LLM/13` y `Claude outputs/14` cuando haya diferencias.
Entrega: sábado 2026-12-05, demo en el computador de Jason.

## Stack
- Backend: Python (FastAPI) + MongoDB
- Frontend: React (Vite)
- Login simulado: se elige el usuario de una lista (no hay contraseñas en el MVP). Los permisos se validan en el backend.
- Para compartir un enlace temporal: reenvío de puertos de VS Code (ver README).

## Estructura del negocio
- Una **organización** tiene muchas **sedes**.
- Una **sede** tiene varios **consultorios** (sillas), especialistas y recepcionistas.
- Especialistas y recepcionistas **pueden rotar entre sedes**: cada usuario tiene una lista de sedes y, para los especialistas, un horario por sede y día.
- Los pacientes son de la organización (se comparten entre sedes).

## Reglas de agenda
- No se crean ni se modifican citas en fechas u horas pasadas.
- No se puede agendar en un espacio ya ocupado:
  - el mismo especialista no tiene dos citas a la vez,
  - el mismo consultorio no tiene dos citas a la vez,
  - el mismo paciente no tiene dos citas a la vez.
- La cita debe caer dentro del horario del especialista en esa sede.
- Las citas canceladas o marcadas como "No asistió" liberan el espacio.
- Tipos de cita visibles para recepción: **Valoración, Control, Diagnóstico** (no se muestran tratamientos ni información clínica).
- El especialista podrá agendar con las mismas reglas que recepción, sin autorización previa (rol Especialista: fase siguiente).

## Estados de la cita
- Por confirmar → Confirmada → En sala → Atendida
- Cancelada · No asistió
- Acciones de recepción en la agenda: **Llega a sala**, **Confirmar**, **No asiste**, **Cancelar**.
- "Llega a sala" (check-in) envía un aviso al especialista (en el MVP, una notificación dentro del sistema).
- "Atendida" la marca el especialista (en el MVP queda en los datos de demo).
- Cancelar es distinto de "No asiste". Los dos crean un caso en Seguimiento; al cancelar se intenta reprogramar.

## Menú de recepción
1. **Inicio**: citas de hoy con sus acciones, pendientes de confirmar, seguimientos prioritarios, recordatorios por enviar.
2. **Agenda**: día, semana y mes; por especialista; crear, mover, cancelar; validación de cruces.
3. **Pacientes**: buscar, crear y editar. **Nunca eliminar.** Ficha administrativa con historial de citas, comunicaciones y notas administrativas.
4. **Seguimiento**: pacientes que no asistieron o cancelaron; registro de gestiones y reprogramación.
5. **Comunicación**: recordatorios de 7 días y 1 día antes de la cita.

## Comunicación (sin costo de API)
- El sistema arma el mensaje desde una plantilla basada en los guiones de la clínica.
- Recepción puede revisar y editar cada mensaje.
- El botón **"Enviar pendientes"** abre WhatsApp (enlace wa.me) con el mensaje ya escrito, uno por uno; recepción solo presiona enviar en WhatsApp.
- Plan Plus (fase siguiente): envío automático con la API de WhatsApp Business de Meta.
- ~~Los mensajes nunca incluyen información clínica~~ → cambiado el 2026-11-27: los mensajes nombran el servicio (tipo de cita + plan, ej. "control de ortodoncia") para que el paciente tenga claridad. La interfaz de recepción sigue sin diagnósticos ni notas clínicas.
- Enviar un recordatorio **no** significa que el paciente confirmó; la confirmación se marca aparte.

## Datos
- Solo datos sintéticos, generados con fechas relativas al día en que se cargan (para que la demo siempre tenga citas "hoy").

## Historial del paciente en Inicio (2026-11-27)
- En la agenda del día, el botón ⌄ junto a ⋮ despliega debajo de la fila el historial del paciente; al cerrarlo se enrolla de nuevo. No es una ventana emergente.
- Línea de tiempo deslizable (izquierda y derecha, con el dedo, arrastrando o con flechas). Colores: verde asistió, amarillo no asistió, rojo canceló, azul reagendó; gris para las próximas.
- Debajo de cada punto, fecha y hora. Al tocar un punto se muestran solo las notas de recepción de ese día.
- Resumen: total de citas y porcentaje de cada tipo (suman 100 %).
- Avance del tratamiento = citas atendidas / citas del plan (las no asistidas y canceladas no cuentan). Recepción ve los números, no el nombre del tratamiento.
- Citas por plan en la demo (estimadas desde las frecuencias de `01 Contexto LLM/14`, por validar): ortodoncia 24, rehabilitación 10, implantes 8, fase higiénica 6, operatoria 4, endodoncia 3, cirugía 3.

## Pacientes extranjeros y mensajes bilingües (2026-11-27)
- La ficha del paciente tiene **Idioma: Español / Inglés**. Los pacientes en inglés llevan la etiqueta **EN** en todas las listas.
- Todos los mensajes salen en el idioma de la ficha, con el banco de `01 Contexto LLM/16 plan de choque bilingüe`:
  - 7 días antes: A1 · 1 día antes: A3 si la cita es de Control (continuidad), si no A2.
  - Al cancelar: B1 · al no asistir: B3 · seguimiento día 3: C1, día 7: C2, día 15: C3.
- `{{opcion_1}}` y `{{opcion_2}}`: el sistema propone las dos próximas horas libres del mismo especialista en la sede (en días distintos, desde mañana). La recepcionista puede editar el texto antes de abrir WhatsApp.
- Horario real: L–V 8:00 a.m. – 5:00 p.m. y sábados 8:00 a.m. – 12:00 m. El Poblado usa la dirección real (Torre Médica 2, Cons. 1156 y 1157); Laureles es ficticia. Cada sede tiene 4 consultorios.

## Inicio y listas (2026-11-27)
- Filas desplegables iguales en Inicio, Pacientes, Seguimiento y Comunicación: se toca la flecha o la fila y se abre la información del paciente (vista de recepción). Las demás filas se atenúan.
- "Línea de tiempo del tratamiento" abre en la fecha de hoy; solo el punto de hoy acepta comentarios de recepción. En Pacientes la línea es vertical.
- Filtros de la agenda del día: Todas, En cita, Confirmada, Por confirmar, Cancelada, No asiste.
- "Llega a sala" pasa a **"Llega a la cita"**: el paciente sale de la lista y queda en el bloque **Pacientes en cita** (nombre, consultorio, hora, especialista). Cerrar la cita será del rol Especialista.
- "No asiste" solo aparece cuando ya pasó la hora de la cita. "Mover / editar" pasa a **"Reagendar"**.
- Botón flotante **Nueva cita** en todas las pantallas. El buscador superior busca por nombre o correo.
- Al cancelar o marcar no asiste se abre "Reagendar de inmediato" con el mensaje B1/B3 listo.

## Gestión: motivos y estados (2026-11-27, ronda 3)
- Un caso de Seguimiento tiene **motivo** (por qué está) y **estado de avance** (cómo va). Un paciente puede tener varios motivos a la vez, nunca el mismo dos veces abierto.
- Motivos (8): Canceló · No asistió · Reagendó · Sin iniciar tratamiento · Inactivo (+3 meses) · Abono pendiente · Urgencia · Lista de espera.
  - Automáticos: Canceló y No asistió (al marcarlos), Reagendó (desde 2 reagendamientos), Sin iniciar tratamiento (solo valoración y 30 días sin volver), Inactivo (90 días sin citas).
  - A mano desde Pacientes (⋮): Abono pendiente, Urgencia, Lista de espera, Reagendó.
- Estados de avance (7): Por contactar · Contactado · Sin respuesta · Quiere reagendar · Reagendado · No desea continuar · Resuelto. El estado es obligatorio al registrar una gestión.
- Reagendado sale de "Pacientes a gestionar" y pasa al bloque "Pacientes reagendados".
- Mensajes por motivo (archivo 16): Canceló B1/B2/F1/F2/C1–C3 · No asistió B3/C1–C3 · Reagendó F3/B2 · Sin iniciar E1/F2 · Inactivo E2 · Abono D1–D3 · Urgencia F4 · Lista de espera E3 · paciente EN: + F5.
- Mensajes legibles: sin enlaces wa.me codificados ni asteriscos, con pocos emojis; el paciente responde en el mismo chat. Solo se dejan Maps y blissens.com.
- Estados en Pacientes: los del día (Llegó a la cita, Por confirmar, Confirmada, Reagendó, No asistió, Canceló) + los motivos de gestión abiertos.

## Pantallas (2026-11-27, ronda 3)
- Ancho mínimo 600 px. Horario L–V 8:00–5:00 p. m., sábado 8:00–12:00 m.
- Inicio: tarjetas, "Pacientes en cita" y "Seguimiento de citas" quedan fijos arriba y se compactan al bajar; "Agenda del día" con título fijo y opción de ocultar la lista; filtros 3 + 3 en celular.
- Línea de tiempo: punto gris sin relleno = Agendada; cada punto tiene texto de ayuda al pasar el mouse; leyenda debajo.
- Seguimiento: tarjetas por motivo con porcentaje; secciones Información general, Mensaje, Notas de la gestión, Total de citas, Línea de tiempo, Mensajes en la línea de tiempo.
- Comunicación: "Clientes a notificar", filtros Mañana (siguiente día hábil) y En 7 días; varias plantillas para escoger por cliente; la línea de tiempo va sin notas.
- Pacientes: buscador y "Registrar paciente" fijos; desplegable vertical en celular y horizontal en web; "Ver ficha completa" destacado.
- Ficha: información en grupos; todos los mensajes y notas en una bitácora con filtros.
- Agenda en celular: Hoy · fecha · flechas; día en lista por hora, semana en cuadrícula, mes en cuadrícula; detalle por secciones. Recepción no ve "Ver ficha" en el detalle de la cita.

## Ronda 4 (2026-11-27)
- Ancho mínimo 360 px (el celular más común); hasta ese ancho todo cabe sin desplazamiento lateral.
- Al desplegar un paciente, su fila sube justo debajo de lo fijo y la información se recorre en su propio espacio: el nombre no se pierde y al llegar al final no salta al siguiente paciente.
- Inicio web: "Seguimiento de citas" en la columna derecha, encima de WhatsApp. Celular: arriba, debajo de "Pacientes en cita" (uno encima del otro). Los bloques abiertos se cierran al empezar a hacer scroll.
- Seguimiento de citas: un paciente por línea; punto = estado de avance más urgente; EN; hasta 2 seguimientos (motivo · estado) y "+N"; tocar el paciente lleva a su caso.
- Tarjetas de números: en celular salen pequeñas desde el inicio (número, título, comentario e ícono); al hacer scroll se reducen a una fila.
- Información del cliente: en web en una fila distribuida; en celular apilada.
- Agenda: el detalle de la cita es una ventana centrada, con la línea de tiempo vertical.

## Ronda 5 (2026-11-27)
- El comentario de gestión solo se puede escribir el día de la cita del paciente (también lo valida el backend). La línea de tiempo siempre abre en hoy.
- Títulos de sección fijos al hacer scroll y sin descripciones: Citas del día, Agenda, Pacientes, Seguimiento, Comunicación. "Cada cita, una sonrisa." queda como eslogan debajo del bloque de WhatsApp.
- Inicio web: la columna derecha (Seguimiento de citas + WhatsApp + eslogan) se queda fija al hacer scroll.
- Tarjetas pequeñas (web al hacer scroll, celular siempre): ícono o punto, número y porcentaje en Seguimiento; sin texto.
- Información del cliente en tres espacios: Identificación / Idioma · Celular / Email · Ver ficha completa.
- Pacientes: nombre y celular · ES/EN · estados · próxima cita (solo web) · ⌄ ⋮.
- Agenda web: detalle con línea horizontal; en celular vertical. Comunicación sigue sin notas.

## Ronda 6 (2026-11-27)
- Seguimiento de citas: flecha → a la derecha de cada paciente.
- Celular: los filtros de "Agenda del día" y "Pacientes a gestionar" son un botón con ícono que despliega las opciones (en web siguen las fichas).
- Comunicación: Por enviar · Enviados · Omitidos como selector tipo Día/Semana/Mes; Mañana y En 7 días siguen como fichas.
- Celular, filas en una línea: Seguimiento = paciente (nombre y doctora) · botón del color del motivo con el día · estado · ⌄ ⋮. Comunicación = cliente (nombre y doctora) · día · hora · ⌄ ⋮.

## Cancelar y No asiste (2026-11-27)
- La ventana de cancelar tiene **Mejor reagendar**: si el paciente solo quiere otra fecha, se mueve la cita y no se abre seguimiento.
- Después de cancelar o marcar "No asiste" se abre **Gestión de la cancelación / inasistencia**:
  1. Reagendar ya: los dos horarios libres sugeridos se agendan en un toque (mismo especialista, tipo y duración; el consultorio se elige solo) y el caso pasa a Reagendado; o "Ver otros horarios".
  2. Mensaje por WhatsApp (categoría, mensaje, texto editable).
  3. Registrar gestión: estado obligatorio + canal + nota.
  - "Cerrar (queda en Seguimiento)" deja el caso abierto.

## Ronda 7 (2026-11-27)
- Sin "baile" al hacer scroll: la zona fija deja un relleno invisible al compactarse (la página no se mueve) y los encabezados de lista mantienen su alto.
- Filtros de "Agenda del día" y "Pacientes a gestionar": fichas arriba; al hacer scroll, un solo botón de filtro en el mismo espacio (web). En celular siempre el botón.
- "Pacientes a gestionar" ya no tiene Abiertos/Cerrados: "Cerrados" es una opción del filtro.
- Fecha del caso en texto normal; en celular con un puntico del color del motivo.
- Botón de cerrar del paciente abierto en rojo, en todas las vistas.
- Buscador: nombre y correo a la izquierda, celular a la derecha, en negrita.
- Pacientes: sin celular en la fila; ⌄ y ⋮ al extremo derecho; en celular el buscador queda visible y "Registrar paciente" se muestra como ícono.

## Ingreso y portal del paciente (2026-11-27)
- Pantalla de ingreso con tres caminos: Soy paciente · Trabajo en el consultorio · Crear organización (próximamente).
- Personal: correo + clave (guardada cifrada, PBKDF2) + sede. Por ahora solo entra Recepción; los demás perfiles ven "próximamente".
- Paciente: cédula + últimos 4 dígitos del celular. Puede confirmar, reagendar él mismo (horarios libres del mismo especialista), pedir cancelar y pedir cita de diagnóstico.
  - Cancelar no cancela sola: abre WhatsApp con la recepcionista y anota la solicitud en Seguimiento (motivo "Solicitud del paciente"); la recepcionista cancela después de hablar con el paciente.
  - Diagnóstico: persona nueva se inscribe con cédula, nombre, correo y celular; registrada o nueva, se abre WhatsApp y queda la solicitud en Seguimiento.
- Botón de filtro: al hacer scroll se ubica a la derecha del encabezado (junto a la flecha en Agenda del día).

## Perfil Especialista (2026-11-27)
- Entra con correo y clave (especialista@blissens.com). Menú: **Citas · Agenda · Pacientes · Rendimiento**. No ve Inicio, Seguimiento ni Comunicación (el backend también lo bloquea).
- **Citas:** como el Inicio de recepción pero solo con sus pacientes de la sede donde entró (en sala, atendidos, por confirmar, confirmados), con navegación por días. Sin WhatsApp ni Seguimiento de citas.
- **Agenda:** toda la sede; las citas de otros especialistas se ven tenues y las suyas destacadas.
- **Pacientes:** solo los de la sede (con citas en ella).
- **Ficha (sección "Atención del especialista", recepción no la ve):**
  - Comentario de especialista: solo el día de la cita del paciente.
  - Ver ficha médica: historia clínica con las notas de todos los especialistas; cada uno edita solo las suyas.
  - Terminar cita: solo con el paciente en sala; pide comentario de cita obligatorio; la cita queda Atendida.
- **Rendimiento:** atendidos, programadas, ocupación, nuevos, asistencia, avance promedio, seguimientos abiertos, asistencia del mes y atendidos por semana; comparación con el mes anterior; por sede si trabaja en varias.

## Especialista, ronda 2 (2026-11-27)
- **Agenda:** solo ve sus propias citas y solo agenda consigo mismo (no tiene permiso para ver ni agendar a otros especialistas; lo valida el servidor). Al tocar una cita se abre la **ficha completa** del paciente.
- **Historia médica:** botón que abre en otra pestaña el enlace a la historia clínica en el CRM odontológico del consultorio. Si el paciente no tiene enlace, el especialista lo asigna ahí mismo (debe empezar por https://). Solo el especialista lo ve.
- **Procedimiento de la cita:** el especialista lo elige del catálogo de servicios (01 Contexto LLM/14), sugerido según el plan del paciente; es obligatorio para terminar la cita. Recepción no lo ve.
- **Rendimiento:** se agrega "Tratamientos realizados en el mes" con cantidad y porcentaje por procedimiento.
- **Notas:** las de especialista pasan a "Todas las notas" en la ficha (filtros: Notas de especialista · Notas de recepción); el especialista ya no ve Comunicaciones ni Seguimiento ahí. Bajo la línea de tiempo cada nota indica si es de Recepción o de Especialista.
- **Citas:** subtítulo "Pacientes asignados para el [día]"; sin teléfono en la lista.
- **Paciente desplegado (todas las listas):** la información se ve completa, la fila del paciente queda fija arriba al hacer scroll y al llegar al final el scroll hace una pausa antes de pasar a los otros pacientes.

## Roles de administración y ajustes de plataforma (2026-11-27)
**Roles:** paciente (portal), recepcionista, especialista, administrador de sede y administrador de organización. Todos menos la recepcionista trabajan como especialistas (atienden sus citas); los administradores solo ven opciones extra.
- Usuarios de demo: administrador@ = Dr. Juan Vélez (organización + especialista, dos sedes); liderdesede@ = Dr. Santiago Gil (sede El Poblado + especialista). No se crean usuarios administrativos "sueltos".
- **Administrador de sede:** Citas (las suyas) · Citas de la sede (vista de recepción) · Agenda general de la sede · Pacientes · Seguimiento · Comunicación · Rendimiento de la sede y por especialista. Lee las notas de otros especialistas pero solo edita las suyas.
- **Administrador de organización:** todo lo anterior + **Usuarios** (listar, crear, modificar, asignar sedes —es quien asigna sedes al administrador de sede— y **desactivar**, nunca eliminar, para conservar el registro de quién trabajó) + **Configuración** en el aside, debajo del bloque de la sede (sedes de la organización y tratamientos con precios: crear y modificar).
- **Crear organización** desde el ingreso: organización, primera sede (dirección y consultorios) y su administrador (que también atiende). Se cargan los 9 tratamientos base con precios de demostración. Cada organización ve solo sus sedes, usuarios y pacientes.

**Ingreso:**
- Mensaje genérico "Correo o clave incorrectos" (no revela si el correo existe). Máximo 4 intentos; al 5.º la cuenta se bloquea.
- El bloqueo avisa a los administradores de la organización y de las sedes del usuario: en la campana, en Usuarios y en una franja bajo la barra superior que se mantiene hasta que un administrador usa **"Cambiar clave de usuario"** (desbloquea y cierra el aviso).
- Sede elegida con más contraste; quien tiene una sola sede entra directo. Todos los perfiles del consultorio aterrizan en **Citas** (para recepción, "Inicio" pasa a llamarse "Citas").
- Portal: texto de bienvenida de 16 px ("Si ya eres nuestro paciente, ¡bienvenido!…"). Con citas, el botón es **"Volver al inicio"** → mensaje de agradecimiento → pantalla de ingreso. Sin citas sigue "Pedir una cita de diagnóstico".

**Plataforma:**
- Todas las páginas: título y descripción debajo, fijos arriba.
- Pacientes no seleccionados: atenuados y en "esqueleto" de baja fidelidad (texto como líneas grises redondeadas, chips grises vacíos). Paciente seleccionado: franja de información (identificación, idioma, celular, email, botón) resaltada en verde #2F6B57.
- Idioma: "Inglés" (sin "(paciente extranjero)").
- "Ver ficha completa" → **"Ficha del paciente"**, que se abre en una ventana (modal) desde cualquier lista, la Agenda y el buscador.
- Aside "Tu sede": se quita "Operación activa"; el número de consultorios va en 30 px con "Consultorios" debajo, alineado a la izquierda.
- "Pacientes en sala / en cita" no se reduce al hacer scroll.

**Atención del especialista (ficha):** botón **"Comenzar cita"** (especialistas y administradores), activo solo con el paciente en sala. Abre: datos de la cita · interruptor "¿Desea agregar la URL de la historia clínica?" (guardada muestra "Modificar"; apagarla avisa que se borra definitivamente y pide confirmar) · línea separadora · "Procedimiento de la cita" (tratamiento realizado + comentario largo obligatorio) · **"Guardar y terminar cita"** con confirmación. El comentario queda en las notas del especialista.

**Notas de la cita (canal recepción ↔ especialista):** en la línea de tiempo, el día de la cita ambos escriben. Título para recepción: "Notas de la cita para el especialista"; para especialistas y administradores: "Notas de la cita para el recepcionista". Cada nota muestra autor → destinatario (p. ej. "Penélope Díaz → Dra. Laura Mejía"). Debajo, las otras notas de esa fecha. El especialista no ve gestiones de Seguimiento ni Comunicación.

**Especialista · Citas:** subtítulo "Pacientes asignados para el [día]"; al abrir un paciente: información, "¿Cómo voy con mi tratamiento?" (números y barra de avance), línea de tiempo y notas de la cita.

**Rendimiento:** por **día, semana o mes** (comparado con el periodo anterior); "Tratamientos realizados" con el total de citas atendidas. Administración ve la sede en general y cada especialista (tabla y detalle), y su propio rendimiento.

## Citas, Oficina y Rendimiento de administración (2026-11-27)
**Títulos de Citas:** especialista "Mis citas" · recepcionista "Citas del día" · administradores "Citas".

**Citas de administración** (de sede y de organización). Desaparece "Citas de la sede" del menú: ahora es un filtro debajo del título, con el estilo de "Pacientes en sala".
- **Sedes:** botón por sede; encendida, muestra todas las citas de esa sede.
- **Especialistas | Mis citas:** botones de las sedes donde atiendo; encendido, muestra mis citas en esa sede.
- **Flecha de Especialistas:** lista de los demás especialistas (nombre · botones de las sedes donde atiende); cada sede encendida suma sus citas de esa sede.
- Todo lo encendido se suma. La selección se recuerda mientras dure la sesión.
- El administrador de organización ve todas las sedes de la organización; el de sede solo las que tiene asignadas.
- Las acciones (llega, confirmar, no asiste, cancelar) funcionan sobre citas de cualquier sede visible. Para reagendar una cita de otra sede hay que cambiar a esa sede, porque el formulario usa sus consultorios y horarios.

**Menú de administración:** Citas · Agenda · Pacientes · Seguimiento · Comunicación · Rendimiento. Debajo del bloque "Tu sede", **Oficina** (engranaje), que reemplaza a "Configuración" y a "Usuarios".

**Oficina** (bloques que se abren con la flecha; flecha abajo muestra, arriba oculta):
- **Usuarios** (+ Crear usuario). Cada fila muestra nombre, rol en un color de contraste y estado. Al abrirla se ven correo, **celular** (dato nuevo), rol, sedes y especialidad, con los botones Cambiar clave de usuario y Modificar.
- **Sedes de la organización** (+ Crear sede). Arriba va el WhatsApp de la organización. Cada fila muestra nombre y consultorios; al abrirla se ven dirección, WhatsApp de la sede, enlace de Maps, horario y especialistas.
  - Cada sede usa el WhatsApp de la organización (un solo número para todas) o un **número propio**.
  - El recordatorio de 7 días lleva el número y el horario de su sede, así que las plantillas cambian según la sede.
  - Al cambiar un número, los recordatorios pendientes se vuelven a generar.
- **Tratamientos y precios** (+ Crear tratamiento). Al abrir uno se ven su descripción y la cuenta precio − costo (materiales, laboratorio) = **ganancia**, con el porcentaje del precio. Los costos y las descripciones son de demostración.
- **Oficina es solo del administrador de organización** (el administrador de sede no la ve). El administrador de sede sigue recibiendo el aviso de cuentas bloqueadas de sus sedes y puede usar "Cambiar clave de usuario" desde la franja roja.

**Rendimiento de administración.** Debajo del título van los botones **Sedes · Especialistas · Mi rendimiento**; Día, Semana y Mes van encima de la fecha, a la izquierda.
- **Sedes:** lista con nombre, horario, atendidos y ocupación. La flecha muestra dirección, consultorios, especialistas, WhatsApp, citas y asistencia. El botón de cada sede la suma a las gráficas.
- **Especialistas:** el mismo filtro de Citas; cada especialista encendido, en cada sede, se suma a las gráficas.
- Encima de las gráficas se lee qué se está sumando.

**Datos de demostración:**
- El Dr. Santiago Gil (administrador de sede) ahora también atiende en Laureles los miércoles.
- WhatsApp de la organización: +57 300 555 0101. Laureles tiene uno propio: +57 301 555 0202. Ninguno de los dos es el número real.
- Horarios: El Poblado atiende de lunes a viernes de 8:00 a 17:00 y sábados de 8:00 a 12:00; Laureles, de lunes a viernes de 8:00 a 18:00.

## Agenda, Mi horario y ventana de citas (2026-11-27)
**Horario:**
- La agenda funciona solo dentro del horario de cada sede. Fuera de él, la agenda está cerrada para todos.
- Cada especialista organiza su tiempo dentro de ese horario: qué días y en qué franjas atiende en cada sede.
- Puede quitar horas o días de su agenda, como en un calendario (vacaciones, diligencias, un día libre).
- **No se puede quitar tiempo donde ya hay una cita**, ni con un bloqueo ni cambiando el horario semanal: primero hay que reagendar la cita. El sistema dice cuál cita lo impide.
- Lo quitado deja de ofrecerse en todas partes: Nueva cita, Reagendar, portal del paciente y opciones de los mensajes.

**Mi horario** (menú de especialistas y administradores):
- Horario semanal por sede (franjas por día, limitadas al horario de la sede).
- "Quitar horas o días": un día, varios días o un rango de horas, en una sede o en todas, con motivo.
- Lista del tiempo quitado, con el botón "Devolver a la agenda".
- La administración puede elegir a otro especialista de sus sedes y gestionar su horario.

**Ventana de citas:**
- Desde "Nueva cita", el título y el botón dicen "Nueva cita". Desde "Reagendar" (y desde Seguimiento), dicen "Reagendar cita".
- En lugar del calendario libre se muestran los próximos **30 días** en que el especialista atiende en esa sede y tiene horas libres, cada uno con su número de horas.
- Debajo va una **mini agenda** del día elegido: espacios libres (se pueden tocar), ocupados, no disponibles (con el motivo) y sin consultorio. Al reagendar, la hora actual de la cita aparece marcada.

**Mis pacientes (Citas del especialista y de administración):** se agregan los filtros "No asistió" y "Canceladas".

**Datos de demostración:** la Dra. Laura Mejía tiene un día quitado ("Congreso de rehabilitación oral"). La Dra. Camila Restrepo tiene sábados en su horario, pero Laureles no abre los sábados, así que ese día no se ofrece.

## Descargar la base de datos (2026-11-27)
En Oficina, a la derecha del título, el administrador de organización tiene el botón **"Descargar datos"**:
- **Excel (.xlsx):** un archivo con una hoja por tabla (organizaciones, sedes, consultorios, usuarios, pacientes, citas, seguimientos, mensajes, notificaciones, tratamientos, bloqueos).
- **CSV (.zip):** un archivo `.csv` por tabla, con tildes legibles en Excel.
- Solo se exportan los datos de su organización. **Nunca se exportan las claves** ni los tokens de sesión.
- Las listas y los sub-documentos (horarios, historial, notas) van como texto JSON en su celda.
- Requiere la librería `openpyxl` (agregada a `requirements.txt`).
