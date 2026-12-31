from django.contrib.auth import views as auth_views
from django.urls import path
from . import views

app_name = "solemnidad"

urlpatterns = [
    path("tramite/", views.tramite, name="tramite"),
    path("tramite/<int:paso>/", views.tramite, name="tramite_paso"),
    path("solicitud-enviada/<uuid:uuid>/", views.confirmacion, name="confirmacion"),
    path("consulta/", views.consulta, name="consulta"),
    path("firmar/<uuid:uuid>/", views.firmar_acta, name="firmar_acta"),
    path("acta/<uuid:uuid>/", views.descargar_acta_ciudadano, name="descargar_acta_ciudadano"),
    # Panel Funcionario Alcaldía
    path("funcionarios/", views.funcionario_dashboard, name="funcionario_dashboard"),
    path("funcionarios/solicitudes/<int:pk>/", views.funcionario_detalle, name="funcionario_detalle"),
    path("funcionarios/solicitudes/<int:pk>/soportes/<int:soporte_id>/", views.ver_soporte, name="ver_soporte"),
    # Panel Funeraria
    path(
        "funeraria/ingreso/",
        auth_views.LoginView.as_view(template_name="solemnidad/funeraria_login.html", redirect_authenticated_user=True),
        name="funeraria_login",
    ),
    path("funeraria/", views.funeraria_dashboard, name="funeraria_dashboard"),
    path("funeraria/solicitudes/<int:pk>/", views.funeraria_detalle, name="funeraria_detalle"),
    path("funeraria/solicitudes/<int:pk>/soportes/<int:soporte_id>/", views.ver_soporte_funeraria, name="ver_soporte_funeraria"),
    path("funeraria/solicitudes/<int:pk>/acta/", views.descargar_acta_funeraria, name="descargar_acta_funeraria"),
    path("funeraria/solicitudes/<int:pk>/evidencia/", views.ver_evidencia_funeraria, name="ver_evidencia_funeraria"),
]
