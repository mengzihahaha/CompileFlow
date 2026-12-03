import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from courses.models import Course, CourseModule, Question, RubricItem, ValidatorSpec
from courses.store import CourseStore


def make_question(qid: str, module: str) -> Question:
    return Question(
        id=qid, module=module, title="测试题", prompt="题干", kind="short_answer",
        difficulty="beginner", knowledge_tags=("tag",), reference_answer="答案",
        rubric=(RubricItem(criterion="正确", points=10),),
        hints=("提示1", "提示2", "提示3"),
        source_ids=("src",),
        validator=ValidatorSpec(kind="contains_all", expected=("答案",)),
    )


class CourseStoreTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.path = Path(self._tmp.name) / "courses.json"
        self.store = CourseStore(path=self.path)

    def tearDown(self):
        self._tmp.cleanup()

    def test_seeded_catalog(self):
        self.assertEqual(len(self.store.courses), 1)
        self.assertEqual(len(self.store.questions), 20)

    def test_module_sources_map_to_corpus_topics(self):
        self.assertEqual(self.store.get_module_sources("dependency"), ["compiler-dependencies"])
        self.assertEqual(self.store.get_module_sources("lexing"), ["compiler-front-end"])
        self.assertEqual(self.store.get_module_sources("unknown"), [])

    def test_add_course_module_and_question(self):
        self.store.add_course(Course(
            id="stochastic", title="随机过程", description="测试课程",
            modules=(CourseModule(id="stochastic-base", title="随机过程基础",
                                  description="基础概念", source_ids=("stochastic-corpus",)),),
            question_count=0,
        ))
        self.assertEqual(self.store.get_module_sources("stochastic-base"), ["stochastic-corpus"])
        question = make_question("stoch-001", "stochastic-base")
        self.store.add_question(question)
        self.assertEqual(self.store.get_question("stoch-001"), question)
        self.assertEqual(self.store.get_course("stochastic").question_count, 1)

    def test_add_question_requires_existing_module(self):
        with self.assertRaises(ValueError):
            self.store.add_question(make_question("x-001", "no-such-module"))

    def test_remove_course_removes_its_questions(self):
        self.store.add_course(Course(
            id="stochastic", title="随机过程", description="测试课程",
            modules=(CourseModule(id="stochastic-base", title="随机过程基础", description="基础"),),
            question_count=0,
        ))
        self.store.add_question(make_question("stoch-001", "stochastic-base"))
        self.store.remove_course("stochastic")
        self.assertIsNone(self.store.get_course("stochastic"))
        self.assertIsNone(self.store.get_question("stoch-001"))


if __name__ == "__main__":
    unittest.main()
