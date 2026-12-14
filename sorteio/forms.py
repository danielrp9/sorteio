from decimal import Decimal, InvalidOperation

from django import forms

from .models import Participante, Sorteio


def parse_valor_monetario_brl(valor_bruto: str) -> Decimal:
    """Interpreta strings monetárias nos formatos BR (100,00 / 1.200,50) ou US (100.00)."""
    texto = (valor_bruto or "").strip().replace("R$", "").replace(" ", "")
    if not texto:
        raise forms.ValidationError("Informe o valor máximo do presente.")

    if "," in texto and "." in texto:
        # Assume formato 1.200,50 quando a vírgula vem depois do ponto
        if texto.rfind(",") > texto.rfind("."):
            texto = texto.replace(".", "").replace(",", ".")
        else:
            texto = texto.replace(",", "")
    elif "," in texto:
        texto = texto.replace(",", ".")

    try:
        valor = Decimal(texto).quantize(Decimal("0.01"))
    except InvalidOperation as exc:
        raise forms.ValidationError(
            "Digite um valor numérico válido (ex: 50,00 ou 100)."
        ) from exc

    if valor <= Decimal("0.00"):
        raise forms.ValidationError("O valor máximo deve ser maior que zero.")

    if valor > Decimal("9999999.99"):
        raise forms.ValidationError("O valor informado é muito alto.")

    return valor


class CriarSorteioForm(forms.Form):
    """Formulário principal da Home para criação de um novo sorteio."""

    nome = forms.CharField(
        label="Nome do Sorteio",
        max_length=120,
        error_messages={
            "required": "Dê um nome para o seu amigo secreto.",
            "max_length": "O nome pode ter no máximo 120 caracteres.",
        },
    )
    teto_gastos = forms.CharField(
        label="Valor Máximo / Teto de Gastos (R$)",
        max_length=20,
        error_messages={"required": "Informe o valor máximo do presente."},
    )
    senha = forms.CharField(
        label="Senha de Administração",
        min_length=4,
        max_length=64,
        widget=forms.PasswordInput,
        error_messages={
            "required": "Defina uma senha para acessar o painel depois.",
            "min_length": "A senha deve ter pelo menos 4 caracteres.",
        },
    )

    def clean_nome(self) -> str:
        nome = " ".join(self.cleaned_data["nome"].split())
        if not nome:
            raise forms.ValidationError("Dê um nome para o seu amigo secreto.")
        return nome

    def clean_teto_gastos(self) -> Decimal:
        return parse_valor_monetario_brl(self.cleaned_data["teto_gastos"])


class AdminLoginForm(forms.Form):
    """Formulário de autenticação por senha no Painel do Organizador."""

    senha = forms.CharField(
        label="Senha de Administração",
        widget=forms.PasswordInput,
        error_messages={"required": "Digite a senha de administração."},
    )


class AdicionarParticipanteForm(forms.Form):
    """Formulário para adicionar um novo participante no painel."""

    nome = forms.CharField(
        label="Nome do participante",
        max_length=80,
        error_messages={
            "required": "Digite o nome do participante.",
            "max_length": "O nome pode ter no máximo 80 caracteres.",
        },
    )

    def __init__(self, *args, sorteio: Sorteio | None = None, **kwargs):
        super().__init__(*args, **kwargs)
        self.sorteio = sorteio

    def clean_nome(self) -> str:
        nome = " ".join(self.cleaned_data["nome"].split())
        if not nome:
            raise forms.ValidationError("Digite um nome válido.")

        if self.sorteio is not None:
            existentes = Participante.objects.filter(sorteio=self.sorteio).values_list(
                "nome", flat=True
            )
            if any(existente.casefold() == nome.casefold() for existente in existentes):
                raise forms.ValidationError(
                    f"Já existe um participante chamado '{nome}'. Use um sobrenome ou apelido."
                )

        return nome
