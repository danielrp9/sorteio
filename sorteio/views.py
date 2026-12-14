from django.contrib import messages
from django.db import transaction
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from .forms import AdicionarParticipanteForm, AdminLoginForm, CriarSorteioForm
from .models import Participante, Sorteio
from .services import (
    MINIMO_PARTICIPANTES,
    construir_link_revelacao,
    construir_link_whatsapp,
    normalizar_lista_participantes,
    realizar_sorteio_ciclo_unico,
)

SESSION_AUTH_KEY = "sorteios_autenticados"


def _esta_autenticado(request: HttpRequest, sorteio: Sorteio) -> bool:
    autorizados = request.session.get(SESSION_AUTH_KEY, [])
    return str(sorteio.uuid_admin) in autorizados


def _autenticar_sessao(request: HttpRequest, sorteio: Sorteio) -> None:
    autorizados = list(request.session.get(SESSION_AUTH_KEY, []))
    chave = str(sorteio.uuid_admin)
    if chave not in autorizados:
        autorizados.append(chave)
    request.session[SESSION_AUTH_KEY] = autorizados
    request.session.modified = True


def _desautenticar_sessao(request: HttpRequest, sorteio: Sorteio) -> None:
    autorizados = list(request.session.get(SESSION_AUTH_KEY, []))
    chave = str(sorteio.uuid_admin)
    if chave in autorizados:
        autorizados.remove(chave)
        request.session[SESSION_AUTH_KEY] = autorizados
        request.session.modified = True


def home(request: HttpRequest) -> HttpResponse:
    """Página inicial com criação do sorteio e lista dinâmica de participantes."""
    participantes_preenchidos = ["", "", ""]

    if request.method == "POST":
        form = CriarSorteioForm(request.POST)
        nomes_brutos = request.POST.getlist("participantes")
        nomes_validos, erros_participantes = normalizar_lista_participantes(nomes_brutos)

        # Preserva os nomes digitados (no mínimo 3 campos) em caso de erro de validação
        participantes_preenchidos = [
            " ".join(n.split()) for n in nomes_brutos if n.strip()
        ] or ["", "", ""]
        while len(participantes_preenchidos) < MINIMO_PARTICIPANTES:
            participantes_preenchidos.append("")

        if form.is_valid() and not erros_participantes:
            with transaction.atomic():
                sorteio = Sorteio(
                    nome=form.cleaned_data["nome"],
                    teto_gastos=form.cleaned_data["teto_gastos"],
                )
                sorteio.definir_senha(form.cleaned_data["senha"])
                sorteio.save()

                Participante.objects.bulk_create(
                    [Participante(sorteio=sorteio, nome=nome) for nome in nomes_validos]
                )
                realizar_sorteio_ciclo_unico(sorteio)

            _autenticar_sessao(request, sorteio)
            return redirect("sorteio:painel_organizador", uuid_admin=sorteio.uuid_admin)
    else:
        form = CriarSorteioForm()
        erros_participantes = []

    return render(
        request,
        "sorteio/home.html",
        {
            "form": form,
            "participantes_preenchidos": participantes_preenchidos,
            "erros_participantes": erros_participantes,
            "minimo_participantes": MINIMO_PARTICIPANTES,
        },
    )


def painel_organizador(request: HttpRequest, uuid_admin) -> HttpResponse:
    """
    Painel privado do organizador protegido por senha em sessão.
    Nunca expõe quem tirou quem (privacidade estrita).
    """
    sorteio = get_object_or_404(Sorteio, uuid_admin=uuid_admin)

    if not _esta_autenticado(request, sorteio):
        return _processar_login_painel(request, sorteio)

    participantes_qs = sorteio.participantes.only(
        "id", "uuid_participante", "nome", "visualizado", "criado_em"
    ).order_by("criado_em", "id")

    participantes_view = []
    total_visualizados = 0

    for participante in participantes_qs:
        if participante.visualizado:
            total_visualizados += 1
        link_revelacao = construir_link_revelacao(request, participante)
        participantes_view.append(
            {
                "uuid_participante": participante.uuid_participante,
                "nome": participante.nome,
                "visualizado": participante.visualizado,
                "link_revelacao": link_revelacao,
                "whatsapp_url": construir_link_whatsapp(
                    participante, sorteio, link_revelacao
                ),
            }
        )

    total_participantes = len(participantes_view)
    return render(
        request,
        "sorteio/painel.html",
        {
            "sorteio": sorteio,
            "participantes": participantes_view,
            "total_participantes": total_participantes,
            "total_visualizados": total_visualizados,
            "pode_remover": total_participantes > MINIMO_PARTICIPANTES,
            "minimo_participantes": MINIMO_PARTICIPANTES,
            "add_form": AdicionarParticipanteForm(sorteio=sorteio),
        },
    )


def _processar_login_painel(request: HttpRequest, sorteio: Sorteio) -> HttpResponse:
    if request.method == "POST":
        form = AdminLoginForm(request.POST)
        if form.is_valid():
            if sorteio.verificar_senha(form.cleaned_data["senha"]):
                _autenticar_sessao(request, sorteio)
                return redirect(
                    "sorteio:painel_organizador", uuid_admin=sorteio.uuid_admin
                )
            form.add_error("senha", "Senha incorreta. Tente novamente.")
    else:
        form = AdminLoginForm()

    return render(
        request,
        "sorteio/painel_login.html",
        {
            "sorteio": sorteio,
            "form": form,
        },
    )


