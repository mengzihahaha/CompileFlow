import { useMemo, useState } from "react";
import { useCourses } from "../../hooks/useCourses";
import type { Course, CourseModule, Question } from "../../types";
import "./CourseManager.css";

interface CourseForm {
  id: string;
  title: string;
  description: string;
  moduleId: string;
  moduleTitle: string;
  moduleDescription: string;
  moduleSources: string;
}

interface QuestionForm {
  module: string;
  id: string;
  title: string;
  prompt: string;
  kind: string;
  difficulty: string;
  tags: string;
  reference: string;
  rubric: string;
  hint1: string;
  hint2: string;
  hint3: string;
  sources: string;
  useValidator: boolean;
  validatorKind: string;
  validatorExpected: string;
  validatorMin: string;
  validatorMax: string;
}

const EMPTY_COURSE: CourseForm = {
  id: "", title: "", description: "", moduleId: "", moduleTitle: "",
  moduleDescription: "", moduleSources: "",
};

const EMPTY_QUESTION: QuestionForm = {
  module: "", id: "", title: "", prompt: "", kind: "short_answer",
  difficulty: "beginner", tags: "", reference: "", rubric: "",
  hint1: "", hint2: "", hint3: "", sources: "",
  useValidator: false, validatorKind: "contains_all",
  validatorExpected: "", validatorMin: "", validatorMax: "",
};

function splitList(text: string): string[] {
  return text.split(/[,，]/).map((item) => item.trim()).filter(Boolean);
}

function parseRubric(text: string): { criterion: string; points: number }[] {
  const items: { criterion: string; points: number }[] = [];
  for (const line of text.split("\n")) {
    const trimmed = line.trim();
    if (!trimmed) continue;
    const parts = trimmed.split(/[:：=]/);
    if (parts.length < 2) continue;
    const points = Number(parts[parts.length - 1].trim());
    if (!Number.isFinite(points)) continue;
    items.push({ criterion: parts.slice(0, -1).join(":").trim(), points });
  }
  return items;
}

interface ConfirmDelete {
  kind: "course" | "question";
  id: string;
  label: string;
}

