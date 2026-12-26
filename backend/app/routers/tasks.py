"""Tareas pendientes (arrastradas entre días)."""
from fastapi import APIRouter, HTTPException

from ..models.schemas import TaskIn, TaskOut, TaskPatch
from ..services import storage

router = APIRouter(prefix="/api/tasks", tags=["tasks"])


@router.get("", response_model=list[TaskOut])
def list_tasks(status: str | None = None):
    return storage.list_tasks(status)


@router.post("", response_model=TaskOut)
def create_task(task: TaskIn):
    return storage.add_task(task.title, task.priority, "manual", task.planned_date)


@router.patch("/{task_id}", response_model=TaskOut)
def patch_task(task_id: int, patch: TaskPatch):
    updated = storage.update_task(
        task_id,
        title=patch.title,
        status=patch.status,
        priority=patch.priority,
        planned_date=patch.planned_date,
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Tarea no encontrada.")
    return updated