@require_POST
def painel_logout(request: HttpRequest, uuid_admin) -> HttpResponse:
    """Encerra a sessão de administração do sorteio atual."""
    sorteio = get_object_or_404(Sorteio, uuid_admin=uuid_admin)
    _desautenticar_sessao(request, sorteio)
    return redirect("sorteio:painel_organizador", uuid_admin=sorteio.uuid_admin)


@require_POST
def refazer_sorteio(request: HttpRequest, uuid_admin) -> HttpResponse:
    """Refaz o sorteio em ciclo único e reinicia os status de visualização."""
    sorteio = get_object_or_404(Sorteio, uuid_admin=uuid_admin)
    if not _esta_autenticado(request, sorteio):
        return redirect("sorteio:painel_organizador", uuid_admin=sorteio.uuid_admin)

    try:
        realizar_sorteio_ciclo_unico(sorteio)
        messages.success(
            request,
            "Sorteio refeito com sucesso! Novos pares foram gerados e todos os status foram reiniciados.",
        )
    except ValueError as exc:
        messages.error(request, str(exc))

    return redirect("sorteio:painel_organizador", uuid_admin=sorteio.uuid_admin)


@require_POST
def adicionar_participante(request: HttpRequest, uuid_admin) -> HttpResponse:
    """Adiciona um novo participante e refaz o sorteio para manter o ciclo único."""
    sorteio = get_object_or_404(Sorteio, uuid_admin=uuid_admin)
    if not _esta_autenticado(request, sorteio):
        return redirect("sorteio:painel_organizador", uuid_admin=sorteio.uuid_admin)

    form = AdicionarParticipanteForm(request.POST, sorteio=sorteio)
    if not form.is_valid():
        erro = next(iter(form.errors.get("nome", ["Nome inválido."])))
        messages.error(request, erro)
        return redirect("sorteio:painel_organizador", uuid_admin=sorteio.uuid_admin)

    with transaction.atomic():
        novo = Participante.objects.create(
            sorteio=sorteio,
            nome=form.cleaned_data["nome"],
        )
        realizar_sorteio_ciclo_unico(sorteio)

    messages.success(
        request,
        f"{novo.nome} foi adicionado(a) e o sorteio foi refeito automaticamente.",
    )
    return redirect("sorteio:painel_organizador", uuid_admin=sorteio.uuid_admin)


@require_POST
def remover_participante(
    request: HttpRequest, uuid_admin, uuid_participante
) -> HttpResponse:
    """Remove um participante (respeitando o mínimo de 3) e refaz o sorteio."""
    sorteio = get_object_or_404(Sorteio, uuid_admin=uuid_admin)
    if not _esta_autenticado(request, sorteio):
        return redirect("sorteio:painel_organizador", uuid_admin=sorteio.uuid_admin)

    participante = get_object_or_404(
        Participante, sorteio=sorteio, uuid_participante=uuid_participante
    )

    if sorteio.participantes.count() <= MINIMO_PARTICIPANTES:
        messages.error(
            request,
            f"O sorteio precisa ter no mínimo {MINIMO_PARTICIPANTES} participantes.",
        )
        return redirect("sorteio:painel_organizador", uuid_admin=sorteio.uuid_admin)

    nome_removido = participante.nome
    with transaction.atomic():
        participante.delete()
        realizar_sorteio_ciclo_unico(sorteio)

    messages.success(
        request,
        f"{nome_removido} foi removido(a) e o sorteio foi refeito automaticamente.",
    )
    return redirect("sorteio:painel_organizador", uuid_admin=sorteio.uuid_admin)


@require_GET
def revelar_amigo(request: HttpRequest, uuid_participante) -> HttpResponse:
    """
    Tela individual do participante.
    O nome sorteado fica oculto inicialmente até o toque no card, evitando
    visualização acidental e impedindo que pré-visualizações de links marquem como visto.
    """
    participante = get_object_or_404(
        Participante.objects.select_related("sorteio"),
        uuid_participante=uuid_participante,
    )
    return render(
        request,
        "sorteio/revelar.html",
        {
            "participante": participante,
            "sorteio": participante.sorteio,
        },
    )


@require_POST
def confirmar_revelacao(request: HttpRequest, uuid_participante) -> JsonResponse:
    """
    Chamado ao tocar no card de revelação.
    Marca visualizado=True no banco e retorna o nome da pessoa sorteada.
    """
    participante = get_object_or_404(
        Participante.objects.select_related("sorteio", "amigo_sorteado"),
        uuid_participante=uuid_participante,
    )

    if participante.amigo_sorteado is None:
        return JsonResponse(
            {"erro": "Este sorteio ainda não possui um par atribuído."},
            status=409,
        )

    if not participante.visualizado:
        participante.visualizado = True
        participante.visualizado_em = timezone.now()
        participante.save(update_fields=["visualizado", "visualizado_em"])

    return JsonResponse(
        {
            "amigo_nome": participante.amigo_sorteado.nome,
            "visualizado": True,
        }
    )
