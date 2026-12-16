import re
import unicodedata
from datetime import datetime
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import or_
import modelos

# --- PALABRAS VACÍAS Y EQUIVALENCIAS PARA MATCH Y BÚSQUEDA ESCALONADA ---

STOPWORDS_BUSQUEDA = {
    "busco", "busca", "buscando", "cliente", "quiere", "necesita", "desea",
    "interesado", "interesada", "para", "con", "sin", "por", "los", "las",
    "del", "una", "uno", "unos", "unas", "que", "como", "hasta", "max",
    "maximo", "aprox", "aproximadamente", "presupuesto", "precio", "valor",
    "monto", "mil", "usd", "dolares", "dolar", "venta", "comprar", "compra",
    "alquiler", "alquilar", "arrendar", "arriendo", "renta", "zona", "sector",
    "cerca", "hab", "habitacion", "habitaciones", "cuartos", "banos", "bano",
    "puestos", "estacionamiento", "amoblado", "amoblada", "urgente", "favor",
    "de", "en", "el", "la", "un", "y", "o", "al", "lo"
}

TIPOS_INMUEBLE = {
    "apto": "apartamento",
    "aptos": "apartamento",
    "apartamento": "apartamento",
    "apartamentos": "apartamento",
    "casa": "casa",
    "casas": "casa",
    "quinta": "casa",
    "th": "townhouse",
    "townhouse": "townhouse",
    "local": "local",
    "locales": "local",
    "terreno": "terreno",
    "terrenos": "terreno",
    "parcela": "terreno",
    "lote": "terreno",
    "oficina": "oficina",
    "oficinas": "oficina",
    "consultorio": "oficina",
    "galpon": "galpon",
    "galpones": "galpon",
    "deposito": "galpon"
}

VARIANTES_POR_TIPO = {
    "apartamento": ["apartamento", "apto"],
    "casa": ["casa", "quinta", "townhouse", "th"],
    "townhouse": ["townhouse", "th", "casa"],
    "local": ["local", "comercial"],
    "terreno": ["terreno", "parcela", "lote"],
    "oficina": ["oficina", "consultorio"],
    "galpon": ["galpon", "deposito"]
}


# --- FUNCIONES DE LIMPIEZA Y FORMATO ---

def quitar_acentos(texto: str) -> str:
    if not texto:
        return ""
    normalizado = unicodedata.normalize("NFD", texto)
    return "".join(c for c in normalizado if unicodedata.category(c) != "Mn")

def formatear_nombre(nombre: str) -> str:
    if not nombre:
        return ""
    return " ".join(palabra.capitalize() for palabra in nombre.strip().split())

def formatear_montos_en_texto(texto: str) -> str:
    if not texto:
        return ""
    def reemplazar_numero(match):
        num_str = match.group(0)
        try:
            valor = int(num_str)
            return f"{valor:,}".replace(",", ".")
        except ValueError:
            return num_str

    return re.sub(r'\b\d{4,}\b', reemplazar_numero, texto.strip())

