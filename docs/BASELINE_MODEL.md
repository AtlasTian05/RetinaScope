# Baseline 模型配置

当前项目仅使用 baseline，不部署优化主模型。原实验比较资料由旧版 `v1` 分支保留，不作为当前系统的模型选择或效果声明。

## 默认模型

- Swin-Tiny Linear + CB-ASL + TTA。
- 权重目录：`artifacts/models/baselines/swin_tiny_cb_asl/`。
- Checkpoint：`best_swin_tiny_linear_asl_cb.pth`。
- 校准文件：`eval_swin_tiny_cb_asl_tta.json`。
- 保持双眼 RGB、亮度增强、左右拼接、512×512 标准化、水平翻转 TTA 与八标签契约。
- 支持现有 Swin Grad-CAM；baseline 缺失时不加载其他模型替代。

## 可选对照

EfficientNet-B4 Linear + BCE 保留于 `artifacts/models/baselines/effnet_b4_bce/`，采用 checkpoint 阈值、关闭 TTA。它不支持当前 Swin Grad-CAM；验证时显式使用 `--no-tta --skip-cam`，不伪造解释图。

## 核验边界

两组 baseline 均以 `weights_only=True` 安全加载，核对八标签顺序并严格匹配参数；来源与哈希仅在 Git 忽略的 `artifacts/models/provenance.json` 中保存。已通过标记为合成图的 CPU 链路检查，不能据此宣称临床准确率或复现历史指标。

离线验证与配置命令见根目录 README；真实患者数据和权重不提交到 Git。
