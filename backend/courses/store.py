import json
import threading
from pathlib import Path

from config import settings
from .catalog import _COURSES, _QUESTIONS
from .models import Course, CourseModule, Difficulty, Question


class CourseStore:
    """Persistent, extensible course catalog: courses, modules and questions."""

    def __init__(self, path: Path | None = None):
        self._path = path or self._default_path()
        self._lock = threading.RLock()
        self._courses: list[Course] = []
        self._questions: list[Question] = []
        self._course_by_id: dict[str, Course] = {}
        self._question_by_id: dict[str, Question] = {}
        self._module_by_id: dict[str, CourseModule] = {}
        self._load()

    @staticmethod
    def _default_path() -> Path:
        if settings.course_path:
            return Path(settings.course_path)
        return Path(__file__).resolve().parent.parent / "data" / "courses.json"

    @property
    def courses(self) -> list[Course]:
        return list(self._courses)

    @property
    def questions(self) -> list[Question]:
        return list(self._questions)

    def _load(self) -> None:
        if self._path.exists():
            data = json.loads(self._path.read_text(encoding="utf-8"))
            courses = [Course(**item) for item in data.get("courses", [])]
            questions = [Question(**item) for item in data.get("questions", [])]
        else:
            courses = [Course(**item.model_dump()) for item in _COURSES]
            questions = [Question(**item.model_dump()) for item in _QUESTIONS]
            self._path.parent.mkdir(parents=True, exist_ok=True)
            self._write(courses, questions)
        self._courses = courses
        self._questions = questions
        self._rebuild_maps()

    def _rebuild_maps(self) -> None:
        self._course_by_id = {item.id: item for item in self._courses}
        self._question_by_id = {item.id: item for item in self._questions}
        self._module_by_id = {}
        for course in self._courses:
            for module in course.modules:
                self._module_by_id[module.id] = module

    def _write(self, courses: list[Course], questions: list[Question]) -> None:
        data = {
            "courses": [item.model_dump() for item in courses],
            "questions": [item.model_dump() for item in questions],
        }
        self._path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        tmp.replace(self._path)

    def list_courses(self) -> list[Course]:
        return list(self._courses)

    def list_questions(
        self,
        module: str | None = None,
        difficulty: Difficulty | None = None,
    ) -> list[Question]:
        return [
            question
            for question in self._questions
            if (module is None or question.module == module)
            and (difficulty is None or question.difficulty == difficulty)
        ]

    def get_course(self, course_id: str) -> Course | None:
        return self._course_by_id.get(course_id)

    def get_question(self, question_id: str) -> Question | None:
        return self._question_by_id.get(question_id)

    def get_module_sources(self, module_id: str) -> list[str]:
        module = self._module_by_id.get(module_id)
        return list(module.source_ids) if module else []

    def add_course(self, course: Course) -> Course:
        with self._lock:
            if course.id in self._course_by_id:
                raise ValueError(f"课程 {course.id} 已存在")
            self._courses.append(course)
            self._rebuild_maps()
            self._write(self._courses, self._questions)
            return course

    def add_module(self, course_id: str, module: CourseModule) -> Course:
        with self._lock:
            course = self._course_by_id.get(course_id)
            if course is None:
                raise KeyError(course_id)
            if module.id in {item.id for item in course.modules}:
                raise ValueError(f"模块 {module.id} 已存在")
            updated = Course(
                id=course.id, title=course.title, description=course.description,
                modules=course.modules + (module,), question_count=course.question_count,
            )
            self._courses[self._courses.index(course)] = updated
            self._rebuild_maps()
            self._write(self._courses, self._questions)
            return updated

    def add_question(self, question: Question) -> Question:
        with self._lock:
            if question.id in self._question_by_id:
                raise ValueError(f"题目 {question.id} 已存在")
            if question.module not in self._module_by_id:
                raise ValueError(f"模块 {question.module} 不存在")
            self._questions.append(question)
            self._increment_question_count(question.module)
            self._rebuild_maps()
            self._write(self._courses, self._questions)
            return question

    def remove_question(self, question_id: str) -> Question:
        with self._lock:
            question = self._question_by_id.get(question_id)
            if question is None:
                raise KeyError(question_id)
            self._questions.remove(question)
            self._increment_question_count(question.module, delta=-1)
            self._rebuild_maps()
            self._write(self._courses, self._questions)
            return question

    def remove_course(self, course_id: str) -> Course:
        with self._lock:
            course = self._course_by_id.get(course_id)
            if course is None:
                raise KeyError(course_id)
            module_ids = {item.id for item in course.modules}
            self._questions = [q for q in self._questions if q.module not in module_ids]
            self._courses.remove(course)
            self._rebuild_maps()
            self._write(self._courses, self._questions)
            return course

    def _increment_question_count(self, module_id: str, delta: int = 1) -> None:
        for index, course in enumerate(self._courses):
            if any(item.id == module_id for item in course.modules):
                updated = Course(
                    id=course.id, title=course.title, description=course.description,
                    modules=course.modules,
                    question_count=max(0, course.question_count + delta),
                )
                self._courses[index] = updated
                return


course_store = CourseStore()
