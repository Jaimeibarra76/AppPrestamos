"""Utilidades de seguridad: sesión obligatoria y comprobación de propiedad de los datos."""
from functools import wraps

from flask import abort, flash, redirect, session, url_for
from firebase_admin import db


def login_required(view):
    """Redirige al login si no hay un asesor con sesión iniciada."""
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not session.get('user_id'):
            flash('Debes iniciar sesión para continuar', 'danger')
            return redirect(url_for('auth.login_view'))
        return view(*args, **kwargs)
    return wrapper


def asesor_actual():
    return session.get('user_id')


def clientes_del_asesor():
    """Devuelve {cliente_id: datos} solo con los clientes del asesor en sesión."""
    return db.reference('clientes').order_by_child('id_asesor').equal_to(asesor_actual()).get() or {}


def _leer(nodo, clave):
    """Lee nodo/clave; un ID vacío o con caracteres no válidos para Firebase da 404."""
    if not clave or not isinstance(clave, str):
        abort(404)
    try:
        return db.reference(f'{nodo}/{clave}').get()
    except ValueError:
        abort(404)


def cliente_del_asesor(cliente_id):
    """Devuelve los datos del cliente si pertenece al asesor; si no, responde 404."""
    cliente = _leer('clientes', cliente_id)
    if not cliente or cliente.get('id_asesor') != asesor_actual():
        abort(404)
    return cliente


def prestamo_del_asesor(prestamo_id):
    """Devuelve los datos del préstamo si su cliente pertenece al asesor; si no, 404."""
    prestamo = _leer('prestamos', prestamo_id)
    if not prestamo:
        abort(404)
    cliente_del_asesor(prestamo.get('cliente_id'))
    return prestamo


def movimiento_del_asesor(movimiento_id):
    """Devuelve los datos del movimiento si su préstamo pertenece al asesor; si no, 404."""
    movimiento = _leer('movimientos', movimiento_id)
    if not movimiento:
        abort(404)
    prestamo_del_asesor(movimiento.get('prestamo_id'))
    return movimiento
