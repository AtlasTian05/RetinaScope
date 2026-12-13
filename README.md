# RetinaScope

**从双眼影像，到可追溯的分析、复核与检索咨询。**

基于 **Vue 3 / TypeScript + FastAPI** 的眼底影像研究工作台：以病例为中心，集成本地 Swin-Tiny baseline 推理、Grad-CAM、人工复核与医学关系图谱，通过 **LangChain / LangGraph + Chroma + DeepSeek** 实现带引用校验的检索咨询。

项目重点是 AI 应用的端到端集成、可追溯记录和异常恢复，而非模型训练或临床诊断效果；仅供研究与筛查辅助，不能替代医生判断。

[快速启动](#快速启动) · [三分钟演示与面试说明](docs/SHOWCASE.md) · [部署与备份](docs/DEPLOYMENT.md) · [迁移与模型细节](docs/MIGRATION_V2.md)

![首页：影像优先的产品布局](docs/screenshots/home.png)

## 一条完整工作流

上传左右眼 → 图像质量检查 → 病例级八标签评分 → Grad-CAM → 人工复核 → 关联病例咨询 → 引用与记录导出。

- **不是只有界面**：病例、分析、反馈、会话和运行状态进入 SQLite，Alembic 管理迁移；刷新后可以恢复记录。
- **有边界的 AI 流程**：LangGraph 编排安全路由、检索、生成与引用校验，DeepSeek 仅接收必要文本。无密钥不伪造回答；急症建议可在本地返回。
- **可恢复的 RAG**：本地嵌入 + Chroma，内容指纹、候选集合校验、manifest 原子切换；集合缺失/块数不符可重建，不可用时明确降级关键词检索。
- **交互与工程细节**：SVG / d3-force 图谱支持聚焦、逐层展开、指针缩放、键盘和减少动态效果；CAM 请求串行发布并复用已有文件，避免并发产生孤儿文件。
- **可检查的验证**：离线 Python 回归、Vue 单测、托管式 Playwright 测试及 GitHub Actions。E2E 使用带身份标记的独立临时实例，不写开发病例库。

## 架构与数据流

```text
Vue 3 + Router + Pinia
  │ HTTP / SSE（已校验回答分块交付）
  ▼
FastAPI /api/v1
  ├─ 病例 / 反馈 / 会话 ── SQLAlchemy + SQLite / Alembic
  ├─ 图像校验 / RGB 重编码 ── 私有 media 目录
  ├─ 本地 Swin-Tiny CB-ASL baseline ── 八标签 / Grad-CAM
  ├─ 本地文档 ── HuggingFace embeddings / Chroma → 关键词降级
  └─ LangGraph ── 安全路由 → 检索 → DeepSeek → 引用校验 → 持久化
```

单工作区、单 Uvicorn worker。图像留在本地；云端只处理经用户授权和尽力脱敏的文本。共享访问凭证不是多租户权限系统。

## 界面

![图谱：可聚焦的疾病、风险、症状与检查关系](docs/screenshots/knowledge.png)

<details>
<summary>真实 baseline 链路与移动端截图</summary>

![合成输入下的真实 baseline 推理与 CAM](docs/screenshots/screening-synthetic.png)

**以上输入明确标记为 SYNTHETIC TEST；分数与 CAM 仅验证工程链路，没有医学意义，不构成精度或临床验证。** 权重不随源码分发。

![移动端图谱](docs/screenshots/knowledge-mobile.png)

</details>

## 快速启动

需要 Python 3.11、[uv](https://docs.astral.sh/uv/) 和 Node.js 22.14+（22 系列）或 24+。首次安装依赖需要网络；基础应用运行不下载医学模型或嵌入模型。

```bash
# 项目根目录：先启动不含 ML extras 的真实基础应用
uv sync --frozen --python 3.11
uv run --no-sync uvicorn backend.app.main:create_app --factory --host 127.0.0.1 --port 8000 --workers 1 --no-access-log
```

另开终端：

```bash
cd frontend
npm ci
npm run dev
```

访问 <http://127.0.0.1:5173>。基础体验不需要 `.env`、私有权重或 API 密钥。

| 能力 | 基础安装 | 额外条件 |
| --- | --- | --- |
| 病例上传、质量检查、私有存储 | 可用 | 自备合规影像；演示请用合成图 |
| 医学图谱、关键词证据检索 | 可用 | 仓库内参考材料，不是临床审核指南 |
| 本地紧急就医建议 | 可用 | 当前明确急症问题，不需要云端授权 |
| 八标签评分、CAM、分析复核 | 不生成假结果 | `inference` extras + 可信 baseline 权重 |
| 向量检索 | 明确使用关键词降级 | `rag` extras + 本地嵌入模型和完整索引 |
| 普通 DeepSeek 咨询 | 未配置时明确拒绝 | 后端密钥、可用模型及发送文本授权 |

### 启用真实 baseline 与向量检索

```bash
uv sync --frozen --python 3.11 --extra inference --extra rag
```

默认仅加载 **Swin-Tiny + CB-ASL + TTA baseline**。管理员将可信文件放在 `artifacts/models/baselines/swin_tiny_cb_asl/`：

```text
best_swin_tiny_linear_asl_cb.pth
eval_swin_tiny_cb_asl_tta.json
```

校准 JSON 可选；缺失时用 checkpoint 阈值，损坏时拒绝推理。固定标签 `N D G C A H M O`，保持双眼 RGB、亮度 1.2、条件裁剪/缩放、左右拼接、512×512 和 TTA 规则。输出是**病例级双眼联合结果**，不是单眼诊断。加载使用 `weights_only=True`，严格检查标签和 state_dict；缺权重返回 503，不切换其他模型。

详细配置见 [Baseline 模型说明](docs/BASELINE_MODEL.md)。当前仅保留 baseline；可选 EfficientNet-B4 + BCE 对照不支持当前 Swin CAM。不包含优化主模型。私有权重、校验清单和来源快照被 Git 忽略，不随源码发布。授权及分发范围需单独核查。

```bash
# 首次嵌入模型下载必须显式授权；以后重建去掉 --allow-download
uv run --no-sync python -m scripts.manage index --allow-download
uv run --no-sync python -m scripts.manage index
```

索引跟踪文档内容、分块版本与嵌入配置；同指纹但损坏的集合不会被当作健康索引。应用启动/搜索不自动下载模型。建议将 `EMBEDDING_REVISION` 固定到审核过的模型提交。

### 启用 DeepSeek

仅在本地新建 `.env`（可参考 `.env.example`），填写 `DEEPSEEK_API_KEY`、账号支持的 `DEEPSEEK_MODEL`，需要时配置 `DEEPSEEK_API_BASE_URL`，再重启后端。不要把密钥放进前端或 Git。

发送前需授权；会发送必要症状、病史摘要、结构化结果、对话和检索片段，**不发送原始眼底图像**。常见标识会被过滤，但自由文本不保证彻底匿名。引用校验不等于事实审查。回答先校验并落库，再分块交付，不是未经校验的 token 草稿。

## 自动验证

完整 Python 套件会导入 torch，并使用真实 Chroma + 确定性合成向量，因此需要完整 extras；不下载嵌入模型、不请求云端。

```bash
uv sync --frozen --python 3.11 --extra dev --extra inference --extra rag
uv run --no-sync ruff check backend scripts tests utils
uv run --no-sync pytest -q

cd frontend
npm ci
npm run format:check
npm test
npm run build
npm audit --omit=dev
npm audit --audit-level=high
npx playwright install chromium
npm run test:runner
npm run test:e2e
# 可选：已安装 inference 且已有本地 baseline
npm run test:e2e:model
```

`test:e2e` 自行创建独立运行目录和端口、启动前后端、验证实例身份，并在退出时收尾；**无需提前运行开发服务**。默认清空云端凭证且不加载权重，模型用例明确跳过。模拟云端/模型响应仅存在测试中；可选 model 模式使用标注合成图和真实本地 baseline，仍然隔离存储。

2026-12-10 本地验证：Python **53 passed + 3 subtests**；Vitest **17 passed**；默认 E2E **7 passed / 1 skipped**；真实 baseline 模式 **8 passed**；格式、类型与生产构建通过。另在不含 ML extras 的全新临时环境验证了基础 E2E。清理旧版专用存储/聊天封装及对应旧测试后，保留新版回归；最新边界见 [展示说明](docs/SHOWCASE.md#验证记录与边界)。

生产依赖审计 **0 告警**；全依赖剩余 **4 项 moderate 开发工具告警**，不等于安全审计全面通过，详见展示说明。CI 定义见 [.github/workflows/ci.yml](.github/workflows/ci.yml)。提交 `e3c9619` 的 [远端验证记录](https://github.com/AtlasTian05/RetinaScope/actions/runs/48579632610)中，Python、前端/E2E、轻量容器 smoke 三项均通过；此记录不代表后续提交自动通过。Docker 本机未实测，完整 ML 容器和私有权重部署仍未验证。

## 项目结构与交付

```text
frontend/src/          Vue 页面、状态、图谱与安全 SSE 客户端
backend/app/          API、推理服务、RAG 与 LangGraph
backend/migrations/   Alembic 数据库迁移
knowledge/            项目参考文档
utils/                复用模型与旧格式兼容工具
training/             独立离线训练，不参与应用启动
scripts/              索引、迁移与 smoke 检查
frontend/tests/       隔离浏览器流程与合成测试图片
deployment/           完整/轻量容器、Nginx 与 CI smoke
```

版本分支：`main` 为 Vue 3 / FastAPI v2；`v1` 保留 Streamlit 旧版（`6b62f00`）。两个版本均保留原 Git 历史；运行数据和私有权重不属于分支内容。

运行数据位于被忽略的 `artifacts/runtime/`，包含 SQLite、影像、CAM 和索引。旧反馈导入默认 dry-run，显式 `--apply` 才写入，重复导入去重；详见 [部署与备份](docs/DEPLOYMENT.md)。

沿用 GPLv3。**仅供研究与筛查辅助，不替代医生诊断，不构成经过临床验证的医疗系统。**
