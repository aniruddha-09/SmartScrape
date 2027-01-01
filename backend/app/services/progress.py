"""WebSocket-based progress tracking for scrape jobs."""

import asyncio
import json
import logging
from typing import Dict, Set

from fastapi import WebSocket

logger = logging.getLogger(__name__)


class ProgressManager:
    """Manages WebSocket connections and progress updates for scrape jobs."""

    def __init__(self):
        self._connections: Dict[str, Set[WebSocket]] = {}
        self._lock = asyncio.Lock()

    async def connect(self, job_id: str, websocket: WebSocket):
        """Register a WebSocket connection for a job."""
        await websocket.accept()
        async with self._lock:
            if job_id not in self._connections:
                self._connections[job_id] = set()
            self._connections[job_id].add(websocket)
        logger.debug("WebSocket connected for job %s", job_id)

    async def disconnect(self, job_id: str, websocket: WebSocket):
        """Remove a WebSocket connection."""
        async with self._lock:
            if job_id in self._connections:
                self._connections[job_id].discard(websocket)
                if not self._connections[job_id]:
                    del self._connections[job_id]
        logger.debug("WebSocket disconnected for job %s", job_id)

    async def send_progress(
        self,
        job_id: str,
        status: str,
        progress: float,
        current_step: str = "",
        pages_scraped: int = 0,
        error: str = None,
    ):
        """Send progress update to all connected clients for a job."""
        message = {
            "job_id": job_id,
            "status": status,
            "progress": round(progress, 2),
            "current_step": current_step,
            "pages_scraped": pages_scraped,
        }
        if error:
            message["error"] = error

        async with self._lock:
            connections = self._connections.get(job_id, set()).copy()

        dead = []
        for ws in connections:
            try:
                await ws.send_text(json.dumps(message))
            except Exception:
                dead.append(ws)

        # Clean up dead connections
        if dead:
            async with self._lock:
                for ws in dead:
                    if job_id in self._connections:
                        self._connections[job_id].discard(ws)

    async def close_all(self, job_id: str):
        """Close all connections for a job."""
        async with self._lock:
            connections = self._connections.pop(job_id, set())

        for ws in connections:
            try:
                await ws.close()
            except Exception:
                pass


# Global instance
progress_manager = ProgressManager()
