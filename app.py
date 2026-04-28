from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
import bcrypt

app = Flask(__name__)
app.config['SECRET_KEY'] = 'tu_clave_secreta_aqui_cambiala'

# =========================
# 📚 BASE DE DATOS 1: USUARIOS (SQLite)
# =========================
app.config['SQLALCHEMY_BINDS'] = {
    'usuarios': 'sqlite:///usuarios.db',
    'inventario': 'sqlite:///inventario.db'  # Base de datos separada para productos
}
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Inicializar SQLAlchemy
db = SQLAlchemy(app)

# =========================
# 🧱 MODELO USUARIO (Base: usuarios)
# =========================
from flask_login import UserMixin  # Asegúrate de importar esto al inicio

class Usuario(UserMixin, db.Model):  # ← Agrega UserMixin aquí
    __bind_key__ = 'usuarios'
    __tablename__ = 'usuarios'
    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100), nullable=False)
    usuario = db.Column(db.String(80), unique=True, nullable=False)
    celular = db.Column(db.String(15), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(128), nullable=False)
    es_admin = db.Column(db.Boolean, default=False)

    def get_id(self):
        return str(self.id)

# =========================
# 🧱 MODELO PRODUCTO (Base: inventario)
# =========================
class Producto(db.Model):
    __bind_key__ = 'inventario'  # Usar base de datos 'inventario'
    __tablename__ = 'productos'
    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100), nullable=False)
    stock = db.Column(db.Integer, nullable=False, default=0)
    precio = db.Column(db.Float, nullable=False)
    descripcion = db.Column(db.String(200), nullable=True)  # Campo opcional
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())

# Configurar Flask-Login
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'
login_manager.login_message = 'Por favor inicia sesión para acceder a esta página'

@login_manager.user_loader
def load_user(user_id):
    return Usuario.query.get(int(user_id))

# Funciones de seguridad
def hash_password(password):
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode('utf-8'), salt).decode('utf-8')

def verify_password(password, password_hash):
    return bcrypt.checkpw(password.encode('utf-8'), password_hash.encode('utf-8'))

# =========================
# 🗄️ CREAR TABLAS EN AMBAS BASES DE DATOS
# =========================
with app.app_context():
    # Crear tablas en la base de datos 'usuarios'
    db.create_all(bind_key='usuarios')
    
    # Crear tablas en la base de datos 'inventario'
    db.create_all(bind_key='inventario')
    
    # Crear usuario admin si no existe (solo en BD de usuarios)
    admin = Usuario.query.filter_by(usuario='admin').first()
    if not admin:
        admin_password = hash_password('admin123')
        admin = Usuario(
            nombre='Administrador',
            usuario='admin',
            celular='0000000000',
            email='admin@ejemplo.com',
            password_hash=admin_password,
            es_admin=True
        )
        db.session.add(admin)
        db.session.commit()
        print("✅ Usuario admin creado: usuario='admin', contraseña='admin123'")
    
    print("✅ Bases de datos inicializadas:")
    print("   - usuarios.db (tabla: usuarios)")
    print("   - inventario.db (tabla: productos)")

# =========================
# 📦 API: PRODUCTOS (Base de datos inventario)
# =========================

# Obtener todos los productos
@app.route('/api/productos', methods=['GET'])
def obtener_productos():
    productos = Producto.query.all()
    return jsonify([{
        'id': p.id,
        'nombre': p.nombre,
        'stock': p.stock,
        'precio': p.precio,
        'descripcion': p.descripcion
    } for p in productos])

# Crear nuevo producto
@app.route('/api/productos', methods=['POST'])
def crear_producto():
    data = request.get_json()
    
    # Validaciones
    if not data or 'nombre' not in data or 'precio' not in data:
        return jsonify({"error": "Faltan datos requeridos (nombre, precio)"}), 400
    
    nombre_producto = data['nombre'].strip()
    stock_nuevo = int(data.get('stock', 0))
    precio_nuevo = float(data['precio'])
    
    # Buscar si el producto ya existe (por nombre, ignorando mayúsculas/minúsculas)
    producto_existente = Producto.query.filter(
        Producto.nombre.ilike(nombre_producto)  # Búsqueda case-insensitive
    ).first()
    
    if producto_existente:
        # Si existe, SUMAR el stock al existente
        producto_existente.stock += stock_nuevo
        
        # Opcional: Actualizar el precio si es diferente (puedes comentar esta línea si no quieres)
        if producto_existente.precio != precio_nuevo:
            producto_existente.precio = precio_nuevo
        
        db.session.commit()
        
        return jsonify({
            "ok": True, 
            "mensaje": f"Producto actualizado. Se sumaron {stock_nuevo} unidades. Stock total: {producto_existente.stock}",
            "id": producto_existente.id,
            "actualizado": True
        }), 200
    else:
        # Si no existe, crear nuevo producto
        nuevo_producto = Producto(
            nombre=nombre_producto,
            stock=stock_nuevo,
            precio=precio_nuevo,
            descripcion=data.get('descripcion', '')
        )
        
        db.session.add(nuevo_producto)
        db.session.commit()
        
        return jsonify({
            "ok": True, 
            "mensaje": "Producto creado exitosamente",
            "id": nuevo_producto.id,
            "actualizado": False
        }), 201

