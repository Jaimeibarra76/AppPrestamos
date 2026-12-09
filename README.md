# AppPrestamos

Aplicación web para administrar préstamos semanales: clientes, préstamos, pagos y multas. Cada **asesor** inicia sesión y solo ve y gestiona a sus propios clientes.

Hecha con **Flask** (Python), **Firebase Realtime Database** para los datos y **Firebase Authentication** para el inicio de sesión.

## Funciones

- **Clientes:** alta, edición y baja. Cada cliente recibe una calificación (Bueno / Regular / Malo) según sus multas.
- **Préstamos:** monto, pago por semana, plazo y fecha de inicio. La fecha de término se calcula sola.
- **Catálogo de semanas:** plazos disponibles (número de semanas) y la multa de cada plazo.
- **Pagos (movimientos):** registro semanal con o sin multa. Los pagos hechos en lunes no llevan multa. Al completar las semanas, el préstamo pasa a "Pagado".
- **Historial:** resumen de todos los préstamos del asesor, con el total prestado y lo que falta por cobrar.
- **Asesores:** un asesor con sesión puede registrar a otros asesores.

## Estructura

```
AppPrestamos/
├── app.py                  # Crea la app Flask (secret key, CSRF, cookies, blueprints)
├── wsgi.py                 # Punto de entrada para gunicorn
├── auth/
│   ├── login.py            # Login, registro, clientes e historial
│   ├── prestamos.py        # Préstamos, pagos y catálogo de semanas
│   └── seguridad.py        # login_required y comprobación de propiedad de datos
├── config/
│   └── firebase_config.py  # Conexión a Firebase y consultas de clientes
├── templates/              # Páginas HTML (Jinja2 + Bootstrap)
├── requirements.txt
├── Procfile / render.yaml  # Despliegue en Render
└── .env.example            # Plantilla de variables de entorno
```

## Datos en Firebase Realtime Database

| Nodo | Campos principales |
|---|---|
| `clientes` | `nombre`, `direccion`, `telefono`, `id_asesor` |
| `prestamos` | `cliente_id`, `semanas_id`, `monto`, `pagoxSemana`, `montoCMulta`, `estado`, `fecha_inicio`, `fecha_termino` |
| `movimientos` | `prestamo_id`, `monto`, `semana`, `fechaPago`, `BitMulta` |
| `catalogo_semanas` | `semanas`, `multa` |

`id_asesor` es el UID del usuario en Firebase Authentication.

## Requisitos

- Python 3.10 o superior.
- Un proyecto de Firebase con:
  - **Realtime Database** creada.
  - **Authentication** con el proveedor **Correo electrónico/contraseña** activado.

## Puesta en marcha local

1. **Clonar e instalar dependencias** (PowerShell):

   ```powershell
   git clone https://github.com/Jaimeibarra76/AppPrestamos.git
   cd AppPrestamos
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

2. **Descargar la clave de servicio:** Firebase → ⚙️ Configuración del proyecto → **Cuentas de servicio** → **Generar nueva clave privada**. Guarda el archivo en la carpeta del proyecto como `firebase_credentials.json`. Git lo ignora.

3. **Crear el archivo `.env`** a partir de la plantilla:

   ```powershell
   Copy-Item .env.example .env
   ```

   Rellena los valores:

   | Variable | Qué es |
   |---|---|
   | `FIREBASE_CREDENTIALS_FILE` | Ruta al JSON del paso 2 (por defecto `firebase_credentials.json`). |
   | `FIREBASE_API_KEY` | "Clave de API web": Configuración del proyecto → **General**. Empieza por `AIza`. |
   | `SECRET_KEY` | Texto largo y aleatorio para firmar las sesiones. |

   Para generar una `SECRET_KEY`:

   ```powershell
   python -c "import secrets; print(secrets.token_hex(32))"
   ```

4. **Arrancar la app:**

   ```powershell
   python app.py
   ```

   Abre http://127.0.0.1:5000 e inicia sesión con un asesor que exista en Firebase Authentication.

## Despliegue en Render

`render.yaml` ya define el servicio (`gunicorn wsgi:app`). En el panel de Render configura estas variables:

| Variable | Valor |
|---|---|
| `FIREBASE_CONFIG` | El **contenido completo** del JSON de la clave de servicio, no la ruta. |
| `FIREBASE_API_KEY` | La clave de API web. |
| `SECRET_KEY` | Render la genera sola (`generateValue: true`). |

En Render las cookies de sesión solo viajan por HTTPS.

## Seguridad

- **Nunca subas claves al repositorio.** `.gitignore` excluye `.env`, `firebase_credentials.json` y los JSON con `adminsdk` o `credentials` en el nombre. Antes de cada commit, revisa `git status`.
- Si una clave se publica por error, revócala en Google Cloud Console → IAM → Cuentas de servicio → Claves, y genera otra.
- El login verifica la contraseña con Firebase Authentication.
- Todas las rutas exigen sesión. Cada asesor solo puede leer o modificar sus propios clientes, préstamos y pagos.
- Todos los formularios tienen protección CSRF, y los borrados se hacen por POST con confirmación.

## Problemas frecuentes

| Síntoma | Causa probable |
|---|---|
| `Configura FIREBASE_CONFIG o FIREBASE_CREDENTIALS_FILE` al arrancar | Falta el `.env` o la ruta al JSON es incorrecta. |
| "No se pudo iniciar sesión en este momento" | `FIREBASE_API_KEY` vacía o sin conexión a internet. |
| "Correo o contraseña incorrectos" con datos correctos | La contraseña no es la registrada en Firebase. Restablécela en Authentication → Usuarios. El motivo exacto aparece en el registro del servidor (`Login rechazado por Firebase: ...`). |
| Se cierra la sesión al reiniciar | No hay `SECRET_KEY` en el entorno; la app usa una clave temporal. |
