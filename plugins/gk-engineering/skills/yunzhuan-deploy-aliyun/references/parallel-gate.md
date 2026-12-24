# 云效单 Run 并行门禁

以 Video2 目标提交的 `scripts/yunxiao/flow.mjs` 和仓库 `docs/reference/2026-09-10-workbench-release.md` 为准。不要复制历史 YAML、临时控制器或把前置任务另拆成一个 Run。

## 1. 冻结输入

- 在权限受限的批次目录准备 `input.json`。填写 `targetSha`、`baselineSha`、`baselineReceipt`、`commitCoverageRecord`、`mode`、`reason`、`expectedSkippedByFile`、`media`、`timings`、`focus`。从可信配置提取 `connections.codeup` 和 `connections.packages` 的连接标识，不写密钥。
- 用可信基线到目标提交的累计差异逐项核对静态和动态消费者、共享合同、历史数据、替身以及既有 UI 入口。每类影响关联完整测试文件或列为未验证。完整测试文件为最小单位，`vitest related` 只能辅助判断。同步记录命令、工具链、锁文件、环境、摘要和未执行理由。
- `affected` 指定 `selectedTestFiles` 和 `notApplicable`，每组排除项都有 `files`、`reason`。零测试仅限已证实无运行时影响的纯文档或注释，须有 `zeroTestsReason`。新 SHA 保留质量和构建。`full` 自动枚举全部测试。准确列出媒体文件，普通与媒体不得重叠、遗漏。
- 聚焦集覆盖已知失败、不同消费者及代表性链路。只选本次必要执行的文件，不把完整正式清单再跑一次。补验的 `focus` 也不得夹带已保留文件。聚焦不能抵扣正式验证。
- 在仓库根目录运行 `node scripts/yunxiao/flow.mjs "$RUN_DIR/input.json" "$RUN_DIR/candidate"`。输出目录必须全新。检查 `validation-plan.json` 中的 `selectedTestFiles`、`testFilesByJob`、`requiredJobs`、`sources` 和 `retained`。正式清单由仓库编译器生成，技能内 `scripts/plan_test_shards.py` 仅供离线估算，不用它另写清单。保留历史秒数来源和工具链，缺失时仓库按 10 秒估算。

## 2. 提交和依赖

按[流水线持久化检查](yunxiao-readiness.md#3-流水线持久化检查)调用仓库的 `scripts/yunxiao/submit.py` 一次。核对生成的 `release-request.yaml` 只有一个 `verify_stage`。按实际依赖对账，不能硬编码任务数。

| 环节 | 本轮任务和检查 |
| --- | --- |
| 前置 | `preflight_job` 上传探针，`preflight_public_read_job` 依赖它并回读。另有 `audit_1_job`、`audit_2_job`、`python_focus_job`。正式任务等待回读、两项审计和聚焦验证。 |
| 正式 | 全量首次通常为 quality、test-1 至 test-10、test-media、build-release 共 13 项。实际键为 `quality_job`、`test_<n>_job`、`test_media_job`、`build_release_job`。按历史耗时均衡分配，局部及补验只为新选集创建非空任务。 |
| 晋级 | `publish_verified_job` 按 `needs` 等待本轮全部新必要任务，核验复用收据和精确覆盖。仅需补晋级时不能创建虚假成功 Job。 |

核对预检与验证的 Run ID 相同。首次默认全量共 19 个 Job，包括 5 个前置与 1 个晋级。补验时同 SHA、同环境且前置证据完整才可省略前置任务。诊断失败先看 `FAILED_FILES` 和原报告，随后按[逐文件补验](result-reuse.md)处理。

## 3. 各 Job 执行边界

- 每个任务核对 `git rev-parse HEAD`、`CI_COMMIT_SHA`、完整 `TARGET_SHA`、工作树、Node 22.22.0 和 `gate.mjs check`。检查实际使用的 Node、Python、原生编译工具链及独立 `npm ci`，不共享可写依赖或测试数据库。
- `quality_job` 执行仓库 `audit.sh`、`npm run typecheck`、`git diff --check`。保留 `npm audit --omit=dev --audit-level=critical` 的门禁语义，实际使用完整锁文件、固定审计版本与网络预算。low/moderate/high 进入风险摘要，critical 阻止晋级。前置审计不能抵扣正式质量任务。
- 普通与媒体任务使用 `install.sh` 校验固定摘要的 FFmpeg/FFprobe，调用 `node scripts/yunxiao/gate.mjs test <job>`。由 `reporter.mjs` 记录每个完整文件及断言计数，上传 `tmp/gate-receipt.json`。采集成功不能推断文件全部通过。不得换成只看退出码的脚本、仅截取日志或使用 `continueOnFail`。
- `build_release_job` 运行 `build.sh`。生产构建保留 `npm run build`、`.video2-build-commit`、`dist/app/index.html` 与 `dist/validation-plan.json`。在源码树之外打包，核对摘要后上传隔离的 pending 制品，不能直接部署。

## 4. 制品与晋级契约

1. 逐项比对计划、运行身份、原始 Packages 及日志，并核对复用文件加新执行文件恰好覆盖计划。任一文件失败、重复、遗漏、意外跳过、待办或全局异常均不能晋级。未执行范围单列，不能计为通过。禁止无条件发布。
2. 按[可信制品传输](artifact-transfer.md)核对制品版本和大小。使用 `sha256sum --check` 及仓库 `check-archive.py` 安全检查内外包。拒绝路径穿越与逃逸链接。先输出完整 tar 清单再检查，避免管道提前退出。敏感路径检查仅限 Release 根目录，保留 `^(\./)?(` 形式，拒绝 `.env`、`data/`、`storage/`、SQLite 和私钥，不能误拦 `src/**/storage/` 等源码。
3. 仅在 `publish_verified_job` 成功后，按[证据目录约定](result-reuse.md)执行 `node scripts/yunxiao/flow.mjs verify "$CANDIDATE_DIR"`。复核返回的两组来源、计划摘要、覆盖数、实际制品 checksum 及嵌入的原构建计划。复用候选包时仍须在本地验包。发生任何不一致禁止传包。历史可信制品按原有效合同复核。

## 5. 并发、超时与计费

- 优先通过已授权资源 API 核验当前并发额度；API 不可读时按[无网页登录的并发与额度核验](yunxiao-readiness.md#7-无网页登录的并发与额度核验)记录额度未知和实际 Job 重叠，不强制打开“Flow → 资源用量”。不要根据套餐宣传页、历史配置或已观察并发推定实际最大配额。
- 按现有配额调度计划中的独立 Job；局部模式仅运行必要 Job，不自动开通按量计费或弹性扩容。
- 公共集群按任务实际运行的 CPU 核数 × 分钟计核分。并行主要缩短墙钟时间，不会自动减少累计核分；独立 `npm ci` 可能略微增加核分。
- Job 排队时间不应记为构建核分，但必须计入整体发布墙钟时间。
- 以生成的 timeoutMinutes 为准，评估实际 P95、独立安装、工具准备与上传时间。预算不足时先分析缺少有效结果的文件并调整分组，不能借调整预算重跑已通过文件。
- 孤立时序断言有同输入成功证据时，只对受影响文件做一次有界复核。再次失败按代码问题处理，不增加 sleep 或放宽断言。
- 同一共享基础设施原因连续失败三次时停止受影响的剩余矩阵，诊断公共故障。孤立审计超时按预检参考的分层预算处理，保留仍健康的独立 Job；不要把请求重试次数当作整轮矩阵次数，也不要用重跑矩阵代替诊断。