# Obtener un producto específico
@app.route('/api/productos/<int:id>', methods=['GET'])
def obtener_producto(id):
    producto = Producto.query.get(id)
    if not producto:
        return jsonify({"error": "Producto no encontrado"}), 404
    
    return jsonify({
        'id': producto.id,
        'nombre': producto.nombre,
        'stock': producto.stock,
        'precio': producto.precio,
        'descripcion': producto.descripcion
    })

# Actualizar producto
@app.route('/api/productos/<int:id>', methods=['PUT'])
def actualizar_producto(id):
    producto = Producto.query.get(id)
    if not producto:
        return jsonify({"error": "Producto no encontrado"}), 404
    
    data = request.get_json()
    
    if 'nombre' in data:
        producto.nombre = data['nombre']
    if 'stock' in data:
        producto.stock = int(data['stock'])
    if 'precio' in data:
        producto.precio = float(data['precio'])
    if 'descripcion' in data:
        producto.descripcion = data['descripcion']
    
    db.session.commit()
    return jsonify({"ok": True, "mensaje": "Producto actualizado"})

# Eliminar producto
@app.route('/api/productos/<int:id>', methods=['DELETE'])
def eliminar_producto(id):
    producto = Producto.query.get(id)
    if not producto:
        return jsonify({"error": "Producto no encontrado"}), 404
    
    db.session.delete(producto)
    db.session.commit()
    return jsonify({"ok": True, "mensaje": "Producto eliminado"})

# =========================
# 👤 API: USUARIOS (Base de datos usuarios)
# =========================

# Ruta principal
@app.route('/')
def index():
    return redirect(url_for('login'))

# Registro de usuarios
@app.route('/registro', methods=['GET', 'POST'])
def registro():
    if request.method == 'POST':
        nombre = request.form.get('nombre')
        usuario = request.form.get('usuario')
        celular = request.form.get('celular')
        email = request.form.get('email')
        password = request.form.get('password')
        
        usuario_existente = Usuario.query.filter_by(usuario=usuario).first()
        email_existente = Usuario.query.filter_by(email=email).first()
        
        if usuario_existente:
            flash('El nombre de usuario ya está en uso', 'error')
            return redirect(url_for('registro'))
        
        if email_existente:
            flash('El correo electrónico ya está registrado', 'error')
            return redirect(url_for('registro'))
        
        password_hash = hash_password(password)
        
        nuevo_usuario = Usuario(
            nombre=nombre,
            usuario=usuario,
            celular=celular,
            email=email,
            password_hash=password_hash,
            es_admin=False
        )
        
        db.session.add(nuevo_usuario)
        db.session.commit()
        
        flash('Registro exitoso. Por favor inicia sesión', 'success')
        return redirect(url_for('login'))
    
    return render_template('registro.html')

# Login
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        usuario = request.form.get('usuario')
        password = request.form.get('password')
        
        user = Usuario.query.filter_by(usuario=usuario).first()
        
        if user and verify_password(password, user.password_hash):
            login_user(user)
            flash(f'Bienvenido {user.nombre}!', 'success')
            
            if user.es_admin:
                return redirect(url_for('dashboard'))
            else:
                return redirect(url_for('perfil'))
        else:
            flash('Usuario o contraseña incorrectos', 'error')
    
    return render_template('login.html')

# Perfil de usuario
@app.route('/perfil')
@login_required
def perfil():
    return render_template('perfil.html', usuario=current_user)

