# Notes MCP - Justfile
# Run commands with: just <command>

# Default recipe
default:
    @just --list

# Development setup
dev-setup:
    # Create virtual environment
    python3 -m venv venv
    # Activate and install dependencies
    source venv/bin/activate && pip install --upgrade pip
    source venv/bin/activate && pip install -r requirements.txt
    # Install package in development mode
    source venv/bin/activate && pip install -e .
    @echo "✅ Development environment setup complete!"

# Install for system-wide use (pipx)
install:
    # Install with pipx (recommended for system-wide)
    pipx install --force --editable .
    # Inject all dependencies
    pipx inject notes-mcp pyyaml python-frontmatter ulid2 python-ulid mcp
    @echo "✅ System-wide installation complete!"
    @echo "Run 'notes-mcp --help' to verify"

# Install for development
install-dev:
    # Activate venv and install
    source venv/bin/activate && pip install -e .
    @echo "✅ Development installation complete!"

# Run tests
test:
    source venv/bin/activate && python -m pytest tests/ -v

# Run tests with coverage
test-cov:
    source venv/bin/activate && python -m pytest tests/ -v --cov=notes_mcp --cov-report=html

# Run MCP server
server:
    source venv/bin/activate && python -m notes_mcp.server

# Run CLI tools
cli *args:
    source venv/bin/activate && python -m notes_mcp.cli_tools {{args}}

# Delete a note
delete *args:
    source venv/bin/activate && python -m notes_mcp.cli_tools delete-note {{args}}

# List notes
list *args:
    source venv/bin/activate && python -m notes_mcp.cli_tools list-notes {{args}}

# Server status
status:
    source venv/bin/activate && python -m notes_mcp.server --status

# Rebuild index
rebuild:
    source venv/bin/activate && python -m notes_mcp.server --rebuild-index

# Validate index
validate:
    source venv/bin/activate && python -m notes_mcp.server --validate-index

# Create test note
test-note:
    source venv/bin/activate && python -m notes_mcp.cli_tools create-note "Test Note" "# Test Note\n\nCreated via justfile." --tags test

# Search for test notes
search-test:
    source venv/bin/activate && python -m notes_mcp.cli_tools search-note "test" --json

# Clean installation
clean:
    # Remove virtual environment
    rm -rf venv/
    # Uninstall from pipx
    pipx uninstall notes-mcp || true
    @echo "✅ Cleaned up installation"

# Full reset
reset: clean
    just dev-setup
    @echo "✅ Full reset complete!"

# Check installation
check:
    @echo "🔍 Checking installation..."
    @echo "Python version: $(python3 --version)"
    @echo "Virtual environment: $(test -d venv && echo '✅ exists' || echo '❌ missing')"
    @if command -v notes-mcp >/dev/null 2>&1; then echo "✅ notes-mcp command available"; else echo "❌ notes-mcp command not found"; fi
    @if command -v pipx >/dev/null 2>&1; then echo "✅ pipx available"; else echo "❌ pipx not found"; fi

# Development server (for testing MCP protocol)
dev-server:
    source venv/bin/activate && python -m notes_mcp.server --notes-dir ./test-notes

# Web app - install frontend dependencies
web-install:
    cd notes_mcp/web/frontend && npm install

# Web app - run frontend dev server
web-dev:
    cd notes_mcp/web/frontend && npm run dev

# Web app - build frontend for production
web-build:
    cd notes_mcp/web/frontend && npm run build

# Web app - run backend server
web-server:
    source venv/bin/activate && uvicorn notes_mcp.web.app:app --reload --port 8000

# Web app - run full stack (build frontend, start backend)
web:
    cd notes_mcp/web/frontend && npm run build
    source venv/bin/activate && uvicorn notes_mcp.web.app:app --port 8000

# Windsurf configuration
windsurf-config:
    @echo "🔧 Windsurf Configuration:"
    @echo "{"
    @echo "  \"mcpServers\": {"
    @echo "    \"notes-mcp\": {"
    @echo "      \"command\": \"notes-mcp\","
    @echo "      \"args\": [],"
    @echo "      \"env\": {"
    @echo "        \"NOTES_DIR\": \"~/notes\""
    @echo "      }"
    @echo "    }"
    @echo "  }"
    @echo "}"

# Claude Desktop configuration
claude-config:
    @echo "🔧 Claude Desktop Configuration:"
    @echo "{"
    @echo "  \"mcpServers\": {"
    @echo "    \"notes-mcp\": {"
    @echo "      \"command\": \"notes-mcp\","
    @echo "      \"args\": [],"
    @echo "      \"env\": {"
    @echo "        \"NOTES_DIR\": \"~/notes\""
    @echo "      }"
    @echo "    }"
    @echo "  }"
    @echo "}"

# Development configuration (uses venv)
dev-config:
    @echo "🔧 Development Configuration (uses virtual environment):"
    @echo "{"
    @echo "  \"mcpServers\": {"
    @echo "    \"notes-mcp\": {"
    @echo "      \"command\": \"python3\","
    @echo "      \"args\": [\"-m\", \"notes_mcp.server\"],"
    @echo "      \"cwd\": \"$(pwd)\","
    @echo "      \"env\": {"
    @echo "        \"PYTHONPATH\": \"$(pwd)\","
    @echo "        \"NOTES_DIR\": \"~/notes\""
    @echo "      }"
    @echo "    }"
    @echo "  }"
    @echo "}"

# Show help
help:
    @echo "📚 Available Commands:"
    @echo "  just dev-setup      - Set up development environment"
    @echo "  just install        - Install system-wide with pipx"
    @echo "  just install-dev    - Install in development mode"
    @echo "  just test           - Run tests"
    @echo "  just test-cov       - Run tests with coverage"
    @echo "  just server         - Run MCP server"
    @echo "  just cli <args>     - Run CLI tools"
    @echo "  just delete <args>  - Delete a note"
    @echo "  just list <args>    - List notes"
    @echo "  just status         - Show server status"
    @echo "  just rebuild        - Rebuild index"
    @echo "  just validate       - Validate index"
    @echo "  just test-note      - Create a test note"
    @echo "  just search-test    - Search for test notes"
    @echo "  just clean          - Clean installation"
    @echo "  just reset          - Full reset and setup"
    @echo "  just check          - Check installation"
    @echo "  just dev-server     - Development server"
    @echo "  just windsurf-config - Show Windsurf config"
    @echo "  just claude-config  - Show Claude Desktop config"
    @echo "  just dev-config     - Show development config"
    @echo "  just web-install    - Install frontend dependencies"
    @echo "  just web-dev        - Run frontend dev server"
    @echo "  just web-build      - Build frontend for production"
    @echo "  just web-server     - Run backend server"
    @echo "  just web            - Run full web app (build + serve)"
    @echo "  just help           - Show this help"
