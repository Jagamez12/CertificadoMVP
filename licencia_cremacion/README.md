# MVP · Certificado de licencia de cremación de restos

Aplicación full-stack desarrollada con **Django 5.2**, SQLite y ReportLab. Incluye el recorrido ciudadano, la gestión por funcionarios y la expedición del certificado en PDF.

## Funcionalidades

### Ciudadano

- Formulario en 7 pasos con barra lateral de progreso y guardado progresivo del borrador.
- Información del trámite: gratuito y con duración estimada de 5 minutos.
- Datos del solicitante y selección de correo o WhatsApp como método de validación.
- Verificación con el código estático de demostración `112233`.
- Datos del fallecido y carga de soportes PDF de hasta 10 MB.
- Soportes dinámicos:
  - Documento `RN`: certificado de recién nacido vivo.
  - Muerte no natural: certificado de conocimiento de Fiscalía.
- Resumen, autorización de tratamiento de datos y declaración de veracidad.
- Radicado único y consulta del estado mediante radicado + documento.
- Descarga del certificado cuando haya sido expedido.

### Funcionarios

- Acceso restringido a usuarios con permiso de personal (`is_staff`).
- Bandeja con indicadores, búsqueda, filtros y paginación.
- Detalle del expediente y apertura protegida de soportes PDF.
- Verificación individual de documentos y observaciones.
- Estados: radicada, en revisión, observada y certificado expedido.
- Bloqueo de la expedición hasta verificar todos los soportes obligatorios.
- Expedición de certificado PDF con número único, funcionario, fecha y trazabilidad.

## Ejecutar localmente

Requiere Python 3.12 o compatible.

```bash
python -m venv .venv
source .venv/bin/activate       # En Windows: .venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo
python manage.py runserver 0.0.0.0:3000
```

Abrir `http://localhost:3000`.

### Credenciales de demostración

- Usuario: `funcionario`
- Contraseña: `ClaveDemo2026!`

El comando `seed_demo` es idempotente y crea cuatro expedientes de ejemplo en distintos estados.

## Ejecutar con Docker

```bash
docker build -t licencia-cremacion .
docker run --rm -p 3000:3000 -v cremacion_data:/data licencia-cremacion
```

El contenedor ejecuta migraciones, crea los datos demo si no existen y sirve la aplicación con Gunicorn en el puerto `3000`. La base SQLite y los archivos se almacenan en `/data`.

## Pruebas

```bash
python manage.py test
```

Las pruebas cubren el flujo ciudadano completo, código inválido, requisitos condicionales, control de acceso, reglas de expedición, descarga del PDF y consulta ciudadana.

## Estructura principal

- `config/`: configuración, URLs y WSGI.
- `tramites/models.py`: solicitudes, soportes y eventos de revisión.
- `tramites/forms.py`: formularios y validaciones.
- `tramites/views.py`: flujo ciudadano y panel institucional.
- `tramites/certificados.py`: generación del certificado PDF.
- `templates/`: vistas ciudadanas e institucionales.
- `static/`: estilos, JavaScript, icono y fuentes locales.
- `tramites/management/commands/seed_demo.py`: datos de demostración.

## Alcance y consideraciones del MVP

- El código `112233` es estático; no hay integración real con correo ni WhatsApp.
- Se usa SQLite y almacenamiento local de archivos. Para producción se recomienda PostgreSQL y almacenamiento de objetos con cifrado, copias de seguridad y políticas de retención.
- Las observaciones quedan visibles en la consulta, pero no se incluye un flujo de corrección del expediente ya radicado.
- Antes de producción: configurar `SECRET_KEY`, `DEBUG=0`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, HTTPS, cuentas institucionales reales y lineamientos de seguridad/privacidad de la entidad.
- La interfaz utiliza Public Sans bajo SIL Open Font License; la licencia está en `static/fonts/OFL.txt`.
