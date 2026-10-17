import streamlit as st
import sqlite3
import os
import pandas as pd
from PIL import Image
import io
from fpdf import FPDF
from datetime import datetime, timedelta
import bcrypt
import hashlib
from io import BytesIO

"""
SISTEMA DE GESTION DE INVENTARIO Y VENTAS (StockS)

EXPLICACION PARA PERSONAS NO TECNICAS:
Este archivo es el cerebro central del negocio. Funciona como una aplicacion
web que cualquier empleado o gerente puede abrir en su navegador para llevar el
control del dia a dia de la tienda o taller.

Que hace este programa en terminos sencillos:
1. Control de Mercancia: Guarda cada articulo con su foto, talla, color,
   cantidad disponible y precio. Avisa si algo se esta agotando.
2. Caja y Ventas: Permite que el vendedor seleccione productos, los meta en
   un carrito virtual y cobre la venta.
3. Impresion de Facturas: Genera automaticamente un documento PDF listo
   para imprimir o enviar por WhatsApp al cliente.
4. Niveles de Seguridad (Roles):
   - Administrador: Puede ver ganancias, cambiar precios y crear usuarios.
   - Gerente: Puede recibir pedidos de mercancia y revisar inventarios.
   - Vendedor: Solo puede vender y consultar articulos disponibles.
5. Memoria Segura: Las contraseñas estan encriptadas para que nadie pueda
   leerlas, y los datos se guardan en un archivo seguro en la misma computadora.
"""

# Configuracion visual de la pantalla en el navegador
st.set_page_config(page_title="Sistema de Gestión Pro", layout="wide")

COLORES_PERMITIDOS = ["Blanco", "Negro", "Azul", "Amarillo", "Rojo", "Verde"]
ITEMS_POR_PAGINA = 20
COSTO_POR_DISENO = 100
ROLES = ["Admin", "Vendedor", "Gerente"]

# --- 2. INICIALIZAR SESSION STATE ---
if 'usuario_logueado' not in st.session_state:
    st.session_state.usuario_logueado = None
if 'rol_usuario' not in st.session_state:
    st.session_state.rol_usuario = None
if 'id_usuario' not in st.session_state:
    st.session_state.id_usuario = None
if 'pagina_actual' not in st.session_state:
    st.session_state.pagina_actual = 0
if 'vista_detalle' not in st.session_state:
    st.session_state.vista_detalle = None
if 'carrito' not in st.session_state:
    st.session_state.carrito = []
if 'vista_carrito' not in st.session_state:
    st.session_state.vista_carrito = False
if 'pagina_actualizar' not in st.session_state:
    st.session_state.pagina_actualizar = 0
if 'producto_editando' not in st.session_state:
    st.session_state.producto_editando = None

# --- 3. FUNCIONES DE BASE DE DATOS ---
def get_connection():
    db_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'inventario_empresa.db')
    return sqlite3.connect(db_path, check_same_thread=False)

def init_db():
    conn = get_connection()
    c = conn.cursor()
    
    # Tablas originales
    c.execute('''CREATE TABLE IF NOT EXISTS ropas (
        id INTEGER PRIMARY KEY AUTOINCREMENT, 
        nombre TEXT, tipo TEXT, foto BLOB, cantidad INTEGER, 
        size TEXT, precio_compra REAL, precio_venta REAL, color TEXT
    )''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS tazas (
        id INTEGER PRIMARY KEY AUTOINCREMENT, 
        nombre TEXT, tipo TEXT, imagen BLOB, tamano_oz INTEGER,  
        precio_compra REAL, precio_venta REAL, color TEXT, cantidad INTEGER
    )''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS otros (
        id INTEGER PRIMARY KEY AUTOINCREMENT, 
        nombre TEXT, tipo TEXT, imagen BLOB, cantidad INTEGER,  
        precio_compra REAL, precio_venta REAL
    )''')
    
    # NUEVAS TABLAS - TIER 1
    c.execute('''CREATE TABLE IF NOT EXISTS usuarios (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        contraseña TEXT NOT NULL,
        rol TEXT NOT NULL,
        activo INTEGER DEFAULT 1,
        fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP
    )''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS ventas (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        numero_factura TEXT UNIQUE NOT NULL,
        usuario_id INTEGER NOT NULL,
        cliente_nombre TEXT,
        fecha DATETIME DEFAULT CURRENT_TIMESTAMP,
        total REAL NOT NULL,
        cantidad_items INTEGER,
        estado TEXT DEFAULT 'completada',
        FOREIGN KEY (usuario_id) REFERENCES usuarios(id)
    )''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS detalles_venta (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        venta_id INTEGER NOT NULL,
        producto_id INTEGER NOT NULL,
        categoria TEXT,
        nombre_producto TEXT,
        cantidad INTEGER NOT NULL,
        precio_unitario_prenda REAL,
        precio_unitario_estampado REAL,
        precio_unitario_total REAL,
        subtotal REAL NOT NULL,
        FOREIGN KEY (venta_id) REFERENCES ventas(id)
    )''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS auditoria (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        usuario_id INTEGER,
        accion TEXT,
        tabla_afectada TEXT,
        registro_id INTEGER,
        detalles TEXT,
        fecha DATETIME DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (usuario_id) REFERENCES usuarios(id)
    )''')
    
    conn.commit()
    
    # Crear admin por defecto si no existe
    try:
        c.execute("SELECT id FROM usuarios WHERE username = 'admin'")
        if not c.fetchone():
            hashed = bcrypt.hashpw(b'admin123', bcrypt.gensalt()).decode('utf-8')
            c.execute("INSERT INTO usuarios (username, contraseña, rol) VALUES (?, ?, ?)", 
                     ('admin', hashed, 'Admin'))
            conn.commit()
    except:
        pass
    
    return conn

conn = init_db()

# --- 4. FUNCIONES DE AUTENTICACIÓN ---
def hash_password(password):
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

def verify_password(password, hash_stored):
    return bcrypt.checkpw(password.encode('utf-8'), hash_stored.encode('utf-8'))

def login_usuario(username, contraseña):
    c = conn.cursor()
    c.execute("SELECT id, rol, contraseña FROM usuarios WHERE username = ? AND activo = 1", (username,))
    resultado = c.fetchone()
    
    if resultado:
        id_user, rol, hash_stored = resultado
        if verify_password(contraseña, hash_stored):
            registrar_auditoria(id_user, "LOGIN", "usuarios", id_user, f"Login exitoso: {username}")
            return True, id_user, rol
    return False, None, None

def registrar_auditoria(usuario_id, accion, tabla, registro_id, detalles=""):
    c = conn.cursor()
    try:
        c.execute("""INSERT INTO auditoria (usuario_id, accion, tabla_afectada, registro_id, detalles) 
                     VALUES (?, ?, ?, ?, ?)""", (usuario_id, accion, tabla, registro_id, detalles))
        conn.commit()
    except:
        pass

