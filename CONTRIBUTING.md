# 贡献指南

感谢你关注 LearnFlow。项目目前以 RISC-V 与编译原理教学为首课，欢迎提交缺陷报告、课程内容改进和代码贡献。

## 开始前

1. 先搜索现有 issues，避免重复报告。
2. 说明问题对应的页面、题目或 API，并尽可能提供可复现步骤。
3. 不要在 issue、截图、测试样例或提交中包含 API Key、访问令牌、个人附件或真实学生数据。

## 本地验证

```bash
cd backend
python -m pip install -r requirements.txt
python -m unittest discover -s tests -p 'test_*.py'

cd ../frontend
npm ci
npm run lint
npm run build
```

涉及题库/验证的改动，请同时提供正确、错误和无法判断的边界用例；涉及 RAG 的改动，请记录语料版本、查询和目标来源，不要仅用单个成功例子声称检索质量提升。

## 提交说明

- 保持改动聚焦，并说明用户可见变化及验证命令。
- 更新受影响的 README、手册、类型定义和测试。
- 不提交 `.env`、`backend/data/`、本地 PDF、模型输出中的私有资料或生成缓存。
- 新增第三方依赖时说明用途、版本范围和许可证。

提交即表示你有权贡献所提交的内容，并同意该贡献按照仓库 `LICENSE` 发布。
