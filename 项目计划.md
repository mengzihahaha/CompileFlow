# RISC-V 并行编译可视化教学平台

## 一、项目概述

### 1.1 项目定位

面向高校编译原理、体系结构课程的 Web 交互式教学平台。以**逐步动画**方式展示编译器从源代码到 RISC-V 并行指令的全过程，核心聚焦于**并行编译**——依赖分析、循环变换、自动向量化、多核并行化、指令调度与流水线。

### 1.2 核心价值

| 维度 | 说明 |
|------|------|
| **教学** | 填补编译器课"只讲顺序、不讲并行"的空白，替代静态 PPT，16 周课程每阶段可演示 |
| **产业** | RISC-V 人才缺口巨大，本平台面向芯片/编译器方向人才培养 |
| **竞赛** | 支持一生一芯、集成电路创新创业大赛等 RISC-V 相关实训 |
| **学术** | 可发表教学类论文（计算机教育、IEEE TALE 等） |

### 1.3 技术栈

| 层次 | 选型 | 理由 |
|------|------|------|
| 后端 | Python 3.11 + FastAPI | 原生 WebSocket 支持，异步友好，科学计算生态丰富 |
| 前端 | React 18 + TypeScript + Vite | 组件化开发，复杂交互状态管理 |
| 可视化 | d3.js | 最灵活的 SVG 可视化库，适合自定义图/树/动画 |
| 深度学习 | PyTorch + Transformers | 代码分析、AST 嵌入、并行化建议 |
| LLM | httpx 异步客户端 | 抽象接口层，支持 OpenAI / DeepSeek / Ollama 可切换 |
| 部署 | Docker Compose（nginx + Python） | 跨平台一键部署，教学环境免配置 |

---

## 二、系统总体架构

```
┌──────────────────────────────────────────────────────────┐
│                    Docker Compose                         │
│                                                           │
│  ┌─────────────────────────┐   ┌────────────────────────┐│
│  │    Backend (FastAPI)     │   │   Frontend (React+TS)   ││
│  │                         │   │                        ││
│  │ ┌─────────────────────┐ │   │ ┌────────────────────┐ ││
│  │ │ 编译前端 (Lex→Sem)   │ │   │ │ CodeEditor        │ ││
│  │ └─────────────────────┘ │   │ │ SamplePicker      │ ││
│  │ ┌─────────────────────┐ │   │ └────────────────────┘ ││
│  │ │ 并行分析 (依赖/变换)  │ │WS │ ┌────────────────────┐ ││
│  │ └─────────────────────┘ │═══╪══│ │ PlaybackBar       │ ││
│  │ ┌─────────────────────┐ │   │ └────────────────────┘ ││
│  │ │ 并行代码生成          │ │   │ ┌────────────────────┐ ││
│  │ │ (向量化/多核/RVV)    │ │   │ │ VisualizerPanels   │ ││
│  │ └─────────────────────┘ │   │ │ ├─ LL/AST Viewer   │ ││
│  │ ┌─────────────────────┐ │   │ │ ├─ DepGraph        │ ││
│  │ │ 后端调度 (流水线/DAG) │ │   │ │ ├─ LoopTransform   │ ││
│  │ └─────────────────────┘ │   │ │ ├─ Vectorization   │ ││
│  │ ┌─────────────────────┐ │   │ │ ├─ Parallelization │ ││
│  │ │ LLM 抽象层           │ │   │ │ ├─ RISC-Pipeline   │ ││
│  │ └─────────────────────┘ │   │ │ ├─ DAG Scheduler   │ ││
│  │ ┌─────────────────────┐ │   │ │ └─ RegisterAlloc   │ ││
│  │ │ DL 分析模块           │ │   │ └────────────────────┘ ││
│  │ └─────────────────────┘ │   └────────────────────────┘│
│  └─────────────────────────┘                              │
└──────────────────────────────────────────────────────────┘
```

### 数据流设计

