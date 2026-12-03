import { useCallback, useEffect, useState } from "react";
import type { Course, CourseModule, CourseQuestion, Question } from "../types";

function getErrorMessage(error: unknown) {
  return error instanceof Error ? error.message : "请求失败，请稍后重试";
}

function authHeaders(withBody: boolean) {
  const headers: Record<string, string> = {};
  if (withBody) headers["Content-Type"] = "application/json";
  return headers;
}

export function useCourses() {
  const [courses, setCourses] = useState<Course[]>([]);
  const [questions, setQuestions] = useState<CourseQuestion[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);

  function clearNotice() {
    setNotice(null);
  }

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [coursesRes, questionsRes] = await Promise.all([
        fetch("/api/v1/courses"),
        fetch("/api/v1/questions"),
      ]);
      if (!coursesRes.ok || !questionsRes.ok) throw new Error("加载课程失败");
      setCourses((await coursesRes.json()) as Course[]);
      setQuestions((await questionsRes.json()) as CourseQuestion[]);
    } catch (loadError) {
      setError(getErrorMessage(loadError));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  async function mutate(action: () => Promise<void>, message: string) {
    setBusy(true);
    setError(null);
    try {
      await action();
      await refresh();
      setNotice(message);
    } catch (actionError) {
      setError(getErrorMessage(actionError));
      throw actionError;
    } finally {
      setBusy(false);
    }
  }

  async function addCourse(course: Course) {
    await mutate(async () => {
      const response = await fetch("/api/v1/courses", {
        method: "POST",
        headers: authHeaders(true),
        body: JSON.stringify(course),
      });
      const body = await response.json().catch(() => null);
      if (!response.ok) throw new Error(body?.detail || `新建课程失败：${response.status}`);
    }, `已新增课程「${course.title}」`);
  }

  async function addModule(courseId: string, module: CourseModule) {
    await mutate(async () => {
      const response = await fetch(`/api/v1/courses/${encodeURIComponent(courseId)}/modules`, {
        method: "POST",
        headers: authHeaders(true),
        body: JSON.stringify(module),
      });
      const body = await response.json().catch(() => null);
      if (!response.ok) throw new Error(body?.detail || `新增模块失败：${response.status}`);
    }, `已为课程新增模块「${module.title}」`);
  }

  async function addQuestion(question: Question) {
    await mutate(async () => {
      const response = await fetch("/api/v1/questions", {
        method: "POST",
        headers: authHeaders(true),
        body: JSON.stringify(question),
      });
      const body = await response.json().catch(() => null);
      if (!response.ok) throw new Error(body?.detail || `新增题目失败：${response.status}`);
    }, `已新增题目「${question.title}」`);
  }

  async function removeCourse(id: string) {
    await mutate(async () => {
      const response = await fetch(`/api/v1/courses/${encodeURIComponent(id)}`, {
        method: "DELETE",
        headers: authHeaders(false),
      });
      const body = await response.json().catch(() => null);
      if (!response.ok) throw new Error(body?.detail || `删除课程失败：${response.status}`);
    }, "已删除课程");
  }

  async function removeQuestion(id: string) {
    await mutate(async () => {
      const response = await fetch(`/api/v1/questions/${encodeURIComponent(id)}`, {
        method: "DELETE",
        headers: authHeaders(false),
      });
      const body = await response.json().catch(() => null);
      if (!response.ok) throw new Error(body?.detail || `删除题目失败：${response.status}`);
    }, "已删除题目");
  }

  return {
    courses,
    questions,
    loading,
    error,
    busy,
    notice,
    clearNotice,
    refresh,
    addCourse,
    addModule,
    addQuestion,
    removeCourse,
    removeQuestion,
  };
}
