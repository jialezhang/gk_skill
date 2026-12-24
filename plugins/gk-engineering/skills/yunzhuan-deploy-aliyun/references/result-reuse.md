# 测试按文件恢复

分片只是并行调度单位。禁止整片重跑，禁止用原分片 retry 代替筛选。先核对来源 Run 的终态、配置、SHA 和逐文件结果。仅对需要补验的文件重新分组，保留独立健康任务和隔离的 pending 包。正在运行或有意停止的任务不能自动重发。

## 1. 保存一轮完整证据

每个候选使用独立私有目录。另保留之前各轮原始目录，不能覆盖。按[区域 PAT 操作](yunxiao-readiness.md#已实测的-pat-操作)读取完整数据，不把凭据、带签名 URL 或原始任务参数写入长期报告。

- 编译和提交保留 `validation-plan.json`、`release-request.yaml`、`request.json`、`release-intent.json`、`release-readback.json`、`release-run-id.txt`。精确 Run 的终态 GET 原文存为 `terminal.json`，检查流水线、配置版本、精确 ref 和源 SHA。
- 保存每个任务的 `job-<id>-steps.json`、`job-<id>-step-<index>-full.log` 和 `job-<id>-log-receipt.json`。日志收据含 `run`（字符串）、`name`（去掉 `verify_stage-`）、`job`、`sha`、`terminal`、`files`（日志文件名到 SHA-256）。核对所有步骤和真实 checkout。
- 每个成功采集任务按该任务 Packages 输出下载原始外包为 `<name>.tgz`，如 `test_1_job.tgz`。核对 module、版本、大小、传输摘要及 `gate-receipt.json` 与日志 `FILE_RECEIPT_SHA256`。不要重新打包。`FAILED_FILES` 用于定位，不能替代收据。采集任务即使 SUCCESS 也可能含失败文件。
- `scripts/yunxiao/evidence.mjs` 会复核来源 DAG、任务身份、命令、日志和包。证据异常时先从原 Run 找回，缺失、篡改或旧版整片报告不能手工改写为 v3 凭据。若编译器无法接纳，先诊断，保留有效结果并报告阻塞，不省略来源目录重新启动。

## 2. 确定失效范围

| 情况 | 处理 |
| --- | --- |
| 一个分片中部分断言失败 | 只选失败文件及受影响消费者，保留同组输入等价的成功文件。失败文件内的单个通过用例不单独复用。 |
| 未执行、超时、取消、全局错误或报告不完整 | 保留其他有效收据。无法找回完整证据的文件均未验证。若缺口恰好覆盖整组，先说明逐文件缺证依据和额外消耗，再只按缺口分配任务。不能从截断日志推断通过。 |
| 同 SHA、同环境 | 保留已核实的质量、构建与前置结果。只缺非测试门禁时不重测有效文件。预检失败先修复其原因，直接重试仅限范围吻合的非测试任务且不得连带重启有效任务。 |
| 新 SHA | 重新验证质量和构建。按实际依赖精确判断哪些测试失效。未覆盖的累计义务仍从可信基线计算，不得改用失败版本作基线。 |
| 已晋级且同 SHA、同 checksum | 核实有效收据与环境变化后直接进入传输和运行验收，不触发验证 Run。 |

本地先集中修复和验证失败文件、受影响合同、替身及正常路径。补验输入沿用首次结构与可信基线，保留累计选集。`impact` 必须逐项对应上次候选到本次候选的 Git 差异。同 SHA 填空对象。每个变更路径对应 `files` 和 `reason`，列出受影响的完整文件及核对依据。变动测试自身自动失效。代码、配置、fixture、运行时读取的文档和资源都要沿消费者复核，静态引用只能辅助。不得用空列表跳过真实消费者。边界不明则扩大到有依据的范围并说明。共享工具链、锁文件、环境或测试执行变化可能使全部旧结果失效。

## 3. 只编译一次补验计划

在 Video2 根目录执行，下列变量指向本轮全新目录和上一轮已保存的完整证据目录。

```bash
node scripts/yunxiao/flow.mjs "$RUN_DIR/repair.json" "$REPAIR_DIR" "$PREVIOUS_DIR"
node scripts/yunxiao/flow.mjs check "$REPAIR_DIR"
```

- 逐项核对 `sources`、`retained`、`unchangedTree`、`invalidated`、`runtime`、原 SHA、Run、Job、计划、命令和结果摘要。检查旧结果的传递依赖和动态输入确实等价。不能仅凭 SHA 相同复用。
- `testFilesByJob` 的并集必须等于失败、未验证、受影响及新纳入文件去重后的集合。与有效保留集合不相交，两者并集恰为 `selectedTestFiles`。复核 `focus` 也不夹带已保留文件。缺失、重复、新增 skip、未知状态或放宽断言时禁止晋级。
- 报告各轮复用量、补验清单、失效理由、必要任务和成本。批准范围内通过 `scripts/yunxiao/submit.py` 对补验目录提交一次，不单独发预检。再次失败要用刚结束的补验目录作为新的 `PREVIOUS_DIR`，保留所有有效来源。严禁原样重启成功任务或直接 retry 失败的晋级任务来掩盖测试失败。
- 本地使用 `node scripts/yunxiao/flow.mjs verify "$REPAIR_DIR"` 复核全部证据。分别记录 `ARTIFACT_ORIGIN_RUN_ID`（`artifactOriginRun`）、构建计划 `artifactPlanDigest`，以及 `VALIDATION_RUN_ID`（`runId`）、验证计划 `planDigest`。禁止改写包内计划或手工拼接结果。

## 适配验收

先用隔离临时数据验证合法汇合及以下拒绝路径：错 SHA/run/配置/工具链或输入摘要、缺失/失败/取消的必要结果、空分片、漏文件、跨片重复、意外 skip、旧部分日志冒充成功、制品版本或 checksum 不匹配，以及依赖未完成时提前晋级。核对并行收据时以已校验唯一 Job 身份对齐，不能因字典序与数值序不同误判后重跑。

这些离线验证只证明校验器逻辑；真实执行与晋级必须由本轮云效日志及完整收据证明。报告分别列出复用与新执行文件数、来源 run、实际并发、排队/准备/测试/上传耗时、恢复开销及未覆盖能力。
