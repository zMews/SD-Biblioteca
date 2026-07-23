from rest_framework import serializers

from .models import Emprestimo, Livro


class LivroSerializer(serializers.ModelSerializer):
    class Meta:
        model = Livro
        fields = [
            "id",
            "titulo",
            "autor",
            "isbn",
            "quantidade_total",
            "quantidade_disponivel",
            "criado_em",
            "atualizado_em",
        ]
        read_only_fields = [
            "id",
            "criado_em",
            "atualizado_em",
        ]

    def validate(self, dados):
        quantidade_total = dados.get(
            "quantidade_total",
            getattr(self.instance, "quantidade_total", 1),
        )

        quantidade_disponivel = dados.get(
            "quantidade_disponivel",
            getattr(self.instance, "quantidade_disponivel", 1),
        )

        if quantidade_disponivel > quantidade_total:
            raise serializers.ValidationError(
                {
                    "quantidade_disponivel": (
                        "A quantidade disponível não pode ser maior "
                        "que a quantidade total."
                    )
                }
            )

        return dados


class EmprestimoSerializer(serializers.ModelSerializer):
    usuario = serializers.StringRelatedField(read_only=True)
    livro_titulo = serializers.CharField(
        source="livro.titulo",
        read_only=True,
    )

    class Meta:
        model = Emprestimo
        fields = [
            "id",
            "usuario",
            "livro",
            "livro_titulo",
            "status",
            "solicitado_em",
            "emprestado_em",
            "devolvido_em",
        ]
        read_only_fields = [
            "id",
            "usuario",
            "status",
            "solicitado_em",
            "emprestado_em",
            "devolvido_em",
        ]