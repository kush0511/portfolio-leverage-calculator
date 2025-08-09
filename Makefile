# Portfolio Leverage Calculator - IBeam Edition

.PHONY: help install test test-unit test-integration run clean docker-up docker-down docker-logs up down logs restart status setup

help:  ## Show this help message
	@echo "Portfolio Leverage Calculator - IBeam Edition"
	@echo "============================================="
	@echo "Available commands:"
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-20s %s\n", $$1, $$2}'

install:  ## Install Python dependencies
	pip install -r requirements.txt
	pip install -e .

test: test-unit  ## Run all tests

test-unit:  ## Run unit tests with mock data
	cd tests && python test_leverage.py

test-integration:  ## Run integration tests (requires IBeam)
	cd tests && python test_ibeam_integration.py

test-api:  ## Test IBeam API connectivity
	cd tests && python test_ibeam_api.py

run:  ## Run the main application
	cd src && python main.py

clean:  ## Clean up Python cache files
	find . -type f -name "*.pyc" -delete
	find . -type d -name "__pycache__" -delete
	find . -type d -name "*.egg-info" -exec rm -rf {} +

docker-up:  ## Start Docker stack (IBeam, backend, frontend)
	docker-compose up -d

docker-down:  ## Stop Docker stack
	docker-compose down

docker-logs:  ## Show all service logs
	docker-compose logs -f

docker-restart:  ## Restart all containers
	docker-compose restart

up: docker-up  ## Alias for docker-up

down: docker-down  ## Alias for docker-down

logs: docker-logs  ## Alias for docker-logs

restart: docker-restart  ## Alias for docker-restart

status:  ## Check IBeam status
	@echo "🔍 Checking IBeam status..."
	@docker-compose ps
	@echo ""
	@echo "🌐 Testing API connectivity..."
	@curl -k -s https://localhost:5500/v1/api/iserver/auth/status | grep -q "authenticated" && echo "✅ IBeam API is accessible" || echo "❌ IBeam API not accessible"

setup:  ## Complete setup (create pyenv env, install deps, start Docker stack)
	@echo "🚀 Setting up Portfolio Leverage Calculator..."
	pyenv versions --bare | grep -qx options-3.11.9 || pyenv virtualenv 3.11.9 options-3.11.9
	pyenv local options-3.11.9
	python -m pip install -r requirements.txt
	docker-compose up -d --build
	@echo ""
	@echo "✅ Setup complete!"
	@echo "📋 Next steps:"
	@echo "   1. Open https://localhost:5500 to authenticate with IBeam (one-time)"
	@echo "   2. Open http://localhost:8080 for the dashboard"
	@echo "   3. Run 'make test' to verify everything works"