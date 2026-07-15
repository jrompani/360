# GUÍA DE INSTALACIÓN Y CONFIGURACIÓN

## Opción 1: PostgreSQL con Docker (Recomendado)

### Requisitos
- Docker Desktop instalado

### Pasos
```bash
# Navegar al directorio del proyecto
cd /path/to/360

# Levantar PostgreSQL y pgAdmin
docker-compose up -d

# Verificar que los contenedores están corriendo
docker ps

# Esperar a que PostgreSQL esté listo (aprox. 10 segundos)
```

### Acceder a pgAdmin
- URL: http://localhost:5050
- Email: admin@example.com
- Password: admin

### Conexión desde la aplicación
Actualizar `.env`:
```
DATABASE_URL=postgresql://conversational_360:secure_password_change_this@localhost:5432/conversational_360
```

---

## Opción 2: PostgreSQL Local (Windows/macOS/Linux)

### En Windows

1. Descargar desde https://www.postgresql.org/download/windows/
2. Instalar con opción "Stack Builder"
3. Durante instalación:
   - Puerto: 5432
   - Password: (guardar para después)
   - Username: postgres

4. Crear base de datos:
```bash
# Abrir pgAdmin o psql
psql -U postgres

# Crear base de datos
CREATE DATABASE conversational_360;
CREATE USER conversational_360 WITH PASSWORD 'secure_password_change_this';
GRANT ALL PRIVILEGES ON DATABASE conversational_360 TO conversational_360;
```

### En macOS

```bash
# Con Homebrew
brew install postgresql

# Iniciar servicio
brew services start postgresql

# Crear base de datos
createdb conversational_360
createuser conversational_360 -P
```

### En Linux (Ubuntu/Debian)

```bash
# Instalar
sudo apt-get update
sudo apt-get install postgresql postgresql-contrib

# Iniciar servicio
sudo systemctl start postgresql

# Crear base de datos
sudo -u postgres psql

# En la consola psql:
CREATE DATABASE conversational_360;
CREATE USER conversational_360 WITH PASSWORD 'secure_password_change_this';
GRANT ALL PRIVILEGES ON DATABASE conversational_360 TO conversational_360;
\q
```

---

## Configuración de la aplicación

### 1. Crear archivo .env
```bash
cp .env.example .env
```

### 2. Editar .env con tu configuración
```
DATABASE_URL=postgresql://conversational_360:secure_password_change_this@localhost:5432/conversational_360
SECRET_KEY=your-secret-key-here-change-in-production
ENVIRONMENT=development
```

### 3. Instalar dependencias
```bash
# Activar entorno virtual
python -m venv venv
source venv/bin/activate  # En Windows: venv\Scripts\activate

# Instalar paquetes
pip install -r requirements.txt
```

### 4. Inicializar base de datos
```bash
python init_db.py
```

Esto creará todas las tablas y agregará las 10 competencias del proyecto.

### 5. Iniciar servidor
```bash
python main.py
```

El servidor estará en: http://localhost:8000
Documentación interactiva: http://localhost:8000/docs

---

## Verificar que todo funciona

### Test 1: Health check
```bash
curl http://localhost:8000/health
```

### Test 2: Flujo completo
```bash
python test_flow.py
```

### Test 3: Usar la API
```bash
python example_usage.py
```

---

## Solucionar problemas

### "Connection refused"
- Verificar que PostgreSQL está corriendo: `docker ps` o `psql -U postgres`
- Verificar DATABASE_URL en .env

### "ModuleNotFoundError"
- Asegurarse que venv está activado
- Reinstalar: `pip install -r requirements.txt`

### "psycopg2 error"
- En Windows: instalar build tools
  ```bash
  pip install --upgrade setuptools wheel
  pip install psycopg2-binary
  ```

### Ver logs de PostgreSQL
```bash
docker logs conversational_360_db
```

---

## Limpiar entorno

```bash
# Detener contenedores Docker
docker-compose down

# Eliminar base de datos
docker volume rm 360_postgres_data
```

---
Versión: 0.1.0 | Fecha: Julio 2026
