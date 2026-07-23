from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import APIException, PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import Emprestimo, Livro
from .mqtt_service import ErroPublicacaoMQTT, publicar_evento
from .serializers import EmprestimoSerializer, LivroSerializer


class ServicoMQTTIndisponivel(APIException):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_detail = "O serviço de eventos MQTT está indisponível."
    default_code = "mqtt_indisponivel"


class LivroViewSet(viewsets.ModelViewSet):
    queryset = Livro.objects.all()
    serializer_class = LivroSerializer
    permission_classes = [IsAuthenticated]


class EmprestimoViewSet(viewsets.ModelViewSet):
    serializer_class = EmprestimoSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        queryset = Emprestimo.objects.select_related(
            "usuario",
            "livro",
        )

        if self.request.user.is_staff:
            return queryset

        return queryset.filter(usuario=self.request.user)

    def perform_create(self, serializer):
        emprestimo = serializer.save(
            usuario=self.request.user,
            status=Emprestimo.Status.PENDENTE,
        )

        try:
            publicar_evento(
                topico="biblioteca/emprestimos/solicitados",
                dados={
                    "emprestimo_id": emprestimo.id,
                    "usuario_id": emprestimo.usuario_id,
                    "usuario": emprestimo.usuario.username,
                    "livro_id": emprestimo.livro_id,
                    "livro": emprestimo.livro.titulo,
                    "status": emprestimo.status,
                },
            )

        except ErroPublicacaoMQTT as erro:
            emprestimo.delete()
            raise ServicoMQTTIndisponivel() from erro

    @action(
        detail=True,
        methods=["post"],
        url_path="devolver",
    )
    def devolver(self, request, pk=None):
        emprestimo = self.get_object()

        if (
            not request.user.is_staff
            and emprestimo.usuario_id != request.user.id
        ):
            raise PermissionDenied(
                "Você não pode devolver o empréstimo de outro usuário."
            )

        if emprestimo.status != Emprestimo.Status.ATIVO:
            return Response(
                {
                    "detail": (
                        "Somente empréstimos ativos podem ser devolvidos."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            evento = publicar_evento(
                topico="biblioteca/emprestimos/devolucoes/solicitadas",
                dados={
                    "emprestimo_id": emprestimo.id,
                    "usuario_id": emprestimo.usuario_id,
                    "livro_id": emprestimo.livro_id,
                    "status_atual": emprestimo.status,
                },
            )

        except ErroPublicacaoMQTT as erro:
            raise ServicoMQTTIndisponivel() from erro

        return Response(
            {
                "mensagem": "Solicitação de devolução enviada.",
                "emprestimo_id": emprestimo.id,
                "evento_id": evento["evento_id"],
            },
            status=status.HTTP_202_ACCEPTED,
        )