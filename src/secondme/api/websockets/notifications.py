"""Demo websocket endpoint, discovered by corewishlib's register_websockets()."""

from fastapi import FastAPI, WebSocket, WebSocketDisconnect


def register(app: FastAPI):
    """Called automatically at startup by register_websockets()."""

    @app.websocket("/ws/notifications")
    async def notifications_socket(websocket: WebSocket):
        # Simple echo socket — replace with your own notification logic.
        await websocket.accept()
        await websocket.send_json({"message": "Websocket connected", "service": "Secondme"})
        try:
            while True:
                text = await websocket.receive_text()
                await websocket.send_json({"echo": text})
        except WebSocketDisconnect:
            pass
