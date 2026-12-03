# LearnFlow / ReasoningFlow 架构

## 分层

```text
LearnFlow UI
  |-- 课程与问题选择
  |-- 学习者答案
  |-- 推理步骤回放
  |-- 引用、验证、诊断、提示
  `-- 策略对比
          |
          v
ReasoningFlow API
  |-- Strategy Orchestrator
  |-- LLM Provider（多种 OpenAI 兼容接口 / Anthropic 原生接口 / Mock）
  |-- Materials（PDF 提取清洗 / 页面转图 / 视觉识别 / 附件相关页选择）
  |-- Retrieval
  |-- Verification
  |-- Evaluation
  `-- Run Store
          |
          v
RISC-V / Compiler Course Domain
```

## 推理运行

```text
RunRequest
  -> 选择 Direct / Structured / RAG Structured
  -> 按前端连接或部署默认选择 Provider
   -> 附件先提取并清洗文字；长材料按问题选择相关页；图片直读或由独立识别模型转写
  -> 调用主讲模型，按能力选择结构化输出与推理参数
  -> 校验结构化 JSON
  -> 过滤未知引用 ID
  -> 使用题目规则验证答案
  -> 定位不确定步骤或错误结论
  -> 保存 ReasoningRun
```

Direct 关闭 Thinking Mode 并生成单个结论步骤。Structured 生成 2-6 个公开教学步骤。RAG Structured 先检索本地语料，再把可用引用 ID 交给模型。

## 资料处理与检索

- 持久语料按“主题 → 来源文件 → 片段”保存，记录相对路径、内容哈希、章节定位及 PDF 原始页码；预览阶段不写盘，提交时按路径和哈希识别重复/更新。
- Markdown/TXT 按标题、段落与长度切片；PDF 经 pypdf 提取后将数学字母数字规范化、合并常见行内断行，并保留页码；页面图片由 pypdfium2 渲染。
- 检索使用 BM25-lite：jieba 中文精确分词、课程专业词典、中英文停用词过滤；英文标识符和数字由正则保留，locator 标题额外计入词频。
- 题库题按课程模块关联的 source_ids 限定语料主题；自定义题搜索全库。语料库最多提供 Top-4 正分片段。
- 学习附件是单次请求的显式资料范围，不混入全局语料。文字不超过 8 页/段时全文使用；更长材料按问题相关性筛选最多 8 个正分页面，无命中则取开头至多 8 页。选定图像页独立保留。
- Jieba/专业词典消融在固定 12 条人工查询上的 Top-3/Top-4 未显示总体提升；因此该实现是可复现的工程选择，召回质量仍需扩充查询集评估。

## 数据边界

- `reasoning_content` 只用于记录模型是否启用了内部推理，不返回原始内容。
- 公开题目 DTO 不包含参考答案、Rubric 或完整提示。
- 引用只能来自本次检索和附件生成的白名单 ID；提取文字、图片和模型转写分别标注。
- 验证器的 `fail` 表示规则不满足，`unknown` 表示证据不足。
- 题库题调用已配置的验证器和提示；自定义问题没有题目级验证规则/预设提示，且当前普通自定义问题的 learner_answer 尚未进入生成消息。
- `APP_ACCESS_TOKEN` 未配置时不启用额外访问令牌；配置后，写接口要求 `X-Access-Token`。当前网页没有登录/令牌输入流程，非空令牌配置不能直接保护网页写请求。
- 运行存储目前是容量为 200 的进程内 FIFO。
- 连接 Key 为请求级 SecretStr，不进入运行记录或错误响应；不把默认服务商的 Key 转发到另一个接口地址。
- 附件原图仅用于本次调用，运行只保存处理摘要及引用内容。当前并未实现多用户持久化学习空间。

## Legacy

`/ws/compile` 和 `backend/engine/lexer.py` 保留用于已有词法分析演示，不参与 ReasoningFlow 请求。当前网页的编译可视化改用 REST 接口 `/api/v1/analysis/*`（见 `backend/parallel/dependency_graph.py`）。

## 部署

```text
Browser -> Vite/nginx -> FastAPI -> 用户选定的模型 API
                              |-> local retrieval
                              `-> deterministic validators
```

开发编排默认使用 Mock Provider。可通过环境配置或网页模型设置选择 DeepSeek、OpenAI、千问、Gemini、Anthropic、Ollama、Mock 或自定义 OpenAI 兼容连接。真实服务可用性、模型能力和费用由账号及服务商决定。

模型能力配置、API 和附件限制见 [model-access.md](model-access.md)。归档论文实验对应当时版本；本轮接入层修改不覆盖原始实验记录。回归测试与协议测试不等同于真实模型效果评测。