```
用户输入源码
     │
     ▼
[编译前端] ──Token[], AST, SymbolTable──▶ 状态快照
                                              │
                                              ▼
[并行分析] 依赖图(DG) ←─ GCD/Banerjee测试 ── 循环识别
     │
     ├──▶ [向量化流水线] ──▶ RISC-V RVV 汇编
     │
     ├──▶ [多核并行化] ──▶ 带 OpenMP 标注的并行代码
     │
     └──▶ [DAG 依赖图] ──▶ 表调度决策序列
                              │
                              ▼
[RISC-V 后端] ──▶ 伪汇编 + 流水线推演 + 寄存器分配
```

### WebSocket 消息协议

**请求（Client → Server）:**
```json
{
  "cmd": "compile" | "step" | "play" | "pause" | "reset" | "jump",
  "source": "int main() { ... }",
  "phase": "lexer" | "parser" | ... | "pipeline",
  "speed": 200
}
```

**响应（Server → Client）:**
```json
{
  "phase": "vectorize",
  "step": 17,
  "total_steps": 45,
  "data": {
    "current": { ... },
    "history": [ ... ],
    "type": "step_update" | "phase_done" | "error"
  }
}
```

---

## 三、模块详细设计

### 模块 1：编译前端（P0）

| 子功能 | 输入 | 输出 | 可视化方式 |
|--------|------|------|-----------|
| 词法分析（LL） | 源码字符串 | Token[] | 双缓冲动画，字符指针移动，Token 逐个点亮 |
| 正则→NFA | 正则表达式 | NFA 状态图 | Thompson 构造法逐步派生 |
| NFA→DFA | NFA | DFA 状态图 | 子集构造 ε-closure 计算过程，状态合并动画 |
| DFA 最小化 | DFA | 最小化 DFA | Hopcroft 分区逐轮分裂 |
| LL(1) 语法分析 | Token[] + LL(1) 文法 | 分析步骤序列 | 预测分析表 + 分析栈 + 输入缓冲区三者联动 |
| LR(0)/SLR(1) | Token[] + LR 文法 | 移进-归约步骤 | 状态栈 + 符号栈并行变化，ATT 表格高亮 |
| 属性文法 | AST | 属性依赖图 | 综合属性上游（绿色）、继承属性下传（蓝色） |
| 语义栈 | LR 分析步骤 | 属性值栈 | 语义栈与符号栈并行联动 |
| 符号表 | 声明语句 | 符号表 + 作用域链 | 散列表桶可视化，作用域 push/pop 动画 |

**数据类型：**
```python
@dataclass
class Token:
    kind: str       # KEYWORD | IDENTIFIER | NUMBER | STRING | OPERATOR | DELIMITER | EOF
    value: str
    line: int
    col: int

@dataclass
class ASTNode:
    kind: str       # Program | FunctionDecl | Block | IfStmt | WhileStmt | ForStmt
                    # AssignExpr | BinaryExpr | UnaryExpr | CallExpr | VarDecl
                    # Number | Identifier | ...
    value: str | None
    children: list['ASTNode']
    attributes: dict  # 属性文法存放，如 type, place, code 等

@dataclass
class SymbolEntry:
    name: str
    kind: str       # variable | function | parameter
    type: str       # int | float | char | array(n, T) | T -> T
    scope_level: int
    attributes: dict
```

---

### 模块 2：依赖分析（P0 — 并行编译核心入口）

| 子功能 | 说明 | 可视化 |
|--------|------|--------|
| 循环识别 | AST 遍历提取 `for`/`while` 循环体 | 源码高亮循环边界 |
| 数组下标分析 | 提取数组访问表达式 `a[f(i)]` | 下标函数展示 |
| GCD 测试 | 判断两个下标函数是否存在依赖 | 数学推导过程逐步展示（d = gcd(a,b)，检查 d|c） |
| Banerjee 测试 | 实值不等式范围判断 | 上限/下限计算过程，不等式成立条件推导 |
| 依赖分类 | 分类：Flow(RAW) / Anti(WAR) / Output(WAW) / Input(无依赖) | 彩色有向边标注依赖类型 |
| 依赖图构建 | 以数组访问为节点构建依赖 DAG | d3.js 力导向图，节点/边逐步添加 |

