from fastapi import Depends, FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from auth import require_access_token
from session_manager import CompilerSession, PHASE_ORDER, CompilerPhase
import asyncio
import json
from uuid import uuid4

from llm.errors import LLMError
from llm.factory import create_llm_provider
from llm.routes import router as model_router
from materials.routes import router as material_router
from parallel.dependency_graph import analyze_dependencies
from courses import get_question, list_courses, list_questions
from courses.models import Course, CourseModule, Difficulty, ModuleId, Question, QuestionSummary
from courses.store import course_store
from reasoning.models import ReasoningRun, RunRequest
from reasoning.orchestrator import ReasoningOrchestrator, ReasoningOutputError
from reasoning.store import run_store
from evaluation import EvaluationRequest, build_report
from retrieval import corpus_store
from retrieval.importing import CorpusImportError
from retrieval.models import (
    BatchImportCommit, BatchImportRequest, ChunkCreate, CorpusImportRequest,
    DocumentCreate, SourceChunk, SourceDocument,
)

app = FastAPI(title="LearnFlow Reasoning API", version="0.2.0")
app.include_router(model_router)
app.include_router(material_router)


@app.exception_handler(LLMError)
async def model_error_handler(_: Request, exc: LLMError):
    return JSONResponse(status_code=exc.status_code, content={"detail": str(exc), "error_code": exc.code})


@app.exception_handler(CorpusImportError)
async def corpus_import_error_handler(_: Request, exc: CorpusImportError):
    return JSONResponse(status_code=exc.status_code, content={"detail": str(exc), "error_code": "import_error"})


@app.exception_handler(RequestValidationError)
async def validation_error_handler(_: Request, exc: RequestValidationError):
    # FastAPI's default includes invalid input values, which may contain credentials/base64.
    messages: list[str] = []
    for error in exc.errors():
        loc = ".".join(str(part) for part in error["loc"])
        etype = error.get("type", "")
        if etype == "string_pattern_mismatch":
            messages.append(f"{loc} 只能使用小写字母、数字和短横线")
        elif etype == "missing":
            messages.append(f"缺少必填字段 {loc}")
        elif etype in {"string_too_short", "too_short"}:
            messages.append(f"{loc} 不能为空")
        else:
            messages.append(loc)
    detail = "；".join(sorted(set(messages)))
    return JSONResponse(status_code=422, content={
        "detail": "请求参数不合法：" + detail, "error_code": "invalid_input",
    })


@app.middleware("http")
async def limit_material_body(request: Request, call_next):
    length = request.headers.get("content-length")
    if length and (not length.isdigit() or int(length) > 24 * 1024 * 1024):
        return JSONResponse(status_code=413, content={"detail": "请求超过 24 MB，请减少附件。"})
    return await call_next(request)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

sessions: dict[str, CompilerSession] = {}


def get_reasoning_orchestrator() -> ReasoningOrchestrator:
    return ReasoningOrchestrator(create_llm_provider())


@app.get("/api/health")
async def health():
    return {"status": "ok", "service": "reasoning-flow"}


@app.get("/api/v1/courses")
async def get_courses():
    return list_courses()


@app.get("/api/v1/questions", response_model=list[QuestionSummary])
async def get_questions(
    module: ModuleId | None = None,
    difficulty: Difficulty | None = None,
):
    return [
        QuestionSummary(
            id=question.id,
            module=question.module,
            title=question.title,
            prompt=question.prompt,
            kind=question.kind,
            difficulty=question.difficulty,
            knowledge_tags=question.knowledge_tags,
        )
        for question in list_questions(module=module, difficulty=difficulty)
    ]


@app.get("/api/v1/questions/{question_id}", response_model=QuestionSummary)
async def get_question_by_id(question_id: str):
    question = get_question(question_id)
    if question is None:
        raise HTTPException(status_code=404, detail="Question not found")
    return QuestionSummary(
        id=question.id,
        module=question.module,
        title=question.title,
        prompt=question.prompt,
        kind=question.kind,
        difficulty=question.difficulty,
        knowledge_tags=question.knowledge_tags,
    )


@app.get("/api/v1/questions/{question_id}/hints/{level}")
async def get_question_hint(question_id: str, level: int):
    question = get_question(question_id)
    if question is None:
        raise HTTPException(status_code=404, detail="Question not found")
    if level < 1 or level > 3:
        raise HTTPException(status_code=422, detail="Hint level must be between 1 and 3")
    return {"question_id": question_id, "level": level, "content": question.hints[level - 1]}


@app.post("/api/v1/reasoning/runs", response_model=ReasoningRun)
async def create_reasoning_run(
    request: RunRequest,
    orchestrator: ReasoningOrchestrator = Depends(get_reasoning_orchestrator),
    _: None = Depends(require_access_token),
):
    if request.question_id and get_question(request.question_id) is None:
        raise HTTPException(status_code=404, detail="Question not found")
    if request.connection is not None:
        orchestrator = ReasoningOrchestrator(create_llm_provider(connection=request.connection))
    elif request.api_key:
        orchestrator = ReasoningOrchestrator(create_llm_provider(api_key=request.api_key.get_secret_value()))
    try:
        run = await orchestrator.run(request)
        run_store.add(run)
        return run
    except ReasoningOutputError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.get("/api/v1/reasoning/runs")
