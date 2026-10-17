<div align="center">

# 📦 StockS — Enterprise Stock & POS Management System

**Sistema integral de gestión de inventarios, punto de venta (POS), roles de usuario (RBAC) y facturación automatizada en PDF.**

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.30%2B-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)](https://streamlit.io/)
[![SQLite](https://img.shields.io/badge/SQLite-Database-003B57?style=for-the-badge&logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![Security](https://img.shields.io/badge/Auth-Bcrypt%20Encrypted-2ea44f?style=for-the-badge)](https://en.wikipedia.org/wiki/Bcrypt)
[![Pandas](https://img.shields.io/badge/Data-Pandas%20Analytics-150458?style=for-the-badge&logo=pandas&logoColor=white)](https://pandas.pydata.org/)

</div>

---

## 🚀 Descripción del Proyecto

**StockS** es una solución robusta y ergonómica diseñada para talleres de personalización textil y comercios minoristas. Integra el ciclo completo de inventario: control de stock en tiempo real por variantes (talla, color, tipo), gestión transaccional de compras y ventas, catálogo visual con almacenamiento binario (BLOB) de imágenes, autenticación segura con roles y exportación automática de facturas y reportes ejecutivos en PDF.

---

## ✨ Características Principales

### 1. Control de Inventario Multidimensional
* **Variantes de Producto:** Seguimiento granular por prenda/artículo, color, talla y tipo de tela/material.
* **Catálogo Visual:** Almacenamiento y compresión de fotografías de productos directamente en la base de datos relacional.
* **Alertas de Stock Bajo:** Indicadores visuales en tiempo real para reabastecimiento crítico.

### 2. Punto de Venta (POS) & Carrito de Compras
* **Carrito de Compra Interactivo:** Selección rápida de artículos, cálculo dinámico de subtotales, impuestos y costos de diseño personalizados.
* **Emisión de Facturas en PDF:** Motor de renderizado automatizado con **FPDF** para generar comprobantes de venta listos para impresión.
* **Historial de Ventas & Trazabilidad:** Registro transaccional auditado con fecha, hora, vendedor asignado y método de pago.

### 3. Seguridad y Control de Acceso Basado en Roles (RBAC)
* **Roles Diferenciados:**
  * **Administrador:** Acceso irrestricto a auditoría, balance financiero, edición de precios y gestión de usuarios.
  * **Gerente:** Control de inventario, recepción de compras y reportes de ventas.
  * **Vendedor:** Operación exclusiva de facturación, consulta de existencias y pedidos.
* **Criptografía Segura:** Hashing de contraseñas mediante **Bcrypt** con salt criptográfico.

### 4. Inteligencia de Negocio & Reportes
* Visualización analítica de rotación de stock, productos más vendidos y márgenes de ganancia con **Pandas**.
* Exportación de métricas y estados de inventario en formatos tabulares estándar.

---

## 🛠️ Stack Tecnológico

* **Lenguaje:** Python 3.10+
* **Frontend / UI:** [Streamlit](https://streamlit.io/)
* **Base de Datos:** SQLite3 (con transacciones ACID)
* **Seguridad:** `bcrypt`, `hashlib`
* **Manipulación de Datos:** `pandas`
* **Procesamiento de Imágenes:** `Pillow (PIL)`
* **Generación Documental:** `fpdf`

---

## 📋 Arquitectura de la Base de Datos

```sql
-- Estructura principal de inventario
CREATE TABLE ropas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL,
    tipo TEXT NOT NULL,
    foto BLOB,
    cantidad INTEGER NOT NULL DEFAULT 0,
    size TEXT NOT NULL,
    precio_compra REAL NOT NULL,
    precio_venta REAL NOT NULL,
    color TEXT NOT NULL
);

-- Registro de usuarios y control de acceso
CREATE TABLE usuarios (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    rol TEXT NOT NULL CHECK(rol IN ('Admin', 'Gerente', 'Vendedor')),
    activo INTEGER DEFAULT 1
);

-- Trazabilidad transaccional
CREATE TABLE ventas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fecha DATETIME DEFAULT CURRENT_TIMESTAMP,
    usuario_id INTEGER,
    total REAL NOT NULL,
    FOREIGN KEY(usuario_id) REFERENCES usuarios(id)
);
```

---

## ⚡ Instalación y Puesta en Marcha

### Prerrequisitos
* Python 3.10 o superior instalado.

### 1. Clonar el Repositorio
```bash
git clone https://github.com/raymonrz4r-spec/StockS.git
cd StockS
```

### 2. Configurar el Entorno Virtual
```bash
python -m venv venv
# En Windows:
venv\Scripts\activate
# En Linux/macOS:
source venv/bin/activate
```

### 3. Instalar Dependencias
```bash
pip install -r requirements.txt
```

### 4. Ejecutar la Aplicación
```bash
streamlit run stock.py
```
O simplemente ejecuta en Windows:
```bat
iniciar.bat
```

---

## 👤 Autor

**Raymon Rosario**  
* Software Engineer | Backend Developer  
* GitHub: [@raymonrz4r-spec](https://github.com/raymonrz4r-spec)  
* LinkedIn: [linkedin.com/in/raymon-rosario](https://www.linkedin.com/in/raymon-rosario/)
