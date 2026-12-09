import logging
import os
import secrets

from flask import Flask
from flask_wtf.csrf import CSRFProtect

from auth.login import auth_bp
from auth.prestamos import prestamos_bp

csrf = CSRFProtect()


def create_app():
    app = Flask(__name__)

    secret_key = os.environ.get('SECRET_KEY')
    if not secret_key:
        # Sin SECRET_KEY la app sigue funcionando, pero las sesiones se pierden
        # en cada reinicio. Configúrala en el entorno (Render la genera sola).
        logging.warning('SECRET_KEY no está configurada; se usa una clave temporal aleatoria.')
        secret_key = secrets.token_hex(32)
    app.secret_key = secret_key

    # Cookies de sesión más seguras
    app.config.update(
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE='Lax',
        # Solo por HTTPS en Render (que define RENDER); en local se usa http.
        SESSION_COOKIE_SECURE=bool(os.environ.get('RENDER')),
    )

    # Protección CSRF para todos los formularios POST
    csrf.init_app(app)

    # Registra las rutas
    app.register_blueprint(auth_bp)
    app.register_blueprint(prestamos_bp)

    return app


if __name__ == '__main__':
    app = create_app()
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)))