async def list_reasoning_runs(limit: int = 20, _: None = Depends(require_access_token)):
    return run_store.list(limit)


@app.get("/api/v1/reasoning/runs/{run_id}", response_model=ReasoningRun)
async def get_reasoning_run(run_id: str, _: None = Depends(require_access_token)):
    run = run_store.get(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    return run


@app.post("/api/v1/evaluations")
async def evaluate_runs(
    request: EvaluationRequest,
    _: None = Depends(require_access_token),
):
    runs = []
    missing = []
    for run_id in request.run_ids:
        run = run_store.get(run_id)
        if run is None:
            missing.append(run_id)
        else:
            runs.append(run)
    if missing:
        raise HTTPException(status_code=404, detail={"missing_run_ids": missing})
    question_keys = {run.question_id or run.question for run in runs}
    if len(question_keys) != 1:
        raise HTTPException(status_code=422, detail="Runs must belong to the same question")
    if len({run.strategy for run in runs}) < 2:
        raise HTTPException(status_code=422, detail="At least two strategies are required")
    return build_report(runs)


@app.get("/api/v1/corpus")
async def list_corpus():
    return {
        "documents": [item.model_dump() for item in corpus_store.documents],
        "chunks": [item.model_dump() for item in corpus_store.chunks],
        "files": [item.model_dump() for item in corpus_store.files],
    }


@app.post("/api/v1/corpus/documents", response_model=SourceDocument)
async def add_corpus_document(
    body: DocumentCreate,
    _: None = Depends(require_access_token),
):
    document = SourceDocument(
        id=body.id or f"doc-{uuid4().hex[:8]}",
        title=body.title,
        description=body.description,
    )
    try:
        return corpus_store.add_document(document)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post("/api/v1/corpus/chunks", response_model=SourceChunk)
async def add_corpus_chunk(
    body: ChunkCreate,
    _: None = Depends(require_access_token),
):
    chunk_id = body.id or f"chunk-{uuid4().hex[:8]}"
    chunk = SourceChunk(id=chunk_id, source_id=body.source_id, locator=body.locator, text=body.text)
    try:
        return corpus_store.add_chunk(chunk)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.delete("/api/v1/corpus/chunks/{chunk_id}")
async def delete_corpus_chunk(chunk_id: str, _: None = Depends(require_access_token)):
    try:
        corpus_store.remove_chunk(chunk_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=f"片段 {chunk_id} 不存在") from exc
    return {"deleted": chunk_id}


@app.delete("/api/v1/corpus/documents/{document_id}")
async def delete_corpus_document(document_id: str, _: None = Depends(require_access_token)):
    try:
        corpus_store.remove_document(document_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=f"主题 {document_id} 不存在") from exc
    return {"deleted": document_id}


@app.post("/api/v1/corpus/import")
async def import_corpus_files(
    body: CorpusImportRequest,
    _: None = Depends(require_access_token),
):
    return corpus_store.import_files(body.source_id, body.title, body.files, mode=body.mode)


@app.post("/api/v1/corpus/import/preview")
async def preview_corpus_import(
    body: BatchImportRequest,
    _: None = Depends(require_access_token),
):
    return corpus_store.preview_import(body)


@app.post("/api/v1/corpus/import/commit")
async def commit_corpus_import(
    body: BatchImportCommit,
    _: None = Depends(require_access_token),
):
    return corpus_store.import_batch(body, preview_token=body.preview_token)


@app.delete("/api/v1/corpus/files/{file_id}")
async def delete_corpus_file(file_id: str, _: None = Depends(require_access_token)):
    try:
        corpus_store.remove_file(file_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=f"文件 {file_id} 不存在") from exc
    return {"deleted": file_id}


@app.post("/api/v1/courses", response_model=Course)
async def add_course(
    body: Course,
    _: None = Depends(require_access_token),
):
    try:
        return course_store.add_course(body)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post("/api/v1/courses/{course_id}/modules", response_model=Course)
async def add_course_module(
    course_id: str,
    body: CourseModule,
    _: None = Depends(require_access_token),
):
    try:
        return course_store.add_module(course_id, body)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=f"课程 {course_id} 不存在") from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post("/api/v1/questions", response_model=Question)
async def add_question(
    body: Question,
    _: None = Depends(require_access_token),
):
    try:
        return course_store.add_question(body)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.delete("/api/v1/courses/{course_id}")
async def delete_course(course_id: str, _: None = Depends(require_access_token)):
    try:
        course_store.remove_course(course_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=f"课程 {course_id} 不存在") from exc
    return {"deleted": course_id}


@app.delete("/api/v1/questions/{question_id}")
async def delete_question(question_id: str, _: None = Depends(require_access_token)):
    try:
        course_store.remove_question(question_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=f"题目 {question_id} 不存在") from exc
    return {"deleted": question_id}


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


class LexRequest(BaseModel):
    source: str = Field(min_length=1, max_length=20000)


class DependencyRequest(BaseModel):
    source: str = Field(min_length=1, max_length=20000)


@app.post("/api/v1/analysis/lex")
async def analyze_lex(body: LexRequest):
    from engine.lexer import tokenize
    return {"tokens": tokenize(body.source)}


@app.post("/api/v1/analysis/dependency")
async def analyze_dependency(body: DependencyRequest):
    return analyze_dependencies(body.source)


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