def analizar_consulta_propiedad(texto: str) -> dict:
    """
    Analiza una descripción o búsqueda libre (ej. 'apartamento en las acacias de 40.000')
    y separa:
      - accion_detectada: 'VENTA' / 'ALQUILER' / ''
      - monto_objetivo: float | None (ej. 40000.0)
      - tipos_canonicos: list[str] (ej. ['apartamento'])
      - palabras_zona: list[str] (ej. ['acacias'])
      - texto_crudo_norm: str
    """
    if not texto or not texto.strip():
        return {
            "accion_detectada": "",
            "monto_objetivo": None,
            "tipos_canonicos": [],
            "palabras_zona": [],
            "texto_crudo_norm": ""
        }

    texto_norm = quitar_acentos(texto.strip()).lower()

    # 1. Detectar operación si viene en el texto
    accion_detectada = ""
    if re.search(r'\b(alquiler|alquilar|arrendar|arriendo|renta)\b', texto_norm):
        accion_detectada = "ALQUILER"
    elif re.search(r'\b(venta|comprar|compra|adquirir)\b', texto_norm):
        accion_detectada = "VENTA"

    # 2. Detectar monto objetivo (ej. "40.000", "40000", "40 mil", "40k")
    monto_objetivo = None
    match_mil = re.search(
        r'(?:\$|usd)?\s*(\d{1,3}(?:[.,]\d{3})*|\d{1,3})\s*(?:mil|k)\b',
        texto_norm
    )
    if match_mil:
        num_limpio = re.sub(r'[.,]', '', match_mil.group(1))
        try:
            val = float(num_limpio)
            if val < 1000:
                val *= 1000
            monto_objetivo = val
        except ValueError:
            pass

    if monto_objetivo is None:
        match_monto = re.search(
            r'(?:(?:\$|usd|hasta|presupuesto|maximo|max|de)\s*[:\-]?\s*)?(\d{1,3}(?:[.,]\d{3})+|\d{4,7})(?:\s*(?:usd|\$|dolares))?',
            texto_norm
        )
        if match_monto:
            num_limpio = re.sub(r'[.,]', '', match_monto.group(1))
            try:
                val = float(num_limpio)
                if val >= 100:
                    monto_objetivo = val
            except ValueError:
                pass

    # 3. Extraer tokens sin montos
    texto_sin_montos = re.sub(
        r'(?:\$|usd)?\s*\d{1,3}(?:[.,]\d{3})*\s*(?:mil|k|usd|\$|dolares)?\b',
        ' ',
        texto_norm
    )
    tokens = re.findall(r'[a-z0-9]+', texto_sin_montos)

    tipos_canonicos = []
    palabras_zona = []

    for tok in tokens:
        if len(tok) < 3 and tok != "th":
            continue
        if tok in TIPOS_INMUEBLE:
            canon = TIPOS_INMUEBLE[tok]
            if canon not in tipos_canonicos:
                tipos_canonicos.append(canon)
            continue
        if tok in STOPWORDS_BUSQUEDA:
            continue
        if tok not in palabras_zona:
            palabras_zona.append(tok)

    return {
        "accion_detectada": accion_detectada,
        "monto_objetivo": monto_objetivo,
        "tipos_canonicos": tipos_canonicos,
        "palabras_zona": palabras_zona,
        "texto_crudo_norm": texto_norm
    }

def extraer_parametros_match(requerimiento: str) -> dict:
    """
    Construye los parámetros de búsqueda inicial al pulsar 'Match' en un lead.
    Mantiene el texto limpio para que el buscador escalonado muestre primero
    lo más exacto y luego las alternativas por zona y tipo.
    """
    analisis = analizar_consulta_propiedad(requerimiento)
    partes_q = []
    partes_q.extend(analisis["tipos_canonicos"])
    partes_q.extend(analisis["palabras_zona"][:3])
    if analisis["monto_objetivo"] is not None:
        partes_q.append(str(int(analisis["monto_objetivo"])))

    return {
        "q_propiedad": " ".join(partes_q).strip(),
        "accion": analisis["accion_detectada"],
        "precio_max": ""
    }


# --- OPERACIONES CRUD: CLIENTES (LEADS) ---

def obtener_clientes(bd: Session, busqueda: str = None):
    consulta = bd.query(modelos.Cliente)
    if busqueda:
        filtro = f"%{busqueda.strip()}%"
        consulta = consulta.filter(
            or_(
                modelos.Cliente.nombre.ilike(filtro),
                modelos.Cliente.telefono.ilike(filtro),
                modelos.Cliente.requerimiento.ilike(filtro),
                modelos.Cliente.origen.ilike(filtro)
            )
        )
    return consulta.order_by(modelos.Cliente.fecha_creacion.desc()).all()

def obtener_cliente_por_id(bd: Session, cliente_id: int):
    return bd.query(modelos.Cliente).filter(modelos.Cliente.id == cliente_id).first()