export default function CourseManager() {
  const store = useCourses();
  const [courseForm, setCourseForm] = useState<CourseForm>(EMPTY_COURSE);
  const [questionForm, setQuestionForm] = useState<QuestionForm>(EMPTY_QUESTION);
  const [confirmDelete, setConfirmDelete] = useState<ConfirmDelete | null>(null);

  const allModules = useMemo(
    () => store.courses.flatMap((course) => course.modules),
    [store.courses],
  );

  const questionsByModule = (moduleId: string) =>
    store.questions.filter((question) => question.module === moduleId);

  async function submitCourse(event: React.FormEvent) {
    event.preventDefault();
    const module: CourseModule = {
      id: courseForm.moduleId,
      title: courseForm.moduleTitle,
      description: courseForm.moduleDescription,
      source_ids: splitList(courseForm.moduleSources),
    };
    const course: Course = {
      id: courseForm.id,
      title: courseForm.title,
      description: courseForm.description,
      modules: [module],
      question_count: 0,
    };
    try {
      await store.addCourse(course);
      setCourseForm(EMPTY_COURSE);
    } catch {
      /* 错误已在 hook 中记录 */
    }
  }

  async function submitQuestion(event: React.FormEvent) {
    event.preventDefault();
    const hints = [questionForm.hint1, questionForm.hint2, questionForm.hint3] as [string, string, string];
    let validator: Question["validator"] = null;
    if (questionForm.useValidator) {
      if (questionForm.validatorKind === "numeric_range") {
        validator = {
          kind: "numeric_range",
          minimum: questionForm.validatorMin ? Number(questionForm.validatorMin) : null,
          maximum: questionForm.validatorMax ? Number(questionForm.validatorMax) : null,
        };
      } else {
        validator = {
          kind: questionForm.validatorKind as "exact" | "contains_all",
          expected: splitList(questionForm.validatorExpected),
        };
      }
    }
    const question: Question = {
      id: questionForm.id,
      module: questionForm.module,
      title: questionForm.title,
      prompt: questionForm.prompt,
      kind: questionForm.kind as Question["kind"],
      difficulty: questionForm.difficulty as Question["difficulty"],
      knowledge_tags: splitList(questionForm.tags),
      reference_answer: questionForm.reference,
      rubric: parseRubric(questionForm.rubric),
      hints,
      source_ids: splitList(questionForm.sources),
      validator,
    };
    try {
      await store.addQuestion(question);
      setQuestionForm(EMPTY_QUESTION);
    } catch {
      /* 错误已在 hook 中记录 */
    }
  }

  async function doRemoveCourse(id: string) {
    await store.removeCourse(id);
    setConfirmDelete(null);
  }

  async function doRemoveQuestion(id: string) {
    await store.removeQuestion(id);
    setConfirmDelete(null);
  }

  return (
    <main className="course-manager">
      <header className="course-header">
        <div className="eyebrow">COURSE MANAGEMENT</div>
        <h2>课程管理</h2>
        <p>新建课程、模块和题目，让它们关联语料主题，形成可学习的学习计划。</p>
      </header>

      {store.error && <div className="course-error">{store.error}</div>}
      {store.notice && (
        <div className="course-notice">
          <span>{store.notice}</span>
          <button onClick={store.clearNotice} aria-label="关闭">×</button>
        </div>
      )}

      <section className="course-forms">
        <form className="course-form" onSubmit={submitCourse}>
          <h3>新建课程</h3>
          <label>课程编号<input value={courseForm.id} onChange={(e) => setCourseForm({ ...courseForm, id: e.target.value })} placeholder="如 stochastic（小写字母、数字、短横线）" pattern="[a-z0-9-]+" title="只能使用小写字母、数字和短横线" required /></label>
          <label>课程标题<input value={courseForm.title} onChange={(e) => setCourseForm({ ...courseForm, title: e.target.value })} placeholder="如 随机过程" required /></label>
          <label>课程说明<input value={courseForm.description} onChange={(e) => setCourseForm({ ...courseForm, description: e.target.value })} placeholder="一句话描述这门课" required /></label>
          <h4>首个模块</h4>
          <label>模块编号<input value={courseForm.moduleId} onChange={(e) => setCourseForm({ ...courseForm, moduleId: e.target.value })} placeholder="如 markov（小写字母、数字、短横线或下划线）" pattern="[a-z0-9_-]+" title="只能使用小写字母、数字、短横线和下划线" required /></label>
          <label>模块标题<input value={courseForm.moduleTitle} onChange={(e) => setCourseForm({ ...courseForm, moduleTitle: e.target.value })} placeholder="如 马尔可夫链" required /></label>
          <label>模块说明<input value={courseForm.moduleDescription} onChange={(e) => setCourseForm({ ...courseForm, moduleDescription: e.target.value })} placeholder="一句话" required /></label>
          <label>关联语料主题（逗号分隔）<input value={courseForm.moduleSources} onChange={(e) => setCourseForm({ ...courseForm, moduleSources: e.target.value })} placeholder="如 random-process" /></label>
          <button type="submit" disabled={store.busy}>新建课程</button>
        </form>

        <form className="course-form course-form-question" onSubmit={submitQuestion}>
          <h3>新建题目</h3>
          <label>
            所属模块
            <select value={questionForm.module} onChange={(e) => setQuestionForm({ ...questionForm, module: e.target.value })} required>
              <option value="">请选择模块</option>
              {allModules.map((module) => (
                <option key={module.id} value={module.id}>{module.title}（{module.id}）</option>
              ))}
            </select>
          </label>
          <label>题目编号<input value={questionForm.id} onChange={(e) => setQuestionForm({ ...questionForm, id: e.target.value })} placeholder="如 markov-001（小写字母、数字、短横线）" pattern="[a-z0-9-]+" title="只能使用小写字母、数字和短横线" required /></label>
          <label>标题<input value={questionForm.title} onChange={(e) => setQuestionForm({ ...questionForm, title: e.target.value })} placeholder="如 马尔可夫性质" required /></label>
          <label>题干<textarea value={questionForm.prompt} onChange={(e) => setQuestionForm({ ...questionForm, prompt: e.target.value })} rows={3} required /></label>
          <div className="course-form-row">
            <label>题型
              <select value={questionForm.kind} onChange={(e) => setQuestionForm({ ...questionForm, kind: e.target.value })}>
                <option value="short_answer">简答</option>
                <option value="analysis">分析</option>
                <option value="multiple_choice">选择</option>
                <option value="coding">编程</option>
              </select>
            </label>
            <label>难度
              <select value={questionForm.difficulty} onChange={(e) => setQuestionForm({ ...questionForm, difficulty: e.target.value })}>
                <option value="beginner">入门</option>
                <option value="intermediate">进阶</option>
                <option value="advanced">高级</option>
              </select>
            </label>
          </div>
          <label>知识标签（逗号分隔）<input value={questionForm.tags} onChange={(e) => setQuestionForm({ ...questionForm, tags: e.target.value })} placeholder="如 markov, memoryless" required /></label>
          <label>参考答案<textarea value={questionForm.reference} onChange={(e) => setQuestionForm({ ...questionForm, reference: e.target.value })} rows={2} required /></label>
          <label>评分细则（每行「准则:分数」，总分 10）<textarea value={questionForm.rubric} onChange={(e) => setQuestionForm({ ...questionForm, rubric: e.target.value })} rows={2} placeholder={"识别依赖:3\n距离正确:3"} required /></label>
          <label>提示 1<input value={questionForm.hint1} onChange={(e) => setQuestionForm({ ...questionForm, hint1: e.target.value })} required /></label>
          <label>提示 2<input value={questionForm.hint2} onChange={(e) => setQuestionForm({ ...questionForm, hint2: e.target.value })} required /></label>
          <label>提示 3<input value={questionForm.hint3} onChange={(e) => setQuestionForm({ ...questionForm, hint3: e.target.value })} required /></label>
          <label>教材索引（逗号分隔）<input value={questionForm.sources} onChange={(e) => setQuestionForm({ ...questionForm, sources: e.target.value })} placeholder="如 book-1" required /></label>
          <label className="course-check">
            <input type="checkbox" checked={questionForm.useValidator} onChange={(e) => setQuestionForm({ ...questionForm, useValidator: e.target.checked })} />
            启用验证规则
          </label>
          {questionForm.useValidator && (
            <>
              <label>验证方式
                <select value={questionForm.validatorKind} onChange={(e) => setQuestionForm({ ...questionForm, validatorKind: e.target.value })}>
                  <option value="contains_all">包含关键词</option>
                  <option value="exact">完全匹配</option>
                  <option value="numeric_range">数值范围</option>
                </select>
              </label>
              {questionForm.validatorKind === "numeric_range" ? (
                <div className="course-form-row">
                  <label>最小值<input value={questionForm.validatorMin} onChange={(e) => setQuestionForm({ ...questionForm, validatorMin: e.target.value })} /></label>
                  <label>最大值<input value={questionForm.validatorMax} onChange={(e) => setQuestionForm({ ...questionForm, validatorMax: e.target.value })} /></label>
                </div>
              ) : (
                <label>关键词（逗号分隔）<input value={questionForm.validatorExpected} onChange={(e) => setQuestionForm({ ...questionForm, validatorExpected: e.target.value })} placeholder="如 RAW, 距离" /></label>
              )}
            </>
          )}
          <button type="submit" disabled={store.busy}>新建题目</button>
        </form>
      </section>

      <section className="course-list">
        {store.loading ? (
          <p className="course-loading">加载中……</p>
        ) : (
          store.courses.map((course) => (
            <article className="course-card" key={course.id}>
              <div className="course-card-head">
                <div>
                  <strong>{course.title}</strong>
                  <span className="course-card-id">{course.id}</span>
                  <small>{course.description}</small>
                </div>
                {confirmDelete?.kind === "course" && confirmDelete.id === course.id ? (
                  <span className="course-confirm">
                    <span>删除「{course.title}」及其 {course.question_count} 道题？</span>
                    <button onClick={() => doRemoveCourse(course.id)} disabled={store.busy}>确定</button>
                    <button onClick={() => setConfirmDelete(null)}>取消</button>
                  </span>
                ) : (
                  <button className="course-delete" onClick={() => setConfirmDelete({ kind: "course", id: course.id, label: course.title })} disabled={store.busy}>删除课程</button>
                )}
              </div>
              {course.modules.map((module) => (
                <div className="course-module" key={module.id}>
                  <div className="course-module-head">
                    <span className="course-module-title">{module.title}</span>
                    <span className="course-module-sources">语料：{module.source_ids.join(", ") || "无"}</span>
                  </div>
                  {questionsByModule(module.id).length === 0 ? (
                    <p className="course-empty">暂无题目</p>
                  ) : (
                    <ul className="course-questions">
                      {questionsByModule(module.id).map((question) => (
                        <li key={question.id}>
                          <span>{question.title}</span>
                          {confirmDelete?.kind === "question" && confirmDelete.id === question.id ? (
                            <span className="course-confirm">
                              <span>删除？</span>
                              <button onClick={() => doRemoveQuestion(question.id)} disabled={store.busy}>确定</button>
                              <button onClick={() => setConfirmDelete(null)}>取消</button>
                            </span>
                          ) : (
                            <button className="course-delete" onClick={() => setConfirmDelete({ kind: "question", id: question.id, label: question.title })} disabled={store.busy}>删除</button>
                          )}
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              ))}
            </article>
          ))
        )}
      </section>
    </main>
  );
}
