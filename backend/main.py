from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from session_manager import CompilerSession, PHASE_ORDER, CompilerPhase
import asyncio
import json

app = FastAPI(title="RISC-V Parallel Compiler Viz", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

sessions: dict[str, CompilerSession] = {}


@app.get("/api/health")
async def health():
    return {"status": "ok"}


@app.get("/api/v1/samples")
async def list_samples():
    from samples import SAMPLES
    return [{"id": s["id"], "name": s["name"], "description": s["description"]} for s in SAMPLES]


@app.get("/api/v1/samples/{sample_id}")
async def get_sample(sample_id: str):
    from samples import SAMPLES
    for s in SAMPLES:
        if s["id"] == sample_id:
            return s
    return {"error": "not found"}


async def _play_loop(websocket: WebSocket, session: CompilerSession):
    while session.is_playing and session.current_phase in session.generators:
        step = session.next_step()
        if step is None:
            session.is_playing = False
            break
        await websocket.send_json(step)
        if step.get("type") == "phase_done":
            session.is_playing = False
            break
        await asyncio.sleep(session.speed_ms / 1000.0)


@app.websocket("/ws/compile")
async def compile_ws(websocket: WebSocket):
    await websocket.accept()
    session_id = str(id(websocket))
    session = CompilerSession(source="")
    sessions[session_id] = session

    try:
        while True:
            raw = await websocket.receive_text()
            msg = json.loads(raw)

            cmd = msg.get("cmd", "")
            source = msg.get("source", "")
            phase = msg.get("phase", "")
            speed = msg.get("speed", 200)

            if source:
                session.source = source

            if cmd == "compile":
                session.reset()
                if session.source:
                    step = session.next_step(CompilerPhase.LEXER.value)
                    if step:
                        await websocket.send_json(step)

            elif cmd == "step":
                step = session.next_step()
                if step:
                    await websocket.send_json(step)

            elif cmd == "step_back":
                step = session.rewind_step()
                if step:
                    await websocket.send_json(step)

            elif cmd == "play":
                session.is_playing = True
                session.speed_ms = speed
                await _play_loop(websocket, session)

            elif cmd == "pause":
                session.is_playing = False

            elif cmd == "reset":
                session.reset()
                await websocket.send_json({
                    "type": "phase_done",
                    "phase": "init",
                    "step": 0,
                    "total_steps": 0,
                    "data": {"message": "Reset"}
                })

            elif cmd == "jump":
                valid_phases = [p.value for p in CompilerPhase]
                if phase in valid_phases:
                    session.current_phase = phase
                    step = session.next_step(phase)
                    if step:
                        await websocket.send_json(step)

    except WebSocketDisconnect:
        sessions.pop(session_id, None)