def crear_cliente(
    bd: Session,
    nombre: str,
    telefono: str,
    origen: str,
    requerimiento: str,
    fecha_creacion: str = None
):
    nombre_limpio = formatear_nombre(nombre)
    req_limpio = formatear_montos_en_texto(requerimiento)
    
    fecha_obj = datetime.now()
    if fecha_creacion and fecha_creacion.strip():
        try:
            fecha_obj = datetime.strptime(fecha_creacion.strip(), "%Y-%m-%d")
        except ValueError:
            fecha_obj = datetime.now()

    nuevo_cliente = modelos.Cliente(
        nombre=nombre_limpio,
        telefono=telefono.strip(),
        origen=origen.strip(),
        requerimiento=req_limpio,
        estado="En Seguimiento",
        fecha_creacion=fecha_obj,
        fecha_ultimo_contacto=fecha_obj
    )
    bd.add(nuevo_cliente)
    bd.commit()
    bd.refresh(nuevo_cliente)
    return nuevo_cliente

def actualizar_fecha_cliente(bd: Session, cliente_id: int, nueva_fecha: str):
    cliente = bd.query(modelos.Cliente).filter(modelos.Cliente.id == cliente_id).first()
    if cliente and nueva_fecha:
        try:
            cliente.fecha_creacion = datetime.strptime(nueva_fecha.strip(), "%Y-%m-%d")
            bd.commit()
        except ValueError:
            pass
    return cliente

def actualizar_estado_cliente(bd: Session, cliente_id: int, nuevo_estado: str):
    cliente = bd.query(modelos.Cliente).filter(modelos.Cliente.id == cliente_id).first()
    if cliente:
        cliente.estado = nuevo_estado
        cliente.fecha_ultimo_contacto = datetime.now()
        bd.commit()
    return cliente

def registrar_contacto_cliente(bd: Session, cliente_id: int):
    cliente = bd.query(modelos.Cliente).filter(modelos.Cliente.id == cliente_id).first()
    if cliente:
        cliente.fecha_ultimo_contacto = datetime.now()
        bd.commit()
    return cliente

def eliminar_cliente(bd: Session, cliente_id: int):
    cliente = bd.query(modelos.Cliente).filter(modelos.Cliente.id == cliente_id).first()
    if cliente:
        bd.delete(cliente)
        bd.commit()
        return True
    return False


# --- OPERACIONES CRUD: ASESORES Y CAPTACIONES (INVENTARIO) ---

def obtener_asesores(bd: Session):
    return bd.query(modelos.Asesor).order_by(modelos.Asesor.nombre_completo.asc()).all()

def generar_siguiente_id_asesor(bd: Session) -> str:
    asesores = bd.query(modelos.Asesor.id_asesor).all()
    max_num = 0
    for (codigo,) in asesores:
        if codigo:
            match = re.search(r'(\d+)$', str(codigo).strip())
            if match:
                num = int(match.group(1))
                if num > max_num:
                    max_num = num
    return f"ASIN{max_num + 1:04d}"

def crear_asesor(
    bd: Session,
    nombre_completo: str,
    telefono: str = "",
    inmobiliaria_asesor: str = "Independiente"
):
    nuevo_codigo = generar_siguiente_id_asesor(bd)
    telefono_limpio = re.sub(r'\D', '', telefono or "")
    inmo_limpia = inmobiliaria_asesor.strip() if inmobiliaria_asesor and inmobiliaria_asesor.strip() else "Independiente"

    nuevo_asesor = modelos.Asesor(
        id_asesor=nuevo_codigo,
        nombre_completo=formatear_nombre(nombre_completo),
        telefono=telefono_limpio,
        inmobiliaria_asesor=inmo_limpia
    )
    bd.add(nuevo_asesor)
    bd.commit()
    bd.refresh(nuevo_asesor)
    return nuevo_asesor

def actualizar_asesor(
    bd: Session,
    id_asesor: str,
    nombre_completo: str,
    telefono: str = "",
    inmobiliaria_asesor: str = "Independiente"
):
    asesor = bd.query(modelos.Asesor).filter(modelos.Asesor.id_asesor == id_asesor.strip()).first()
    if asesor:
        if nombre_completo and nombre_completo.strip():
            asesor.nombre_completo = formatear_nombre(nombre_completo)
        asesor.telefono = re.sub(r'\D', '', telefono or "")
        asesor.inmobiliaria_asesor = (
            inmobiliaria_asesor.strip()
            if inmobiliaria_asesor and inmobiliaria_asesor.strip()
            else "Independiente"
        )
        bd.commit()
        bd.refresh(asesor)
    return asesor

