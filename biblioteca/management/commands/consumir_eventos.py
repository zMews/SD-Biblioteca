import json
import logging
import os
from uuid import uuid4

import paho.mqtt.client as mqtt
from django.core.management.base import BaseCommand
from django.db import close_old_connections, transaction
from django.utils import timezone

from biblioteca.models import Emprestimo, Livro


MQTT_HOST = os.getenv("MQTT_HOST", "localhost")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))

TOPICO_EMPRESTIMOS = "biblioteca/emprestimos/solicitados"
TOPICO_DEVOLUCOES = "biblioteca/emprestimos/devolucoes/solicitadas"
TOPICO_RESULTADOS = "biblioteca/emprestimos/resultados"

logger = logging.getLogger("biblioteca.consumidor")


class Command(BaseCommand):
    help = "Consome e processa eventos de empréstimos e devoluções via MQTT."

    def handle(self, *args, **options):
        cliente = mqtt.Client(
            callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
            client_id="servidor-biblioteca",
        )

        cliente.on_connect = self.ao_conectar
        cliente.on_disconnect = self.ao_desconectar
        cliente.on_message = self.ao_receber_mensagem

        self.stdout.write(
            self.style.WARNING(
                f"Conectando ao Mosquitto em {MQTT_HOST}:{MQTT_PORT}..."
            )
        )

        try:
            cliente.connect(
                host=MQTT_HOST,
                port=MQTT_PORT,
                keepalive=60,
            )

            cliente.loop_forever()

        except KeyboardInterrupt:
            self.stdout.write(
                self.style.WARNING("Consumidor MQTT encerrado.")
            )
            cliente.disconnect()

        except Exception:
            logger.exception("Erro ao executar o consumidor MQTT.")
            raise

    def ao_conectar(
        self,
        cliente,
        dados_usuario,
        flags,
        reason_code,
        properties,
    ):
        if reason_code != 0:
            logger.error(
                "Falha ao conectar ao MQTT. Código: %s",
                reason_code,
            )
            return

        cliente.subscribe(
            [
                (TOPICO_EMPRESTIMOS, 1),
                (TOPICO_DEVOLUCOES, 1),
            ]
        )

        self.stdout.write(
            self.style.SUCCESS(
                "Consumidor conectado aos tópicos de empréstimos e devoluções."
            )
        )

    def ao_desconectar(
        self,
        cliente,
        dados_usuario,
        flags_desconexao,
        reason_code,
        properties,
    ):
        logger.warning(
            "Consumidor desconectado do MQTT. Código: %s",
            reason_code,
        )

    def ao_receber_mensagem(
        self,
        cliente,
        dados_usuario,
        mensagem,
    ):
        close_old_connections()

        try:
            conteudo = mensagem.payload.decode("utf-8")
            evento = json.loads(conteudo)

            dados = evento.get("dados")

            if not isinstance(dados, dict):
                raise ValueError(
                    "O evento não possui um campo 'dados' válido."
                )

            emprestimo_id = dados.get("emprestimo_id")

            if not emprestimo_id:
                raise ValueError(
                    "O evento não possui o campo 'emprestimo_id'."
                )

            if mensagem.topic == TOPICO_EMPRESTIMOS:
                tipo_evento = "emprestimo"
                resultado = self.processar_emprestimo(emprestimo_id)

            elif mensagem.topic == TOPICO_DEVOLUCOES:
                tipo_evento = "devolucao"
                resultado = self.processar_devolucao(emprestimo_id)

            else:
                raise ValueError(
                    f"Tópico MQTT não reconhecido: {mensagem.topic}"
                )

            resposta = {
                "evento_id": str(uuid4()),
                "evento_origem_id": evento.get("evento_id"),
                "tipo": tipo_evento,
                "timestamp": timezone.now().isoformat(),
                "dados": resultado,
            }

            publicacao = cliente.publish(
                topic=TOPICO_RESULTADOS,
                payload=json.dumps(
                    resposta,
                    ensure_ascii=False,
                    default=str,
                ),
                qos=1,
            )

            if publicacao.rc != mqtt.MQTT_ERR_SUCCESS:
                logger.error(
                    "Falha ao publicar resultado. Código: %s",
                    publicacao.rc,
                )
                return

            logger.info(
                "Evento processado | tipo=%s | empréstimo=%s | status=%s",
                tipo_evento,
                emprestimo_id,
                resultado["status"],
            )

        except UnicodeDecodeError:
            logger.exception("A mensagem MQTT não está em UTF-8.")

        except json.JSONDecodeError:
            logger.exception("A mensagem MQTT não contém um JSON válido.")

        except ValueError:
            logger.exception("Evento MQTT inválido.")

        except Emprestimo.DoesNotExist:
            logger.exception("O empréstimo informado não existe.")

        except Exception:
            logger.exception(
                "Erro inesperado ao processar o evento MQTT."
            )

        finally:
            close_old_connections()

    @staticmethod
    @transaction.atomic
    def processar_emprestimo(emprestimo_id: int) -> dict:
        emprestimo = (
            Emprestimo.objects
            .select_for_update()
            .select_related("livro", "usuario")
            .get(id=emprestimo_id)
        )

        if emprestimo.status != Emprestimo.Status.PENDENTE:
            return {
                "emprestimo_id": emprestimo.id,
                "status": emprestimo.status,
                "mensagem": "O empréstimo já foi processado.",
            }

        livro = (
            Livro.objects
            .select_for_update()
            .get(id=emprestimo.livro_id)
        )

        if livro.quantidade_disponivel > 0:
            livro.quantidade_disponivel -= 1
            livro.save(
                update_fields=[
                    "quantidade_disponivel",
                    "atualizado_em",
                ]
            )

            emprestimo.status = Emprestimo.Status.ATIVO
            emprestimo.emprestado_em = timezone.now()
            emprestimo.save(
                update_fields=[
                    "status",
                    "emprestado_em",
                ]
            )

            return {
                "emprestimo_id": emprestimo.id,
                "livro_id": livro.id,
                "usuario_id": emprestimo.usuario_id,
                "status": emprestimo.status,
                "mensagem": "Empréstimo aprovado.",
            }

        emprestimo.status = Emprestimo.Status.RECUSADO
        emprestimo.save(update_fields=["status"])

        return {
            "emprestimo_id": emprestimo.id,
            "livro_id": livro.id,
            "usuario_id": emprestimo.usuario_id,
            "status": emprestimo.status,
            "mensagem": "Empréstimo recusado: livro indisponível.",
        }

    @staticmethod
    @transaction.atomic
    def processar_devolucao(emprestimo_id: int) -> dict:
        emprestimo = (
            Emprestimo.objects
            .select_for_update()
            .select_related("livro", "usuario")
            .get(id=emprestimo_id)
        )

        if emprestimo.status == Emprestimo.Status.DEVOLVIDO:
            return {
                "emprestimo_id": emprestimo.id,
                "status": emprestimo.status,
                "mensagem": "O empréstimo já foi devolvido.",
            }

        if emprestimo.status != Emprestimo.Status.ATIVO:
            return {
                "emprestimo_id": emprestimo.id,
                "status": emprestimo.status,
                "mensagem": "Somente empréstimos ativos podem ser devolvidos.",
            }

        livro = (
            Livro.objects
            .select_for_update()
            .get(id=emprestimo.livro_id)
        )

        livro.quantidade_disponivel += 1

        if livro.quantidade_disponivel > livro.quantidade_total:
            livro.quantidade_disponivel = livro.quantidade_total

        livro.save(
            update_fields=[
                "quantidade_disponivel",
                "atualizado_em",
            ]
        )

        emprestimo.status = Emprestimo.Status.DEVOLVIDO
        emprestimo.devolvido_em = timezone.now()
        emprestimo.save(
            update_fields=[
                "status",
                "devolvido_em",
            ]
        )

        return {
            "emprestimo_id": emprestimo.id,
            "livro_id": livro.id,
            "usuario_id": emprestimo.usuario_id,
            "status": emprestimo.status,
            "mensagem": "Livro devolvido com sucesso.",
        }