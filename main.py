from typing import Optional
from urllib.parse import urlencode
from fastapi import FastAPI, Request, Form, Depends
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

import modelos
import crud
from database import motor, SesionLocal

# Crear tablas en MySQL si no existen
modelos.Base.metadata.create_all(bind=motor)

app = FastAPI(title="Micro-CRM Inmobiliario | RE/MAX Momentum")
templates = Jinja2Templates(directory="templates")

def obtener_bd():
    bd = SesionLocal()
    try:
        yield bd
    finally:
        bd.close()

def construir_url_captaciones(
    q_propiedad: Optional[str] = None,
    accion: Optional[str] = None,
    precio_max: Optional[str] = None,
    match_cliente_id: Optional[int] = None
) -> str:
    params = {"tab": "captaciones"}
    if q_propiedad and q_propiedad.strip():
        params["q_propiedad"] = q_propiedad.strip()
    if accion and accion.strip():
        params["accion"] = accion.strip()
    if precio_max and str(precio_max).strip():
        params["precio_max"] = str(precio_max).strip()
    if match_cliente_id:
        params["match_cliente_id"] = match_cliente_id
    return f"/?{urlencode(params)}"


# --- VISTA PRINCIPAL UNIFICADA (LEADS + CAPTACIONES) ---

@app.get("/", response_class=HTMLResponse)
def inicio(
    request: Request,
    tab: str = "clientes",
    q_cliente: Optional[str] = None,
    q_propiedad: Optional[str] = None,
    accion: Optional[str] = None,
    precio_max: Optional[str] = None,
    match_cliente_id: Optional[int] = None,
    bd: Session = Depends(obtener_bd)
):
    clientes = crud.obtener_clientes(bd, busqueda=q_cliente)
    asesores = crud.obtener_asesores(bd)
    siguiente_id_asesor = crud.generar_siguiente_id_asesor(bd)
    
    monto_limite = None
    if precio_max and precio_max.strip():
        try:
            monto_limite = float(precio_max)
        except ValueError:
            monto_limite = None

    captaciones = crud.obtener_captaciones(
        bd,
        busqueda=q_propiedad,
        accion=accion,
        precio_max=monto_limite
    )

    cliente_match = None
    if match_cliente_id:
        cliente_match = crud.obtener_cliente_por_id(bd, match_cliente_id)

    return templates.TemplateResponse(
        "index.html",
        {
            "request": request,
            "tab": tab,
            "clientes": clientes,
            "asesores": asesores,
            "siguiente_id_asesor": siguiente_id_asesor,
            "captaciones": captaciones,
            "cliente_match": cliente_match,
            "q_cliente": q_cliente or "",
            "q_propiedad": q_propiedad or "",
            "accion": accion or "",
            "precio_max": precio_max or ""
        }
    )


# --- RUTA DE MATCH AUTOMÁTICO DESDE UN LEAD ---

@app.get("/clientes/{cliente_id}/match")
def ruta_match_cliente(cliente_id: int, bd: Session = Depends(obtener_bd)):
    cliente = crud.obtener_cliente_por_id(bd, cliente_id)
    if not cliente:
        return RedirectResponse(url="/?tab=clientes", status_code=303)

    criterios = crud.extraer_parametros_match(cliente.requerimiento)
    url_destino = construir_url_captaciones(
        q_propiedad=criterios["q_propiedad"],
        accion=criterios["accion"],
        precio_max=criterios["precio_max"],
        match_cliente_id=cliente.id
    )
    return RedirectResponse(url=url_destino, status_code=303)


# --- RUTAS DE CLIENTES (LEADS) ---

@app.post("/clientes/crear")
def ruta_crear_cliente(
    nombre: str = Form(...),
    telefono: str = Form(...),
    origen: str = Form(...),
    requerimiento: str = Form(...),
    fecha_creacion: Optional[str] = Form(None),
    bd: Session = Depends(obtener_bd)
):
    crud.crear_cliente(bd, nombre, telefono, origen, requerimiento, fecha_creacion)
    return RedirectResponse(url="/?tab=clientes", status_code=303)

@app.post("/clientes/{cliente_id}/editar-fecha")
def ruta_editar_fecha(
    cliente_id: int,
    fecha_creacion: str = Form(...),
    bd: Session = Depends(obtener_bd)
):
    crud.actualizar_fecha_cliente(bd, cliente_id, fecha_creacion)
    return RedirectResponse(url="/?tab=clientes", status_code=303)

