from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from .models import Emprestimo, Livro


Usuario = get_user_model()


class BibliotecaAPITests(APITestCase):
    def setUp(self):
        self.usuario = Usuario.objects.create_user(
            username="usuario_teste",
            password="senha_teste_123",
        )

        refresh = RefreshToken.for_user(self.usuario)
        access_token = str(refresh.access_token)

        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {access_token}"
        )

        self.livro = Livro.objects.create(
            titulo="Dom Casmurro",
            autor="Machado de Assis",
            isbn="9788535910663",
            quantidade_total=2,
            quantidade_disponivel=2,
        )

    def test_listar_livros_autenticado(self):
        resposta = self.client.get(
            reverse("livro-list")
        )

        self.assertEqual(
            resposta.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            len(resposta.data),
            1,
        )

        self.assertEqual(
            resposta.data[0]["titulo"],
            "Dom Casmurro",
        )

    def test_bloquear_acesso_sem_jwt(self):
        self.client.credentials()

        resposta = self.client.get(
            reverse("livro-list")
        )

        self.assertEqual(
            resposta.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_cadastrar_livro(self):
        dados = {
            "titulo": "O Cortiço",
            "autor": "Aluísio Azevedo",
            "isbn": "9788508155589",
            "quantidade_total": 3,
            "quantidade_disponivel": 3,
        }

        resposta = self.client.post(
            reverse("livro-list"),
            data=dados,
            format="json",
        )

        self.assertEqual(
            resposta.status_code,
            status.HTTP_201_CREATED,
        )

        self.assertTrue(
            Livro.objects.filter(
                isbn="9788508155589"
            ).exists()
        )

    def test_impedir_quantidade_disponivel_maior_que_total(self):
        dados = {
            "titulo": "Livro inválido",
            "autor": "Autor",
            "isbn": "123456789",
            "quantidade_total": 1,
            "quantidade_disponivel": 2,
        }

        resposta = self.client.post(
            reverse("livro-list"),
            data=dados,
            format="json",
        )

        self.assertEqual(
            resposta.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    @patch("biblioteca.views.publicar_evento")
    def test_solicitar_emprestimo_publica_evento_mqtt(
        self,
        publicar_evento_mock,
    ):
        publicar_evento_mock.return_value = {
            "evento_id": "evento-teste",
            "timestamp": "2026-07-23T18:00:00+00:00",
            "dados": {},
        }

        resposta = self.client.post(
            reverse("emprestimo-list"),
            data={
                "livro": self.livro.id,
            },
            format="json",
        )

        self.assertEqual(
            resposta.status_code,
            status.HTTP_201_CREATED,
        )

        emprestimo = Emprestimo.objects.get(
            id=resposta.data["id"]
        )

        self.assertEqual(
            emprestimo.usuario,
            self.usuario,
        )

        self.assertEqual(
            emprestimo.status,
            Emprestimo.Status.PENDENTE,
        )

        publicar_evento_mock.assert_called_once()

        argumentos = publicar_evento_mock.call_args.kwargs

        self.assertEqual(
            argumentos["topico"],
            "biblioteca/emprestimos/solicitados",
        )

        self.assertEqual(
            argumentos["dados"]["emprestimo_id"],
            emprestimo.id,
        )

    def test_usuario_so_visualiza_proprios_emprestimos(self):
        outro_usuario = Usuario.objects.create_user(
            username="outro_usuario",
            password="outra_senha_123",
        )

        Emprestimo.objects.create(
            usuario=self.usuario,
            livro=self.livro,
            status=Emprestimo.Status.PENDENTE,
        )

        Emprestimo.objects.create(
            usuario=outro_usuario,
            livro=self.livro,
            status=Emprestimo.Status.PENDENTE,
        )

        resposta = self.client.get(
            reverse("emprestimo-list")
        )

        self.assertEqual(
            resposta.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            len(resposta.data),
            1,
        )

        self.assertEqual(
            resposta.data[0]["usuario"],
            self.usuario.username,
        )   