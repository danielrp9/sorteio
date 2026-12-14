import uuid
from decimal import Decimal

from django.contrib.auth.hashers import check_password, make_password
from django.db import models


def formatar_moeda_brl(valor: Decimal) -> str:
    """Formata um valor Decimal no padrão monetário brasileiro (ex: R$ 120,00)."""
    quantizado = f"{valor:,.2f}"
    # Converte separadores US (1,234.56) para BR (1.234,56)
    br = quantizado.replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {br}"


class Sorteio(models.Model):
    """Representa um evento de Amigo Secreto criado por um organizador."""

    uuid_admin = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False,
        db_index=True,
    )
    nome = models.CharField("Nome do Sorteio", max_length=120)
    teto_gastos = models.DecimalField(
        "Valor Máximo do Presente (R$)",
        max_digits=10,
        decimal_places=2,
    )
    senha_hash = models.CharField("Hash da Senha", max_length=255)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-criado_em"]
        verbose_name = "Sorteio"
        verbose_name_plural = "Sorteios"

    def __str__(self) -> str:
        return f"{self.nome} ({self.teto_formatado})"

    def definir_senha(self, senha_pura: str) -> None:
        self.senha_hash = make_password(senha_pura)

    def verificar_senha(self, senha_pura: str) -> bool:
        if not senha_pura or not self.senha_hash:
            return False
        return check_password(senha_pura, self.senha_hash)

    @property
    def teto_formatado(self) -> str:
        return formatar_moeda_brl(self.teto_gastos)


class Participante(models.Model):
    """Representa cada participante e seu respectivo link secreto."""

    sorteio = models.ForeignKey(
        Sorteio,
        on_delete=models.CASCADE,
        related_name="participantes",
    )
    uuid_participante = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False,
        db_index=True,
    )
    nome = models.CharField("Nome", max_length=80)
    amigo_sorteado = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sorteado_por",
    )
    visualizado = models.BooleanField("Visualizado", default=False)
    visualizado_em = models.DateTimeField(null=True, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["criado_em", "id"]
        verbose_name = "Participante"
        verbose_name_plural = "Participantes"

    def __str__(self) -> str:
        return f"{self.nome} - {self.sorteio.nome}"
