from django.urls import path

from . import views

app_name = "sorteio"

urlpatterns = [
    path("", views.home, name="home"),
    path(
        "painel/<uuid:uuid_admin>/",
        views.painel_organizador,
        name="painel_organizador",
    ),
    path(
        "painel/<uuid:uuid_admin>/sair/",
        views.painel_logout,
        name="painel_logout",
    ),
    path(
        "painel/<uuid:uuid_admin>/refazer/",
        views.refazer_sorteio,
        name="refazer_sorteio",
    ),
    path(
        "painel/<uuid:uuid_admin>/participantes/adicionar/",
        views.adicionar_participante,
        name="adicionar_participante",
    ),
    path(
        "painel/<uuid:uuid_admin>/participantes/<uuid:uuid_participante>/remover/",
        views.remover_participante,
        name="remover_participante",
    ),
    path(
        "revelar/<uuid:uuid_participante>/",
        views.revelar_amigo,
        name="revelar_amigo",
    ),
    path(
        "revelar/<uuid:uuid_participante>/confirmar/",
        views.confirmar_revelacao,
        name="confirmar_revelacao",
    ),
]
