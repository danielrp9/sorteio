from django.contrib import admin

from .models import Participante, Sorteio


@admin.register(Sorteio)
class SorteioAdmin(admin.ModelAdmin):
    list_display = ("nome", "teto_gastos", "uuid_admin", "criado_em")
    search_fields = ("nome", "uuid_admin")
    readonly_fields = ("uuid_admin", "criado_em", "atualizado_em")


@admin.register(Participante)
class ParticipanteAdmin(admin.ModelAdmin):
    list_display = ("nome", "sorteio", "visualizado", "visualizado_em")
    list_filter = ("visualizado", "sorteio")
    search_fields = ("nome", "uuid_participante")
    readonly_fields = ("uuid_participante", "criado_em", "visualizado_em")
    # Oculta o par sorteado no Django Admin para preservar o sigilo por padrão
    exclude = ("amigo_sorteado",)
