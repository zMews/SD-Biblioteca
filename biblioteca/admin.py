from django.contrib import admin

from .models import Emprestimo, Livro


@admin.register(Livro)
class LivroAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "titulo",
        "autor",
        "isbn",
        "quantidade_total",
        "quantidade_disponivel",
    )
    search_fields = (
        "titulo",
        "autor",
        "isbn",
    )
    list_filter = (
        "criado_em",
    )


@admin.register(Emprestimo)
class EmprestimoAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "usuario",
        "livro",
        "status",
        "solicitado_em",
        "emprestado_em",
        "devolvido_em",
    )
    search_fields = (
        "usuario__username",
        "livro__titulo",
    )
    list_filter = (
        "status",
        "solicitado_em",
    )
    autocomplete_fields = (
        "usuario",
        "livro",
    )