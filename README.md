# LearnFlow / ReasoningFlow

面向 RISC-V 与编译原理课程的可验证推理学习平台。项目保留大创课题《RISC-V 并行编译可视化教学平台设计与实现》，探索如何把大模型讲解、课程资料、确定性学科工具和学生作答组织成可回查的学习过程。

LearnFlow 的核心分工是：**模型负责讲解，检索提供资料依据，程序核查可确定的局部，学生据此检查和修正自己的理解。** 当前题库以 RISC-V 和编译原理为首课；项目不声称已实现通用自动教学或验证任意开放式答案。

## 当前能力

- 20 道 RISC-V 与编译原理课程题目
- Direct、Structured、RAG Structured 三种推理策略
- 多服务商模型连接：DeepSeek、OpenAI、千问、Gemini、Claude、Ollama 及自定义 OpenAI 兼容接口；按模型能力配置文本、图像、结构化输出与推理选项
- PDF 文字提取、指定页面转图、笔记及图片附件；支持独立视觉识别模型配合文字主讲模型
- 公式 / Markdown / 代码显示，以及主讲、识别和格式修复调用的用量记录
- 无密钥可运行的 Mock Provider
- 本地 BM25-lite 检索：jieba 中文分词、课程领域词典、中英文停用词、英文标识符保留和标题词加权
- PDF 提取清洗：处理数学字母数字字符、常见中文断行和空白；原始页码进入引用定位
- 语料库管理：网页按主题导入 Markdown/TXT 文件夹与 PDF，预览分块，保留相对路径，支持内容去重和文件级更新
- 学习附件：短附件全文进入本次上下文；长附件按问题检索最多 8 个相关文字页/段，图像页可由视觉模型阅读
- 步骤级引用绑定，模型生成的未知引用会被过滤
- exact、contains-all、numeric-range 和保守 token 覆盖验证
- 首个不确定步骤或错误结论诊断
- 三级苏格拉底式提示
- 推理步骤回放、暂停、前进、后退和调速
- 多次运行的策略正确性、Token、延迟和引用覆盖对比
- 受限 C 循环子集的依赖分析器：读写实例、RAW/WAR/WAW、依赖距离与可并行判定
- 编译可视化视图：词法 token 流 + SVG 依赖图，作为学习平台的确定性学科工具
- 原有 C 词法分析器及 Legacy 编译 WebSocket 保留

默认内置课程有 20 道题、6 个模块和 20 个自编知识片段。运行时新增的课程、题目和语料写入 `backend/data/`，该目录不随 Git 提交。

## 架构

```text
React + TypeScript
        |
        | REST
        v
FastAPI
  |-- Courses: 课程、题目、提示
  |-- ReasoningFlow: 策略编排与结构化步骤
  |-- Retrieval: 本地知识检索与引用
  |-- Verification: 确定性答案验证与步骤诊断
  |-- Evaluation: 多策略运行对比
  |-- Analysis: 词法 token 流与循环依赖分析（确定性学科工具）
  |-- Materials: PDF 提取、页面转图与附件来源
  `-- LLM Provider: OpenAI 兼容适配 / Anthropic 原生适配 / Mock
```

用户选择的模型负责生成教学解释，本地检索提供依据，验证器负责检查能够确定判断的内容。附件提取文字、视觉模型转写和原始图片分别标注，识别结果不作为确定性验证。

## 快速启动

### 无密钥演示

```bash
docker compose -f docker-compose.dev.yml up --build
```

开发编排默认使用 `LLM_PROVIDER=mock`，打开 `http://localhost:5173` 即可体验完整流程。

### Docker 单机运行

复制 `.env.example` 为 `.env`，仅在本机 `.env` 中填写模型提供方和 Key，然后运行：

```bash
docker compose up --build -d
```

访问 `http://localhost`。`http://localhost:8000/docs` 提供 FastAPI 接口文档。语料和课程文件位于 `backend/data/`；部署前应为该目录配置备份。

### DeepSeek 模式

在根目录创建 `.env`（不要提交到 Git）：

```env
LLM_PROVIDER=deepseek
APP_ACCESS_TOKEN=
DEEPSEEK_API_KEY=
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-flash
DEEPSEEK_TIMEOUT_SECONDS=90
DEEPSEEK_MAX_TOKENS=4096
```

