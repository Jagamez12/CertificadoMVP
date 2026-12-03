from django.contrib.auth import views as auth_views
from django.urls import path
from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("tramite/", views.tramite, name="tramite"),
    path("tramite/<int:paso>/", views.tramite, name="tramite_paso"),
    path("solicitud-enviada/<uuid:uuid>/", views.confirmacion, name="confirmacion"),
    path("consulta/", views.consulta, name="consulta"),
    path("consulta/certificado/", views.certificado_ciudadano, name="certificado_ciudadano"),
    path("consulta/certificado/<str:codigo>/", views.certificado_ciudadano, name="certificado_ciudadano_tipo"),
    path("funcionarios/ingreso/", auth_views.LoginView.as_view(template_name="registration/login.html", redirect_authenticated_user=True), name="funcionario_login"),
    path("funcionarios/salir/", auth_views.LogoutView.as_view(), name="funcionario_logout"),
    path("funcionarios/", views.funcionario_dashboard, name="funcionario_dashboard"),
    path("funcionarios/solicitudes/<int:pk>/", views.funcionario_detalle, name="funcionario_detalle"),
    path("funcionarios/solicitudes/<int:pk>/soportes/<int:soporte_id>/", views.ver_soporte, name="ver_soporte"),
    path("funcionarios/solicitudes/<int:pk>/certificado/", views.certificado_funcionario, name="certificado_funcionario"),
    path("funcionarios/solicitudes/<int:pk>/certificado/<str:codigo>/", views.certificado_funcionario, name="certificado_funcionario_tipo"),
]
