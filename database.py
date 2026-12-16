from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

# Conexión local a XAMPP MySQL (Usuario root sin contraseña)
URL_BASE_DATOS = "mysql+pymysql://root:@localhost:3306/crm_inmobiliario_db?charset=utf8mb4"

motor = create_engine(URL_BASE_DATOS)
SesionLocal = sessionmaker(autocommit=False, autoflush=False, bind=motor)

Base = declarative_base()

def obtener_bd():
    bd = SesionLocal()
    try:
        yield bd
    finally:
        bd.close()