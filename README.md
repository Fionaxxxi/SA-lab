# 公务员模拟面试语音作答分析

## 项目目录与当前入口

| 目录 | 用途 |
| --- | --- |
| [mobile](mobile/) | Android 客户端与本地语音分析 |
| [server](server/) | Python 网关、算法适配与桌面网页。网页代码位于 server/desktop/ |
| [contracts](contracts/)、[planner](planner/) | 端云接口与切分求解 |
| [scripts](scripts/) | 网关启动与实验入口 |
| [docs](docs/) | 开发说明、升级计划与课程资料。任务书和模板在 [docs/course](docs/course/) |
| [deliverables](deliverables/) | SAD V1.0、交付材料与历史报告 |
| [实验结果](deliverables/s456-results/) | 最新独立测试报告、联合日志与原始证据索引 |

双机实验与验收以 [S4–S6 阶段报告](docs/S4-S6实施计划与验收结果.md) 和结果目录为准。网页迭代见 [升级与真题在线验收计划](docs/网页端升级优化与真题在线验收计划.md)。百炼配置使用仓库根目录下被 Git 忽略的本地环境文件。

## 开发与运行说明

| 入口 | 内容 |
| --- | --- |
| mobile/ | Gradle 工程、录音和 WAV、SentencePiece JNI、Silero/Vosk/MiniLM、协调和反馈。 |
| models/prepare_models.py | 固定提交下载、模型文件 SHA256、manifest 和 Android 模型包生成。 |
| server/modules/ | 真实 VAD、ASR、语义及匹配。 |
| server/app.py | 网关启动，SA_MODULE_FACTORY 指向真实模块工厂。 |
| experiments/scripts/ | 实际样本检查、基线运行、统计、CER 和匹配质量。 |
| contracts/ | v1 候选契约、固定样例和错误约定。 |

阶段通过须按原 S0–S3 计划复核，特别是模型 token IDs、两机断网运行、人工标签、跨端容差和非作者签收。


无需手机的电脑端入口：experiments/scripts/analyze_desktop.py。电脑启动/内存测量、真实服务异常用例和固定回归样例见 [电脑验证说明](docs/desktop-validation.md)。手机与人工录音验证按用户安排后续执行。


APK 0.2.0 的节点计时面板、运行配置/样本自动关联及完整记录导出见 [实验操作说明](docs/experiment-workflow.md)。正式采集前先导出设备信息并用 mobile_experiment.py 生成配置。

质量审核统计、逐观测 CER 分布和报告入口见 [质量报告说明](docs/quality-report.md)。运行 python -m experiments.scripts.quality_metrics <审核JSON> --output <新目录>。

电脑浏览器前端现已提供，双击本机 outputs/打开电脑界面.cmd 自动打开。选择 WAV 或合成示例，页面直接显示转写、要点覆盖、证据及耗时，详见 [电脑前端说明](docs/desktop-frontend.md)。

