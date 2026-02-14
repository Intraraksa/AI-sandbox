.PHONY: up down build logs shell test clean setup

# ============================================================
# Quick Start
# ============================================================

# Start everything (backend + frontend + databases)
up:
	docker-compose up -d
	@echo ""
	@echo "✅ Open Arena is running!"
	@echo "🖥  Frontend:  http://localhost:3000"
	@echo "📡 API:       http://localhost:8000"
	@echo "📄 API Docs:  http://localhost:8000/docs"
	@echo ""

# First-time setup
setup:
	@test -f .env || cp .env.example .env
	@echo "📝 Edit .env to add your API keys, then run: make up"

# Stop everything
down:
	docker-compose down

# ============================================================
# Development
# ============================================================

# Build/rebuild all containers
build:
	docker-compose build --no-cache

# View API logs
logs:
	docker-compose logs -f api

# View frontend logs
logs-frontend:
	docker-compose logs -f frontend

# View all logs
logs-all:
	docker-compose logs -f

# Shell into API container
shell:
	docker-compose exec api bash

# Restart API only (after code changes)
restart-api:
	docker-compose restart api

# Restart frontend only
restart-frontend:
	docker-compose restart frontend

# ============================================================
# Database Tools
# ============================================================

# MongoDB shell
mongo:
	docker-compose exec mongodb mongosh open_arena

# Redis CLI
redis-cli:
	docker-compose exec redis redis-cli

# ============================================================
# Testing
# ============================================================

# Run tests
test:
	docker-compose exec api pytest tests/ -v

# Quick API health check
health:
	@curl -s http://localhost:8000/health | python3 -m json.tool 2>/dev/null || echo "API not running"

# ============================================================
# Cleanup
# ============================================================

# Remove all data (destructive!)
clean:
	docker-compose down -v
	@echo "🗑️  All volumes and data removed"
