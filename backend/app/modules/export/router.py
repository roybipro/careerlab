from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Response

from app.core.deps import CurrentUser, DbSession, require_csrf
from app.core.rate_limit import RateLimiter
from app.modules.export import service
from app.modules.export.schemas import ExportDataset, WorkspaceExportOut

router = APIRouter(
    prefix="/account/export",
    tags=["export"],
    dependencies=[Depends(require_csrf)],
)

_json_export_limiter = RateLimiter(limit=10, window_seconds=60)
_csv_export_limiter = RateLimiter(limit=20, window_seconds=60)


@router.get("", response_model=WorkspaceExportOut)
def export_workspace_json(
    response: Response, user: CurrentUser, db: DbSession
) -> WorkspaceExportOut:
    _json_export_limiter.check(str(user.id))
    now = datetime.now(UTC)
    archive = service.export_workspace(db, user, now=now)
    date_str = now.strftime("%Y-%m-%d")
    response.headers["Content-Disposition"] = (
        f'attachment; filename="careerlab-export-{date_str}.json"'
    )
    # A full personal-data archive must not linger in shared browser or proxy caches.
    response.headers["Cache-Control"] = "no-store"
    return archive


@router.get("/{dataset}.csv", response_class=Response)
def export_dataset_csv(dataset: ExportDataset, user: CurrentUser, db: DbSession) -> Response:
    _csv_export_limiter.check(str(user.id))
    date_str = datetime.now(UTC).strftime("%Y-%m-%d")
    filename = f"careerlab-{dataset.value}-{date_str}.csv"
    content = service.export_csv(db, user, dataset)
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
        },
    )