**状态生成器设计：**
```python
def dependency_analyzer(ast: ASTNode) -> Generator[DependencyStep]:
    loops = extract_loops(ast)
    for loop in loops:
        accesses = extract_array_accesses(loop)
        yield DependencyStep(type="loop_detected", loop=loop, accesses=accesses)

        for i, a1 in enumerate(accesses):
            for a2 in accesses[i:]:
                result = gcd_test(a1.subscript, a2.subscript)
                yield DependencyStep(type="gcd_test", a1=a1, a2=a2, result=result)
                if result.inconclusive:
                    result2 = banerjee_test(a1.subscript, a2.subscript)
                    yield DependencyStep(type="banerjee_test", result=result2)
```

---

### 模块 3：循环变换（P0）

| 变换 | 说明 | 可视化 |
|------|------|--------|
| 循环交换 | 交换内外层循环顺序 | 矩阵访问模式动画对比（变换前行遍历/列遍历差异） |
| 循环分布 | 一个循环拆成多个顺序循环 | 循环体拆解动画 |
| 循环融合 | 多个兼容循环合并 | 反向分布，两个循环合二为一 |
| 循环分块 | 大循环切成若干 tile | 二维矩阵色块划分动画，展示 cache 命中率变化示意 |
| 循环倾斜 | 修改迭代空间形状 | 波前可视化 |
| 循环展开 | 复制循环体，减少分支 | 源码展开前后并排对比 |

**交互设计：**
- 学生选中一段循环代码
- 右侧展示当前迭代空间（矩阵网格）
- 点击变换名称，动画展示变换前后差异
- 可撤销、可组合变换

---

### 模块 4：标量→向量化（P0）

| 子功能 | 说明 |
|--------|------|
| 向量化判据 | 检查循环：无循环携带依赖 + 连续内存访问 + 简单控制流 |
| 向量因子计算 | VLEN / element_size，确定一次处理多少元素 |
| Strip-mining | 循环分块为向量长度倍数 + 尾数循环 |
| RVV 指令映射 | `lw`→`vle32.v`, `add`→`vfadd.vv`, `sw`→`vse32.v` |
| RVV 配置 | `vsetvli` 指令设置 VL，VLEN 配置面板可调 |
| 对标量代码 | 左侧原始标量循环，右侧对应 RVV 向量指令，逐条映射亮起 |

**RISC-V V Extension (RVV) 教学点：**
- 向量寄存器 v0-v31，VLEN 可变（演示不同 VLEN 的影响）
- `vsetvli` 指令的 strip-mining 作用
- 向量长度不可拆分时的尾部处理
- 对比 AVX/SSE 的固定宽度 SIMD，理解 RVV 的优势

---

### 模块 5：自动多核并行化（P0）

| 子功能 | 说明 |
|--------|------|
| 并行性判定 | 依赖分析通过 → 无循环携带依赖 → 可并行化 |
| 迭代空间分配 | 静态块分配 / 循环调度（static/dynamic/guided），展示各线程分到的迭代范围 |
| OpenMP 插入 | 在 AST 中标注 `#pragma omp parallel for`，展示变换前后的 AST 差异 |
| 多核 RISC-V 汇编 | 生成简化并行代码（假设 4 核，每核执行一部分迭代） |
| 并行加速比 | 理论加速比展示（Amdahl 定律），不同并行度下的速度曲线 |

---

### 模块 6：RISC-V 流水线 + 冒险（P1）

| 子功能 | 说明 | 可视化 |
|--------|------|--------|
| 5 级流水线 | IF → ID → EX → MEM → WB | 时空图逐拍推进，每拍一行 |
| 数据冒险检测 | 指令间寄存器 RAW/WAR/WAW 检测 | 依赖弧线画出 |
| 定向转发 | 从 EX/MEM 或 MEM/WB 旁路回送到 EX | 转发路径动态画线 |
| 流水线气泡 | stall 时插入 nop | 气泡在流水线中逐级移动 |
| 静态分支预测 | 总是失败/总是成功/编译器标注 | 预测正确/错误计数面板 |
| 2-bit 动态预测 | 有限状态机翻转 | 4 状态 FSM 图，当前状态高亮 |

**交互：** 学生拖拽指令到流水槽中，逐拍观察冒险如何被检测和解决。

---

### 模块 7：DAG 指令调度（P1）

