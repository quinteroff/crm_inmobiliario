@"
# Documentación Técnica — Micro-CRM Inmobiliario (RE/MAX Momentum)

## 1. Qué hace el sistema
Aplicación web local monolítica desarrollada en **Python + FastAPI + SQLAlchemy + Jinja2** sobre **MySQL (XAMPP)**, diseñada para centralizar el trabajo diario entre el asesor y su asistente en **RE/MAX Momentum** desde una sola vista (`/?tab=...`):

* **Cartera de Leads (`/?tab=clientes`):**
  * Registro de clientes/prospectos con `nombre`, `telefono`, `origen` (`Marketplace`, `WhatsApp`, `Referido`, `Instagram`), `requerimiento` y `fecha_creacion` opcional.
  * Búsqueda por texto (`q_cliente`), cambio rápido de `estado` (*En Seguimiento*, *Cita / Visita*, *Negociación*, *Cerrado*, *Descartado*), ajuste de `fecha_creacion`, eliminación y botón **Match** por cliente.
* **Captaciones / Inventario (`/?tab=captaciones`):**
  * Alta y edición de asesores (`nombre_completo`, `telefono`, `inmobiliaria_asesor`) con generación automática de código `ASINxxxx` (`generar_siguiente_id_asesor`) y enlace directo a WhatsApp.
  * Alta, edición (incluido ajuste de `monto`, `propiedad`, `accion`, `publicada` e `id_asesor`) mediante modal y eliminación de captaciones.
  * Barra de búsqueda y filtros superior fija (`sticky`) con búsqueda escalonada: prioriza coincidencia ideal (zona + tipo + cercanía al monto objetivo), luego misma zona y más abajo alternativas similares (como otros apartamentos y/o casas) en orden ascendente de precio (`monto ASC`). El campo `Presupuesto Máx ($)` actúa como tope estricto (`monto <= precio_max`) cuando se indica.

---

## 2. Estructura de la base de datos y relaciones
Base de datos MySQL: `crm_inmobiliario_db` (definida en `database.py` y `modelos.py`).

### Tabla `clientes` (`modelos.Cliente`)
* `id`: `Integer`, `primary_key=True`, `index=True`.
* `nombre`: `String(150)`, `nullable=False`.
* `telefono`: `String(50)`, `nullable=False`.
* `origen`: `String(50)`, `nullable=False`.
* `requerimiento`: `Text`, `nullable=False`.
* `estado`: `String(50)`, `default="En Seguimiento"`.
* `fecha_creacion`: `DateTime`, `default=func.now()`.
* `fecha_actualizacion`: `DateTime`, `default=func.now()`, `onupdate=func.now()`.
* `fecha_ultimo_contacto`: `DateTime`, `default=func.now()`, `onupdate=func.now()`.

### Tabla `asesores` (`modelos.Asesor`)
* `id`: `Integer`, `primary_key=True`, `index=True`.
* `id_asesor`: `String(50)`, `unique=True`, `index=True`, `nullable=False` (formato `ASINxxxx`).
* `nombre_completo`: `String(150)`, `nullable=False`.
* `telefono`: `String(50)`, `nullable=True`.
* `inmobiliaria_asesor`: `String(120)`, `default="Independiente"`.
* **Relación:** `captaciones = relationship("Captacion", back_populates="asesor")` (**1 a muchos**).

### Tabla `captaciones` (`modelos.Captacion`)
* `id`: `Integer`, `primary_key=True`, `index=True`.
* `id_asesor`: `String(50)`, `ForeignKey("asesores.id_asesor")`, `nullable=False`.
* `propiedad`: `Text`, `nullable=False`.
* `accion`: `String(30)`, `nullable=False` (`VENTA` / `ALQUILER`).
* `monto`: `Numeric(12, 2)`, `nullable=False`.
* `publicada`: `String(10)`, `default="SI"`.
* **Relación:** `asesor = relationship("Asesor", back_populates="captaciones")` (**muchos a 1**).

---

## 3. Flujo de datos del sistema
1. **Interfaz (`templates/index.html`):** Envía formularios `POST` y consultas `GET /` (pestañas, filtros, botón **Match**, modal de edición de captaciones, edición de asesores).
2. **Rutas y control (`main.py`):** Recibe parámetros, invoca funciones de `crud.py`, gestiona el salto `/clientes/{cliente_id}/match` con `match_cliente_id` y devuelve `RedirectResponse` (`303`) o `TemplateResponse` con Jinja2.
3. **Lógica de negocio y consultas (`crud.py`):** Limpia/formatea textos y teléfonos, calcula el siguiente `ASINxxxx`, analiza consultas libres (`analizar_consulta_propiedad`), ordena captaciones por relevancia/precio y ejecuta el CRUD.
4. **Persistencia (`modelos.py` + `database.py` -> MySQL):** SQLAlchemy lee y escribe en `crm_inmobiliario_db` usando `joinedload(modelos.Captacion.asesor)` para cargar asesor y captación sin consultas N+1.

---

## 4. Reglas obligatorias de continuidad (No romper sin consentimiento)
* **No renombrar** tablas ni columnas de `clientes`, `asesores` y `captaciones`, ni alterar la relación `captaciones.id_asesor -> asesores.id_asesor` (`ASINxxxx`).
* **No cambiar** la lógica de pestañas, buscador `sticky`, búsqueda escalonada con orden ascendente en alternativas, modal de edición de captaciones, edición de asesores ni el botón **Match** sin pedir aprobación previa.
* **Proponer antes de codificar** cualquier cambio de estructura o comportamiento, y entregar archivos completos al aplicar cambios aprobados.
"@ | Out-File -FilePath DOCUMENTACION_CRM.md -Encoding utf8