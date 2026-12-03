import unittest

from backend.courses.catalog import get_question, list_courses, list_questions
from backend.courses.models import Question


class CourseCatalogTests(unittest.TestCase):
    def test_catalog_has_exactly_twenty_unique_questions(self) -> None:
        questions = list_questions()
        self.assertEqual(len(questions), 20)
        self.assertEqual(len({question.id for question in questions}), 20)
        self.assertTrue(all(isinstance(question, Question) for question in questions))

    def test_every_question_has_required_learning_metadata(self) -> None:
        for question in list_questions():
            with self.subTest(question=question.id):
                self.assertEqual(len(question.hints), 3)
                self.assertTrue(all(question.hints))
                self.assertTrue(question.knowledge_tags)
                self.assertTrue(question.source_ids)
                self.assertEqual(sum(item.points for item in question.rubric), 10)
                self.assertTrue(question.reference_answer)

    def test_catalog_covers_all_requested_modules(self) -> None:
        expected = {"lexing", "syntax_ast", "dependency", "riscv", "pipeline", "rvv"}
        self.assertEqual({question.module for question in list_questions()}, expected)

    def test_courses_report_catalog_size(self) -> None:
        courses = list_courses()
        self.assertEqual(len(courses), 1)
        self.assertEqual(courses[0].question_count, 20)
        self.assertEqual(len(courses[0].modules), 6)

    def test_lookup_and_filters(self) -> None:
        question = get_question("pipe-002")
        self.assertIsNotNone(question)
        self.assertEqual(question.module, "pipeline")
        self.assertIsNone(get_question("missing"))
        self.assertTrue(list_questions(module="rvv"))
        self.assertTrue(all(q.module == "rvv" for q in list_questions(module="rvv")))
        self.assertTrue(all(q.difficulty == "advanced" for q in list_questions(difficulty="advanced")))


if __name__ == "__main__":
    unittest.main()
