from datetime import date, datetime
import requests
import random
from time import sleep
import pandas as pd
import oracledb
import argparse
import os
from dotenv import load_dotenv

load_dotenv() # This loads the variables from .env

# Configuración de la conexión a Oracle
DB_CONFIG = {
    "user": os.getenv("DB_USER"),
    "password": os.getenv("DB_PASSWORD"),
    "dsn": os.getenv("DB_DSN")
}

def insert_bird_data(cursor, bird_data):
    """Inserta un registro de ave en la base de datos"""
    sql = """
    INSERT INTO ADMINISTRADOR1.SPECIES 
    (COMMON_NAME, SCIENTIFIC_NAME, FAMILY, MIGRATION_PATTERN, 
     CONSERVATION_STATUS, DESCRIPTION, CREATED_AT, UPDATED_AT) 
    VALUES(:common_name, :scientific_name, 
           :family, :migration_pattern, :conservation_status, :description, 
           CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
    """
    cursor.execute(sql, bird_data)

def insert_location_data(cursor, location_data):
    """Inserta un registro de ubicación en la base de datos"""
    sql = """
    INSERT INTO ADMINISTRADOR1.LOCATION 
    (LOCATION_NAME, LATITUDE, LONGITUDE, REGION, COUNTRY, 
     HABITAT_TYPE, DESCRIPTION, CREATED_AT, UPDATED_AT) 
    VALUES(:location_name, :latitude, :longitude, 
           :region, :country, :habitat_type, :description, 
           CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
    RETURNING LOCATION_ID INTO :id
    """
    id_var = cursor.var(int)
    params = {
        **location_data,
        "id": id_var
    }
    cursor.execute(sql, params)
    return id_var.getvalue()[0]

def insert_observer_data(cursor, observer_data):
    """Inserta un registro de observador en la base de datos"""
    sql = """
    INSERT INTO ADMINISTRADOR1.OBSERVER 
    (FIRST_NAME, LAST_NAME, EMAIL, PHONE_NUMBER, ORGANIZATION, 
     CERTIFICATION_LEVEL, CREATED_AT, UPDATED_AT) 
    VALUES(:first_name, :last_name, :email, 
           :phone_number, :organization, :certification_level, 
           CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
    RETURNING OBSERVER_ID INTO :id
    """
    id_var = cursor.var(int)
    params = {
        **observer_data,
        "id": id_var
    }
    cursor.execute(sql, params)
    return id_var.getvalue()[0]

def insert_sighting_data(cursor, sighting_data):
    """Inserta un registro de avistamiento en la base de datos"""
    sql = """
    INSERT INTO ADMINISTRADOR1.SIGHTING 
    (SPECIES_ID, LOCATION_ID, OBSERVER_ID, SIGHTING_DATE, SIGHTING_TIME, 
     BIRD_COUNT, WEATHER_CONDITIONS, BEHAVIOR_OBSERVED, NOTES, 
     VERIFICATION_STATUS, CREATED_AT, UPDATED_AT) 
    VALUES(:species_id, :location_id, :observer_id, 
           :sighting_date, :sighting_time, :bird_count, 
           :weather_conditions, :behavior_observed, :notes, 
           :verification_status, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
    """
    cursor.execute(sql, sighting_data)

def search_bird_by_scientific_name(cursor, scientific_name):
    """Busca un ave por su nombre científico"""
    sql = """
    SELECT * FROM ADMINISTRADOR1.SPECIES 
    WHERE SCIENTIFIC_NAME = :scientific_name
    """
    cursor.execute(sql, {"scientific_name": scientific_name})
    return cursor.fetchone()

def search_observer_by_email(cursor, email):
    """Busca un observador por su email"""
    sql = """
    SELECT * FROM ADMINISTRADOR1.OBSERVER 
    WHERE EMAIL = :email
    """
    cursor.execute(sql, {"email": email})
    return cursor.fetchone()

def search_location_by_lat_long(cursor, latitude, longitude):
    """Busca una ubicación por sus coordenadas"""
    sql = """
    SELECT * FROM ADMINISTRADOR1.LOCATION 
    WHERE LATITUDE = :latitude AND LONGITUDE = :longitude
    """
    cursor.execute(sql, {"latitude": latitude, "longitude": longitude})
    return cursor.fetchone()

