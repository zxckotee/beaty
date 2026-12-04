from __future__ import annotations

from fastapi import APIRouter

from app.web.routes.admin import auth, jobs, leads, meta, tenants

router = APIRouter(prefix="/api/admin")
router.include_router(auth.router)
router.include_router(meta.router)
router.include_router(jobs.router)
router.include_router(leads.router)
router.include_router(tenants.router)