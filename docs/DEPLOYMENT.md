# 部署与维护

## Docker

在项目根目录：

```bash
cp .env.example .env
mkdir -p artifacts/models/baselines/swin_tiny_cb_asl train/images
docker compose -f deployment/docker-compose.yml config --quiet
docker compose -f deployment/docker-compose.yml up -d --build
```

访问 <http://127.0.0.1:8080>。前端 Nginx 代理 `/api` 到 FastAPI，SPA 支持直接打开深层路由；后端不发布宿主机端口。两个运行阶段均使用非 root 用户。

首次下载嵌入模型并建索引：

```bash
docker compose -f deployment/docker-compose.yml exec backend python -m scripts.manage index --allow-download
```

后续离线重建去掉 `--allow-download`。知识库目前构建进镜像，修改后重建后端镜像，或由管理员将审核过的知识目录只读挂载到 `/app/knowledge`。

持久卷：

- `runtime`：SQLite、私有图像、CAM、Chroma 与索引 manifest。
- `embedding-cache`：本地嵌入模型缓存。
- `artifacts/models`、`train/images`：私有文件只读挂载。缺失权重不阻止其他功能启动。

不要运行 `docker compose down -v`，除非明确要删除病例和模型缓存。该环境没有 Docker，镜像构建和 Compose 的真实启动尚未验证。

基础体验可不安装 ML 依赖：

```bash
RETINASCOPE_BACKEND_TARGET=backend-lite docker compose -f deployment/docker-compose.yml up -d --build
```

该构建提供真实 API、上传、图谱、关键词检索和本地安全建议；不提供假评分。需要推理或向量检索时，去掉变量重新构建完整 backend。`deployment/docker-compose.smoke.yml` 是 CI 专用无密钥、无模型挂载的配置，不复用开发运行卷。

## 暴露范围与访问凭证

默认仅绑定本机。若确需局域网或公网访问：

1. 先设置高强度 `RETINASCOPE_API_KEY`，前端右上角连接设置输入该值；只保存在当前页面内存，不进入构建产物。
2. 在 `RETINASCOPE_ALLOWED_HOSTS` 添加实际域名或主机 IP；在 `ALLOWED_ORIGINS` 设置精确的 HTTPS 前端源。
3. 配置 TLS、反向代理及网络访问限制后才更改端口绑定。不要直接公开 Uvicorn 或将所有 CORS 源设为 `*`。
4. 本版本是单工作区部署，共享访问凭证不是多用户/多租户授权；不适用于不同医疗机构共用同一实例。

后端健康端点不需要凭证。其他 API 和媒体均走相同鉴权；媒体由前端携带请求头读取成 Blob，密钥不放 URL。日志不记录请求正文、密钥或病例自由文本；容器关闭访问日志。

同一部署只运行一个 Uvicorn worker，推理与 CAM 共用进程内锁，索引重建也为单进程协调。多进程扩展前须改成独立推理服务及跨进程任务/索引协调，不能直接增加 `--workers`。

## 权重与推理环境

默认运行 Swin-Tiny + CB-ASL baseline。将 `best_swin_tiny_linear_asl_cb.pth` 与配套 `eval_swin_tiny_cb_asl_tta.json` 放在 `artifacts/models/baselines/swin_tiny_cb_asl/`；Compose 将父模型目录只读挂载，并显式指向该 baseline 子目录。项目不包含优化主模型，也不自动回退到其他 checkpoint。

仅加载受信任的管理员权重。PyTorch checkpoint 含配置与序列化对象，不能作为普通用户上传文件处理。服务验证输入模式、512 分辨率、八标签及参数完整性；架构或阈值不匹配不能视为成功推理。

校准文件需与模型、标签和 TTA 设置配套。保留来源、训练版本及私有校验清单；现有旧格式校准文件并无足够元信息自动证明匹配关系。CUDA 明确请求后不可用会报错，不静默切换 CPU。

服务默认 CPU。GPU 服务器需单独匹配 PyTorch CUDA 发行版、主机驱动与容器运行时；本次 macOS 开发环境未做 GPU 验证。离线训练继续使用 `training/` 原脚本，与 API 启动和模型晋级隔离。

## 数据迁移与备份

```bash
uv run python -m scripts.manage migrate
uv run python -m scripts.manage import-feedback /private/feedback
uv run python -m scripts.manage import-feedback /private/feedback --apply
```

首次迁移先 dry-run、备份再应用。旧记录可独立保留，不猜测其对应影像。导入错误仅报告文件名与位置，不输出病例正文。

新建本地运行目录使用仅当前用户可访问的权限；已有私有目录的权限由管理员核对。上传图像会重新编码并移除 EXIF。

**一致性备份**：停止后端后，备份整个 runtime 卷/目录（包含 SQLite WAL/SHM、media、index），以及嵌入模型缓存；不要在写入期间只复制 `.db`。另行保管权重、校准文件、`.env` 和知识库版本。恢复到相同应用版本后再启动，检查数据库迁移、图像引用和检索状态。

**回退**：先保存或提交当前未提交改动，再切换 `v1`。v2 SQLite 不会被 v1 自动读取；需要保留 v1 原始反馈文件与依赖环境。不要对包含真实数据的目录使用硬重置/清理命令。

## 检查

```bash
curl http://127.0.0.1:8080/api/v1/health
curl -H 'X-API-Key: YOUR_LOCAL_KEY' http://127.0.0.1:8080/api/v1/capabilities
```

`capabilities` 分别报告权重存在、生成配置与索引状态，不代表对模型精度、云端账号可用性或临床有效性的验证。真实验收须用可信 checkpoint、去标识化测试影像与单独授权的 DeepSeek 调用。

以上 8080 用于容器；本地 Uvicorn 开发服务使用 8000。CI 配置已提供，但远端执行结果需在代码发布后查看，本地未运行 Docker。