| 子功能 | 说明 |
|--------|------|
| 指令依赖 DAG 构建 | 从三地址码构建指令节点，依赖为有向边 |
| 关键路径识别 | 拓扑排序 + 最长路径计算，关键路径着色 |
| 表调度算法 | ALAP/ALA 优先级计算，逐拍调度决策推演 |
| 多发射 | 展示 VLIW / Superscalar 如何在同一周期发射多条无依赖指令 |

**可视化：** DAG 图 + 右侧调度时间槽，逐拍看到哪些指令被调度到哪个功能单元。

---

### 模块 8：寄存器分配（P1）

| 子功能 | 说明 |
|--------|------|
| 活跃变量分析 | 数据流方程迭代收敛过程，各基本块的 live-in/live-out 集合 |
| 冲突图构建 | 同活跃变量两两连线 |
| 图着色 | 干涸→合并→溢出→选择四阶段迭代可视化 |
| 线性扫描 | 作为对比方案，展示 LiveInterval + 扫描过程 |
| RISC-V 寄存器堆 | 32 个整型 GPR + 32 个浮点 FPR + 32 个向量 VPR，色块表示分配状态 |

---

### 模块 9：LLM 智能分析与并行化建议（P2）

| 功能 | 说明 |
|------|------|
| 代码语义摘要 | 输入代码片段，LLM 输出自然语言描述"这段代码做了什么" |
| 并行化建议 | LLM 分析循环结构，建议可用的并行化策略 |
| 编译错误解释 | 用通俗语言解释编译错误原因 + 修复建议 |
| 对比学习 | 同一算法，展示串行代码 vs 并行代码，LLM 解释差异 |

---

### 模块 10：AST 嵌入 + GNN 分析（P2，研究型）

| 功能 | 说明 |
|------|------|
| AST 图化 | 将 AST 转为异构图（token 节点 + 语法规则节点 + 边） |
| GNN 嵌入 | 使用 GCN/GAT 将每个节点编码为向量 |
| 图池化 | 将整个 AST 表示为一个固定维度向量 |
| 代码相似度 | 两个代码片段 → 两个 AST 向量 → 余弦相似度，检测语义等价 |
| 聚类可视化 | 多段代码的 AST 向量在 2D 空间降维可视化 |

---

## 四、前端组件树

```
App
├── Header
│   ├── Logo + 标题
│   ├── PhaseProgressBar  (当前阶段指示)
│   └── ThemeToggle       (亮/暗主题)
│
├── MainLayout (左右两栏，可调节宽度)
│   │
│   ├── LeftPanel (380px)
│   │   ├── CodeEditor         (带行号 + 语法高亮)
│   │   ├── SamplePicker       (预置代码示例下拉)
│   │   ├── PlaybackBar        (控制按钮)
│   │   │   ├── ⏮     (重置)
│   │   │   ├── ⏪     (退一步)
│   │   │   ├── ▶ / ⏸  (播放/暂停)
│   │   │   ├── ⏩     (进一步)
│   │   │   ├── ⏭     (跳过当前阶段)
│   │   │   └── SpeedSlider    (播放速度 0.25x ~ 4x)
│   │   ├── PhaseSelector      (阶段下拉，可跳转)
│   │   └── StepCounter        (步骤 n/m)
│   │
│   └── RightPanel (flex: 1)
│       ├── TabBar
│       │   ├── 词法分析
│       │   ├── 语法分析
│       │   ├── 语义分析
│       │   ├── 依赖分析
│       │   ├── 循环变换
│       │   ├── 向量化
│       │   ├── 多核并行
│       │   ├── 流水线
│       │   ├── DAG调度
│       │   └── 寄存器分配
│       │
│       └── VisualizerContainer
│           ├── TokenFlow        (字符扫描 + 状态机图)
│           ├── DFAGraph         (d3 力导向图)
│           ├── LL1TableViewer   (分析表 + 栈 + 输入)
│           ├── LRTableViewer    (状态栈 + 符号栈 + ATT)
│           ├── ASTViewer        (d3 tree 逐节点生长)
│           ├── AttrDepGraph     (属性依赖图 d3)
│           ├── SymbolTable      (嵌套表格)
│           ├── DependencyGraph  (依赖图 d3)
│           ├── LoopTransform    (矩阵网格 + 变换动画)
│           ├── Vectorization    (标量/向量并排对比)
│           ├── Parallelization  (线程分配可视化)
│           ├── PipelineViewer   (时空图 5 行)
│           ├── DAGScheduler     (DAG + 时间槽)
│           ├── RegisterPanel    (寄存器堆色块)
│           └── LLMChat          (AI 辅助面板，右侧可折叠)

└── ErrorPanel (底部，显示当前阶段错误/警告)
```