@app.post("/clientes/{cliente_id}/estado")
def ruta_actualizar_estado(
    cliente_id: int,
    estado: str = Form(...),
    bd: Session = Depends(obtener_bd)
):
    crud.actualizar_estado_cliente(bd, cliente_id, estado)
    return RedirectResponse(url="/?tab=clientes", status_code=303)

@app.post("/clientes/{cliente_id}/eliminar")
def ruta_eliminar_cliente(cliente_id: int, bd: Session = Depends(obtener_bd)):
    crud.eliminar_cliente(bd, cliente_id)
    return RedirectResponse(url="/?tab=clientes", status_code=303)


# --- RUTAS DE ASESORES Y CAPTACIONES (INVENTARIO / MATCHMAKING) ---

@app.post("/asesores/crear")
def ruta_crear_asesor(
    nombre_completo: str = Form(...),
    telefono: Optional[str] = Form(""),
    inmobiliaria_asesor: Optional[str] = Form("Independiente"),
    q_propiedad: Optional[str] = Form(None),
    accion: Optional[str] = Form(None),
    precio_max: Optional[str] = Form(None),
    match_cliente_id: Optional[int] = Form(None),
    bd: Session = Depends(obtener_bd)
):
    crud.crear_asesor(bd, nombre_completo, telefono, inmobiliaria_asesor)
    return RedirectResponse(
        url=construir_url_captaciones(q_propiedad, accion, precio_max, match_cliente_id),
        status_code=303
    )

@app.post("/asesores/editar")
def ruta_editar_asesor(
    id_asesor: str = Form(...),
    nombre_completo: str = Form(...),
    telefono: Optional[str] = Form(""),
    inmobiliaria_asesor: Optional[str] = Form("Independiente"),
    q_propiedad: Optional[str] = Form(None),
    accion: Optional[str] = Form(None),
    precio_max: Optional[str] = Form(None),
    match_cliente_id: Optional[int] = Form(None),
    bd: Session = Depends(obtener_bd)
):
    crud.actualizar_asesor(bd, id_asesor, nombre_completo, telefono, inmobiliaria_asesor)
    return RedirectResponse(
        url=construir_url_captaciones(q_propiedad, accion, precio_max, match_cliente_id),
        status_code=303
    )

@app.post("/captaciones/crear")
def ruta_crear_captacion(
    id_asesor: str = Form(...),
    propiedad: str = Form(...),
    accion: str = Form(...),
    monto: float = Form(...),
    publicada: str = Form("SI"),
    q_propiedad: Optional[str] = Form(None),
    precio_max: Optional[str] = Form(None),
    match_cliente_id: Optional[int] = Form(None),
    bd: Session = Depends(obtener_bd)
):
    crud.crear_captacion(bd, id_asesor, propiedad, accion, monto, publicada)
    return RedirectResponse(
        url=construir_url_captaciones(q_propiedad, accion, precio_max, match_cliente_id),
        status_code=303
    )

@app.post("/captaciones/{captacion_id}/editar")
def ruta_editar_captacion(
    captacion_id: int,
    id_asesor: str = Form(...),
    propiedad: str = Form(...),
    accion: str = Form(...),
    monto: float = Form(...),
    publicada: str = Form("SI"),
    q_propiedad: Optional[str] = Form(None),
    filtro_accion: Optional[str] = Form(None),
    precio_max: Optional[str] = Form(None),
    match_cliente_id: Optional[int] = Form(None),
    bd: Session = Depends(obtener_bd)
):
    crud.actualizar_captacion(bd, captacion_id, id_asesor, propiedad, accion, monto, publicada)
    return RedirectResponse(
        url=construir_url_captaciones(q_propiedad, filtro_accion, precio_max, match_cliente_id),
        status_code=303
    )

@app.post("/captaciones/{captacion_id}/eliminar")
def ruta_eliminar_captacion(
    captacion_id: int,
    q_propiedad: Optional[str] = Form(None),
    accion: Optional[str] = Form(None),
    precio_max: Optional[str] = Form(None),
    match_cliente_id: Optional[int] = Form(None),
    bd: Session = Depends(obtener_bd)
):
    crud.eliminar_captacion(bd, captacion_id)
    return RedirectResponse(
        url=construir_url_captaciones(q_propiedad, accion, precio_max, match_cliente_id),
        status_code=303
    )