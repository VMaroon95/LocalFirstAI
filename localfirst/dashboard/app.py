"""FastAPI dashboard application for LocalFirst AI."""

import os
from pathlib import Path
from typing import Dict, Any
from fastapi import FastAPI, Request, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, JSONResponse
import uvicorn

from ..config import get_config
from ..utils.logger import get_logger
from .routes import router

logger = get_logger(__name__)

def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    config = get_config()
    
    app = FastAPI(
        title="LocalFirst AI Dashboard",
        description="Privacy-first AI agent framework dashboard",
        version="0.1.0",
        docs_url="/api/docs",
        redoc_url="/api/redoc",
    )
    
    # Get the dashboard directory
    dashboard_dir = Path(__file__).parent
    static_dir = dashboard_dir / "static"
    
    # Ensure static directory exists
    static_dir.mkdir(exist_ok=True)
    
    # Create basic static files if they don't exist
    _ensure_static_files(static_dir)
    
    # Mount static files
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")
    
    # Setup templates
    templates = Jinja2Templates(directory=str(dashboard_dir))
    
    # Include API routes
    app.include_router(router, prefix="/api")
    
    @app.get("/", response_class=HTMLResponse)
    async def dashboard_home(request: Request):
        """Dashboard home page."""
        return templates.TemplateResponse("index.html", {
            "request": request,
            "title": "LocalFirst AI Dashboard"
        })
    
    @app.get("/health")
    async def health_check():
        """Health check endpoint."""
        return {"status": "healthy", "service": "localfirst-ai-dashboard"}
    
    @app.exception_handler(404)
    async def not_found_handler(request: Request, exc: HTTPException):
        """Handle 404 errors."""
        return JSONResponse(
            status_code=404,
            content={"error": "Not found", "path": str(request.url.path)}
        )
    
    @app.exception_handler(500)
    async def internal_error_handler(request: Request, exc: Exception):
        """Handle 500 errors."""
        logger.error(f"Internal server error: {exc}")
        return JSONResponse(
            status_code=500,
            content={"error": "Internal server error"}
        )
    
    return app

