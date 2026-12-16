import pandas as pd
from database import SesionLocal, motor
from modelos import Base, Asesor, Captacion

def importar_datos():
    # Asegura que las tablas de modelos.py existan en MySQL antes de importar
    Base.metadata.create_all(bind=motor)

    excel_path = "Hoja de cálculo sin título.xlsx"
    xls = pd.ExcelFile(excel_path)
    bd = SesionLocal()

    print("Importando asesores...")
    df_asesores = pd.read_excel(excel_path, sheet_name="Asesores")
    for _, row in df_asesores.iterrows():
        id_as = str(row['id_asesor']).strip()
        nombre = str(row['nombre_completo']).strip()

        # Limpiar teléfono si es numérico o NaN
        tel = row['telefono']
        telefono_str = str(int(tel)) if pd.notna(tel) else ""

        inmo = str(row['inmobiliaria_asesor']).strip() if pd.notna(row['inmobiliaria_asesor']) else "Independiente"

        # Verificar si ya existe para evitar duplicados
        existente = bd.query(Asesor).filter(Asesor.id_asesor == id_as).first()
        if not existente:
            nuevo_asesor = Asesor(
                id_asesor=id_as,
                nombre_completo=nombre,
                telefono=telefono_str,
                inmobiliaria_asesor=inmo
            )
            bd.add(nuevo_asesor)
    bd.commit()

    print("Importando captaciones...")
    df_captaciones = pd.read_excel(excel_path, sheet_name="Captaciones-Disponibles")

    # La primera fila del excel de captaciones son las cabeceras reales
    df_captaciones.columns = ['id_asesor', 'propiedad', 'accion', 'monto', 'publicada', 'extra']
    df_captaciones = df_captaciones.iloc[1:]  # Omitir la fila de títulos repetida

    for _, row in df_captaciones.iterrows():
        id_as = str(row['id_asesor']).strip()
        propiedad = str(row['propiedad']).strip() if pd.notna(row['propiedad']) else ""
        accion = str(row['accion']).strip() if pd.notna(row['accion']) else "VENTA"

        monto_val = row['monto']
        try:
            monto_num = float(monto_val) if pd.notna(monto_val) else 0.0
        except ValueError:
            monto_num = 0.0

        publicada = str(row['publicada']).strip() if pd.notna(row['publicada']) else "SI"

        if propiedad and id_as != "nan":
            nueva_cap = Captacion(
                id_asesor=id_as,
                propiedad=propiedad,
                accion=accion,
                monto=monto_num,
                publicada=publicada
            )
            bd.add(nueva_cap)

    bd.commit()
    bd.close()
    print("¡Importación completada con éxito!")

if __name__ == "__main__":
    importar_datos()