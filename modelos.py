from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, Numeric
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from database import Base

class Cliente(Base):
    __tablename__ = "clientes"

    id = Column(Integer, primary_key=True, index=True)
    nombre = Column(String(150), nullable=False)
    telefono = Column(String(50), nullable=False)
    origen = Column(String(50), nullable=False)
    requerimiento = Column(Text, nullable=False)
    estado = Column(String(50), default="En Seguimiento")
    fecha_creacion = Column(DateTime, server_default=func.now())
    fecha_actualizacion = Column(DateTime, server_default=func.now(), onupdate=func.now())
    fecha_ultimo_contacto = Column(DateTime, server_default=func.now(), onupdate=func.now())


class Asesor(Base):
    __tablename__ = "asesores"

    id = Column(Integer, primary_key=True, index=True)
    id_asesor = Column(String(50), unique=True, index=True, nullable=False)
    nombre_completo = Column(String(150), nullable=False)
    telefono = Column(String(50), nullable=True)
    inmobiliaria_asesor = Column(String(100), nullable=True)

    captaciones = relationship("Captacion", back_populates="asesor")


class Captacion(Base):
    __tablename__ = "captaciones"

    id = Column(Integer, primary_key=True, index=True)
    id_asesor = Column(String(50), ForeignKey("asesores.id_asesor"), nullable=False)
    propiedad = Column(Text, nullable=False)
    accion = Column(String(50), nullable=False)
    monto = Column(Numeric(12, 2), nullable=True)
    publicada = Column(String(50), nullable=True)
    
    asesor = relationship("Asesor", back_populates="captaciones")