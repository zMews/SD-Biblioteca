import logging
import time
from datetime import datetime, timezone
from uuid import uuid4

from django.http import JsonResponse


logger = logging.getLogger("biblioteca.middleware")


class RegistroRequisicoesMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        inicio = time.monotonic()
        requisicao_id = str(uuid4())
        timestamp = datetime.now(timezone.utc).isoformat()

        request.requisicao_id = requisicao_id

        try:
            response = self.get_response(request)

        except Exception:
            duracao_ms = round(
                (time.monotonic() - inicio) * 1000,
                2,
            )

            logger.exception(
                "Erro não tratado | id=%s | método=%s | rota=%s "
                "| timestamp=%s | duração_ms=%s",
                requisicao_id,
                request.method,
                request.path,
                timestamp,
                duracao_ms,
            )

            return JsonResponse(
                {
                    "detail": "Erro interno do servidor.",
                    "requisicao_id": requisicao_id,
                    "timestamp": timestamp,
                },
                status=500,
            )

        duracao_ms = round(
            (time.monotonic() - inicio) * 1000,
            2,
        )

        response["X-Request-ID"] = requisicao_id
        response["X-Response-Timestamp"] = datetime.now(
            timezone.utc
        ).isoformat()

        logger.info(
            "Requisição processada | id=%s | método=%s | rota=%s "
            "| status=%s | timestamp=%s | duração_ms=%s",
            requisicao_id,
            request.method,
            request.path,
            response.status_code,
            timestamp,
            duracao_ms,
        )

        return response