运行时的 API Key 只能放在本地 `.env` 或部署平台的密钥配置中，不能写进源码、示例题目、截图或 issue。网页填写的 Key 按请求使用，不进入运行记录。当前网页尚无访问令牌输入界面，设置非空 `APP_ACCESS_TOKEN` 会使网页写请求因缺少请求头而失败。

分别启动后端与前端：

```bash
cd backend
python -m pip install -r requirements.txt
uvicorn main:app --reload --env-file ../.env
```

```bash
cd frontend
npm install
npm run dev
```

访问 `http://localhost:5173`。FastAPI 文档位于 `http://localhost:8000/docs`。

## 使用流程

1. 从课程题库选择题目，或输入自定义问题。
2. 在「模型设置」选择服务商、模型并填写 Key；也可使用部署默认配置。Mock 模式无需 Key。
3. 题库题可先填写自己的初步答案，平台按该题已配置的规则反馈；自定义问题目前没有题目级验证器。
4. 选择 Direct、Structured 或 RAG 策略。
5. 若模型支持，可对 Structured / RAG 启用增强推理。
6. 运行后逐步查看公开教学解释、引用、验证和诊断。
7. 按需获取三级提示并重新思考。
8. 对同一道题运行多个策略，生成对比报告。

上传课件或截图时，在学习页「本次学习附件」添加文件。PDF 默认提取文字；需要公式排版或图表时勾选页面图片并填写页码。文字主讲模型需要配合视觉识别连接读取图片。添加附件会转为自定义问题，避免套用原题判分规则。详见[多模型与附件学习指南](docs/model-access.md)。

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | 健康检查 |
| GET | `/api/v1/courses` | 课程目录 |
| GET | `/api/v1/questions` | 公开题目列表，不泄露答案 |
| GET | `/api/v1/questions/{id}` | 题目详情 |
| GET | `/api/v1/questions/{id}/hints/{level}` | 获取 1-3 级提示 |
| POST | `/api/v1/reasoning/runs` | 创建推理运行 |
| GET | `/api/v1/reasoning/runs` | 最近运行 |
| GET | `/api/v1/reasoning/runs/{id}` | 获取运行结果 |
| POST | `/api/v1/evaluations` | 比较多个运行 |
| GET | `/api/v1/corpus` | 列出语料主题与片段 |
| POST | `/api/v1/corpus/documents` | 新增语料主题 |
| POST | `/api/v1/corpus/chunks` | 新增知识片段 |
| DELETE | `/api/v1/corpus/chunks/{id}` | 删除知识片段 |
| DELETE | `/api/v1/corpus/documents/{id}` | 删除主题及其片段 |
| POST | `/api/v1/corpus/import/preview` | 预览多文件导入 |
| POST | `/api/v1/corpus/import/commit` | 确认多文件导入 |
| DELETE | `/api/v1/corpus/files/{id}` | 删除文件及其片段 |
| GET | `/api/v1/models/catalog` | 服务商预设与保守能力配置，不返回 Key |
| POST | `/api/v1/models/test` | 测试文字连接（会产生少量用量） |
| POST | `/api/v1/models/list` | 获取账户模型列表 |
| POST | `/api/v1/materials/prepare` | Multipart 上传附件、提取文字和选定页面图片 |
| POST | `/api/v1/analysis/lex` | 词法分析，返回 token 流 |
| POST | `/api/v1/analysis/dependency` | 循环依赖分析，返回依赖边与可并行判定 |
| WS | `/ws/compile` | Legacy 词法分析步骤协议 |

创建运行示例：

```json
{
  "question_id": "dep-002",
  "question": "分析循环携带依赖距离并判断能否并行化。",
  "learner_answer": "我认为可以直接并行。",
  "strategy": "rag_structured",
  "thinking": true
}
```

## 测试

```bash
# 后端测试（含原有功能、多模型、附件及密钥边界）
cd backend
python -m unittest discover -s tests -p "test_*.py"
```

### 复现实验（在项目根目录运行）

```bash
PYTHONHASHSEED=0 python experiments/复现实验.py
python experiments/请求追踪.py --check
python experiments/教学决策回放.py --check
python experiments/检索优化验证.py --check
```

```bash
# 根目录独立题库测试（5 项，需把 backend 加入导入路径）
PYTHONPATH=backend python -m unittest discover -s tests -p "test_*.py"
```

