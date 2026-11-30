# S4 首轮自助跑测（干净一套）

本目录是一套完整的 S4 自助跑测记录：先按 `baseline` 生成 01/02，手机各跑 1 次全本地、全远程并导出 ZIP，登记实测带宽后 `cut` 生成 03-cut.json，再跑 cut 组，最后对三份 ZIP 做 `check`。

## 环境

| 项 | 值 |
|---|---|
| 时间 | 2026-11-30 23:00–23:50（UTC+8） |
| 手机 | HONOR 200（ELI-AN00，Android 16），`device_id android-63cb4fa7-7ff6-47d3-b177-694f670f574c` |
| APK | 0.3.5-s4-dev（vc9），构建提交 `9a6591a7`，SHA256 `8EFE7004…BC2F` |
| 模型 | rules-v2，`model_version modelset-e8f8c211226b-066409f3d9db-9ba59cbaae79` |
| 样本 | `S01.wav` SHA256 `c20bef21…`；样本清单 SHA256 `01ae303e…` |
| 网络 | 手机热点 `HONOR 200`；PC `10.149.79.19`，手机 `wlan1 10.149.79.249` |
| 实测链路 | 下行 84.69 Mbps、上行 26.14 Mbps、RTT 17 ms |

## 三组结果

| 组 | run_id | 模式 | 端到端 | 要点 |
|---|---|---|---:|---|
| 全本地 | `s4-local-45eafa47215b` | LOCAL | 28,858 ms | 4/4 |
| 全远程 | `s4-remote-d6744f0b76ab` | REMOTE | 5,468 ms | 4/4 |
| 最小割 | `s4-cut-99d83465a880` | MANUAL_MIXED | 4,831 ms | 4/4 |

最小割为 `0110`（M2+M3 远程），预测 4,950 ms，实测 4,831 ms，偏差 −2.40%。全本地 23,835 ms、全远程 5,073 ms 为同枚举下的对照。

## 校验（`check`）

| 文件 | 事件 | run | completion_rate | failed | p50 |
|---|---:|---:|---:|---:|---:|
| 01-validation | 9 | 1 | 1.0 | 0 | LOCAL 28,858 |
| 02-validation | 18 | 2 | 1.0 | 0 | LOCAL 28,858 / REMOTE 5,468 |
| 03-validation | 27 | 3 | 1.0 | 0 | CUT 4,831 / LOCAL 28,858 / REMOTE 5,468 |

三份均 `passed=true`、`unregistered_event_count=0`。

## 口径

- 导出前清空了手机端历史实验记录（保留模型与样本），因此每个 ZIP 内每次提交只有一次成功尝试，失败次数为 0。
- LOCAL 的 M2 为 20,828 ms（App 重启后首跑，冷态），REMOTE 的 M2 为 4,046 ms（热态）；两组不是同一热态，比较时需注明。
- 契约要求 M3 响应带 `text`，配套 APK 0.3.5；旧 APK 会报 `INVALID_PAYLOAD`。
- 本目录 JSON 入库时按仓库 `.gitattributes` 统一为 LF 行尾，字节数比手机导出的原件略小（每行少 1 字节），字段与取值不变。

## 文件

- `01-local.json` / `02-remote.json`：`s4_selfserve baseline` 生成
- `03-cut.json`：`s4_selfserve cut` 生成
- `cost-profile.json`：模块成本（传输项为 ESTIMATED）
- `cut-result.json`：16 种 placement 与最小割
- `01/02/03-validation.json`：三份 ZIP 的 check 结果