def generate_mobile(colombia_cc=True, formatted=False):
    """
    Genera un número móvil colombiano aleatorio.
    - Si colombia_cc=True devuelve con prefijo +57 (ej: +57 3001234567).
    - Si formatted=True agrega espacios para lectura: '+57 300 123 4567' o '300 123 4567'.
    """
    # móviles en Colombia comienzan con '3' y tienen 10 dígitos en total
    first = '3'
    rest = ''.join(str(random.randint(0, 9)) for _ in range(9))  # 9 dígitos restantes
    number = first + rest  # 10 dígitos
    if colombia_cc:
        if formatted:
            return f"+57 {number[:3]} {number[3:6]} {number[6:]}"
        return f"+57{number}"
    else:
        if formatted:
            return f"{number[:3]} {number[3:6]} {number[6:]}"
        return number

def import_species(skip_rows=0, limit=None):
    """Importa especies desde el CSV a la base de datos"""
    # Leer el CSV
    if skip_rows > 0:
        df = pd.read_csv("ebird.csv", skiprows=range(1, skip_rows + 1)).reset_index(drop=True)
    else:
        df = pd.read_csv("ebird.csv")
    
    if limit:
        df = df.head(limit)
    
    # Conectar a Oracle
    try:
        connection = oracledb.connect(**DB_CONFIG)
        cursor = connection.cursor()
        
        inserted_count = 0
        error_count = 0
        
        print(f"Procesando {len(df)} especies...")
        
        for row in df.itertuples():
            try:
                bird_data_local = {
                    "common_name": None,
                    "scientific_name": None,
                    "family": None,
                    "migration_pattern": random.choice([
                        'Resident', 'Short-distance', 'Long-distance', 
                        'Partial', 'Irregular'
                    ]),
                    "conservation_status": "N/A",
                    "description": None
                }
                
                # Obtener datos de eBird
                bird_url_data = f"https://api.ebird.org/v2/ref/taxonomy/ebird/?fmt=json&species={row.SPECIES_CODE}&locale=es_MX"
                category_url_data = f"https://species.birds.cornell.edu/bow/api/v1/auxspecies/{row.SPECIES_CODE}?category=conservation_status"
                
                response = requests.get(bird_url_data)
                if response.status_code == 200:
                    bird_data = response.json()
                    if bird_data:
                        bird_data_local["common_name"] = bird_data[0].get("comName", "N/A")
                        bird_data_local["scientific_name"] = bird_data[0].get("sciName", "N/A")
                        bird_data_local["family"] = bird_data[0].get("familyComName", "N/A")
                        bird_data_local["description"] = bird_data[0].get("speciesComments", "N/A")
                
                # Obtener estado de conservación
                response = requests.get(category_url_data)
                if response.status_code == 200:
                    category_data = response.json()
                    if category_data:
                        for item in category_data:
                            if item.get("value") and item.get("value").startswith("IUCN_"):
                                conservation_status = item.get("value", "IUCN_Unknown")
                                bird_data_local["conservation_status"] = conservation_status.replace("IUCN_", "")
                                break
                        if bird_data_local["conservation_status"] == "N/A":
                            bird_data_local["conservation_status"] = "Unknown"
                    else:
                        bird_data_local["conservation_status"] = "Unknown"
                
                # Insertar en la base de datos
                insert_bird_data(cursor, bird_data_local)
                connection.commit()
                
                inserted_count += 1
                print(f"✓ Insertado: {bird_data_local['common_name']} ({inserted_count}/{len(df)})")
                
                # Pausa para no saturar las APIs
                sleep(0.5)
                
            except oracledb.Error as e:
                error_count += 1
                print(f"✗ Error en {row.SPECIES_CODE}: {e}")
                connection.rollback()
                
            except Exception as e:
                error_count += 1
                print(f"✗ Error general en {row.SPECIES_CODE}: {e}")
        
        print(f"\n--- Resumen ---")
        print(f"Insertados exitosamente: {inserted_count}")
        print(f"Errores: {error_count}")
        
    except oracledb.Error as e:
        print(f"Error de conexión a Oracle: {e}")
        
    finally:
        if 'cursor' in locals():
            cursor.close()
        if 'connection' in locals():
            connection.close()
            print("\nConexión cerrada.")

