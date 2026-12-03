import { useEffect, useRef, useState } from "react";
import type { CourseQuestion, EvaluationReport, ReasoningRun, ReasoningStrategy, StudyAttachment } from "../types";
import { useModelSettings } from "./useModelSettings";

const DEFAULT_QUESTION = `分析下面循环是否可以直接并行化，并说明原因：

for (int i = 1; i < 256; i++) {
    a[i] = a[i - 1] + b[i];
}`;

function getErrorMessage(error: unknown) {
  return error instanceof Error ? error.message : "请求失败，请稍后重试";
}

export function useReasoningRun() {
  const modelSettings = useModelSettings();
  const [question, setQuestion] = useState(DEFAULT_QUESTION);
  const [questions, setQuestions] = useState<CourseQuestion[]>([]);
  const [questionId, setQuestionId] = useState<string | null>("dep-002");
  const [learnerAnswer, setLearnerAnswer] = useState("");
  const [attachments, setAttachments] = useState<StudyAttachment[]>([]);
  const [isPreparing, setIsPreparing] = useState(false);
  const [strategy, setStrategy] = useState<ReasoningStrategy>("structured");
  const [thinking, setThinking] = useState(true);
  const [run, setRun] = useState<ReasoningRun | null>(null);
  const [runHistory, setRunHistory] = useState<ReasoningRun[]>([]);
  const [evaluation, setEvaluation] = useState<EvaluationReport | null>(null);
  const [cursor, setCursor] = useState(0);
  const [isPlaying, setIsPlaying] = useState(false);
  const [speed, setSpeed] = useState(900);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [hint, setHint] = useState<{ level: number; content: string } | null>(null);
  const [isHintLoading, setIsHintLoading] = useState(false);
  const questionEdited = useRef(false);
  const hintRequest = useRef<AbortController | null>(null);

  useEffect(() => {
    let active = true;
    fetch("/api/v1/questions")
      .then(async (response) => {
        if (!response.ok) throw new Error(`题库加载失败：${response.status}`);
        return response.json() as Promise<CourseQuestion[]>;
      })
      .then((items) => {
        if (!active) return;
        setQuestions(items);
        const initial = items.find((item) => item.id === "dep-002");
        if (initial && !questionEdited.current) setQuestion(initial.prompt);
      })
      .catch((loadError) => {
        if (active) setError(getErrorMessage(loadError));
      });
    return () => { active = false; };
  }, []);

  useEffect(() => {
    if (!isPlaying || !run || cursor >= run.steps.length - 1) {
      if (isPlaying && run && cursor >= run.steps.length - 1) {
        setIsPlaying(false);
      }
      return;
    }
    const timer = window.setTimeout(() => setCursor((value) => value + 1), speed);
    return () => window.clearTimeout(timer);
  }, [cursor, isPlaying, run, speed]);

  async function execute() {
    if (isPreparing) return;
    if (question.trim().length < 3) {
      setError("请输入至少 3 个字符的问题");
      return;
    }
    const hasImages = attachments.some((item) => item.pages.some((page) => page.image_data_url));
    if (hasImages && !modelSettings.mainCapabilities.image_input
      && (!modelSettings.readerEnabled || !modelSettings.readerCapabilities.image_input)) {
      setError("附件中有图片。请在模型设置选择能看图的主讲模型，或启用视觉资料识别模型。也可以取消 PDF 页面图片，只提取文字。");
      return;
    }
    setIsLoading(true);
    setError(null);
    setIsPlaying(false);
    try {
      const response = await fetch("/api/v1/reasoning/runs", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          question,
          question_id: questionId,
          learner_answer: learnerAnswer || null,
          strategy,
          thinking: thinking && modelSettings.mainCapabilities.thinking,
          connection: modelSettings.main,
          vision_connection: modelSettings.readerEnabled ? modelSettings.effective(modelSettings.reader) : null,
          attachments,
        }),
      });
      const body = await response.json().catch(() => null) as ReasoningRun | { detail?: string } | null;
      if (!response.ok) {
        const detail = body && "detail" in body ? body.detail : undefined;
        throw new Error(detail || `服务返回 ${response.status}`);
      }
      setRun(body as ReasoningRun);
      setRunHistory((items) => [...items, body as ReasoningRun]);
      setEvaluation(null);
      setCursor(0);
      setHint(null);
    } catch (requestError) {
      setError(getErrorMessage(requestError));
    } finally {
      setIsLoading(false);
    }
  }

  function reset() {
    setRun(null);
    setCursor(0);
    setIsPlaying(false);
    setError(null);
    setHint(null);
    setRunHistory([]);
    setEvaluation(null);
  }

  function selectQuestion(id: string) {
    hintRequest.current?.abort();
    const selected = questions.find((item) => item.id === id);
    questionEdited.current = false;
    setQuestionId(id || null);
    if (selected) setQuestion(selected.prompt);
    if (selected) setAttachments([]);
    setLearnerAnswer("");
    reset();
  }

  function updateQuestion(value: string) {
    hintRequest.current?.abort();
    questionEdited.current = true;
    reset();
    setQuestion(value);
    setQuestionId(null);
    setLearnerAnswer("");
  }

  async function requestHint() {
    if (!questionId) return;
    const level = Math.min((hint?.level ?? 0) + 1, 3);
    hintRequest.current?.abort();
    const controller = new AbortController();
    hintRequest.current = controller;
    setIsHintLoading(true);
    try {
      const response = await fetch(`/api/v1/questions/${questionId}/hints/${level}`, {
        signal: controller.signal,
      });
      const body = await response.json() as { content?: string; detail?: string };
      if (!response.ok) throw new Error(body.detail || "提示加载失败");
      setHint({ level, content: body.content || "" });
    } catch (hintError) {
      if (!(hintError instanceof DOMException && hintError.name === "AbortError")) {
        setError(getErrorMessage(hintError));
      }
    } finally {
      if (hintRequest.current === controller) setIsHintLoading(false);
    }
  }

  async function compareRuns() {
    if (runHistory.length < 2) return;
    try {
      const response = await fetch("/api/v1/evaluations", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ run_ids: runHistory.map((item) => item.id) }),
      });
      const body = await response.json() as EvaluationReport | { detail?: string };
      if (!response.ok) {
        const detail = "detail" in body ? body.detail : undefined;
        throw new Error(typeof detail === "string" ? detail : "策略对比失败");
      }
      setEvaluation(body as EvaluationReport);
    } catch (evaluationError) {
      setError(getErrorMessage(evaluationError));
    }
  }

  const lastStep = Math.max((run?.steps.length ?? 1) - 1, 0);
  const canCompare = new Set(runHistory.map((item) => item.strategy)).size >= 2;

  function addAttachments(items: StudyAttachment[]) {
    hintRequest.current?.abort();
    questionEdited.current = true;
    if (questionId) {
      setQuestion("请结合附件，先用直观例子解释关键内容，再给出必要的推导与学习建议。");
      setLearnerAnswer("");
    }
    setQuestionId(null);
    setAttachments((previous) => [...previous, ...items]);
    reset();
  }

  function removeAttachment(id: string) {
    setAttachments((items) => items.filter((item) => item.id !== id));
    reset();
  }

  return {
    question,
    setQuestion: updateQuestion,
    questions,
    questionId,
    selectQuestion,
    learnerAnswer,
    setLearnerAnswer,
    modelSettings,
    attachments,
    addAttachments,
    removeAttachment,
    isPreparing,
    setIsPreparing,
    strategy,
    setStrategy,
    thinking,
    setThinking,
    run,
    runHistory,
    evaluation,
    canCompare,
    compareRuns,
    cursor,
    setCursor: (value: number) => setCursor(Math.min(Math.max(value, 0), lastStep)),
    isPlaying,
    setIsPlaying,
    speed,
    setSpeed,
    isLoading,
    error,
    hint,
    isHintLoading,
    requestHint,
    execute,
    reset,
  };
}
