# 7×2 本地测试分片合同

本页用于配置发布入口、采集并行证据及实现同版收据。7×2 指七个独立 Vitest 测试进程在同一时段运行，每个分片使用两个 fork worker；峰值共十四个测试 worker，另有七个分片父进程。质量检查、审计和构建不占测试分片编号，仍遵守项目构建锁及 `npm run verify` 串行合同。

## 执行入口

项目的 `release:prepare` 必须解析并传递 `--workers=14 --shard-workers=2 --shards=7`；`workers` 是总测试 worker 预算，`shard-workers` 是每片预算，`shards` 是实际测试分片数。调度器同时启动全部七片，不能用长度为二的进程池轮转七片。使用冻结 checkout 内的脚本，不能从其他版本借用运行器。

2026-10-20 已上线的 `6a2dc9a4b` 调度器仍为四普通片加一媒体片、总预算上限4；本次技能更新没有修改它。部署使用前应在候选冻结之前补齐项目入口、调度器、进程采样与收据支持，并做聚焦验证及提交；若入口尚未实现，则明确 blocked，不运行旧配置冒充新合同。技能的离线 fixture 仅验证验收规则，不证明本机14 worker实跑稳定。

先安装锁定依赖，再以未过滤命令取得完整文件清单：

```text
npm exec -- vitest list --config=config/vitest.config.ts --filesOnly --json=<run>/test-inventory.json
```

将清单与冻结 Git 内全部 `src/tests/**/*.test.{ts,tsx}` 对账。七片分别执行下列命令（i为1至7），包括媒体测试，不加位置过滤器或 exclude：

```text
npm test -- --allowOnly=false --maxWorkers=2 --minWorkers=2 --pool=forks --shard=i/7 --reporter=default --reporter=json --outputFile=<run>/shard-i.json
```

在七个分片父进程存活时采集实际 fork worker PID 与所属父分片 PID，排除 npm/Node 包装进程、模型评估子进程、ffmpeg及其他后代。通过进程父子关系、实际 worker 命令及分片身份识别测试 worker；不能把任意后代计入，也不能把配置数写成观测数。定期采样，至少一帧必须同时观测七个分片各两个测试 worker。正常完成、失败或取消后回收所属子进程，保留报告和日志用于验收或诊断；整次部署验收成功且摘要落盘后，按 SKILL.md 第 4 节删除当次本地测试文档。

## 收据

所有收据、报告和日志来自同一冻结 SHA、同一 run；文件路径限制在该 run 目录。最外层 `receipt.json` 和包内 `.video2-local-verification.json` 的测试计划一致：

```json
{
  "testWorkers": 14,
  "testPlan": {
    "mode": "vitest-shards-v1",
    "workerBudget": 14,
    "shardWorkers": 2,
    "shards": 7,
    "manifest": "test-shards.json",
    "manifestSha256": "<本轮manifest摘要>"
  }
}
```

外层 tests 阶段使用实际 Node 可执行文件，args严格为：`[<checkout>/scripts/run-local-test-shards.mjs, <完整SHA>, <run绝对路径>, --workers=14, --shard-workers=2, --shards=7]`。

`test-shards.json` 保留原分片格式：`schemaVersion:1`、`status:verified`、`commit`、`workerBudget:14`、`shardWorkers:2`、`concurrency:7`、`inventory`、按序 `shards` 和新增的 `processSamples`。

- inventory：完整清单步骤的 executable/args/exitCode、log/logSha256、report/reportSha256、排序后的相对 files。未过滤 Vitest 清单与 Git 文件分母必须相等且不重复。
- shards：恰好按序为 `shard-1` 至 `shard-7`。每项记录实际 executable/args、独立 pid、workers:2、含时区的 startedAt/finishedAt、exitCode、log/logSha256、report/reportSha256；报告文件名为 `shard-i.json`。每片另保存 `shard-i.receipt.json`，内容为该项加固定 commit；额外字段不能覆盖目标 SHA。
- processSamples：实际进程采样，不允许由计划推导。每帧为 `{at: <含时区时间>, shards: [{pid: <分片父PID>, workerPids: [<实际测试workerPID>, <实际测试workerPID>]}]}`。父PID需匹配分片记录，采样时间位于其存活区间；worker PID必须为独立正整数且不能跨片重复或使用父进程PID。

汇总 `tests.json` 的每个计数等于七片之和，testResults按绝对文件名排序拼接。每个测试文件恰好出现一次且与完整清单相等；逐项断言状态与计数匹配，不允许失败/TODO/缺失。媒体测试和既有跳过均如实计数。

独立校验器同时检查七片时间区间相交，以及至少一帧真实采样包含十四个测试 worker。缺少实际采样、串行七片、仅两片轮转、五片旧格式或每片单worker均拒绝；其他原有源码、归档、依赖审计与内外收据检查保留。校验结果的 parallelism 同时输出配置与观测数。

## 失败和报告

超时、OOM、进程启动失败或覆盖不全都应记录为该次门禁失败。先诊断并保留原配置和现场；未经用户明确改变并发合同，不得降并发或修改单项测试时限。用户若另选低并发，应单独记录新合同及实际结果，不能标为7×2通过。

报告依次给出实际分片/每片worker/峰值观测、完整测试分母和跳过数、各片状态、质量与审计、包摘要及线上身份。没有7×2真实运行证据时明确写“技能规则和离线校验已更新，7×2全量尚未实跑”，不把技能文件变更当作性能或部署验证。