```bash
cd frontend
npm run lint
npm run build
```

测试覆盖题库、课程/语料导入、中文分词、PDF 清洗与附件筛选、模型协议、API、推理编排、引用过滤、答案验证、步骤诊断和策略评测。

## 目录

```text
backend/
  courses/       课程和题库
  evaluation/    策略评测
  llm/           多服务商适配、能力预设与连接接口
  materials/     附件提取、页面转图与视觉识别编排
  reasoning/     推理模型、策略编排和运行存储
  retrieval/     内置资料和本地检索
  verification/  答案验证和步骤诊断
  parallel/      循环依赖分析（受限子集）
  engine/        Legacy 编译领域实现
frontend/src/
  components/reasoning/     推理学习工作区
  components/visualizers/   编译可视化（依赖图）
  components/models/        模型设置与连接测试
  hooks/                    运行和课程状态
  types/                    前后端数据契约
experiments/
                  复现脚本与确定性记录
docs/figures/     核心架构图与界面截图
```

## 当前边界

- 运行记录保存在进程内，服务重启后清空。
- 内置检索语料是自编教学摘要，不替代官方规范。
- Mock Provider 用于无密钥演示，不代表真实模型能力。
- 答案验证仅对有限题型做确定性或保守判断，`unknown` 不等于错误。
- 自定义问题尚无题目级参考答案、验证器和预设提示；自定义题 RAG 搜索全库，带附件时以附件为资料范围。
- 原始 DeepSeek `reasoning_content` 不在界面展示。
- 依赖分析器仅支持单个规范 for 循环、单位步长、一维仿射下标；多级循环与多维下标返回 `supported=false`。
- Legacy `/ws/compile` 与 `engine/lexer.py` 保留用于已有词法分析演示，不属于当前 ReasoningFlow 主链路。
- 模型能力标记来自预设或用户声明，文字连接测试不证明看图能力；多服务商适配经过模拟协议测试，真实可用性取决于各自 Key、权限、地域和模型版本。
- 本次学习附件保留在当前页面；运行记录只保存材料摘要与所用引文，不保存 Key 或图片原件。持久化的用户学习空间仍属后续工作。
- 每次最多 5 个附件、6 页图片；单文件 12 MB，PDF 最多 80 页。文字与转写均有限额，并在处理说明中标注。
- 当前学习请求仍整段返回；音频、视频、原生 PDF 直传及自动工具调用尚未启用。
- 语料检索使用词项匹配而非向量语义检索；jieba 领域词典改善专业词切分，但固定的 12 条种子查询对照未显示总体 Top-3/Top-4 命中提升，口语同义表达仍是已知局限。

## 开源与安全

- 原创项目代码按仓库根目录 `LICENSE` 中的 MIT 许可证发布；第三方依赖、服务商名称及单独标注的材料仍适用各自许可。
- 开发版适用于本机或受信任的小范围演示。当前尚无用户账户和多租户隔离；不要把开放写入接口、服务器模型 Key 或个人语料直接暴露给不受信任的公网用户。面向公网多人服务前，需要先增加身份认证、访问控制、限流和数据隔离。
- API Key 和访问令牌必须由部署者自行配置，仓库中的 `.env.example` 只含空占位值。
- 贡献和复现说明见 [`CONTRIBUTING.md`](CONTRIBUTING.md)；引用软件请见 [`CITATION.cff`](CITATION.cff)。

## 文档

- 使用手册：[LaTeX 源码](docs/manual.tex) · [网页版文字稿](docs/manual.md)
- 核心架构图：[Draw.io 源文件](docs/figures/讲解与验证架构.drawio) · [SVG](docs/figures/讲解与验证架构.svg)
- [多模型与附件学习指南](docs/model-access.md)
- [架构说明](docs/architecture.md) · [用户指南](docs/user-guide.md) · [语料管理说明](docs/语料管理说明.md)
- [更新记录](CHANGELOG.md) · [贡献指南](CONTRIBUTING.md) · [安全说明](SECURITY.md)

## 后续扩展

- PostgreSQL/pgvector 持久化
- 导入官方 RISC-V 规范并提供页码级引用
- GCC/LLVM/RISC-V 工具沙箱验证
- 用户账户、学习进度和错题本
- 更严格的评测集与人工标注
- SSE 流式运行事件
