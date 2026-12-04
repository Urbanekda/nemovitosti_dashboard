import threading
from datetime import datetime
from fastapi import APIRouter
from sreality.api.schemas import PipelineStatus

router = APIRouter()

_state: dict = {
    "status": "idle",
    "started_at": None,
    "finished_at": None,
    "error": None,
}
_lock = threading.Lock()


def _run():
    from sreality.data_pipelines.orchestration import run_pipeline
    try:
        run_pipeline()
        with _lock:
            _state["status"] = "done"
            _state["finished_at"] = datetime.now().isoformat(timespec="seconds")
    except Exception as exc:
        with _lock:
            _state["status"] = "error"
            _state["finished_at"] = datetime.now().isoformat(timespec="seconds")
            _state["error"] = str(exc)


@router.post("/run", response_model=PipelineStatus)
def trigger_run():
    with _lock:
        if _state["status"] == "running":
            return PipelineStatus(**_state)
        _state.update(
            status="running",
            started_at=datetime.now().isoformat(timespec="seconds"),
            finished_at=None,
            error=None,
        )
    threading.Thread(target=_run, daemon=True).start()
    return PipelineStatus(**_state)


@router.get("/status", response_model=PipelineStatus)
def get_status():
    with _lock:
        return PipelineStatus(**_state)
