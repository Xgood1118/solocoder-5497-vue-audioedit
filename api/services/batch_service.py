import uuid
import threading
from datetime import datetime


class BatchTask:
    def __init__(self, task_id: str, operations: list):
        self.task_id = task_id
        self.operations = operations
        self.status = "pending"
        self.progress = 0
        self.total = len(operations)
        self.results = []
        self.errors = []
        self.created_at = datetime.now().isoformat()
        self.completed_at = None


_batch_tasks: dict[str, BatchTask] = {}


def create_batch_task(operations: list) -> str:
    task_id = str(uuid.uuid4())
    task = BatchTask(task_id, operations)
    _batch_tasks[task_id] = task
    return task_id


def get_batch_status(task_id: str) -> dict | None:
    task = _batch_tasks.get(task_id)
    if not task:
        return None
    return {
        "task_id": task.task_id,
        "status": task.status,
        "progress": task.progress,
        "total": task.total,
        "results": task.results,
        "errors": task.errors,
        "created_at": task.created_at,
        "completed_at": task.completed_at,
    }


def run_batch(task_id: str, executor_fn):
    task = _batch_tasks.get(task_id)
    if not task:
        return

    def _worker():
        task.status = "running"
        for i, op in enumerate(task.operations):
            try:
                result = executor_fn(op)
                task.results.append({"index": i, "status": "success", "result": result})
            except Exception as e:
                task.errors.append({"index": i, "error": str(e)})
                task.results.append({"index": i, "status": "error", "error": str(e)})
            task.progress = i + 1

        task.status = "completed" if not task.errors else "completed_with_errors"
        task.completed_at = datetime.now().isoformat()

    thread = threading.Thread(target=_worker, daemon=True)
    thread.start()
