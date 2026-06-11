# src/app/main.py
import asyncio
import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.db.session import create_db_and_tables, SessionLocal

# --- ADD AI AP MANAGER TO IMPORTS ---
from app.api.endpoints import (
    documents,
    dashboard,
    invoices,
    copilot,
    learning,
    notifications,
    configuration,
    workflow,
    payments,
    auth,
    users,
    contracts,
    quality_control,  # <--- ADD quality_control IMPORT
    token_usage,  # <--- ADD token_usage IMPORT
)
from app.core.monitoring_service import run_monitoring_cycle, check_held_invoices
from app.modules.automation import executor as automation_executor

# --- ADDED: Import the new learning engine ---
from app.modules.learning import engine as learning_engine
from app.config import settings


# --- DIRECTORY INITIALIZATION FUNCTION ---
def ensure_application_directories():
    """Ensure all required application directories exist on startup."""
    directories = [
        settings.pdf_storage_path,
        settings.generated_pdf_storage_path,
        "generated_documents",  # Additional fallback
    ]

    for directory in directories:
        try:
            os.makedirs(directory, exist_ok=True)
            print(f"✅ Directory ensured: {directory}")
        except OSError as e:
            print(f"⚠️  Could not create directory {directory}: {e}")


# --- NEW LIFESPAN MANAGER ---
async def recurring_background_tasks():
    """Wrapper to run all recurring services on a schedule."""
    while True:
        try:
            print("--- Kicking off recurring background tasks ---")
            # Use consistent session management for all services
            with SessionLocal() as db:
                # Check for expired holds
                check_held_invoices(db)

                # Proactive Monitoring (runs every hour)
                run_monitoring_cycle(db)

                # Automation Engine (runs every 5 minutes)
                automation_executor.run_automation_engine(db)

                # --- ADDED: Run the new insight engine ---
                # This will analyze past events to generate learnings.
                learning_engine.run_analysis_cycle(db)
                # --- END ADDED ---

        except Exception as e:
            print(f"Error in recurring task: {e}")
        # Let's run this more frequently, e.g., every 5 minutes (300 seconds)
        await asyncio.sleep(300)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # On startup
    print("🚀 Application starting up...")

    # Ensure directories exist
    ensure_application_directories()

    # Initialize database
    create_db_and_tables()

    # Start the background tasks
    task = asyncio.create_task(recurring_background_tasks())
    yield
    # On shutdown
    print("👋 Application shutting down...")
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        print("Background tasks successfully cancelled.")


# --- MODIFIED APP INITIALIZATION ---
app = FastAPI(
    title="Supervity AP Command Center API",  # <-- RENAMED
    description="The backend API for the Supervity AI-powered Accounts Payable Command Center.",
    version="2.0.0",  # Version bump for new release
    lifespan=lifespan,  # Use the new lifespan manager
)

# Configure CORS - make origins configurable for Kubernetes deployment
# Fix potential issue with single URL (no comma splitting needed)
cors_origins_env = os.getenv("CORS_ORIGINS", "http://localhost:3000")
if "," in cors_origins_env:
    cors_origins = [
        origin.strip() for origin in cors_origins_env.split(",") if origin.strip()
    ]
else:
    cors_origins = (
        [cors_origins_env.strip()]
        if cors_origins_env.strip()
        else ["http://localhost:3000"]
    )

print(f"🌐 CORS origins configured: {cors_origins}")

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API routers
app.include_router(auth.router, prefix="/api/auth", tags=["Authentication"])
app.include_router(users.router, prefix="/api/users", tags=["User Management"])
app.include_router(documents.router, prefix="/api/documents", tags=["Documents & Jobs"])
app.include_router(invoices.router, prefix="/api/invoices", tags=["Invoices"])
app.include_router(dashboard.router, prefix="/api/dashboard", tags=["Dashboard"])
app.include_router(
    copilot.router, prefix="/api/copilot", tags=["AI AP Manager"]
)  # <-- RENAMED TAG
app.include_router(
    learning.router, prefix="/api/learning", tags=["Learning & Heuristics"]
)
app.include_router(
    notifications.router, prefix="/api/notifications", tags=["Notifications"]
)
app.include_router(
    configuration.router, prefix="/api/config", tags=["Configuration & Settings"]
)  # <-- RENAMED TAG
app.include_router(workflow.router, prefix="/api/workflow", tags=["Workflow & Audit"])
app.include_router(payments.router, prefix="/api/payments", tags=["Payments"])
app.include_router(contracts.router, prefix="/api/contracts", tags=["Contracts"])
app.include_router(quality_control.router, prefix="/api/quality-reports", tags=["Quality Control"])  # <--- ADD THIS LINE
app.include_router(token_usage.router, prefix="/api/token-usage", tags=["Token Usage"])  # <--- ADD TOKEN USAGE ENDPOINT


@app.get("/api/health", tags=["Health Check"])
def health_check():
    return {"status": "ok"}
