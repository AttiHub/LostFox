.PHONY: run test lint clean setup db-init

setup:
	pip install -r requirements.txt
	cd worker && npm install

run:
	python -m src.app

worker:
	cd worker && node index.js

test:
	pytest tests/ -v --tb=short

lint:
	flake8 src/ --max-line-length=120 --ignore=E501

db-init:
	psql -U meridian_app -d meridian -f migrations/001_initial_schema.sql

clean:
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -name "*.pyc" -delete 2>/dev/null || true
	rm -rf tmp/exports/*
	rm -rf .pytest_cache htmlcov

docker-up:
	docker-compose up -d --build

docker-down:
	docker-compose down
