import secrets
from urllib.parse import quote

from django.db import transaction
from django.urls import reverse

from .models import Participante, Sorteio

MINIMO_PARTICIPANTES = 3


def realizar_sorteio_ciclo_unico(sorteio: Sorteio) -> list[Participante]:
    """
    Realiza o sorteio garantindo um ciclo único fechado (derangement hamiltoniano).

    Embaralha todos os participantes com aleatoriedade criptográfica e atribui:
    participantes[i] -> participantes[(i + 1) % N].
    Isso garante que ninguém tire a si mesmo e impede subgrupos isolados.
    Também reinicia o status de visualização de todos os participantes.
    """
    with transaction.atomic():
        participantes = list(
            sorteio.participantes.select_for_update().order_by("id")
        )
        total = len(participantes)
        if total < MINIMO_PARTICIPANTES:
            raise ValueError(
                f"São necessários pelo menos {MINIMO_PARTICIPANTES} participantes para sortear."
            )

        secrets.SystemRandom().shuffle(participantes)

        for indice, participante in enumerate(participantes):
            proximo = participantes[(indice + 1) % total]
            participante.amigo_sorteado = proximo
            participante.visualizado = False
            participante.visualizado_em = None

        Participante.objects.bulk_update(
            participantes,
            ["amigo_sorteado", "visualizado", "visualizado_em"],
        )

    return participantes


def normalizar_lista_participantes(nomes_brutos: list[str]) -> tuple[list[str], list[str]]:
    """
    Limpa nomes vazios e valida quantidade mínima e duplicidades (case-insensitive).
    Retorna (nomes_validos, erros).
    """
    nomes_limpos = [" ".join(nome.split()) for nome in nomes_brutos]
    nomes_nao_vazios = [nome for nome in nomes_limpos if nome]

    erros: list[str] = []
    vistos: set[str] = set()
    duplicados: list[str] = []

    for nome in nomes_nao_vazios:
        chave = nome.casefold()
        if chave in vistos and nome not in duplicados:
            duplicados.append(nome)
        vistos.add(chave)

    if duplicados:
        lista_dup = ", ".join(duplicados)
        erros.append(
            f"Há nomes repetidos ({lista_dup}). Adicione um sobrenome ou apelido para diferenciá-los."
        )

    if len(nomes_nao_vazios) < MINIMO_PARTICIPANTES:
        erros.append(
            f"Adicione pelo menos {MINIMO_PARTICIPANTES} participantes para realizar o sorteio."
        )

    for nome in nomes_nao_vazios:
        if len(nome) > 80:
            erros.append(f"O nome '{nome[:25]}...' excede o limite de 80 caracteres.")
            break

    return nomes_nao_vazios, erros


def construir_link_revelacao(request, participante: Participante) -> str:
    """Constrói a URL absoluta individual de revelação."""
    caminho = reverse(
        "sorteio:revelar_amigo",
        kwargs={"uuid_participante": participante.uuid_participante},
    )
    return request.build_absolute_uri(caminho)


def construir_link_whatsapp(
    participante: Participante,
    sorteio: Sorteio,
    link_revelacao: str,
) -> str:
    """Gera o link wa.me com mensagem pronta contendo nome do sorteio, teto e link."""
    mensagem = (
        f"Olá, {participante.nome}! Tudo bem?\n\n"
        f"Você foi convidado(a) para o Amigo Secreto \"{sorteio.nome}\".\n"
        f"Valor máximo do presente: {sorteio.teto_formatado}.\n\n"
        f"Toque no seu link secreto e individual para descobrir quem você tirou:\n"
        f"{link_revelacao}"
    )
    return f"https://wa.me/?text={quote(mensagem)}"