---

## 五、后端模块组织

```
backend/
├── main.py                     # FastAPI 入口, HTTP + WS 路由
├── session_manager.py          # 会话生命周期, Generator 驱动
├── config.py                   # 配置 (LLM provider, model path 等)
│
├── samples/                    # 预置教学用例
│   ├── __init__.py
│   ├── basic_loop.py           # 基础循环
│   ├── matrix_mul.py           # 矩阵乘法
│   ├── reduction.py            # 归约操作
│   ├── stencil.py              # 模板计算 (stencil)
│   └── spec2000_excerpts.py    # SPEC benchmark 摘录
│
├── engine/                     # 编译前端
│   ├── __init__.py
│   ├── lexer.py                # 词法分析 Generator
│   ├── nfa.py                  # 正则→NFA, ε-closure
│   ├── dfa.py                  # NFA→DFA, 最小化
│   ├── ll1_parser.py           # LL(1) 预测分析
│   ├── lr_parser.py            # LR(0)/SLR(1) 移进-归约
│   ├── ast_builder.py          # AST 构造器
│   ├── attribute_grammar.py    # 属性文法 + 依赖图
│   ├── semantic.py             # 符号表 + 类型检查
│   └── models.py               # Token, ASTNode, Symbol 等
│
├── parallel/                   # 并行分析 (核心)
│   ├── __init__.py
│   ├── loop_detector.py        # AST 循环识别
│   ├── array_access.py         # 数组下标提取
│   ├── gcd_test.py             # GCD 依赖测试
│   ├── banerjee_test.py        # Banerjee 测试
│   ├── dependency_graph.py     # 依赖图构建
│   └── loop_transform.py       # 循环变换 (交换/分布/融合/分块)
│
├── codegen/                    # 并行代码生成
│   ├── __init__.py
│   ├── ir_generator.py         # 三地址码生成
│   ├── vectorizer.py           # 标量→向量化 (RVV)
│   ├── parallelizer.py         # 自动并行化 (多核)
│   └── dag_scheduler.py        # DAG 表调度
│
├── riscv/                      # RISC-V 后端
│   ├── __init__.py
│   ├── instructions.py         # RV32I 指令集定义
│   ├── assembly_generator.py   # 伪汇编生成
│   ├── pipeline.py             # 5级流水线模拟器
│   ├── hazard_detector.py      # 冒险检测 + 转发
│   ├── branch_predictor.py     # 2-bit 动态预测器
│   └── register_allocator.py   # 图着色 / 线性扫描
│
├── llm/                        # LLM 集成
│   ├── __init__.py
│   ├── base.py                 # 抽象基类
│   ├── openai_provider.py      # OpenAI / DeepSeek
│   ├── ollama_provider.py      # Ollama 本地
│   ├── prompts.py              # 提示词模板库
│   └── analyzer.py             # 代码分析 / 并行化建议
│
├── dl/                         # 深度学习 (独立模块)
│   ├── __init__.py
│   ├── ast_to_graph.py         # AST → 异构图 (dgl)
│   ├── gnn_model.py            # GCN/GAT 编码器
│   ├── code_embedding.py       # 代码向量嵌入
│   └── similarity.py           # 代码相似度分析
│
└── tests/                      # 测试
    ├── test_lexer.py
    ├── test_parser.py
    ├── test_dependency.py
    ├── test_vectorizer.py
    └── test_pipeline.py
```

---

## 六、预置教学用例设计

每组用例展示不同的并行编译概念：

**示例 1：基础循环（展示依赖分析 + 向量化）**
```c
for (int i = 0; i < 256; i++) {
    a[i] = b[i] + c[i] * 2;
}
// 无依赖 → 可向量化 ✅
```

