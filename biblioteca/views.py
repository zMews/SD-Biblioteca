from django.db import transaction
from rest_framework import status, viewsets
from rest_framework.exceptions import APIException
from rest_framework.permissions import IsAuthenticated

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

    @transaction.atomic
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
            raise ServicoMQTTIndisponivel() from erro