def _ensure_static_files(static_dir: Path):
    """Create basic static files if they don't exist."""
    
    # Create CSS file
    css_file = static_dir / "style.css"
    if not css_file.exists():
        css_content = """
/* LocalFirst AI Dashboard Styles */
:root {
    --primary-color: #2563eb;
    --secondary-color: #64748b;
    --success-color: #059669;
    --warning-color: #d97706;
    --danger-color: #dc2626;
    --dark-color: #1e293b;
    --light-color: #f8fafc;
    --border-color: #e2e8f0;
}

body {
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'Roboto', sans-serif;
    background-color: var(--light-color);
    color: var(--dark-color);
    margin: 0;
    padding: 0;
}

.container {
    max-width: 1200px;
    margin: 0 auto;
    padding: 20px;
}

header {
    background-color: white;
    border-bottom: 1px solid var(--border-color);
    padding: 20px 0;
    margin-bottom: 30px;
}

.header-content {
    display: flex;
    align-items: center;
    justify-content: space-between;
}

.logo {
    font-size: 24px;
    font-weight: bold;
    color: var(--primary-color);
}

.nav-links {
    display: flex;
    gap: 20px;
}

.nav-links a {
    color: var(--secondary-color);
    text-decoration: none;
    font-weight: 500;
}

.nav-links a:hover {
    color: var(--primary-color);
}

.card {
    background: white;
    border-radius: 8px;
    border: 1px solid var(--border-color);
    padding: 24px;
    margin-bottom: 24px;
    box-shadow: 0 1px 3px rgba(0, 0, 0, 0.1);
}

.card-title {
    font-size: 18px;
    font-weight: 600;
    margin-bottom: 16px;
    color: var(--dark-color);
}

.grid {
    display: grid;
    gap: 24px;
}

.grid-cols-1 { grid-template-columns: 1fr; }
.grid-cols-2 { grid-template-columns: 1fr 1fr; }
.grid-cols-3 { grid-template-columns: 1fr 1fr 1fr; }

@media (max-width: 768px) {
    .grid-cols-2,
    .grid-cols-3 {
        grid-template-columns: 1fr;
    }
}

.status-indicator {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    padding: 4px 12px;
    border-radius: 20px;
    font-size: 14px;
    font-weight: 500;
}

.status-success {
    background-color: #dcfce7;
    color: var(--success-color);
}

.status-warning {
    background-color: #fef3c7;
    color: var(--warning-color);
}

.status-danger {
    background-color: #fecaca;
    color: var(--danger-color);
}

.status-dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background-color: currentColor;
}

.btn {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    padding: 8px 16px;
    border-radius: 6px;
    border: none;
    font-weight: 500;
    text-decoration: none;
    cursor: pointer;
    transition: all 0.2s;
}

.btn-primary {
    background-color: var(--primary-color);
    color: white;
}

.btn-primary:hover {
    background-color: #1d4ed8;
}

.btn-secondary {
    background-color: var(--light-color);
    color: var(--secondary-color);
    border: 1px solid var(--border-color);
}

.btn-secondary:hover {
    background-color: #f1f5f9;
}

.metric-value {
    font-size: 32px;
    font-weight: bold;
    color: var(--primary-color);
}

.metric-label {
    font-size: 14px;
    color: var(--secondary-color);
    margin-top: 4px;
}

.loading {
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 40px;
    color: var(--secondary-color);
}

.error {
    background-color: #fecaca;
    border: 1px solid #f87171;
    border-radius: 6px;
    padding: 12px;
    color: var(--danger-color);
    margin-bottom: 16px;
}

.table {
    width: 100%;
    border-collapse: collapse;
}

.table th,
.table td {
    text-align: left;
    padding: 12px;
    border-bottom: 1px solid var(--border-color);
}

.table th {
    font-weight: 600;
    background-color: var(--light-color);
}
"""
        css_file.write_text(css_content)
    
    # Create JavaScript file
    js_file = static_dir / "app.js"
    if not js_file.exists():
        js_content = """
// LocalFirst AI Dashboard JavaScript

class Dashboard {
    constructor() {
        this.init();
    }

    init() {
        this.loadStatus();
        this.setupEventListeners();
        
        // Refresh status every 30 seconds
        setInterval(() => this.loadStatus(), 30000);
    }

    setupEventListeners() {
        // Add event listeners for interactive elements
        document.addEventListener('click', (e) => {
            if (e.target.matches('[data-action]')) {
                this.handleAction(e.target.dataset.action, e.target);
            }
        });
    }

    async loadStatus() {
        try {
            const response = await fetch('/api/status');
            const data = await response.json();
            this.updateStatusUI(data);
        } catch (error) {
            console.error('Failed to load status:', error);
            this.showError('Failed to connect to LocalFirst AI');
        }
    }

    updateStatusUI(data) {
        // Update system status
        const systemStatus = document.getElementById('system-status');
        if (systemStatus) {
            const isHealthy = data.lemonade?.running && data.models?.installed_count > 0;
            systemStatus.className = `status-indicator ${isHealthy ? 'status-success' : 'status-warning'}`;
            systemStatus.innerHTML = `<div class="status-dot"></div> ${isHealthy ? 'Operational' : 'Issues Detected'}`;
        }

        // Update metrics
        this.updateMetric('total-sessions', data.memory?.session_count || 0);
        this.updateMetric('total-models', data.models?.installed_count || 0);
        this.updateMetric('active-connections', data.privacy?.active_connections || 0);
        this.updateMetric('privacy-score', data.privacy?.compliance_score || 0);

        // Update model list
        if (data.models?.installed) {
            this.updateModelList(data.models.installed);
        }

        // Update connection status
        this.updateConnectionStatus(data.lemonade || {});
    }

    updateMetric(id, value) {
        const element = document.getElementById(id);
        if (element) {
            const valueEl = element.querySelector('.metric-value');
            if (valueEl) {
                valueEl.textContent = typeof value === 'number' ? value.toLocaleString() : value;
            }
        }
    }

    updateModelList(models) {
        const container = document.getElementById('models-list');
        if (!container) return;

        container.innerHTML = models.map(model => `
            <div class="model-item">
                <div class="model-name">${model.name}</div>
                <div class="model-id">${model.id}</div>
                <div class="model-size">${model.size_mb ? model.size_mb + ' MB' : 'Unknown size'}</div>
            </div>
        `).join('');
    }

    updateConnectionStatus(lemonade) {
        const statusEl = document.getElementById('connection-status');
        if (!statusEl) return;

        const isConnected = lemonade.running;
        statusEl.className = `status-indicator ${isConnected ? 'status-success' : 'status-danger'}`;
        statusEl.innerHTML = `<div class="status-dot"></div> ${isConnected ? 'Connected' : 'Disconnected'}`;
    }

    async handleAction(action, element) {
        try {
            switch (action) {
                case 'refresh-status':
                    await this.loadStatus();
                    this.showSuccess('Status refreshed');
                    break;
                    
                case 'start-chat':
                    window.open('/chat', '_blank');
                    break;
                    
                case 'run-audit':
                    await this.runAudit();
                    break;
                    
                default:
                    console.warn('Unknown action:', action);
            }
        } catch (error) {
            console.error('Action failed:', error);
            this.showError('Action failed: ' + error.message);
        }
    }

    async runAudit() {
        try {
            const response = await fetch('/api/privacy/audit', { method: 'POST' });
            const result = await response.json();
            
            if (result.success) {
                this.showSuccess('Privacy audit completed');
                await this.loadStatus(); // Refresh to show updated data
            } else {
                this.showError('Audit failed: ' + result.error);
            }
        } catch (error) {
            this.showError('Audit failed: ' + error.message);
        }
    }

    showError(message) {
        this.showNotification(message, 'error');
    }

    showSuccess(message) {
        this.showNotification(message, 'success');
    }

    showNotification(message, type = 'info') {
        // Create notification element
        const notification = document.createElement('div');
        notification.className = `notification notification-${type}`;
        notification.textContent = message;

        // Add to page
        document.body.appendChild(notification);

        // Auto-remove after 3 seconds
        setTimeout(() => {
            notification.remove();
        }, 3000);
    }
}

// Initialize dashboard when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    new Dashboard();
});
"""
        js_file.write_text(js_content)