def obtener_captaciones(
    bd: Session,
    busqueda: str = None,
    accion: str = None,
    precio_max: float = None
):
    """
    Si no hay búsqueda de texto, devuelve el inventario ordenado por ID descendente
    (aplicando filtros estrictos de 'accion' y 'precio_max' si fueron seleccionados).

    Si hay búsqueda de texto (ej. 'apartamento en las acacias de 40.000'):
      - Nivel 1 (Coincidencia ideal): Misma zona + mismo tipo de inmueble,
        ordenado primero por cercanía al monto de referencia y luego ascendente.
      - Nivel 2 (Misma zona): Otras propiedades en esa misma zona, ordenadas por precio ascendente.
      - Nivel 3 (Alternativa similar): Otros apartamentos y/o casas (o tipos compatibles),
        ordenados en forma ascendente por monto.
    """
    consulta = bd.query(modelos.Captacion).options(joinedload(modelos.Captacion.asesor))

    analisis = analizar_consulta_propiedad(busqueda or "")
    accion_efectiva = (accion or "").strip().upper() or analisis["accion_detectada"]

    if accion_efectiva:
        consulta = consulta.filter(modelos.Captacion.accion.ilike(f"%{accion_efectiva}%"))

    if precio_max is not None and precio_max > 0:
        consulta = consulta.filter(modelos.Captacion.monto <= precio_max)

    if not busqueda or not busqueda.strip():
        resultados = consulta.order_by(modelos.Captacion.id.desc()).all()
        for cap in resultados:
            cap.nivel_match = ""
        return resultados

    todas = consulta.all()
    tipos_buscados = analisis["tipos_canonicos"]
    zonas_buscadas = analisis["palabras_zona"]
    monto_ref = analisis["monto_objetivo"]

    # Construir variantes de texto para tipo de inmueble
    variantes_tipo = []
    for t in tipos_buscados:
        for var in VARIANTES_POR_TIPO.get(t, [t]):
            if var not in variantes_tipo:
                variantes_tipo.append(var)

    # Si buscó tipo residencial (apartamento o casa), incluir ambos en el nivel 3 de alternativas
    variantes_alternativas = list(variantes_tipo)
    if any(t in ("apartamento", "casa", "townhouse") for t in tipos_buscados):
        for extra in ("apartamento", "apto", "casa", "quinta", "townhouse"):
            if extra not in variantes_alternativas:
                variantes_alternativas.append(extra)

    evaluadas = []
    for cap in todas:
        prop_norm = quitar_acentos(cap.propiedad or "").lower()
        asesor_nombre_norm = quitar_acentos(cap.asesor.nombre_completo if cap.asesor else "").lower()
        asesor_inmo_norm = quitar_acentos(cap.asesor.inmobiliaria_asesor if cap.asesor else "").lower()
        asesor_id_norm = quitar_acentos(cap.id_asesor or "").lower()
        texto_asesor = f"{asesor_nombre_norm} {asesor_inmo_norm} {asesor_id_norm}"

        monto_val = float(cap.monto) if cap.monto is not None else 999999999.0

        # Coincidencia directa con asesor / inmobiliaria / código ASIN
        coincide_asesor = bool(zonas_buscadas) and all(z in texto_asesor for z in zonas_buscadas)

        # Coincidencia de zona en la descripción de la propiedad
        zonas_encontradas = [z for z in zonas_buscadas if z in prop_norm]
        coincide_zona_total = bool(zonas_buscadas) and len(zonas_encontradas) == len(zonas_buscadas)
        coincide_zona_parcial = bool(zonas_encontradas)

        # Coincidencia de tipo de inmueble
        coincide_tipo = any(re.search(rf'\b{re.escape(v)}\b', prop_norm) for v in variantes_tipo)
        coincide_alternativa = any(re.search(rf'\b{re.escape(v)}\b', prop_norm) for v in variantes_alternativas)

        if coincide_asesor:
            cap.nivel_match = "Asesor"
            evaluadas.append((1, 0.0, monto_val, cap))
            continue

        # Caso 1: Se especificó zona Y tipo de inmueble (ej. "apartamento en las acacias de 40.000")
        if zonas_buscadas and tipos_buscados:
            if (coincide_zona_total or coincide_zona_parcial) and coincide_tipo:
                diff_precio = abs(monto_val - monto_ref) if monto_ref is not None else 0.0
                # Priorizar si está dentro de un rango cercano (+/- 25%) al monto objetivo
                fuera_rango = 0 if (monto_ref is None or diff_precio <= monto_ref * 0.25) else 1
                cap.nivel_match = "Coincidencia ideal"
                evaluadas.append((1, fuera_rango, diff_precio, monto_val, cap))
            elif coincide_zona_total or coincide_zona_parcial:
                cap.nivel_match = "Misma zona"
                evaluadas.append((2, 0, 0.0, monto_val, cap))
            elif coincide_alternativa:
                cap.nivel_match = "Alternativa (Apto/Casa)"
                evaluadas.append((3, 0, 0.0, monto_val, cap))

        # Caso 2: Solo se especificó zona (ej. "las acacias" o "barrio obrero")
        elif zonas_buscadas:
            if coincide_zona_total:
                diff_precio = abs(monto_val - monto_ref) if monto_ref is not None else 0.0
                cap.nivel_match = "Misma zona"
                evaluadas.append((1, 0, diff_precio, monto_val, cap))
            elif coincide_zona_parcial:
                cap.nivel_match = "Zona relacionada"
                evaluadas.append((2, 0, 0.0, monto_val, cap))

        # Caso 3: Solo se especificó tipo de inmueble (ej. "apartamento 40.000")
        elif tipos_buscados:
            if coincide_tipo:
                diff_precio = abs(monto_val - monto_ref) if monto_ref is not None else 0.0
                cap.nivel_match = "Coincidencia de tipo"
                evaluadas.append((1, 0, diff_precio, monto_val, cap))
            elif coincide_alternativa:
                cap.nivel_match = "Alternativa (Apto/Casa)"
                evaluadas.append((2, 0, 0.0, monto_val, cap))

        # Caso 4: Solo se escribió un monto en el buscador (ej. "40.000")
        elif monto_ref is not None:
            diff_precio = abs(monto_val - monto_ref)
            cap.nivel_match = "Por precio"
            evaluadas.append((1, 0, diff_precio, monto_val, cap))

    evaluadas.sort(key=lambda item: item[:-1])
    return [item[-1] for item in evaluadas]

