import logging
import os

import requests
from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from firebase_admin import auth
from config.firebase_config import obtener_clientes, agregar_cliente, db
from auth.seguridad import login_required, cliente_del_asesor

logger = logging.getLogger(__name__)

# Endpoint de Firebase Authentication que comprueba email + contraseña.
# Necesita la "Clave de API web" del proyecto (Configuración del proyecto → General).
FIREBASE_SIGNIN_URL = 'https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword'

# Crea un blueprint para el módulo de autenticación
auth_bp = Blueprint('auth', __name__)


def verificar_credenciales(email, password):
    """Devuelve el UID si el email y la contraseña son correctos; si no, None."""
    api_key = os.environ.get('FIREBASE_API_KEY')
    if not api_key:
        raise RuntimeError('La variable de entorno FIREBASE_API_KEY no está configurada.')
    resp = requests.post(
        FIREBASE_SIGNIN_URL,
        params={'key': api_key},
        json={'email': email, 'password': password, 'returnSecureToken': True},
        timeout=10,
    )
    if resp.status_code != 200:
        # Solo en el registro del servidor; al usuario se le muestra un mensaje genérico.
        try:
            motivo = resp.json().get('error', {}).get('message')
        except ValueError:
            motivo = resp.text[:200]
        logger.warning('Login rechazado por Firebase: %s', motivo)
        return None
    return resp.json().get('localId')


@auth_bp.route('/')
def index():
    return redirect(url_for('auth.home'))


@auth_bp.route('/login', methods=['GET', 'POST'])
def login_view():
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        try:
            uid = verificar_credenciales(email, password)
        except Exception:
            logger.exception('Fallo al contactar con Firebase Auth')
            flash('No se pudo iniciar sesión en este momento. Inténtalo más tarde.', 'danger')
            return render_template('login.html')

        if not uid:
            flash('Correo o contraseña incorrectos', 'danger')
            return render_template('login.html')

        session.clear()  # Evita reutilizar una sesión anterior
        session['user_id'] = uid
        flash('Inicio de sesión exitoso', 'success')
        return redirect(url_for('auth.home'))
    return render_template('login.html')

@auth_bp.route('/register', methods=['GET', 'POST'])
@login_required
def register():
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        try:
            # Crea un nuevo usuario con el email y la contraseña
            auth.create_user(email=email, password=password)
            flash('Asesor registrado correctamente.', 'success')
            return redirect(url_for('auth.home'))
        except auth.EmailAlreadyExistsError:
            flash('Ya existe un usuario con ese correo.', 'danger')
        except ValueError:
            flash('Correo o contraseña no válidos (mínimo 6 caracteres).', 'danger')
        except Exception:
            logger.exception('Error al registrar usuario')
            flash('No se pudo completar el registro.', 'danger')
    return render_template('register.html')


@auth_bp.route('/home')
@login_required
def home():
    clientes = obtener_clientes(session['user_id'])  # Obtiene la lista de clientes del asesor
    return render_template('home.html', clientes=clientes)

@auth_bp.route('/add_cliente', methods=['GET', 'POST'])
@login_required
def add_cliente():
    if request.method == 'POST':
        nombre = request.form['nombre']
        direccion = request.form['direccion']
        telefono = request.form['telefono']
        id_asesor = session.get('user_id')  # Obtiene el ID del asesor desde la sesión

        if id_asesor:  # Verifica que haya un asesor en la sesión
            agregar_cliente(nombre, direccion, telefono, id_asesor)  # Llama a la función para agregar el cliente
            flash('Cliente agregado exitosamente', 'success')
            return redirect(url_for('auth.home'))  # Redirige a la página de inicio
        else:
            flash('Error: Debes iniciar sesión como asesor', 'danger')

    return render_template('add_cliente.html')  # Carga el formulario para agregar cliente

