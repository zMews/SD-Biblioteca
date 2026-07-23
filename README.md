# Sistema de Biblioteca Baseado em Eventos

Sistema de biblioteca desenvolvido com API REST, autenticação JWT e comunicação assíncrona utilizando MQTT.

## Arquitetura

```text
Swagger
   ↓ REST + JWT
Middleware Django
   ↓
API Django REST Framework
   ↓ MQTT
Broker Eclipse Mosquitto
   ↓ MQTT
Consumidor de eventos
   ↓
SQLite
```

## Tecnologias

- Python
- Django
- Django REST Framework
- Simple JWT
- SQLite
- MQTT
- Eclipse Mosquitto
- Docker
- Docker Compose
- Swagger/OpenAPI
- Paho MQTT

## Funcionalidades

- Autenticação com JWT
- Cadastro e consulta de livros
- Solicitação de empréstimos
- Processamento assíncrono de empréstimos com MQTT
- Aprovação ou recusa conforme disponibilidade
- Devolução de livros por eventos MQTT
- Registro de logs e timestamps
- Tratamento de exceções e timeout
- Documentação Swagger
- Testes funcionais

## Executar com Docker

### 1. Construir e iniciar os serviços

```bash
docker compose up --build
```

### 2. Executar as migrations

Em outro terminal:

```bash
docker compose exec api python manage.py migrate
```

### 3. Criar um administrador

```bash
docker compose exec api python manage.py createsuperuser
```

### 4. Acessar o Swagger

```text
http://127.0.0.1:8000/api/docs/
```

### 5. Acessar o painel administrativo

```text
http://127.0.0.1:8000/admin/
```

## Autenticação

No Swagger, utilize:

```text
POST /api/token/
```

Corpo da requisição:

```json
{
  "username": "seu_usuario",
  "password": "sua_senha"
}
```

Copie o valor de `access` e use o botão **Authorize** do Swagger.

## Principais endpoints

### Livros

```text
GET    /api/livros/
POST   /api/livros/
GET    /api/livros/{id}/
PUT    /api/livros/{id}/
PATCH  /api/livros/{id}/
DELETE /api/livros/{id}/
```

### Empréstimos

```text
GET  /api/emprestimos/
POST /api/emprestimos/
GET  /api/emprestimos/{id}/
POST /api/emprestimos/{id}/devolver/
```

### JWT

```text
POST /api/token/
POST /api/token/refresh/
```

## Tópicos MQTT

```text
biblioteca/emprestimos/solicitados
biblioteca/emprestimos/devolucoes/solicitadas
biblioteca/emprestimos/resultados
```

## Executar os testes

```bash
docker compose exec api python manage.py test biblioteca
```

## Serviços Docker

```text
biblioteca-api
biblioteca-consumidor
biblioteca-mosquitto
```

## Encerrar o sistema

```bash
docker compose down
```

Para apagar também os volumes do Mosquitto:

```bash
docker compose down -v
```

*README feito com auxílio de IA*