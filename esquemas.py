from pydantic import BaseModel
from typing import Optional
from datetime import datetime

class ClienteBase(BaseModel):
    nombre: str
    telefono: str
    origen: str
    requerimiento: Optional[str] = None
    estado: str = "En Seguimiento"
    notas: Optional[str] = None

class ClienteCrear(ClienteBase):
    pass

class ClienteActualizar(BaseModel):
    nombre: Optional[str] = None
    telefono: Optional[str] = None
    origen: Optional[str] = None
    requerimiento: Optional[str] = None
    estado: Optional[str] = None
    notas: Optional[str] = None

class ClienteRespuesta(ClienteBase):
    id: int
    fecha_registro: datetime
    fecha_ultimo_contacto: datetime

    class Config:
        from_attributes = True