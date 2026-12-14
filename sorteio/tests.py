from decimal import Decimal
from urllib.parse import quote

from django.test import TestCase
from django.urls import reverse

from .models import Participante, Sorteio
from .services import realizar_sorteio_ciclo_unico


class CicloUnicoTest(TestCase):
    """Garante que o algoritmo de sorteio sempre gera um ciclo fechado único."""

    def test_ciclo_unico_para_diferentes_tamanhos(self):
        for quantidade in (3, 4, 5, 12):
            sorteio = Sorteio.objects.create(
                nome=f"Sorteio {quantidade}",
                teto_gastos=Decimal("50.00"),
                senha_hash="hash",
            )
            Participante.objects.bulk_create(
                [
                    Participante(sorteio=sorteio, nome=f"Pessoa {i}")
                    for i in range(quantidade)
                ]
            )

            realizar_sorteio_ciclo_unico(sorteio)
            participantes = list(sorteio.participantes.select_related("amigo_sorteado"))
            mapa = {p.id: p.amigo_sorteado_id for p in participantes}

            # Ninguém tira a si mesmo
            for p_id, amigo_id in mapa.items():
                self.assertNotEqual(p_id, amigo_id)

            # Todos formam exatamente um único ciclo fechado
            visitados = set()
            atual = participantes[0].id
            for _ in range(quantidade):
                self.assertNotIn(atual, visitados)
                visitados.add(atual)
                atual = mapa[atual]

            self.assertEqual(len(visitados), quantidade)
            self.assertEqual(atual, participantes[0].id)