**示例 2：循环携带依赖（展示依赖测试失败）**
```c
for (int i = 1; i < 256; i++) {
    a[i] = a[i-1] + b[i];
}
// Flow 依赖 → 不可向量化 ❌ → 提示可考虑循环交换
```

**示例 3：矩阵乘法（展示循环变换 + 并行化）**
```c
for (int i = 0; i < N; i++)
    for (int j = 0; j < N; j++)
        for (int k = 0; k < N; k++)
            c[i][j] += a[i][k] * b[k][j];
// 依赖分析 → 循环交换优化 → 向量化内层 → 多核并行外层
```

**示例 4：归约操作（展示复杂依赖）**
```c
int sum = 0;
for (int i = 0; i < 256; i++) {
    sum += a[i];
}
// sum 有循环携带依赖 → 不能直接向量化
// 展示归约向量化技术 → 分区归约 + 合并
```

**示例 5：模板计算（展示 stencil 依赖模式）**
```c
for (int i = 1; i < N-1; i++) {
    b[i] = (a[i-1] + a[i] + a[i+1]) / 3;
}
// 读依赖距离=1，写无依赖 → 可向量化 ✅ (gather load)
```

---

## 七、交互控制设计

### 7.1 播放模式

| 模式 | 行为 | 后端行为 |
|------|------|---------|
| 逐步前进 | 消费 Generator 的 1 个 yield | `session.next()` |
| 逐步后退 | 从 steps[] 数组中回退一个快照 | 纯前端回退，不调后端 |
| 自动播放 | 按 speed 间隔自动消费 yield | `asyncio.sleep(speed_ms)` 后自动推送 |
| 暂停 | 停止消费 | 后端停止发送，保持 Generator 状态 |
| 跳转阶段 | 重置当前 Generator，创建新阶段的 Generator | 缓存中间结果 |

### 7.2 会话状态管理

```python
class CompilerSession:
    source: str                          # 原始代码
    current_phase: str                   # lexer | parser | ...
    generators: dict[str, Generator]     # 当前活跃的 Generator
    step_history: dict[str, list]        # 每个阶段的步骤快照
    cache: dict[str, Any]                # 阶段结果缓存 (tokens, ast, symbol_table, ...)
    speed_ms: int                        # 播放间隔
    is_playing: bool                     # 自动播放状态
```

---

## 八、开发计划（11 周）

### 第 1-2 周：基础设施

| 任务 | 产出 |
|------|------|
| 初始化项目结构（前后端） | 仓库骨架 |
| WebSocket 通信框架 | 前后端 WS 消息收发 |
| 前端 Layout + 控件 | Header, Editor, PlaybackBar, TabBar, ErrorPanel |
| 后端 session_manager | Generator 驱动框架 |
| Docker Compose 开发环境 | 一键启动 dev 环境 |

### 第 3-4 周：编译前端

| 任务 | 产出 |
|------|------|
| 词法分析 Generator + TokenFlow 可视化 | 字符扫描 + Token 列表 |
| LL(1) 预测分析 + LL(1)Viewer | 分析表 + 栈 + 输入联动 |
| LR(0)/SLR(1) 分析 + LRTableViewer | 状态栈 + 符号栈联动 |
| AST 构造 + ASTViewer (d3 tree) | 树逐节点生长 |
| 符号表 + SymbolTableViewer | 作用域链动画 |

### 第 5-6 周：依赖分析与循环变换（核心模块）

| 任务 | 产出 |
|------|------|
| 循环识别 + 数组下标提取 | 源码高亮 + 数据对象标记 |
| GCD 测试 Generator | 推导步骤可视化 |
| Banerjee 测试 Generator | 不等式推导过程 |
| 依赖图构建 + DependencyGraph | d3 力导向图逐边添加 |
| 循环变换动画（交换/分布/融合/分块） | 矩阵网格动效 |

### 第 7 周：向量化

| 任务 | 产出 |
|------|------|
| 向量化判据 | 判据 checklist 逐步展示 |
| Strip-mining 过程 | 分块动画 |
| RVV 指令映射 | 标量/向量并排对比面板 |
| VLEN 配置 + 尾部处理 | VLEN 滑块 + 剩余迭代展示 |

### 第 8 周：多核并行化 + DAG 调度

