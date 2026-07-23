from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models


class Livro(models.Model):
    titulo = models.CharField(max_length=200)
    autor = models.CharField(max_length=150)
    isbn = models.CharField(max_length=20, unique=True)
    quantidade_total = models.PositiveIntegerField(
        default=1,
        validators=[MinValueValidator(1)],
    )
    quantidade_disponivel = models.PositiveIntegerField(default=1)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["titulo"]
        verbose_name = "Livro"
        verbose_name_plural = "Livros"

    def __str__(self):
        return f"{self.titulo} — {self.autor}"


class Emprestimo(models.Model):
    class Status(models.TextChoices):
        PENDENTE = "pendente", "Pendente"
        ATIVO = "ativo", "Ativo"
        DEVOLVIDO = "devolvido", "Devolvido"
        RECUSADO = "recusado", "Recusado"

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="emprestimos",
    )
    livro = models.ForeignKey(
        Livro,
        on_delete=models.PROTECT,
        related_name="emprestimos",
    )
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.PENDENTE,
    )
    solicitado_em = models.DateTimeField(auto_now_add=True)
    emprestado_em = models.DateTimeField(null=True, blank=True)
    devolvido_em = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-solicitado_em"]
        verbose_name = "Empréstimo"
        verbose_name_plural = "Empréstimos"

    def __str__(self):
        return f"{self.usuario.username} — {self.livro.titulo} — {self.status}"