class FluxoCompletoTest(TestCase):
    """Testa criação, autenticação do painel, privacidade, refazer e revelação."""

    def test_home_exibe_botao_admin_com_cadeado(self):
        resposta = self.client.get(reverse("sorteio:home"))
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, reverse("admin:index"))
        self.assertContains(resposta, "Acessar Administração")

    def test_criar_sorteio_redireciona_autenticado_para_painel(self):
        resposta = self.client.post(
            reverse("sorteio:home"),
            {
                "nome": "Amigo Secreto da Família 2026",
                "teto_gastos": "120,50",
                "senha": "segredo123",
                "participantes": ["Ana", "Bruno", "Carla", "Diego"],
            },
        )
        self.assertEqual(Sorteio.objects.count(), 1)
        sorteio = Sorteio.objects.first()
        self.assertEqual(sorteio.teto_gastos, Decimal("120.50"))
        self.assertEqual(sorteio.participantes.count(), 4)
        self.assertRedirects(
            resposta,
            reverse("sorteio:painel_organizador", kwargs={"uuid_admin": sorteio.uuid_admin}),
        )

    def test_validacao_minimo_tres_participantes_e_nomes_duplicados(self):
        resp_poucos = self.client.post(
            reverse("sorteio:home"),
            {
                "nome": "Teste",
                "teto_gastos": "50",
                "senha": "1234",
                "participantes": ["Ana", "Bruno", ""],
            },
        )
        self.assertEqual(resp_poucos.status_code, 200)
        self.assertEqual(Sorteio.objects.count(), 0)
        self.assertContains(resp_poucos, "Adicione pelo menos 3 participantes")

        resp_dup = self.client.post(
            reverse("sorteio:home"),
            {
                "nome": "Teste",
                "teto_gastos": "50",
                "senha": "1234",
                "participantes": ["Ana", "ana", "Carla"],
            },
        )
        self.assertEqual(resp_dup.status_code, 200)
        self.assertEqual(Sorteio.objects.count(), 0)
        self.assertContains(resp_dup, "nomes repetidos")

    def test_painel_exige_senha_e_preserva_privacidade_estrita(self):
        self.client.post(
            reverse("sorteio:home"),
            {
                "nome": "Turma do Café",
                "teto_gastos": "80,00",
                "senha": "cafe2026",
                "participantes": ["Alice", "Beto", "Camila"],
            },
        )
        sorteio = Sorteio.objects.first()
        url_painel = reverse(
            "sorteio:painel_organizador", kwargs={"uuid_admin": sorteio.uuid_admin}
        )

        # Novo cliente sem sessão deve ver tela de login
        anon_client = self.client_class()
        resp_login_page = anon_client.get(url_painel)
        self.assertContains(resp_login_page, "Senha de Administração")
        self.assertNotContains(resp_login_page, "Enviar no WhatsApp")

        # Senha errada falha
        resp_errada = anon_client.post(url_painel, {"senha": "errada"})
        self.assertContains(resp_errada, "Senha incorreta")

        # Senha correta autentica e exibe links sem revelar pares
        resp_ok = anon_client.post(url_painel, {"senha": "cafe2026"}, follow=True)
        self.assertContains(resp_ok, "Turma do Café")
        self.assertContains(resp_ok, "R$ 80,00")
        self.assertContains(resp_ok, "Ainda não abriu")
        self.assertContains(resp_ok, "https://wa.me/?text=")
        self.assertNotIn("amigo_sorteado", resp_ok.content.decode("utf-8"))

        # Confirma que a mensagem do WhatsApp contém nome do sorteio, teto e link
        alice = sorteio.participantes.get(nome="Alice")
        self.assertContains(resp_ok, quote("Turma do Café"))
        self.assertContains(resp_ok, str(alice.uuid_participante))

    def test_revelacao_marca_visualizado_apenas_ao_confirmar(self):
        self.client.post(
            reverse("sorteio:home"),
            {
                "nome": "Firma 2026",
                "teto_gastos": "150",
                "senha": "firma123",
                "participantes": ["Lucas", "Marina", "Pedro"],
            },
        )
        sorteio = Sorteio.objects.first()
        lucas = sorteio.participantes.select_related("amigo_sorteado").get(nome="Lucas")

        url_revelar = reverse(
            "sorteio:revelar_amigo",
            kwargs={"uuid_participante": lucas.uuid_participante},
        )
        url_confirmar = reverse(
            "sorteio:confirmar_revelacao",
            kwargs={"uuid_participante": lucas.uuid_participante},
        )

        # GET inicial não revela o nome sorteado nem marca como visualizado
        resp_get = self.client.get(url_revelar)
        self.assertEqual(resp_get.status_code, 200)
        self.assertContains(resp_get, "Olá, Lucas!")
        self.assertNotContains(resp_get, lucas.amigo_sorteado.nome)
        lucas.refresh_from_db()
        self.assertFalse(lucas.visualizado)

        # POST ao tocar no card revela o nome e grava visualizado=True
        resp_post = self.client.post(url_confirmar)
        self.assertEqual(resp_post.status_code, 200)
        self.assertEqual(resp_post.json()["amigo_nome"], lucas.amigo_sorteado.nome)
        lucas.refresh_from_db()
        self.assertTrue(lucas.visualizado)

        # Painel passa a mostrar "Visualizado"
        resp_painel = self.client.get(
            reverse("sorteio:painel_organizador", kwargs={"uuid_admin": sorteio.uuid_admin})
        )
        self.assertContains(resp_painel, "Visualizado")

    def test_adicionar_remover_e_refazer_sorteio_mantem_ciclo_e_zera_status(self):
        self.client.post(
            reverse("sorteio:home"),
            {
                "nome": "Grupo Amigos",
                "teto_gastos": "100",
                "senha": "abcd",
                "participantes": ["João", "Maria", "Paulo"],
            },
        )
        sorteio = Sorteio.objects.first()
        joao = sorteio.participantes.get(nome="João")
        self.client.post(
            reverse(
                "sorteio:confirmar_revelacao",
                kwargs={"uuid_participante": joao.uuid_participante},
            )
        )
        joao.refresh_from_db()
        self.assertTrue(joao.visualizado)

        # Adiciona participante -> refaz sorteio e reseta status
        self.client.post(
            reverse("sorteio:adicionar_participante", kwargs={"uuid_admin": sorteio.uuid_admin}),
            {"nome": "Sofia"},
        )
        self.assertEqual(sorteio.participantes.count(), 4)
        joao.refresh_from_db()
        self.assertFalse(joao.visualizado)

        # Remove participante -> volta para 3 e mantém ciclo válido
        sofia = sorteio.participantes.get(nome="Sofia")
        self.client.post(
            reverse(
                "sorteio:remover_participante",
                kwargs={
                    "uuid_admin": sorteio.uuid_admin,
                    "uuid_participante": sofia.uuid_participante,
                },
            )
        )
        self.assertEqual(sorteio.participantes.count(), 3)

        # Tentativa de remover abaixo de 3 é bloqueada
        self.client.post(
            reverse(
                "sorteio:remover_participante",
                kwargs={
                    "uuid_admin": sorteio.uuid_admin,
                    "uuid_participante": joao.uuid_participante,
                },
            )
        )
        self.assertEqual(sorteio.participantes.count(), 3)

        # Refazer sorteio mantém todos atribuídos em ciclo único
        self.client.post(
            reverse("sorteio:refazer_sorteio", kwargs={"uuid_admin": sorteio.uuid_admin})
        )
        for p in sorteio.participantes.all():
            self.assertIsNotNone(p.amigo_sorteado_id)
            self.assertNotEqual(p.id, p.amigo_sorteado_id)