@auth_bp.route('/edit_cliente/<cliente_id>', methods=['GET', 'POST'])
@login_required
def edit_cliente(cliente_id):
    cliente_data = cliente_del_asesor(cliente_id)  # 404 si no es de este asesor
    ref = db.reference('clientes/' + cliente_id)

    if request.method == 'POST':
        # Obtener datos del formulario
        nombre = request.form['nombre']
        direccion = request.form['direccion']
        telefono = request.form['telefono']

        # Actualiza los datos del cliente en Firebase
        ref.update({
            'nombre': nombre,
            'direccion': direccion,
            'telefono': telefono,
        })

        flash('Cliente actualizado exitosamente', 'success')
        return redirect(url_for('auth.home'))  # Redirige a la página de inicio

    return render_template('edit_cliente.html', cliente=cliente_data)  # Muestra el formulario con datos del cliente

@auth_bp.route('/logout')
def logout():
    session.pop('user', None)
    session.clear()  # Elimina el usuario de la sesión
    flash('Has cerrado sesión exitosamente', 'success')
    return redirect(url_for('auth.login_view'))  # Redirige a la página de inicio de sesión


@auth_bp.route('/eliminar_cliente/<cliente_id>', methods=['POST'])
@login_required
def eliminar_cliente(cliente_id):
    cliente_del_asesor(cliente_id)  # 404 si no es de este asesor
    try:
        db.reference(f'clientes/{cliente_id}').delete()
        flash('Cliente eliminado exitosamente', 'success')
    except Exception:
        logger.exception('Error al eliminar cliente %s', cliente_id)
        flash('No se pudo eliminar el cliente.', 'danger')

    return redirect(url_for('auth.home'))




@auth_bp.route('/historial_cliente')
@login_required
def historial_cliente():
    id_asesor = session.get('user_id')
    prestamos_ref = db.reference('prestamos').order_by_child('cliente_id').get() or {}
    clientes_ref = db.reference('clientes').order_by_child('id_asesor').equal_to(id_asesor).get()
    movimientos_ref = db.reference('movimientos').order_by_child('prestamo_id').get() or {}
    catalogo_semanas_ref = db.reference('catalogo_semanas').get() or {}
    prestamos = []
    total = []
    sumaGeneralC = 0
    sumaGeneralI = 0
    numero =0
    if clientes_ref:
        for cliente_id, cliente_data in clientes_ref.items():
            cliente_nombre = cliente_data.get('nombre')

            # Filtramos los préstamos de este cliente directamente
            cliente_prestamos = [prestamo for prestamo in prestamos_ref.values() if prestamo.get('cliente_id') == cliente_id]

            for prestamo_data in cliente_prestamos:
                totalPagado = 0
                # Filtrar los movimientos relevantes para este préstamo
                cliente_movimientos = [movimiento for movimiento in movimientos_ref.values() if movimiento.get('prestamo_id') == prestamo_data.get('id')]

                for movimiento_data in cliente_movimientos:
                    totalPagado += float(movimiento_data.get('monto', 0))

                semanas_id = prestamo_data.get('semanas_id', 0)
                catalogo_semanas = catalogo_semanas_ref.get(semanas_id) if semanas_id else None
                multa_semanas = float(catalogo_semanas['multa'] if catalogo_semanas else 0)
                semanas = catalogo_semanas.get('semanas', 0) if catalogo_semanas else 0

                totalPrestamo = float(prestamo_data.get('monto'))
                totalPagar = semanas * float(prestamo_data.get('pagoxSemana')) - totalPagado

                # Acumular los valores generales
                sumaGeneralC += totalPrestamo
                sumaGeneralI += totalPagar
                numero += 1

                # Agregar los datos del préstamo a la lista
                prestamos.append({
                    'id': prestamo_data.get('id'),
                    'cliente': cliente_nombre,
                    'totalPrestamo': totalPrestamo,
                    'totalPagar': totalPagar,
                    'semanas': semanas,
                    'numero': numero
                })

    # Agregar la fila total
        total.append({
            'Id':0,
            'cliente':'Total',
            'totalPrestamo':sumaGeneralC,
            'totalPagar':sumaGeneralI,
            'semanas': 0,
        })



    clientes = obtener_clientes(id_asesor)  # Obtiene la lista de clientes
    return render_template('historial_cliente.html', clientes=clientes, prestamos = prestamos, totales = total)