# --- 5. FUNCIONES DE IMAGEN ---
def process_image_43(img_data, target_width=400):
    try:
        target_height = int(target_width * 3 / 4)
        img = Image.open(io.BytesIO(img_data))
        if img.mode in ("RGBA", "P"):
            img = img.convert("RGB")
        img_ratio = img.width / img.height
        target_ratio = target_width / target_height
        if img_ratio > target_ratio:
            new_width = int(target_height * img_ratio)
            img = img.resize((new_width, target_height), Image.Resampling.LANCZOS)
            left = (new_width - target_width) / 2
            img = img.crop((left, 0, left + target_width, target_height))
        else:
            new_height = int(target_width / img_ratio)
            img = img.resize((target_width, new_height), Image.Resampling.LANCZOS)
            top = (new_height - target_height) / 2
            img = img.crop((0, top, target_width, top + target_height))
        return img
    except:
        return None

# --- 6. FUNCIONES DE LÓGICA DE NEGOCIO ---
def calcular_precio_final(precio_base, cantidad, num_disenos):
    factor_volumen = 0.90 if cantidad >= 50 else 1.0
    precio_prenda_desc = precio_base * factor_volumen
    costo_estampados = num_disenos * COSTO_POR_DISENO
    unitario_final = precio_prenda_desc + costo_estampados
    total_neto = unitario_final * cantidad
    return {
        "unitario_prenda": precio_prenda_desc,
        "unitario_estampado": costo_estampados,
        "unitario_total": unitario_final,
        "total_final": total_neto,
        "ahorro": (1 - factor_volumen) * 100
    }

def agregar_al_carrito(item_base, cantidad, n_disenos, res_precio):
    nuevo = {
        "id_real": item_base['id_real'],
        "nombre": item_base['nombre'],
        "cat": item_base['cat'],
        "tipo": item_base.get('tipo', ''),
        "color": item_base.get('color', 'N/A'),
        "size": item_base.get('size', 'N/A'),
        "cantidad": cantidad,
        "n_disenos": n_disenos,
        "unitario_prenda": res_precio['unitario_prenda'],
        "unitario_estampado": res_precio['unitario_estampado'],
        "unitario_total": res_precio['unitario_total'],
        "total_final": res_precio['total_final'],
        "ahorro": res_precio['ahorro'],
    }
    for i, c in enumerate(st.session_state.carrito):
        if c['id_real'] == nuevo['id_real'] and c['cat'] == nuevo['cat']:
            st.session_state.carrito[i] = nuevo
            return
    st.session_state.carrito.append(nuevo)

def total_carrito():
    return sum(i['total_final'] for i in st.session_state.carrito)

def generar_pdf_factura(items_carrito, nombre_cliente="", numero_factura=""):
    pdf = FPDF()
    pdf.add_page()
    pdf.set_fill_color(30, 30, 30)
    pdf.rect(0, 0, 210, 35, 'F')
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Arial", "B", 22)
    pdf.set_y(8)
    pdf.cell(190, 10, "FACTURA DE VENTA", ln=True, align="C")
    pdf.set_font("Arial", "", 10)
    pdf.cell(190, 8, f"Fecha: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}", ln=True, align="C")
    pdf.set_text_color(0, 0, 0)
    pdf.ln(10)

    if nombre_cliente:
        pdf.set_font("Arial", "B", 11)
        pdf.cell(190, 8, f"Cliente: {nombre_cliente}", ln=True)
        pdf.ln(3)

    pdf.set_font("Arial", "", 10)
    pdf.cell(190, 6, f"N° Factura: {numero_factura}", ln=True)
    pdf.ln(5)

    pdf.set_fill_color(50, 50, 50)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Arial", "B", 10)
    pdf.cell(60, 9, "Producto", border=1, fill=True)
    pdf.cell(25, 9, "Cant.", border=1, fill=True, align="C")
    pdf.cell(20, 9, "Est.", border=1, fill=True, align="C")
    pdf.cell(30, 9, "U. Prenda", border=1, fill=True, align="R")
    pdf.cell(30, 9, "U. Est.", border=1, fill=True, align="R")
    pdf.cell(25, 9, "Total", border=1, fill=True, align="R", ln=True)
    pdf.set_text_color(0, 0, 0)

    total_general = 0.0
    fill = False
    pdf.set_font("Arial", "", 9)

    for item in items_carrito:
        pdf.set_fill_color(245, 245, 245) if fill else pdf.set_fill_color(255, 255, 255)
        subtotal = item['total_final']
        total_general += subtotal
        nombre_truncado = item['nombre'][:28] + "…" if len(item['nombre']) > 28 else item['nombre']
        pdf.cell(60, 8, nombre_truncado, border=1, fill=fill)
        pdf.cell(25, 8, str(item['cantidad']), border=1, align="C", fill=fill)
        pdf.cell(20, 8, str(item['n_disenos']), border=1, align="C", fill=fill)
        pdf.cell(30, 8, f"${item['unitario_prenda']:.2f}", border=1, align="R", fill=fill)
        pdf.cell(30, 8, f"${item['unitario_estampado']:.2f}", border=1, align="R", fill=fill)
        pdf.cell(25, 8, f"${subtotal:.2f}", border=1, align="R", fill=fill, ln=True)
        detalle = f"   {item['cat']} | {item.get('tipo','')} | Color: {item.get('color','N/A')} | Talla: {item.get('size','N/A')}"
        pdf.set_font("Arial", "I", 8)
        pdf.set_text_color(100, 100, 100)
        pdf.cell(190, 5, detalle, ln=True, fill=fill)
        pdf.set_font("Arial", "", 9)
        pdf.set_text_color(0, 0, 0)
        fill = not fill

    pdf.ln(4)
    pdf.set_font("Arial", "B", 12)
    pdf.set_fill_color(30, 30, 30)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(165, 10, "TOTAL GENERAL:", border=1, fill=True, align="R")
    pdf.cell(25, 10, f"${total_general:.2f}", border=1, fill=True, align="R", ln=True)
    pdf.set_text_color(0, 0, 0)
    pdf.ln(10)
    pdf.set_font("Arial", "I", 9)
    pdf.set_text_color(120, 120, 120)
    pdf.cell(190, 6, "Gracias por su compra. Este documento es su comprobante oficial.", ln=True, align="C")

    return pdf.output(dest='S').encode('latin-1')