def _create_index_template(dashboard_dir: Path):
    """Create the index.html template."""
    template_content = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{{ title }}</title>
    <link rel="stylesheet" href="/static/style.css">
</head>
<body>
    <header>
        <div class="container">
            <div class="header-content">
                <div class="logo">🍋 LocalFirst AI</div>
                <nav class="nav-links">
                    <a href="/">Dashboard</a>
                    <a href="/api/docs">API Docs</a>
                    <a href="#" data-action="start-chat">Chat</a>
                </nav>
            </div>
        </div>
    </header>

    <main class="container">
        <!-- System Status -->
        <div class="card">
            <div class="card-title">System Status</div>
            <div class="grid grid-cols-3">
                <div>
                    <div id="system-status" class="status-indicator status-warning">
                        <div class="status-dot"></div>
                        Loading...
                    </div>
                    <div class="metric-label">Overall Status</div>
                </div>
                <div>
                    <div id="connection-status" class="status-indicator status-warning">
                        <div class="status-dot"></div>
                        Checking...
                    </div>
                    <div class="metric-label">Lemonade Connection</div>
                </div>
                <div>
                    <button class="btn btn-secondary" data-action="refresh-status">
                        🔄 Refresh
                    </button>
                </div>
            </div>
        </div>

        <!-- Metrics -->
        <div class="grid grid-cols-2">
            <div class="card">
                <div class="card-title">Usage Metrics</div>
                <div class="grid grid-cols-2">
                    <div id="total-sessions">
                        <div class="metric-value">0</div>
                        <div class="metric-label">Total Sessions</div>
                    </div>
                    <div id="total-models">
                        <div class="metric-value">0</div>
                        <div class="metric-label">Installed Models</div>
                    </div>
                </div>
            </div>

            <div class="card">
                <div class="card-title">Privacy & Security</div>
                <div class="grid grid-cols-2">
                    <div id="active-connections">
                        <div class="metric-value">0</div>
                        <div class="metric-label">Active Connections</div>
                    </div>
                    <div id="privacy-score">
                        <div class="metric-value">0</div>
                        <div class="metric-label">Privacy Score</div>
                    </div>
                </div>
                <div style="margin-top: 16px;">
                    <button class="btn btn-primary" data-action="run-audit">
                        🔍 Run Privacy Audit
                    </button>
                </div>
            </div>
        </div>

        <!-- Models -->
        <div class="card">
            <div class="card-title">Installed Models</div>
            <div id="models-list" class="loading">
                Loading models...
            </div>
        </div>

        <!-- Quick Actions -->
        <div class="card">
            <div class="card-title">Quick Actions</div>
            <div class="grid grid-cols-3">
                <button class="btn btn-primary" data-action="start-chat">
                    💬 Start Chat
                </button>
                <a href="/api/docs" class="btn btn-secondary">
                    📚 API Documentation
                </a>
                <button class="btn btn-secondary" data-action="refresh-status">
                    🔄 Refresh Status
                </button>
            </div>
        </div>
    </main>

    <script src="/static/app.js"></script>
</body>
</html>"""
    
    template_file = dashboard_dir / "index.html"
    template_file.write_text(template_content)

# Ensure the template exists
_create_index_template(Path(__file__).parent)

if __name__ == "__main__":
    app = create_app()
    uvicorn.run(app, host="0.0.0.0", port=8000)