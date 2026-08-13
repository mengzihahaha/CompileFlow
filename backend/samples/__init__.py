SAMPLES = [
    {
        "id": "basic_loop",
        "name": "基础循环",
        "description": "展示依赖分析 + 向量化：无循环携带依赖，可直接向量化",
        "code": """for (int i = 0; i < 256; i++) {
    a[i] = b[i] + c[i] * 2;
}"""
    },
    {
        "id": "carried_dep",
        "name": "循环携带依赖",
        "description": "展示依赖测试失败：Flow 依赖导致无法向量化",
        "code": """for (int i = 1; i < 256; i++) {
    a[i] = a[i-1] + b[i];
}"""
    },
    {
        "id": "matrix_mul",
        "name": "矩阵乘法",
        "description": "展示循环变换 + 并行化：三重循环 → 交换优化 → 向量化内层",
        "code": """for (int i = 0; i < N; i++)
    for (int j = 0; j < N; j++)
        for (int k = 0; k < N; k++)
            c[i][j] += a[i][k] * b[k][j];"""
    },
    {
        "id": "reduction",
        "name": "归约操作",
        "description": "展示复杂依赖：归约无法直接向量化 → 分区归约技术",
        "code": """int sum = 0;
for (int i = 0; i < 256; i++) {
    sum += a[i];
}"""
    },
    {
        "id": "stencil",
        "name": "模板计算",
        "description": "展示 stencil 依赖模式：读依赖距离=1，可向量化 (gather load)",
        "code": """for (int i = 1; i < N-1; i++) {
    b[i] = (a[i-1] + a[i] + a[i+1]) / 3;
}"""
    },
    {
        "id": "spec2000",
        "name": "SPEC 摘录",
        "description": "SPEC benchmark 典型循环摘录，展示真实场景",
        "code": """for (int i = 0; i < 1024; i++) {
    x[i] = alpha * y[i] + x[i];
}"""
    },
]
