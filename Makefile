.DEFAULT_GOAL := help
.PHONY: help up down logs migrate test lint

help:
	@echo "make up      — собрать и запустить"
	@echo "make down    — остановить контейнеры"
	@echo "make logs    — логи сервисов"
	@echo "make migrate — применить миграции"
	@echo "make test    — запустить тесты"
	@echo "make lint    — проверить линтером"

up:
	docker compose up --build -d

down:
	docker compose down

logs:
	docker compose logs -f --tail=100

migrate:
	cd backend && uv run alembic upgrade head

test:
	cd backend && uv run pytest

lint:
	cd backend && uv run ruff check .
