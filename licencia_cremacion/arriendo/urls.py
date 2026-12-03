from django.urls import path
from . import views

app_name = "arriendo"

urlpatterns = [
    path("tramite/", views.tramite, name="tramite"),
    path("tramite/<int:paso>/", views.tramite, name="tramite_paso"),
    path("solicitud-enviada/<uuid:uuid>/", views.confirmacion, name="confirmacion"),
    path("consulta/", views.consulta, name="consulta"),
    path("pago/<uuid:uuid>/", views.pago_simulado, name="pago_simulado"),
    path("certificado/<uuid:uuid>/", views.certificado_ciudadano, name="certificado_ciudadano"),
    path("funcionarios/", views.funcionario_dashboard, name="funcionario_dashboard"),
    path("funcionarios/solicitudes/<int:pk>/", views.funcionario_detalle, name="funcionario_detalle"),
    path("funcionarios/solicitudes/<int:pk>/soportes/<int:soporte_id>/", views.ver_soporte, name="ver_soporte"),
    path("funcionarios/solicitudes/<int:pk>/certificado/", views.certificado_funcionario, name="certificado_funcionario"),
]