def import_observations(code_region="CO"):
    """Función placeholder para importar ubicaciones"""
    api_key = os.getenv("EBIRD_API_KEY")
    recent_observations_url = f"https://api.ebird.org/v2/data/obs/{code_region}/recent/notable?detail=full&back=30"
    headers = {
        "X-eBirdApiToken": api_key
    }
    # Conectar a Oracle
    try:
        connection = oracledb.connect(**DB_CONFIG)
        cursor = connection.cursor()

        response = requests.get(recent_observations_url, headers=headers)
        if response.status_code == 200:
            observations = response.json()
            for observation in observations:
                date = datetime.strptime(observation.get("obsDt"), "%Y-%m-%d %H:%M")
                sighting_data = {
                    "species_id": search_bird_by_scientific_name(cursor, observation.get("sciName", "N/A"))[0] if search_bird_by_scientific_name(cursor, observation.get("sciName", "N/A")) else None,
                    "location_id": None,  # Se asignará después de insertar la ubicación
                    "observer_id": None,  # Se asignará después de insertar el observador
                    "sighting_date": date.date(),
                    "sighting_time": datetime.combine(date.date(), date.time()),
                    "bird_count": observation.get("howMany", 1),
                    "weather_conditions": random.choice(['Sunny', 'Cloudy', 'Rainy', 'Windy', 'Foggy']),
                    "behavior_observed": "N/A",
                    "notes": "N/A",
                    "verification_status": random.choice(['Pending', 'Verified', 'Rejected', 'Under Review'])
                }

                location_record = search_location_by_lat_long(cursor, observation.get("lat", 0.0), observation.get("lng", 0.0))

                if not location_record:
                    location_data = {
                        "location_name": observation.get("locName", "N/A"),
                        "latitude": observation.get("lat", 0.0),
                        "longitude": observation.get("lng", 0.0),
                        "region": observation.get("subnational1Code", "N/A"),
                        "country": code_region,
                        "habitat_type": random.choice(['Forest', 'Wetland', 'Coastal', 'Mountain', 'Urban', 'Agricultural', 'Tundra', 'Fjord']),
                        "description": "N/A"
                    }
                     # Aquí se podría insertar la ubicación en la base de datos
                    print(f"Ubicación procesada: {location_data['location_name']}")
                    sighting_data["location_id"] = insert_location_data(cursor, location_data)
                    connection.commit()
                else:
                    sighting_data["location_id"] = location_record[0]

                observer_record = search_observer_by_email(cursor, observation.get("userDisplayName", "unknown").replace(" ", ".").lower() + "@example.com")

                if not observer_record:
                    observer_data = {
                        "first_name": observation.get("firstName", "N/A"),
                        "last_name": observation.get("lastName", "N/A"),
                        "email": observation.get("userDisplayName", "unknown").replace(" ", ".").lower() + "@example.com",
                        "phone_number": generate_mobile(colombia_cc=True, formatted=True),
                        "organization": random.choice(['BirdWatchers Inc.', 'Avian Research Group', 'Wildlife Observers', 'Nature Enthusiasts']),
                        "certification_level": random.choice(['Beginner', 'Intermediate', 'Advanced', 'Professional', 'Expert'])
                    }

                    print(f"Observador procesado: {observer_data['first_name']} {observer_data['last_name']}")
                    # Aquí se podría insertar el observador en la base de datos
                    sighting_data["observer_id"] = insert_observer_data(cursor, observer_data)
                    connection.commit()
                else:
                    sighting_data["observer_id"] = observer_record[0]

                print(f"Avistamiento procesado: {sighting_data['species_id']}")
                # Aquí se podría insertar el avistamiento en la base de datos
                insert_sighting_data(cursor, sighting_data)
                connection.commit()
                
    except oracledb.Error as e:
        print(f"Error de conexión a Oracle: {e}")
    finally:
        if 'cursor' in locals():
            cursor.close()
        if 'connection' in locals():
            connection.close()
            print("\nConexión cerrada.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Gestión de especies de aves en Oracle DB",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Ejemplos de uso:
  python script.py import                    # Importar todas las especies
  python script.py import --skip 5537        # Saltar primeros 5537 registros
  python script.py import --limit 100        # Importar solo 100 especies
  python script.py import-observations         # Importar observaciones (no implementado)
        """
    )
    
    subparsers = parser.add_subparsers(dest="command", help="Comando a ejecutar")
    
    # Comando import
    import_parser = subparsers.add_parser("import", help="Importar especies desde CSV")
    import_parser.add_argument("--skip", type=int, default=0, 
                              help="Número de filas a saltar del CSV")
    import_parser.add_argument("--limit", type=int, default=None,
                              help="Límite de especies a importar")
    
    # Comando import-observations
    subparsers.add_parser("import-observations", help="Importar observaciones (no implementado)")
    
    args = parser.parse_args()
    
    if args.command == "import":
        import_species(skip_rows=args.skip, limit=args.limit)
    elif args.command == "import-observations":
        import_observations()
    else:
        parser.print_help()