def ejecutar_facturacion_lote(items):
    tablas = {"Ropa": "ropas", "Taza": "tazas", "Otro": "otros"}
    cur = conn.cursor()
    errores = []

    for item in items:
        tabla_real = tablas.get(item['cat'])
        cur.execute(f"SELECT cantidad FROM {tabla_real} WHERE id = ?", (item['id_real'],))
        resultado = cur.fetchone()
        if not resultado:
            errores.append(f"'{item['nombre']}' no encontrado en BD.")
            continue
        if resultado[0] < item['cantidad']:
            errores.append(f"'{item['nombre']}': stock insuficiente (disponible: {resultado[0]}).")

    if errores:
        return False, errores, None

    try:
        numero_factura = datetime.now().strftime('%Y%m%d%H%M%S')
        cur.execute("""INSERT INTO ventas (numero_factura, usuario_id, cliente_nombre, total, cantidad_items) 
                       VALUES (?, ?, ?, ?, ?)""",
                   (numero_factura, st.session_state.id_usuario, "", 
                    total_carrito(), len(st.session_state.carrito)))
        
        venta_id = cur.lastrowid

        for item in items:
            tabla_real = tablas.get(item['cat'])
            cur.execute(f"SELECT cantidad FROM {tabla_real} WHERE id = ?", (item['id_real'],))
            stock_actual = cur.fetchone()[0]
            cur.execute(f"UPDATE {tabla_real} SET cantidad = ? WHERE id = ?",
                       (stock_actual - item['cantidad'], item['id_real']))
            
            cur.execute("""INSERT INTO detalles_venta 
                          (venta_id, producto_id, categoria, nombre_producto, cantidad, 
                           precio_unitario_prenda, precio_unitario_estampado, precio_unitario_total, subtotal)
                          VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                       (venta_id, item['id_real'], item['cat'], item['nombre'], item['cantidad'],
                        item['unitario_prenda'], item['unitario_estampado'], item['unitario_total'], 
                        item['total_final']))
        
        conn.commit()
        registrar_auditoria(st.session_state.id_usuario, "VENTA", "ventas", venta_id, 
                          f"Venta completada: {numero_factura} - ${total_carrito():.2f}")
        return True, [], numero_factura

    except Exception as e:
        conn.rollback()
        return False, [str(e)], None

# ╔════════════════════════════════════════════════════════════════════════════╗
# ║                            PANTALLA DE LOGIN                              ║
# ╚════════════════════════════════════════════════════════════════════════════╝

if not st.session_state.usuario_logueado:
    st.set_page_config(page_title="Login - Sistema de Gestión", layout="centered")
    
    col1, col2, col3 = st.columns([1, 1, 1])
    with col2:
        st.markdown("#  Sistema de Gestión")
        st.markdown("### Inventario & Ventas")
        st.divider()
        
        username = st.text_input(" Usuario", placeholder="admin")
        contraseña = st.text_input(" Contraseña", type="password", placeholder="admin123")
        
        if st.button(" Ingresar", use_container_width=True, type="primary"):
            exito, id_user, rol = login_usuario(username, contraseña)
            if exito:
                st.session_state.usuario_logueado = username
                st.session_state.id_usuario = id_user
                st.session_state.rol_usuario = rol
                st.success(f"¡Bienvenido {username}! Rol: {rol}")
                st.rerun()
            else:
                st.error(" Usuario o contraseña incorrectos")
        
        st.markdown("---")
        st.caption(" Usuario de demo: **admin** | Contraseña: **admin123**")
    
    st.stop()

# ╔════════════════════════════════════════════════════════════════════════════╗
# ║                       INTERFAZ PRINCIPAL (LOGUEADO)                       ║
# ╚════════════════════════════════════════════════════════════════════════════╝

# --- SIDEBAR ---
with st.sidebar:
    st.markdown(f"###  {st.session_state.usuario_logueado}")
    st.caption(f"Rol: **{st.session_state.rol_usuario}**")
    st.divider()
    
    if st.button(" Logout", use_container_width=True):
        st.session_state.usuario_logueado = None
        st.session_state.id_usuario = None
        st.session_state.rol_usuario = None
        st.rerun()
    
    st.divider()
    menu = [" Dashboard", " Catálogo", " Historial de Ventas"]
    
    # Agregamos la nueva sección para Admin y Gerentes
    if st.session_state.rol_usuario in ["Admin", "Gerente"]:
        menu.append(" Registrar Producto")
        
    if st.session_state.rol_usuario == "Admin":
        menu.append(" Gestión de Usuarios")
        menu.append(" Auditoría")
    
    choice = st.radio("Navegación", menu)
    
    st.divider()
    n_items = len(st.session_state.carrito)
    st.markdown(f"###  Carrito `{n_items}`")
    if n_items > 0:
        for idx, c in enumerate(st.session_state.carrito):
            with st.container(border=True):
                cols = st.columns([3, 1])
                with cols[0]:
                    st.markdown(f"**{c['nombre']}**")
                    st.caption(f"Cant: {c['cantidad']} · Est: {c['n_disenos']}")
                    st.caption(f"${c['total_final']:.2f}")
                with cols[1]:
                    if st.button("X", key=f"del_{idx}"):
                        st.session_state.carrito.pop(idx)
                        st.rerun()
        st.markdown(f"**Total: ${total_carrito():.2f}**")
        if st.button(" Checkout", type="primary", use_container_width=True):
            st.session_state.vista_carrito = True
            st.rerun()
        if st.button(" Vaciar", use_container_width=True):
            st.session_state.carrito = []
            st.rerun()
    else:
        st.caption("Vacío")

# ═══════════════════════════════════════════════════════════════════════════════
# VISTA: DASHBOARD
# ═══════════════════════════════════════════════════════════════════════════════

if choice == " Dashboard":
    st.title(" Dashboard de Reportes")
    
    # KPIs - Métricas principales
    st.subheader(" Métricas Principales")
    
    # Calcular fechas
    hoy = datetime.now().date()
    inicio_semana = hoy - timedelta(days=hoy.weekday())
    inicio_mes = hoy.replace(day=1)
    
    # Consulta de ventas
    df_ventas = pd.read_sql_query("""
        SELECT fecha, total FROM ventas WHERE estado = 'completada'
    """, conn)
    
    if not df_ventas.empty:
        df_ventas['fecha'] = pd.to_datetime(df_ventas['fecha']).dt.date
        
        venta_hoy = df_ventas[df_ventas['fecha'] == hoy]['total'].sum()
        venta_semana = df_ventas[df_ventas['fecha'] >= inicio_semana]['total'].sum()
        venta_mes = df_ventas[df_ventas['fecha'] >= inicio_mes]['total'].sum()
        venta_total = df_ventas['total'].sum()
        
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric(" Hoy", f"${venta_hoy:.2f}")
        with col2:
            st.metric(" Esta Semana", f"${venta_semana:.2f}")
        with col3:
            st.metric(" Este Mes", f"${venta_mes:.2f}")
        with col4:
            st.metric(" Total Acumulado", f"${venta_total:.2f}")
    else:
        st.info("No hay ventas registradas aún.")
        st.stop()
    
    st.divider()
    
    # Margen de ganancia
    st.subheader(" Análisis de Rentabilidad")
    
    # Calcular margen promedio
    df_det = pd.read_sql_query("""
        SELECT 
            precio_unitario_prenda, 
            precio_unitario_estampado, 
            cantidad
        FROM detalles_venta
    """, conn)
    
    if not df_det.empty:
        # Margen = (precio_venta - precio_compra) / precio_venta * 100
        # Para simplicidad: usamos estampado como ganancia
        margen_promedio = (df_det['precio_unitario_estampado'].sum() / 
                          (df_det['precio_unitario_prenda'].sum() + df_det['precio_unitario_estampado'].sum()) * 100) if (df_det['precio_unitario_prenda'].sum() + df_det['precio_unitario_estampado'].sum()) > 0 else 0
        
        st.metric(" Margen Promedio", f"{margen_promedio:.1f}%")
    
    st.divider()
    
    # TOP 10 PRODUCTOS MÁS VENDIDOS
    st.subheader(" Top 10 Productos Más Vendidos")
    
    df_top_vendidos = pd.read_sql_query("""
        SELECT nombre_producto, SUM(cantidad) as total_cantidad, SUM(subtotal) as total_venta
        FROM detalles_venta
        GROUP BY nombre_producto
        ORDER BY total_cantidad DESC
        LIMIT 10
    """, conn)
    
    if not df_top_vendidos.empty:
        st.dataframe(df_top_vendidos, use_container_width=True, hide_index=True)
    else:
        st.info("Sin datos disponibles")
    
    st.divider()
    
    # TOP 10 PRODUCTOS MÁS RENTABLES
    st.subheader(" Top 10 Productos Más Rentables")
    
    df_top_rentables = pd.read_sql_query("""
        SELECT nombre_producto, SUM(subtotal) as ganancia_total, COUNT(*) as veces_vendido
        FROM detalles_venta
        GROUP BY nombre_producto
        ORDER BY ganancia_total DESC
        LIMIT 10
    """, conn)
    
    if not df_top_rentables.empty:
        st.dataframe(df_top_rentables, use_container_width=True, hide_index=True)
    else:
        st.info("Sin datos disponibles")
    
    st.divider()
    
    # ALERTAS DE STOCK BAJO
    st.subheader(" Alertas de Stock Bajo (< 5 unidades)")
    
    df_stock_bajo = pd.concat([
        pd.read_sql_query("SELECT nombre, cantidad, 'Ropa' as categoria FROM ropas WHERE cantidad < 5", conn),
        pd.read_sql_query("SELECT nombre, cantidad, 'Taza' as categoria FROM tazas WHERE cantidad < 5", conn),
        pd.read_sql_query("SELECT nombre, cantidad, 'Otro' as categoria FROM otros WHERE cantidad < 5", conn)
    ], ignore_index=True)
    
    if not df_stock_bajo.empty:
        st.warning(f" {len(df_stock_bajo)} productos con stock bajo:")
        st.dataframe(df_stock_bajo, use_container_width=True, hide_index=True)
    else:
        st.success(" Todos los productos tienen stock adecuado")

# ═══════════════════════════════════════════════════════════════════════════════
# VISTA: CATÁLOGO
# ═══════════════════════════════════════════════════════════════════════════════

elif choice == " Catálogo":
    if st.session_state.vista_carrito:
        st.title(" Checkout — Resumen de Compra")
        
        if not st.session_state.carrito:
            st.warning("El carrito está vacío.")
            st.stop()
        
        nombre_cliente = st.text_input("Nombre del cliente (opcional)", placeholder="Ej. Juan Pérez")
        
        st.subheader("Productos en el pedido")
        filas = []
        for item in st.session_state.carrito:
            filas.append({
                "Producto": item['nombre'],
                "Categoría": item['cat'],
                "Color": item.get('color', 'N/A'),
                "Talla": item.get('size', 'N/A'),
                "Cantidad": item['cantidad'],
                "Estampados": item['n_disenos'],
                "U. Prenda": f"${item['unitario_prenda']:.2f}",
                "U. Estampado": f"${item['unitario_estampado']:.2f}",
                "Subtotal": f"${item['total_final']:.2f}",
            })
        st.dataframe(pd.DataFrame(filas), use_container_width=True, hide_index=True)
        
        st.divider()
        col_tot, col_btn = st.columns([2, 1])
        with col_tot:
            st.markdown(f"##  Total: **${total_carrito():.2f} USD**")
            total_items_carrito = sum(i['cantidad'] for i in st.session_state.carrito)
            st.caption(f"{len(st.session_state.carrito)} producto(s) · {total_items_carrito} unidad(es)")
        
        with col_btn:
            if st.button(" CONFIRMAR Y FACTURAR", type="primary", use_container_width=True):
                exito, errores, numero_factura = ejecutar_facturacion_lote(st.session_state.carrito)
                if exito:
                    st.balloons()
                    st.success(f" Venta procesada. Factura: {numero_factura}")
                    pdf_bytes = generar_pdf_factura(st.session_state.carrito, nombre_cliente, numero_factura)
                    ts = datetime.now().strftime('%Y%m%d_%H%M%S')
                    st.download_button(
                        label=" Descargar Factura PDF",
                        data=pdf_bytes,
                        file_name=f"Factura_{numero_factura}.pdf",
                        mime="application/pdf",
                        use_container_width=True
                    )
                    st.session_state.carrito = []
                    st.session_state.vista_carrito = False
                else:
                    st.error("Error al procesar la venta:")
                    for err in errores:
                        st.warning(f"• {err}")
    
    elif st.session_state.vista_detalle:
        item = st.session_state.vista_detalle
        st.header(f"Configurar: {item['nombre']}")
        
        col_img, col_info = st.columns([1, 1], gap="large")
        with col_img:
            if item['img']:
                img_disp = process_image_43(item['img'], target_width=600)
                if img_disp:
                    st.image(img_disp, use_container_width=True)
            else:
                st.info("Sin imagen")
            st.markdown(f"""
            **Especificaciones:**
            - **Categoría:** {item['cat']} | **Tipo:** {item['tipo']}
            - **Talla/Detalle:** {item['size'] if item['size'] else 'N/A'}
            - **Color:** {item['color'] if item['color'] else 'N/A'}
            - **Stock Disponible:** `{item['cantidad']}`
            """)
        
        with col_info:
            st.subheader("Configurador de Pedido")
            with st.container(border=True):
                c1, c2 = st.columns(2)
                with c1:
                    cant_v = st.number_input("Cantidad", min_value=1, max_value=int(item['cantidad']), value=1)
                with c2:
                    n_disenos = st.number_input("Estampados", min_value=1, max_value=10, value=1)
                res = calcular_precio_final(item['precio_venta'], cant_v, n_disenos)
                st.divider()
                st.write(f"Precio Prenda: `${res['unitario_prenda']:.2f}`")
                st.write(f"Costo Estampados: `${res['unitario_estampado']:.2f}`")
                if res['ahorro'] > 0:
                    st.success(f"Descuento por volumen: {res['ahorro']:.0f}% ")
                st.metric("Precio Unitario Total", f"${res['unitario_total']:.2f}")
                st.markdown(f"## Subtotal: **${res['total_final']:.2f}**")
                if st.button(" Agregar al Carrito", type="primary", use_container_width=True):
                    agregar_al_carrito(item, cant_v, n_disenos, res)
                    st.success(f" Agregado al carrito")
                    st.session_state.vista_detalle = None
                    st.rerun()
        
        if st.button(" Volver al Catálogo"):
            st.session_state.vista_detalle = None
            st.rerun()
    
    else:
        st.title("Catálogo de Productos")
        
        query_base = """
        SELECT * FROM (
            SELECT id as id_real, nombre, tipo, foto as img, cantidad, precio_venta, size, color, 'Ropa' as cat FROM ropas
            UNION ALL
            SELECT id as id_real, nombre, tipo, imagen as img, cantidad, precio_venta, CAST(tamano_oz AS TEXT) as size, color, 'Taza' as cat FROM tazas
            UNION ALL
            SELECT id as id_real, nombre, tipo, imagen as img, cantidad, precio_venta, NULL as size, NULL as color, 'Otro' as cat FROM otros
        )
        """
        
        col_f1, col_f2, col_f3 = st.columns(3)
        with col_f1:
            f_busqueda = st.text_input("Buscar producto")
        with col_f2:
            query_tipos = "SELECT DISTINCT tipo FROM ropas UNION SELECT DISTINCT tipo FROM tazas UNION SELECT DISTINCT tipo FROM otros"
            tipos_db = pd.read_sql_query(query_tipos, conn)['tipo'].dropna().unique().tolist()
            f_tipo = st.selectbox("Tipo", ["Todos"] + sorted(tipos_db))
        with col_f3:
            f_color = st.selectbox("Color", ["Todos"] + COLORES_PERMITIDOS)
        
        condiciones = []
        params = []
        if f_busqueda:
            condiciones.append("nombre LIKE ?"); params.append(f"%{f_busqueda}%")
        if f_tipo != "Todos":
            condiciones.append("tipo = ?"); params.append(f_tipo)
        if f_color != "Todos":
            condiciones.append("color = ?"); params.append(f_color)
        
        where_clause = " WHERE " + " AND ".join(condiciones) if condiciones else ""
        
        total_items = pd.read_sql_query(f"SELECT COUNT(*) as total FROM ({query_base}) {where_clause}", conn, params=params).iloc[0]['total']
        total_paginas = (total_items // ITEMS_POR_PAGINA) + (1 if total_items % ITEMS_POR_PAGINA > 0 else 0)
        offset = st.session_state.pagina_actual * ITEMS_POR_PAGINA
        df_pagina = pd.read_sql_query(f"{query_base} {where_clause} LIMIT {ITEMS_POR_PAGINA} OFFSET {offset}", conn, params=params)
        
        if not df_pagina.empty:
            cols = st.columns(4)
            for i, row in df_pagina.iterrows():
                with cols[i % 4]:
                    with st.container(border=True):
                        if row['img']:
                            thumb = process_image_43(row['img'])
                            if thumb:
                                st.image(thumb, use_container_width=True)
                        else:
                            st.info("Sin Imagen")
                        st.subheader(row['nombre'])
                        st.caption(f"{row['cat']} | Stock: {row['cantidad']}")
                        st.markdown(f"**${row['precio_venta']:.2f}**")
                        en_carrito = any(c['id_real'] == row['id_real'] and c['cat'] == row['cat'] for c in st.session_state.carrito)
                        if en_carrito:
                            st.caption(" En carrito")
                        if st.button("Ver Detalles", key=f"btn_{i}", use_container_width=True):
                            st.session_state.vista_detalle = row.to_dict()
                            st.rerun()
        else:
            st.warning("No hay productos.")
        
        st.divider()
        cp, cc, cn = st.columns([1, 4, 1])
        with cp:
            if st.button("<", disabled=(st.session_state.pagina_actual == 0)):
                st.session_state.pagina_actual -= 1
                st.rerun()
        with cc:
            st.write(f"Página {st.session_state.pagina_actual + 1} de {max(1, total_paginas)}")
        with cn:
            if st.button(">", disabled=(st.session_state.pagina_actual >= total_paginas - 1)):
                st.session_state.pagina_actual += 1
                st.rerun()

# ═══════════════════════════════════════════════════════════════════════════════
# VISTA: HISTORIAL DE VENTAS
# ═══════════════════════════════════════════════════════════════════════════════

elif choice == " Historial de Ventas":
    st.title(" Historial de Ventas")
    
    # FILTROS
    col_f1, col_f2, col_f3 = st.columns(3)
    with col_f1:
        f_fecha_inicio = st.date_input("Fecha Inicio", value=datetime.now().date() - timedelta(days=30))
    with col_f2:
        f_fecha_fin = st.date_input("Fecha Fin", value=datetime.now().date())
    with col_f3:
        f_cliente = st.text_input("Filtrar por cliente")
    
    # QUERY
    query = "SELECT * FROM ventas WHERE estado = 'completada' AND DATE(fecha) BETWEEN ? AND ?"
    params = [f_fecha_inicio, f_fecha_fin]
    
    if f_cliente:
        query += " AND cliente_nombre LIKE ?"
        params.append(f"%{f_cliente}%")
    
    query += " ORDER BY fecha DESC"
    
    df_historial = pd.read_sql_query(query, conn, params=params)
    
    if not df_historial.empty:
        st.metric("Total de Ventas", f"${df_historial['total'].sum():.2f}")
        st.metric("Número de Transacciones", len(df_historial))
        
        st.divider()
        
        # Mostrar cada venta
        for idx, row in df_historial.iterrows():
            with st.container(border=True):
                col1, col2, col3, col4 = st.columns([2, 1, 1, 1])
                with col1:
                    st.markdown(f"**Factura: {row['numero_factura']}**")
                    st.caption(f"Cliente: {row['cliente_nombre'] if row['cliente_nombre'] else 'Sin nombre'}")
                    st.caption(f"Fecha: {row['fecha']}")
                with col2:
                    st.metric("Total", f"${row['total']:.2f}")
                with col3:
                    st.metric("Items", row['cantidad_items'])
                with col4:
                    if st.button(" Ver Detalles", key=f"det_{row['id']}"):
                        df_det = pd.read_sql_query("""
                            SELECT nombre_producto, cantidad, precio_unitario_total, subtotal
                            FROM detalles_venta
                            WHERE venta_id = ?
                        """, conn, params=[row['id']])
                        st.dataframe(df_det, use_container_width=True, hide_index=True)
    else:
        st.info("No hay ventas en este período")

# ═══════════════════════════════════════════════════════════════════════════════
# VISTA: REGISTRO DE PRODUCTOS (NUEVO MÓDULO)
# ═══════════════════════════════════════════════════════════════════════════════

elif choice == " Registrar Producto":
    if st.session_state.rol_usuario not in ["Admin", "Gerente"]:
        st.error(" No tienes permisos para acceder a esta sección.")
        st.stop()

    st.title(" Gestión de Productos")

    # Tabs para Registrar y Actualizar
    tab1, tab2 = st.tabs([" Registrar Nuevo", " Actualizar Existente"])

    # ═══════════════════════════════════════════════════════════════════════════════
    # TAB 1: REGISTRAR NUEVO PRODUCTO
    # ═══════════════════════════════════════════════════════════════════════════════
    with tab1:
        st.subheader("Registrar Nuevo Producto")
        st.markdown("Añade inventario a la base de datos completando los detalles a continuación.")

        cat_nueva = st.selectbox("Categoría del Producto", ["Ropa", "Taza", "Otro"], key="cat_nuevo")

        with st.form("form_registro_prod", clear_on_submit=True):
            col1, col2 = st.columns(2)

            with col1:
                nombre = st.text_input("Nombre del Producto *")
                tipo = st.text_input("Tipo (Ej. Camiseta, Hoodie, Mágica) *")
                cantidad = st.number_input("Cantidad Inicial *", min_value=0, value=1)
                precio_compra = st.number_input("Precio de Compra ($) *", min_value=0.0, value=0.0, step=0.5)
                precio_venta = st.number_input("Precio de Venta ($) *", min_value=0.0, value=0.0, step=0.5)

            with col2:
                color = None
                size = None
                tamano_oz = None

                if cat_nueva in ["Ropa", "Taza"]:
                    color = st.selectbox("Color", COLORES_PERMITIDOS, key="color_nuevo")

                if cat_nueva == "Ropa":
                    size = st.selectbox("Talla", ["S", "M", "L", "XL", "XXL", "Única"], key="size_nuevo")
                elif cat_nueva == "Taza":
                    tamano_oz = st.number_input("Tamaño (Oz)", min_value=1, value=11, key="tamano_nuevo")

                imagen_file = st.file_uploader("Subir Imagen (Opcional)", type=["jpg", "jpeg", "png"], key="img_nuevo")

            st.caption("Los campos marcados con (*) son obligatorios.")
            submit_prod = st.form_submit_button("Guardar Producto", type="primary", use_container_width=True)

            if submit_prod:
                if not nombre or not tipo:
                    st.error(" El nombre y el tipo son obligatorios.")
                else:
                    img_bytes = imagen_file.read() if imagen_file else None
                    c = conn.cursor()

                    try:
                        if cat_nueva == "Ropa":
                            c.execute('''INSERT INTO ropas (nombre, tipo, foto, cantidad, size, precio_compra, precio_venta, color)
                                         VALUES (?, ?, ?, ?, ?, ?, ?, ?)''',
                                      (nombre, tipo, img_bytes, cantidad, size, precio_compra, precio_venta, color))
                            tabla_afectada = "ropas"
                        elif cat_nueva == "Taza":
                            c.execute('''INSERT INTO tazas (nombre, tipo, imagen, tamano_oz, precio_compra, precio_venta, color, cantidad)
                                         VALUES (?, ?, ?, ?, ?, ?, ?, ?)''',
                                      (nombre, tipo, img_bytes, tamano_oz, precio_compra, precio_venta, color, cantidad))
                            tabla_afectada = "tazas"
                        elif cat_nueva == "Otro":
                            c.execute('''INSERT INTO otros (nombre, tipo, imagen, cantidad, precio_compra, precio_venta)
                                         VALUES (?, ?, ?, ?, ?, ?)''',
                                      (nombre, tipo, img_bytes, cantidad, precio_compra, precio_venta))
                            tabla_afectada = "otros"

                        conn.commit()
                        registrar_auditoria(st.session_state.id_usuario, "REGISTRO_PRODUCTO", tabla_afectada, c.lastrowid, f"Registró nuevo producto: {nombre} ({cat_nueva})")
                        st.success(f" Producto '{nombre}' registrado exitosamente en la categoría {cat_nueva}.")

                    except Exception as e:
                        conn.rollback()
                        st.error(f" Error al registrar el producto: {e}")

    # ═══════════════════════════════════════════════════════════════════════════════
    # TAB 2: ACTUALIZAR PRODUCTO EXISTENTE
    # ═══════════════════════════════════════════════════════════════════════════════
    with tab2:
        st.subheader("Actualizar Producto Existente")
        st.markdown("Modifica los datos de un producto que ya está registrado en la base de datos.")

        # Seleccionar categoría
        cat_existente = st.selectbox("Categoría del Producto", ["Ropa", "Taza", "Otro"], key="cat_existente")

        # Obtener total de productos
        c = conn.cursor()
        if cat_existente == "Ropa":
            c.execute("SELECT COUNT(*) FROM ropas")
        elif cat_existente == "Taza":
            c.execute("SELECT COUNT(*) FROM tazas")
        else:
            c.execute("SELECT COUNT(*) FROM otros")

        total_productos = c.fetchone()[0]
        items_por_pagina = 40
        total_paginas = (total_productos // items_por_pagina) + (1 if total_productos % items_por_pagina > 0 else 0)

        if total_productos == 0:
            st.info(f"No hay productos en la categoría '{cat_existente}' registrados.")
        else:
            # Si estamos editando un producto
            if st.session_state.producto_editando is not None:
                prod_id, cat_prod = st.session_state.producto_editando

                # Obtener datos del producto
                if cat_prod == "Ropa":
                    c.execute("SELECT id, nombre, tipo, color, size, cantidad, precio_compra, precio_venta, foto FROM ropas WHERE id = ?", (prod_id,))
                elif cat_prod == "Taza":
                    c.execute("SELECT id, nombre, tipo, color, tamano_oz, cantidad, precio_compra, precio_venta, imagen FROM tazas WHERE id = ?", (prod_id,))
                else:
                    c.execute("SELECT id, nombre, tipo, NULL, NULL, cantidad, precio_compra, precio_venta, imagen FROM otros WHERE id = ?", (prod_id,))

                prod_data = c.fetchone()

                if prod_data:
                    prod_id, prod_nombre, prod_tipo, prod_color, prod_size, prod_cantidad, prod_compra, prod_venta, prod_img = prod_data

                    st.divider()
                    st.subheader(f" Editando: {prod_nombre}")

                    if st.button(" Volver a la lista"):
                        st.session_state.producto_editando = None
                        st.rerun()

                    st.divider()

                    with st.form("form_actualizar_prod", clear_on_submit=False):
                        col1, col2 = st.columns(2)

                        with col1:
                            nuevo_nombre = st.text_input("Nombre del Producto *", value=prod_nombre)
                            nuevo_tipo = st.text_input("Tipo *", value=prod_tipo)
                            nueva_cantidad = st.number_input("Cantidad *", min_value=0, value=prod_cantidad)
                            nuevo_precio_compra = st.number_input("Precio de Compra ($) *", min_value=0.0, value=float(prod_compra), step=0.5)
                            nuevo_precio_venta = st.number_input("Precio de Venta ($) *", min_value=0.0, value=float(prod_venta), step=0.5)

                        with col2:
                            if cat_prod in ["Ropa", "Taza"]:
                                nuevo_color = st.selectbox("Color", COLORES_PERMITIDOS, index=COLORES_PERMITIDOS.index(prod_color) if prod_color in COLORES_PERMITIDOS else 0, key="color_edit")
                            else:
                                nuevo_color = None

                            if cat_prod == "Ropa":
                                nuevo_size = st.selectbox("Talla", ["S", "M", "L", "XL", "XXL", "Única"], index=["S", "M", "L", "XL", "XXL", "Única"].index(prod_size) if prod_size else 0, key="size_edit")
                            elif cat_prod == "Taza":
                                nuevo_tamano_oz = st.number_input("Tamaño (Oz)", min_value=1, value=int(prod_size) if prod_size else 11, key="tamano_edit")
                                nuevo_size = None
                            else:
                                nuevo_size = None

                            nueva_imagen = st.file_uploader("Cambiar Imagen (Opcional)", type=["jpg", "jpeg", "png"], key="img_edit")

                        st.caption("Los campos marcados con (*) son obligatorios.")

                        col_btn1, col_btn2, col_btn3 = st.columns(3)
                        with col_btn1:
                            submit_actualizar = st.form_submit_button(" Guardar Cambios", type="primary", use_container_width=True)
                        with col_btn2:
                            submit_eliminar = st.form_submit_button(" Eliminar Producto", use_container_width=True)
                        with col_btn3:
                            st.form_submit_button(" Cancelar", disabled=True, use_container_width=True)

                        if submit_actualizar or submit_eliminar:
                            if submit_eliminar:
                                # ELIMINAR PRODUCTO
                                try:
                                    if cat_prod == "Ropa":
                                        c.execute("DELETE FROM ropas WHERE id = ?", (prod_id,))
                                        tabla_afectada = "ropas"
                                    elif cat_prod == "Taza":
                                        c.execute("DELETE FROM tazas WHERE id = ?", (prod_id,))
                                        tabla_afectada = "tazas"
                                    else:
                                        c.execute("DELETE FROM otros WHERE id = ?", (prod_id,))
                                        tabla_afectada = "otros"

                                    conn.commit()
                                    registrar_auditoria(st.session_state.id_usuario, "ELIMINAR_PRODUCTO", tabla_afectada, prod_id, f"Eliminó producto: {prod_nombre} ({cat_prod})")
                                    st.success(f" Producto '{prod_nombre}' eliminado exitosamente.")
                                    st.session_state.producto_editando = None
                                    st.rerun()
                                except Exception as e:
                                    conn.rollback()
                                    st.error(f" Error al eliminar el producto: {e}")

                            else:
                                # ACTUALIZAR PRODUCTO
                                if not nuevo_nombre or not nuevo_tipo:
                                    st.error(" El nombre y el tipo son obligatorios.")
                                else:
                                    img_bytes = nueva_imagen.read() if nueva_imagen else None

                                    try:
                                        if cat_prod == "Ropa":
                                            if img_bytes:
                                                c.execute('''UPDATE ropas SET nombre=?, tipo=?, cantidad=?, precio_compra=?, precio_venta=?, color=?, size=?, foto=?
                                                             WHERE id=?''',
                                                          (nuevo_nombre, nuevo_tipo, nueva_cantidad, nuevo_precio_compra, nuevo_precio_venta, nuevo_color, nuevo_size, img_bytes, prod_id))
                                            else:
                                                c.execute('''UPDATE ropas SET nombre=?, tipo=?, cantidad=?, precio_compra=?, precio_venta=?, color=?, size=?
                                                             WHERE id=?''',
                                                          (nuevo_nombre, nuevo_tipo, nueva_cantidad, nuevo_precio_compra, nuevo_precio_venta, nuevo_color, nuevo_size, prod_id))
                                            tabla_afectada = "ropas"

                                        elif cat_prod == "Taza":
                                            if img_bytes:
                                                c.execute('''UPDATE tazas SET nombre=?, tipo=?, cantidad=?, precio_compra=?, precio_venta=?, color=?, tamano_oz=?, imagen=?
                                                             WHERE id=?''',
                                                          (nuevo_nombre, nuevo_tipo, nueva_cantidad, nuevo_precio_compra, nuevo_precio_venta, nuevo_color, nuevo_tamano_oz, img_bytes, prod_id))
                                            else:
                                                c.execute('''UPDATE tazas SET nombre=?, tipo=?, cantidad=?, precio_compra=?, precio_venta=?, color=?, tamano_oz=?
                                                             WHERE id=?''',
                                                          (nuevo_nombre, nuevo_tipo, nueva_cantidad, nuevo_precio_compra, nuevo_precio_venta, nuevo_color, nuevo_tamano_oz, prod_id))
                                            tabla_afectada = "tazas"

                                        else:  # Otro
                                            if img_bytes:
                                                c.execute('''UPDATE otros SET nombre=?, tipo=?, cantidad=?, precio_compra=?, precio_venta=?, imagen=?
                                                             WHERE id=?''',
                                                          (nuevo_nombre, nuevo_tipo, nueva_cantidad, nuevo_precio_compra, nuevo_precio_venta, img_bytes, prod_id))
                                            else:
                                                c.execute('''UPDATE otros SET nombre=?, tipo=?, cantidad=?, precio_compra=?, precio_venta=?
                                                             WHERE id=?''',
                                                          (nuevo_nombre, nuevo_tipo, nueva_cantidad, nuevo_precio_compra, nuevo_precio_venta, prod_id))
                                            tabla_afectada = "otros"

                                        conn.commit()
                                        registrar_auditoria(st.session_state.id_usuario, "ACTUALIZAR_PRODUCTO", tabla_afectada, prod_id, f"Actualizó producto: {prod_nombre} → {nuevo_nombre}")
                                        st.success(f" Producto '{nuevo_nombre}' actualizado exitosamente.")
                                        st.session_state.producto_editando = None
                                        st.rerun()

                                    except Exception as e:
                                        conn.rollback()
                                        st.error(f" Error al actualizar el producto: {e}")

            else:
                # Mostrar tabla con paginación
                offset = st.session_state.pagina_actualizar * items_por_pagina

                if cat_existente == "Ropa":
                    c.execute("SELECT id, nombre, tipo, color, size, cantidad, precio_compra, precio_venta FROM ropas ORDER BY nombre LIMIT ? OFFSET ?",
                              (items_por_pagina, offset))
                elif cat_existente == "Taza":
                    c.execute("SELECT id, nombre, tipo, color, tamano_oz, cantidad, precio_compra, precio_venta FROM tazas ORDER BY nombre LIMIT ? OFFSET ?",
                              (items_por_pagina, offset))
                else:
                    c.execute("SELECT id, nombre, tipo, NULL, NULL, cantidad, precio_compra, precio_venta FROM otros ORDER BY nombre LIMIT ? OFFSET ?",
                              (items_por_pagina, offset))

                productos = c.fetchall()

                # Crear tabla de productos
                datos_tabla = []
                for p in productos:
                    datos_tabla.append({
                        "ID": p[0],
                        "Nombre": p[1],
                        "Tipo": p[2],
                        "Color": p[3] if p[3] else "N/A",
                        "Talla/Oz": p[4] if p[4] else "N/A",
                        "Cantidad": p[5],
                        "P. Compra": f"${p[6]:.2f}",
                        "P. Venta": f"${p[7]:.2f}",
                    })

                # Mostrar tabla
                st.dataframe(pd.DataFrame(datos_tabla), use_container_width=True, hide_index=True)

                # Agregar botones de edición
                st.divider()
                st.markdown("**Selecciona un producto por su ID para editar:**")

                cols = st.columns(len(productos)) if len(productos) > 0 else [st.container()]
                for idx, p in enumerate(productos):
                    with cols[idx % 5]:  # Mostrar máximo 5 botones por fila
                        if st.button(f" ID: {p[0]}", key=f"edit_{p[0]}", use_container_width=True):
                            st.session_state.producto_editando = (p[0], cat_existente)
                            st.rerun()

                # Paginación
                st.divider()
                cp, cc, cn = st.columns([1, 4, 1])
                with cp:
                    if st.button(" Anterior", disabled=(st.session_state.pagina_actualizar == 0), use_container_width=True):
                        st.session_state.pagina_actualizar -= 1
                        st.rerun()
                with cc:
                    st.write(f"Página {st.session_state.pagina_actualizar + 1} de {max(1, total_paginas)} | {total_productos} productos")
                with cn:
                    if st.button("Siguiente ", disabled=(st.session_state.pagina_actualizar >= total_paginas - 1), use_container_width=True):
                        st.session_state.pagina_actualizar += 1
                        st.rerun()

# ═══════════════════════════════════════════════════════════════════════════════
# VISTA: GESTIÓN DE USUARIOS (ADMIN ONLY)
# ═══════════════════════════════════════════════════════════════════════════════

elif choice == " Gestión de Usuarios":
    if st.session_state.rol_usuario != "Admin":
        st.error(" Solo administradores pueden acceder aquí")
        st.stop()
    
    st.title(" Gestión de Usuarios")
    
    tab1, tab2 = st.tabs(["Crear Usuario", "Usuarios Existentes"])
    
    with tab1:
        st.subheader(" Crear Nuevo Usuario")
        with st.form("form_usuario"):
            nuevo_username = st.text_input("Username")
            nueva_contraseña = st.text_input("Contraseña", type="password")
            nuevo_rol = st.selectbox("Rol", ROLES)
            
            if st.form_submit_button("Crear Usuario", use_container_width=True):
                c = conn.cursor()
                try:
                    hashed = hash_password(nueva_contraseña)
                    c.execute("INSERT INTO usuarios (username, contraseña, rol) VALUES (?, ?, ?)",
                             (nuevo_username, hashed, nuevo_rol))
                    conn.commit()
                    registrar_auditoria(st.session_state.id_usuario, "CREAR_USUARIO", "usuarios", 0,
                                      f"Usuario creado: {nuevo_username} - Rol: {nuevo_rol}")
                    st.success(f" Usuario {nuevo_username} creado exitosamente")
                except:
                    st.error(" El usuario ya existe")
    
    with tab2:
        st.subheader(" Usuarios Registrados")
        df_usuarios = pd.read_sql_query("""
            SELECT id, username, rol, activo, fecha_creacion
            FROM usuarios
            ORDER BY id
        """, conn)
        
        if not df_usuarios.empty:
            for idx, row in df_usuarios.iterrows():
                with st.container(border=True):
                    col1, col2, col3, col4 = st.columns([2, 1, 1, 1])
                    with col1:
                        st.markdown(f"**{row['username']}**")
                        st.caption(f"Rol: {row['rol']}")
                    with col2:
                        estado = " Activo" if row['activo'] else " Inactivo"
                        st.caption(estado)
                    with col3:
                        st.caption(f"Creado: {row['fecha_creacion'][:10]}")
                    with col4:
                        if row['id'] != st.session_state.id_usuario:
                            if st.button("Desactivar" if row['activo'] else "Activar", key=f"toggle_{row['id']}"):
                                c = conn.cursor()
                                c.execute("UPDATE usuarios SET activo = ? WHERE id = ?", (1 - row['activo'], row['id']))
                                conn.commit()
                                registrar_auditoria(st.session_state.id_usuario, "MODIFICAR_USUARIO", "usuarios", 
                                                  row['id'], f"Usuario {row['username']} cambió estado")
                                st.rerun()

# ═══════════════════════════════════════════════════════════════════════════════
# VISTA: AUDITORÍA (ADMIN ONLY)
# ═══════════════════════════════════════════════════════════════════════════════

elif choice == " Auditoría":
    if st.session_state.rol_usuario != "Admin":
        st.error(" Solo administradores")
        st.stop()
    
    st.title(" Registro de Auditoría")
    
    col_f1, col_f2 = st.columns(2)
    with col_f1:
        f_fecha = st.date_input("Desde", value=datetime.now().date() - timedelta(days=7))
    with col_f2:
        f_accion = st.selectbox("Acción", ["Todas", "LOGIN", "VENTA", "CREAR_USUARIO", "MODIFICAR_USUARIO", "REGISTRO_PRODUCTO"])
    
    query_audit = "SELECT u.username, a.accion, a.tabla_afectada, a.detalles, a.fecha FROM auditoria a LEFT JOIN usuarios u ON a.usuario_id = u.id WHERE DATE(a.fecha) >= ?"
    params_audit = [f_fecha]
    
    if f_accion != "Todas":
        query_audit += " AND a.accion = ?"
        params_audit.append(f_accion)
    
    query_audit += " ORDER BY a.fecha DESC LIMIT 100"
    
    df_audit = pd.read_sql_query(query_audit, conn, params=params_audit)
    
    if not df_audit.empty:
        st.dataframe(df_audit, use_container_width=True, hide_index=True)
    else:
        st.info("Sin registros")