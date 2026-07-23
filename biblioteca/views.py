from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from .models import Emprestimo, Livro
from .serializers import EmprestimoSerializer, LivroSerializer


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
        serializer.save(usuario=self.request.user)