def crear_captacion(
    bd: Session,
    id_asesor: str,
    propiedad: str,
    accion: str,
    monto: float,
    publicada: str = "SI"
):
    nueva_cap = modelos.Captacion(
        id_asesor=id_asesor.strip(),
        propiedad=propiedad.strip().upper(),
        accion=accion.strip().upper(),
        monto=monto,
        publicada=publicada.strip().upper()
    )
    bd.add(nueva_cap)
    bd.commit()
    bd.refresh(nueva_cap)
    return nueva_cap

def actualizar_captacion(
    bd: Session,
    captacion_id: int,
    id_asesor: str,
    propiedad: str,
    accion: str,
    monto: float,
    publicada: str = "SI"
):
    cap = bd.query(modelos.Captacion).filter(modelos.Captacion.id == captacion_id).first()
    if cap:
        if id_asesor and id_asesor.strip():
            cap.id_asesor = id_asesor.strip()
        if propiedad and propiedad.strip():
            cap.propiedad = propiedad.strip().upper()
        if accion and accion.strip():
            cap.accion = accion.strip().upper()
        cap.monto = monto
        cap.publicada = (publicada or "SI").strip().upper()
        bd.commit()
        bd.refresh(cap)
    return cap

def eliminar_captacion(bd: Session, captacion_id: int):
    cap = bd.query(modelos.Captacion).filter(modelos.Captacion.id == captacion_id).first()
    if cap:
        bd.delete(cap)
        bd.commit()
        return True
    return False