# Dashboard (muestra usuarios y productos de ambas BD)
@app.route('/dashboard')
@login_required
def dashboard():
    if not current_user.es_admin:
        flash('Acceso denegado. Se requieren permisos de administrador', 'error')
        return redirect(url_for('perfil'))
    
    usuarios = Usuario.query.all()  # De BD usuarios
    productos = Producto.query.all()  # De BD inventario
    return render_template('dashboard.html', usuarios=usuarios, productos=productos)

# API para crear usuario (desde dashboard)
@app.route('/api/usuarios', methods=['POST'])
@login_required
def crear_usuario_api():
    if not current_user.es_admin:
        return jsonify({'error': 'Acceso denegado'}), 403
    
    data = request.json
    
    required_fields = ['nombre', 'usuario', 'celular', 'email', 'password']
    for field in required_fields:
        if field not in data:
            return jsonify({'error': f'Campo {field} requerido'}), 400
    
    if Usuario.query.filter_by(usuario=data['usuario']).first():
        return jsonify({'error': 'Usuario ya existe'}), 400
    
    if Usuario.query.filter_by(email=data['email']).first():
        return jsonify({'error': 'Email ya existe'}), 400
    
    password_hash = hash_password(data['password'])
    
    nuevo_usuario = Usuario(
        nombre=data['nombre'],
        usuario=data['usuario'],
        celular=data['celular'],
        email=data['email'],
        password_hash=password_hash,
        es_admin=data.get('es_admin', False)
    )
    
    db.session.add(nuevo_usuario)
    db.session.commit()
    
    return jsonify({
        'mensaje': 'Usuario creado exitosamente',
        'usuario': {
            'id': nuevo_usuario.id,
            'nombre': nuevo_usuario.nombre,
            'usuario': nuevo_usuario.usuario,
            'email': nuevo_usuario.email
        }
    }), 201

# Actualizar usuario
@app.route('/api/usuarios/<int:usuario_id>', methods=['PUT'])
@login_required
def actualizar_usuario_api(usuario_id):
    if not current_user.es_admin:
        return jsonify({'error': 'Acceso denegado'}), 403
    
    usuario = Usuario.query.get_or_404(usuario_id)
    data = request.json
    
    if 'nombre' in data:
        usuario.nombre = data['nombre']
    if 'usuario' in data:
        if Usuario.query.filter_by(usuario=data['usuario']).first() and usuario.usuario != data['usuario']:
            return jsonify({'error': 'Nombre de usuario ya existe'}), 400
        usuario.usuario = data['usuario']
    if 'celular' in data:
        usuario.celular = data['celular']
    if 'email' in data:
        if Usuario.query.filter_by(email=data['email']).first() and usuario.email != data['email']:
            return jsonify({'error': 'Email ya existe'}), 400
        usuario.email = data['email']
    if 'password' in data and data['password']:
        usuario.password_hash = hash_password(data['password'])
    if 'es_admin' in data:
        admin_count = Usuario.query.filter_by(es_admin=True).count()
        if not data['es_admin'] and admin_count == 1 and usuario.es_admin:
            return jsonify({'error': 'No puedes quitar permisos de admin al único administrador'}), 400
        usuario.es_admin = data['es_admin']
    
    db.session.commit()
    
    return jsonify({
        'mensaje': 'Usuario actualizado exitosamente',
        'usuario': {
            'id': usuario.id,
            'nombre': usuario.nombre,
            'usuario': usuario.usuario,
            'email': usuario.email,
            'es_admin': usuario.es_admin
        }
    })

# Eliminar usuario
@app.route('/api/usuarios/<int:usuario_id>', methods=['DELETE'])
@login_required
def eliminar_usuario_api(usuario_id):
    if not current_user.es_admin:
        return jsonify({'error': 'Acceso denegado'}), 403
    
    usuario = Usuario.query.get_or_404(usuario_id)
    
    if usuario.id == current_user.id:
        return jsonify({'error': 'No puedes eliminar tu propio usuario'}), 400
    
    if usuario.es_admin:
        admin_count = Usuario.query.filter_by(es_admin=True).count()
        if admin_count == 1:
            return jsonify({'error': 'No puedes eliminar al único administrador'}), 400
    
    db.session.delete(usuario)
    db.session.commit()
    
    return jsonify({'mensaje': 'Usuario eliminado exitosamente'})

# Logout
@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Sesión cerrada exitosamente', 'success')
    return redirect(url_for('login'))

if __name__ == '__main__':
    app.run(debug=True)