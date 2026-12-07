"""Lightweight performance & memory telemetry for SnitchScope."""

import logging
import os
import time
from contextlib import contextmanager
from typing import Any

from config import LOGS_DIR

logger = logging.getLogger("snitchscope.perf")


def _configure_perf_logger() -> None:
    if logger.handlers:
        return
    try:
        LOGS_DIR.mkdir(parents=True, exist_ok=True)
        fh = logging.FileHandler(LOGS_DIR / "perf.log", encoding="utf-8")
        fh.setFormatter(logging.Formatter("%(asctime)s | %(message)s", "%Y-%m-%d %H:%M:%S"))
        logger.addHandler(fh)
        logger.setLevel(logging.INFO)
        logger.propagate = False
    except OSError:
        pass


def get_rss_memory_mb() -> float | None:
    """Return current process RSS memory in MB if psutil is available."""
    try:
        import psutil
        return round(psutil.Process(os.getpid()).memory_info().rss / (1024 * 1024), 1)
    except Exception:
        return None


@contextmanager
def measure_stage(stage_name: str, metrics_store: dict[str, Any] | None = None):
    """Context manager that logs wall-clock duration and optional RSS memory."""
    _configure_perf_logger()
    t0 = time.perf_counter()
    try:
        yield
    finally:
        elapsed = round(time.perf_counter() - t0, 4)
        rss = get_rss_memory_mb()
        if metrics_store is not None:
            metrics_store[stage_name] = elapsed
            if rss is not None:
                metrics_store["rss_mb"] = rss
        rss_str = f" | rss={rss:.1f}MB" if rss is not None else ""
        logger.info("stage=%s | elapsed=%.4fs%s", stage_name, elapsed, rss_str)
