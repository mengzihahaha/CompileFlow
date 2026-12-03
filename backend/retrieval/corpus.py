from .models import SourceChunk, SourceDocument


DOCUMENTS = (
    SourceDocument(
        id="compiler-front-end",
        title="编译器前端基础",
        description="自编的词法分析、语法树与语义分析知识摘要。",
    ),
    SourceDocument(
        id="compiler-dependencies",
        title="编译优化中的数据依赖",
        description="自编的数据依赖与循环优化知识摘要。",
    ),
    SourceDocument(
        id="riscv-pipeline",
        title="RISC-V 流水线基础",
        description="自编的流水线冒险与转发知识摘要。",
    ),
    SourceDocument(
        id="riscv-base",
        title="RISC-V 基础指令与 ABI",
        description="自编的 RISC-V 整数指令、访存和调用约定摘要。",
    ),
    SourceDocument(
        id="riscv-rvv",
        title="RISC-V Vector Extension 入门",
        description="自编的 RVV 向量长度无关编程知识摘要。",
    ),
)


CHUNKS = (
    SourceChunk(
        id="lex-01",
        source_id="compiler-front-end",
        locator="词法分析 / Token",
        text="词法分析器（lexer）把字符流切分为 token 序列。token 通常由类别与属性组成，例如标识符 token 会携带词素或符号表索引。",
    ),
    SourceChunk(
        id="lex-02",
        source_id="compiler-front-end",
        locator="词法分析 / 最长匹配",
        text="当多个词法规则都能匹配输入前缀时，扫描器通常采用最长匹配（maximal munch），再用规则优先级解决等长冲突。",
    ),
    SourceChunk(
        id="lex-03",
        source_id="compiler-front-end",
        locator="词法分析 / 自动机",
        text="正则表达式可先构造 NFA，再通过子集构造法得到 DFA。DFA 每读取一个字符只沿一条边转移，适合实现高效 lexer。",
    ),
    SourceChunk(
        id="ast-01",
        source_id="compiler-front-end",
        locator="AST / 结构",
        text="抽象语法树（AST）保留程序的核心层次结构，省略括号、分隔符等仅服务于语法的节点；表达式节点的子树体现运算优先级。",
    ),
    SourceChunk(
        id="ast-02",
        source_id="compiler-front-end",
        locator="AST / 语义属性",
        text="语义分析会遍历 AST，完成名字解析、类型检查和作用域检查，并可把类型、符号引用等属性附着到 AST 节点。",
    ),
    SourceChunk(
        id="dep-01",
        source_id="compiler-dependencies",
        locator="数据依赖 / RAW",
        text="真依赖又称读后写依赖（RAW）：前一条操作写入某位置，后一条操作读取同一位置。它表达真实的数据流，不能仅靠指令重排消除。",
    ),
    SourceChunk(
        id="dep-02",
        source_id="compiler-dependencies",
        locator="数据依赖 / WAR 与 WAW",
        text="反依赖 WAR 和输出依赖 WAW 都属于名字依赖。若存储位置可以重命名，编译器可消除这两类依赖，而不改变值的传递关系。",
    ),
    SourceChunk(
        id="dep-03",
        source_id="compiler-dependencies",
        locator="循环依赖 / 距离",
        text="循环携带依赖连接不同迭代。依赖距离描述源迭代与目标迭代之差；距离非零的真依赖通常会限制循环并行化。",
    ),
    SourceChunk(
        id="pipe-01",
        source_id="riscv-pipeline",
        locator="流水线 / 冒险分类",
        text="流水线冒险分为结构冒险、数据冒险和控制冒险。结构冒险来自资源冲突，数据冒险来自操作数尚未就绪，控制冒险来自下一条 PC 尚未确定。",
    ),
    SourceChunk(
        id="riscv-01",
        source_id="riscv-base",
        locator="基础指令 / R 型格式",
        text="RISC-V R 型整数指令由 opcode、rd、funct3、rs1、rs2 和 funct7 字段组成。ADD 使用 opcode 0x33、funct3 0 和 funct7 0。",
    ),
    SourceChunk(
        id="riscv-02",
        source_id="riscv-base",
        locator="访存 / 符号扩展",
        text="LB 把加载的 8 位值符号扩展到 XLEN，LBU 则进行零扩展。字节访问的自然对齐单位是 1 字节。",
    ),
    SourceChunk(
        id="riscv-03",
        source_id="riscv-base",
        locator="立即数 / LUI 与 ADDI",
        text="较大常量通常由 LUI 写入高位，再由 ADDI 补充低 12 位。由于 ADDI 立即数会符号扩展，低 12 位最高位为 1 时需要补偿 LUI 的高位。",
    ),
    SourceChunk(
        id="riscv-04",
        source_id="riscv-base",
        locator="ABI / 函数调用",
        text="RISC-V ABI 中 ra 保存返回地址，s0-s11 是被调用者保存寄存器。RV64 调用边界要求栈指针按 16 字节对齐。",
    ),
    SourceChunk(
        id="pipe-02",
        source_id="riscv-pipeline",
        locator="流水线 / 数据转发",
        text="RISC-V 五级流水线可用 forwarding（旁路或数据转发）把 EX/MEM 或 MEM/WB 的结果直接送到执行级，从而减少多数 RAW 冒险造成的停顿。",
    ),
    SourceChunk(
        id="pipe-03",
        source_id="riscv-pipeline",
        locator="流水线 / Load-use",
        text="load-use 冒险发生在 load 后一条指令立即使用加载结果时。经典五级流水线即使有转发通常仍需插入一个气泡，因为数据到 MEM 级末尾才可用。",
    ),
    SourceChunk(
        id="pipe-04",
        source_id="riscv-pipeline",
        locator="流水线 / 分支",
        text="分支预测用于缓解控制冒险；若预测错误，处理器必须冲刷流水线中的错误路径指令，并从正确目标地址重新取指。",
    ),
    SourceChunk(
        id="rvv-01",
        source_id="riscv-rvv",
        locator="RVV / 向量长度无关",
        text="RVV 采用向量长度无关（vector-length agnostic）模型。程序通过 vsetvli 根据剩余元素数、SEW 和 LMUL 设置 vl，无需假定硬件 VLEN。",
    ),
    SourceChunk(
        id="rvv-02",
        source_id="riscv-rvv",
        locator="RVV / SEW 与 LMUL",
        text="SEW 指定每个向量元素的位宽，LMUL 指定向量寄存器组倍率。二者共同影响一次指令可处理的元素数和寄存器占用。",
    ),
    SourceChunk(
        id="rvv-03",
        source_id="riscv-rvv",
        locator="RVV / Strip mining",
        text="RVV 循环常用 strip mining：每轮以 vsetvli 取得本轮 vl，处理 vl 个元素，再把指针推进 vl×元素字节数并扣减剩余计数。",
    ),
    SourceChunk(
        id="rvv-04",
        source_id="riscv-rvv",
        locator="RVV / 掩码与尾部",
        text="RVV 掩码执行允许只更新选中的向量元素。tail policy 与 mask policy 决定未激活元素是保持原值还是允许成为不确定值。",
    ),
)
