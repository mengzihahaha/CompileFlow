import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from retrieval.retriever import tokenize


class TokenizerTests(unittest.TestCase):
    def test_chinese_domain_terms_stay_whole(self):
        terms = tokenize("随机过程的基本概念是什么")
        self.assertIn("随机过程", terms)
        self.assertNotIn("随机", terms)
        self.assertNotIn("机过", terms)

    def test_markov_chain_and_poisson_terms(self):
        self.assertIn("马尔可夫链", tokenize("马尔可夫链的平稳分布怎么求"))
        self.assertIn("泊松过程", tokenize("泊松过程的到达间隔服从什么分布"))
        self.assertIn("到达间隔", tokenize("泊松过程的到达间隔服从什么分布"))

    def test_stopwords_are_filtered(self):
        terms = tokenize("随机过程的定义是什么")
        self.assertNotIn("的", terms)
        self.assertNotIn("是", terms)
        self.assertNotIn("什么", terms)

    def test_english_identifiers_and_numbers_are_preserved(self):
        terms = tokenize("RVV 中 vsetvli 如何实现向量长度无关编程？")
        self.assertIn("rvv", terms)
        self.assertIn("vsetvli", terms)
        self.assertIn("向量长度无关", terms)

    def test_ascii_tokens_and_stopwords(self):
        terms = tokenize("数据冒险 RAW forwarding for the pipeline")
        self.assertIn("数据冒险", terms)
        self.assertIn("raw", terms)
        self.assertIn("forwarding", terms)
        self.assertIn("pipeline", terms)
        self.assertNotIn("the", terms)
        self.assertNotIn("for", terms)

    def test_single_char_math_term_survives(self):
        self.assertIn("鞅", tokenize("鞅的定义是什么"))


if __name__ == "__main__":
    unittest.main()