| 任务 | 产出 |
|------|------|
| 迭代空间分配可视化 | 线程分配图 |
| OpenMP pragma 插入 | AST 变换对比 |
| 多核汇编生成 | 带核编号的伪汇编 |
| DAG 构建 + 调度推演 | DAG + 时间槽动画 |

### 第 9 周：RISC-V 流水线 + 冒险

| 任务 | 产出 |
|------|------|
| 5 级流水线模拟器 | 逐拍推演引擎 |
| 数据冒险 + 转发 | 危险弧线 + 转发路径 |
| 分支预测器 | 2-bit FSM 状态翻转 |
| PipelineViewer 时空图 | d3 时空图动画 |

### 第 10 周：LLM 集成 + 预置用例

| 任务 | 产出 |
|------|------|
| LLM 抽象层 (OpenAI + Ollama) | 可切换提供者 |
| 代码分析 + 并行化建议 | Prompt 模板 |
| 5 个预置教学用例 | 覆盖各模块概念 |
| 主题切换 (亮/暗) | CSS 变量切换 |

### 第 11 周：测试 + 部署 + 文档

| 任务 | 产出 |
|------|------|
| 后端单元测试 | pytest 测试覆盖 |
| Docker Compose 生产部署 | `docker compose up` |
| 用户使用文档 | README + 操作说明 |
| 开发者文档 | 架构说明 + API 文档 |

---

## 九、核心依赖

### Python 后端
```
fastapi[all]          # WebSocket + Uvicorn
pydantic              # 数据模型
httpx                 # 异步 HTTP (LLM 调用)
```

### 深度学习（按需安装，可选）
```
torch                 # PyTorch
transformers          # HuggingFace
dgl                   # 图神经网络
scikit-learn          # 降维/聚类
```

### 前端
```json
{
  "react": "^18",
  "typescript": "^5",
  "vite": "^5",
  "d3": "^7",
  "monaco-editor": "^0.44"  // 代码编辑器
}
```

---

## 十、验收标准

| 场景 | 验收条件 |
|------|---------|
| 基础循环演示 | 输入数组循环 → 自动展示依赖分析通过 → 向量化成功 → 展示 RVV 汇编 |
| 带依赖循环 | 输入递推循环 → 检测到循环携带依赖 → 标记无法向量化 → 给出解释 |
| 矩阵乘法 | 输入三重循环 → 依赖分析 → 循环交换优化 → 向量化内层 → 并行化外层 |
| 流水线演示 | 输入几条指令 → 逐拍推演 → 显示数据冒险 → 自动转发 |
| 逐步控制 | 单步前进/后退、播放/暂停、速度调节全部正常工作 |
| 部署 | `docker compose up` 后浏览器访问即可使用，无需任何配置 |

---

## 十一、命名与约定

- 文件名：`snake_case.py` / `PascalCase.tsx`
- 类名：`PascalCase`
- 函数/变量：`snake_case` (Python) / `camelCase` (TypeScript)
- 组件：`PascalCase`
- CSS 类名：`kebab-case`
- API 端点：`/api/v1/snake_case`
- WebSocket 路由：`/ws/compile`

---

## 十二、目录结构总览

```
riscv-parallel-compiler-viz/
├── docker-compose.yml
├── docker-compose.dev.yml
├── .env.example
├── README.md
│
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── main.py
│   ├── session_manager.py
│   ├── config.py
│   ├── engine/
│   ├── parallel/
│   ├── codegen/
│   ├── riscv/
│   ├── llm/
│   ├── dl/
│   ├── samples/
│   └── tests/
│
├── frontend/
│   ├── Dockerfile
│   ├── package.json
│   ├── tsconfig.json
│   ├── vite.config.ts
│   ├── index.html
│   └── src/
│       ├── main.tsx
│       ├── App.tsx
│       ├── hooks/
│       │   ├── useWebSocket.ts
│       │   └── useCompiler.ts
│       ├── components/
│       │   ├── layout/
│       │   ├── editor/
│       │   ├── controls/
│       │   └── visualizers/
│       ├── types/
│       └── styles/
│
└── docs/
    ├── architecture.md
    └── user-guide.md
```

---

*计划版本 v1.0 · 2026-07*
