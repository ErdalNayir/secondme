"""POST /git/{op} - Run git operation."""

from fastapi import APIRouter, Request

from corewishlib.exceptions import BusinessException
from corewishlib.responses import success_response

from secondme.api.dependencies.connectors import connector_service
from secondme.application.connectors.dto import GitDTO
from secondme.application.connectors.service import GIT_OPS

router = APIRouter(prefix="/git", tags=["connections"])


@router.post("/{op}")
async def run_git_operation(op: str, payload: GitDTO, request: Request):
    if op not in GIT_OPS:
        raise BusinessException(f"Unknown git operation {op!r}")
    result = await connector_service(request).git(op, payload.folder, url=payload.url, branch=payload.branch,
                                     message=payload.message, name=payload.name, runner_id=payload.runner_id,
                                     allow_protected=payload.allow_protected)
    if not result.get("ok"):
        raise BusinessException(result.get("error") or f"git {op} failed")
    return success_response(message=f"git {op} done", data={k: v for k, v in result.items() if k != "ok"})
