import flet as ft
import sqlite3
import os
import datetime
import traceback

# --- IMPORTACIONES ---
try:
    from modules.inventory_view import inventory_view
    from modules.sales_view import sales_view
    from modules.sales_history_view import sales_history_view
    from modules.initial_setup_view import initial_setup_view 
    from modules.cash_cut_view import cash_cut_view
    from modules.returns_view import returns_view 
    from modules.users_view import users_view
    from modules.settings_view import settings_view
    from modules.clients_view import clients_view 
except ImportError as e:
    print(f"⚠️ Error importando módulos: {e}")

DB_NAME = "pos_data.db" 

def get_db_path():
    if not os.path.exists("database"): os.makedirs("database")
    return os.path.join("database", DB_NAME)

def inicializar_db():
    db_path = get_db_path()
    with sqlite3.connect(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute("CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE, password TEXT, role TEXT, permissions TEXT, full_name TEXT, phone TEXT, email TEXT)")
        cursor.execute("SELECT * FROM users WHERE username = 'admin'")
        if not cursor.fetchone():
            cursor.execute("INSERT INTO users (username, password, role, permissions, full_name) VALUES ('admin', '1234', 'admin', 'sales,inventory,history,returns,users,cash_cut,settings', 'Administrador')")
        cursor.execute("CREATE TABLE IF NOT EXISTS cash_register (id INTEGER PRIMARY KEY AUTOINCREMENT, movement_type TEXT, amount REAL, description TEXT, date_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP, user_id INTEGER)")
        cursor.execute("CREATE TABLE IF NOT EXISTS products (code TEXT PRIMARY KEY, name TEXT, price_retail REAL, price_wholesale REAL, cost REAL, stock INTEGER, category TEXT, extra_info TEXT, business_type TEXT, brand TEXT, size TEXT, color TEXT, active_substance TEXT, requires_prescription INTEGER)")
        cursor.execute("CREATE TABLE IF NOT EXISTS customers (id INTEGER PRIMARY KEY AUTOINCREMENT, full_name TEXT, address TEXT, phone TEXT, email TEXT, personal_refs TEXT, ine_path TEXT, proof_path TEXT, credit_limit REAL DEFAULT 0, current_balance REAL DEFAULT 0, customer_number TEXT UNIQUE, status TEXT DEFAULT 'ACTIVO', date_registered TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
        cursor.execute("CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT)")
        cursor.execute("CREATE TABLE IF NOT EXISTS sales (id INTEGER PRIMARY KEY AUTOINCREMENT, total REAL, payment REAL, change REAL, customer_name TEXT, payment_method TEXT, reference TEXT, items_count INTEGER, date_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP, user_id INTEGER)")
        cursor.execute("CREATE TABLE IF NOT EXISTS sale_items (id INTEGER PRIMARY KEY AUTOINCREMENT, sale_id INTEGER, product_code TEXT, product_name TEXT, quantity INTEGER, unit_price REAL, subtotal REAL, quantity_returned INTEGER DEFAULT 0)")
        try: cursor.execute("CREATE VIEW IF NOT EXISTS sale_details AS SELECT * FROM sale_items")
        except: pass

def get_logo_widget(size=100, is_login=False):
    try:
        with sqlite3.connect(get_db_path()) as conn:
            path = conn.execute("SELECT value FROM settings WHERE key='logo_path'").fetchone()
            if path and path[0] and os.path.exists(path[0]):
                return ft.Image(src=path[0], width=size, height=size, fit="contain")
    except: pass
    if is_login: return ft.Column([ft.Text("🔐", size=60), ft.Text("NEXUS POS", size=30, weight="bold", color="white")], horizontal_alignment="center")
    return ft.Row([ft.Text("🖥️", size=30), ft.Text("NEXUS", weight="bold", size=25, color="white")], alignment="center")

def main(page: ft.Page):
    # --- CONFIGURACIÓN INICIAL ---
    page.title = "NEXUS POS"
    page.theme_mode = ft.ThemeMode.DARK
    page.window_min_width = 1100
    page.window_min_height = 700
    page.bgcolor = "#16171b"
    page.padding = 0
    
    inicializar_db()
    current_user_id = None
    user_permissions = [] 

    # --- PANTALLA DE LOGIN ---
    def show_login():
        nonlocal user_permissions
        page.clean()
        page.overlay.clear() # Limpieza total al salir
        page.vertical_alignment = ft.MainAxisAlignment.CENTER
        page.horizontal_alignment = ft.CrossAxisAlignment.CENTER
        
        user_input = ft.TextField(label="Usuario", width=300, border_radius=10, filled=True, bgcolor="#262a33", text_align="center", autofocus=True)
        pass_input = ft.TextField(label="Contraseña", password=True, width=300, border_radius=10, filled=True, bgcolor="#262a33", text_align="center", on_submit=lambda e: validar_login(e))
        
        def validar_login(e):
            nonlocal current_user_id, user_permissions
            u_val, p_val = user_input.value.strip(), pass_input.value.strip()
            if not u_val or not p_val: return
            
            with sqlite3.connect(get_db_path()) as conn:
                res = conn.execute("SELECT id, permissions, role FROM users WHERE username = ? AND password = ?", (u_val, p_val)).fetchone()
                if res:
                    current_user_id, perms_str, rol = res
                    user_permissions = ['sales','inventory','history','returns','users','cash_cut','settings'] if rol == 'admin' else (perms_str.split(',') if perms_str else [])
                    verificar_estado_caja()
                else:
                    page.snack_bar = ft.SnackBar(ft.Text("❌ Datos incorrectos"), bgcolor="red"); page.snack_bar.open=True; page.update()

        page.add(ft.Container(padding=40, border_radius=20, bgcolor="#1f2128", content=ft.Column([get_logo_widget(150, True), user_input, pass_input, ft.ElevatedButton("INGRESAR", width=300, height=50, bgcolor="#03A9F4", color="white", on_click=validar_login)], horizontal_alignment="center", spacing=10)))

    # --- APERTURA DE CAJA ---
    def verificar_estado_caja():
        try:
            with sqlite3.connect(get_db_path()) as conn:
                res = conn.execute("SELECT movement_type FROM cash_register WHERE movement_type IN ('APERTURA', 'CIERRE') ORDER BY id DESC LIMIT 1").fetchone()
                if res and res[0] == 'APERTURA': show_dashboard()
                else: show_opening_cash()
        except: show_opening_cash()

    def show_opening_cash():
        page.clean()
        page.overlay.clear()
        page.vertical_alignment = "center"; page.horizontal_alignment = "center"
        monto = ft.TextField(label="Monto Inicial", width=300, keyboard_type="number", border_radius=10, filled=True, bgcolor="#262a33", value="0", text_align="center")
        def confirmar(e):
            with sqlite3.connect(get_db_path()) as conn:
                conn.execute("INSERT INTO cash_register (movement_type, amount, description, user_id) VALUES (?, ?, ?, ?)", ("APERTURA", float(monto.value), "Apertura", current_user_id))
            show_dashboard()
        page.add(ft.Container(padding=40, border_radius=20, bgcolor="#1f2128", content=ft.Column([ft.Text("💰 Apertura", size=25), monto, ft.ElevatedButton("ABRIR", width=300, bgcolor="green", color="white", on_click=confirmar)], horizontal_alignment="center")))

    # --- DASHBOARD ---
    def show_dashboard():
        page.clean()
        # No limpiamos el overlay aquí de golpe, lo manejamos en cargar_vista
        page.vertical_alignment = "start"; page.horizontal_alignment = "start"
        
        area_trabajo = ft.Container(expand=True, padding=10)

        def cargar_vista(vista_func):
            # 1. Limpiamos cualquier FilePicker o dialogo basura de la vista anterior
            page.overlay.clear()
            
            try:
                # 2. Lógica específica para pasar argumentos
                if vista_func == cash_cut_view: 
                    # El corte de caja necesita la función 'show_login' para poder cerrar sesión
                    new_view = vista_func(page, current_user_id, show_login)
                else: 
                    # Las demás vistas (incluida Clientes) solo necesitan page y user_id
                    new_view = vista_func(page, current_user_id)
            except Exception as e: 
                new_view = ft.Text(f"Error cargando módulo: {e}", color="red")
                traceback.print_exc()
            
            # 3. Actualización directa sin animaciones
            area_trabajo.content = new_view
            area_trabajo.update()

        def menu_item(emoji, txt, func, perm):
            if perm in user_permissions or perm == "sales":
                return ft.Container(content=ft.Row([ft.Text(emoji), ft.Text(txt)]), padding=15, ink=True, on_click=lambda _: cargar_vista(func))
            return ft.Container()

        sidebar = ft.Container(width=260, bgcolor="#1f2128", content=ft.Column([
            get_logo_widget(50), ft.Divider(),
            menu_item("🛒", "Ventas", sales_view, "sales"),
            menu_item("📦", "Inventario", inventory_view, "inventory"),
            menu_item("📇", "Alta Clientes", clients_view, "sales"),
            menu_item("📜", "Historial", sales_history_view, "history"),
            menu_item("👥", "Usuarios", users_view, "users"),
            menu_item("⚙️", "Configuración", settings_view, "settings"),
            ft.Container(expand=True),
            # Botón Corte de Caja
            menu_item("💵", "Corte de Caja", cash_cut_view, "cash_cut"),
            
            ft.ElevatedButton("SALIR", on_click=lambda _: show_login(), bgcolor="red", color="white")
        ], expand=True))

        page.add(ft.Row([sidebar, area_trabajo], expand=True))
        cargar_vista(sales_view)

    try:
        with sqlite3.connect(get_db_path()) as conn:
            if conn.execute("SELECT value FROM settings WHERE key='business_name'").fetchone(): show_login()
            else: page.add(initial_setup_view(page, on_finished=show_login))
    except: show_login()

if __name__ == "__main__":
    ft.app(target=main)
