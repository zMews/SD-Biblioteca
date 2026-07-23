import json
import logging
import os
from datetime import datetime, timezone
from threading import Event
from uuid import uuid4

import paho.mqtt.client as mqtt


MQTT_HOST = os.getenv("MQTT_HOST", "localhost")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
MQTT_TIMEOUT = int(os.getenv("MQTT_TIMEOUT", "5"))

logger = logging.getLogger("biblioteca.mqtt")


class ErroPublicacaoMQTT(Exception):
    """Erro ocorrido durante a publicação de um evento MQTT."""


def publicar_evento(topico: str, dados: dict) -> dict:
    if not topico or not isinstance(topico, str):
        raise ValueError("O tópico MQTT deve ser informado.")

    if not isinstance(dados, dict):
        raise ValueError("Os dados do evento devem ser um dicionário.")

    evento = {
        "evento_id": str(uuid4()),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "dados": dados,
    }

    mensagem = json.dumps(
        evento,
        ensure_ascii=False,
        default=str,
    )

    conexao_finalizada = Event()
    erro_conexao = {}
    loop_iniciado = False

    def ao_conectar(
        client,
        userdata,
        connect_flags,
        reason_code,
        properties,
    ):
        if reason_code == 0:
            logger.info(
                "Conectado ao broker MQTT em %s:%s",
                MQTT_HOST,
                MQTT_PORT,
            )
        else:
            erro_conexao["motivo"] = str(reason_code)

        conexao_finalizada.set()

    cliente = mqtt.Client(
        callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
        client_id=f"middleware-biblioteca-{uuid4()}",
    )

    cliente.on_connect = ao_conectar

    try:
        cliente.connect(
            host=MQTT_HOST,
            port=MQTT_PORT,
            keepalive=60,
        )

        cliente.loop_start()
        loop_iniciado = True

        if not conexao_finalizada.wait(timeout=MQTT_TIMEOUT):
            raise ErroPublicacaoMQTT(
                "Timeout ao conectar ao broker MQTT."
            )

        if erro_conexao:
            raise ErroPublicacaoMQTT(
                f"Falha na conexão MQTT: {erro_conexao['motivo']}"
            )

        resultado = cliente.publish(
            topic=topico,
            payload=mensagem,
            qos=1,
        )

        if resultado.rc != mqtt.MQTT_ERR_SUCCESS:
            raise ErroPublicacaoMQTT(
                f"Falha ao publicar o evento. Código: {resultado.rc}"
            )

        resultado.wait_for_publish(timeout=MQTT_TIMEOUT)

        if not resultado.is_published():
            raise ErroPublicacaoMQTT(
                "Timeout durante a publicação do evento MQTT."
            )

        logger.info(
            "Evento publicado | tópico=%s | evento_id=%s",
            topico,
            evento["evento_id"],
        )

        return evento

    except ErroPublicacaoMQTT:
        logger.exception(
            "Erro ao publicar evento no tópico %s.",
            topico,
        )
        raise

    except Exception as erro:
        logger.exception(
            "Erro inesperado ao publicar evento no tópico %s.",
            topico,
        )

        raise ErroPublicacaoMQTT(
            "Não foi possível publicar o evento MQTT."
        ) from erro

    finally:
        if loop_iniciado:
            cliente.loop_stop()

        try:
            cliente.disconnect()
        except Exception:
            logger.debug(
                "Não foi necessário desconectar o cliente MQTT.",
                exc_info=True,
            )