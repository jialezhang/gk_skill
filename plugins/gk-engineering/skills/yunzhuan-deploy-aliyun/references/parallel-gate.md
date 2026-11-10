# 云效并行门禁参考

## 目录

1. Job 拓扑
2. 公共前置断言
3. 各 Job 命令
4. 制品与晋级契约
5. 并发、超时与计费

## 1. Job 拓扑

先按主技能确定 `validation-plan.json`。本页描述局部验证，并规定全量默认十个普通测试分片；拓扑由本轮必要选集决定。

### 局部验证（affected）

必要拓扑为 `quality`、`build-release`、`test-affected`（有普通测试时）、`test-media`（有受影响媒体测试时）→ `publish-verified`。无运行时影响的纯文档/注释通常不部署；若明确发布新 SHA，quality 与 build-release 仍执行，测试可按有证据的空选集标记不适用。重部署同一可信制品复用原晋级收据，不新建验证 run。

执行前冻结计划：

- `BASELINE_SHA`、`TARGET_SHA` 与可核验的基线收据；包含全部累计待验证改动，不能只看最后一次 commit。
- `mode`、变更文件、依赖/调用链分析、选定完整测试文件、未执行范围及不适用理由；测试/构建配置、共享资源和动态依赖必须纳入影响分析。
- 必要 Job、实际命令、工具链/环境、manifest/lock 和相关输入摘要；计划内容生成稳定摘要，Job 与晋级步骤使用同一摘要。

选集从完整仓库测试清单中解析出准确路径，按参数数组传给 `npm test -- <files...>`；路径必须存在且确为测试文件，重命名/删除须有替代覆盖。Vitest 的 related/changed 或按文件名匹配只能辅助分析，不能单独证明动态依赖和共享合同没有影响。普通与媒体选集分开，跨链路测试归入实际所需环境。

每个测试 Job 输出实际执行文件清单及通过、失败、既有 skip 数。晋级时与计划逐项对账，不只检查退出码；空选集不得调用 `--passWithNoTests`，也不能创建不执行测试却宣称成功的占位 Job。全量模式的媒体排除列表仅用于分片去重，局部模式不得照抄成遗漏受影响媒体测试。

`quality` 与 `build-release` 使用下文命令，不降低类型、审计或构建要求。`publish-verified` 的 `needs` 只包含本轮必要 Job，并验证计划摘要、SHA、选集覆盖和不适用理由。计划之外的测试不适用与失败、未完成是不同状态；必要 Job 的 skipped/cancelled/unknown 均不能通过。

该模式需要持久化 YAML 和晋级端实际支持计划校验。仍固定旧分片数或不支持计划校验时，在获授权部署的范围内先完成适配及聚焦验证，至少覆盖有效局部计划、漏跑/空选集、计划摘要或 SHA 不符及必要 Job 失败的拒绝。仅改本文不表示这些能力已实现；不能在本地手工确认后绕过旧晋级合同。

### 全量验证（full）

默认拓扑为 quality、test-1 至 test-10、test-media、build-release，共 13 个独立验证 Job；publish-verified 另计。独立 Job 位于同一 Stage，互无串行 needs，晋级器依赖本轮全部必要 Job。局部模式和重划的补验选集只建立必要 Job；原成功 Job 可按 [复用合同](result-reuse.md) 保留，不能创建空成功 Job 冒充复用。

使用 `scripts/plan_test_shards.py` 为已确认的普通测试选集生成显式清单：

```bash
python3 scripts/plan_test_shards.py \
  --manifest "$RUN_DIR/ordinary-test-files.json" \
  --timings "$RUN_DIR/test-duration-seconds.json" \
  --target-sha "$TARGET_SHA" --shards 10 \
  --output "$RUN_DIR/shards.json"
```

脚本路径相对本技能目录，实际调用使用其绝对路径。manifest 为准确完整测试路径数组；timings 为路径到测试秒数的对象，无历史时省略。脚本使用最长耗时优先分配，加入默认每文件 5 秒进程/导入估算；未知文件使用已知选集耗时中位数且至少 1 秒，这些只是可调整估算，不能作为通过证据。保留耗时来源、工具链和安装/导入成本；跨环境或过期数据需重新评估。小选集自动减少分片数，拒绝空/重复/越界路径和覆盖已有输出。

先从完整测试清单分离普通与媒体组，所有完整文件恰好归属一个执行者；脚本只做规划，不判断业务影响，也不替代执行收据。将分配清单及摘要纳入 validation-plan；晋级器验证实跑清单逐项相等，包含全部必要测试且无重复。不要用固定 `--shard=i/4` 替代耗时均衡的显式清单。

平台配额不足时让独立 Job 排队，报告实际重叠；不能据历史十路成功推定当前最大额度，不自动扩容或付费。移除旧 VMDeploy，只有晋级成功后才由 Workbench 发布。

## 2. 公共前置断言

每个验证 Job 都先执行等价检查：

```bash
set -Eeuo pipefail

: "${TARGET_SHA:?TARGET_SHA is required}"
test "${#TARGET_SHA}" -eq 40
test "$(git rev-parse HEAD)" = "$TARGET_SHA"
test -z "$(git status --porcelain)"

node_major="$(node --version | sed -E 's/^v([0-9]+).*/\1/')"
test "$node_major" = "22"
python3 - <<'PY'
import sys
assert sys.version_info >= (3, 8), sys.version
PY
command -v make >/dev/null
command -v gcc >/dev/null
command -v g++ >/dev/null
npm ci
```

流水线源必须固定在 `ci-target-<TARGET_SHA_SHORT>`，环境变量保存完整 `TARGET_SHA`。分支名只能帮助定位，不能代替 SHA 断言。公共 Alinux 3 配置使用 `python38`，并按[云效环境预检](yunxiao-readiness.md#2-公共执行器工具链)设置 Job 独占 Python 入口；上述 `python3` 断言必须检查测试子进程真正使用的解释器，不能只验证已安装的另一条命令。

## 3. 各 Job 命令

### quality

先完成[完整审计预检及分层超时配置](yunxiao-readiness.md#6-审计网络超时与恢复预算)。下面仅表示必须保留的门禁语义；实际命令显式固定审计源、npm版本和超时，使用与预检一致的命令片段。安装源可与审计源不同。

```bash
set -Eeuo pipefail
npm run typecheck
git diff --check
npm audit --omit=dev --audit-level=critical
```

`npm audit` 可以报告 low/moderate/high，但仅 critical 阻止当前发布。完整报告仍进入运行证据和风险摘要。

### test-1 至 test-10（全量默认；选集/恢复可更少）

每个 Job 从冻结计划中提取属于自己的准确清单，先校验计划摘要、SHA、非空和路径；以数组执行完整文件，保留现有 worker/隔离配置：

```bash
set -Eeuo pipefail
mkdir -p tmp/storage-owner
mapfile -t selected_files < "$JOB_TEST_FILES"
test "${#selected_files[@]}" -gt 0
npm test -- --allowOnly=false --run "${selected_files[@]}" \
  --reporter=default --reporter=json --outputFile.json=tmp/validation-report.json
```

每片上传完整 JSON 报告和经验证的收据。观察到部分文件通过但 Job 超时、停止或存在未处理异常，不等于完整成功收据。孤立失败保留其他健康 Job；代码修复先跑失败完整文件和调用链回归。预算耗尽且持续有进展时，不按同一大分片原样再跑；按 [局部恢复](result-reuse.md) 保留有效结果并将受影响选集重划为更小的并行 Job。

### test-media

以下是全量模式的完整媒体组；局部模式只执行计划中受影响的完整媒体测试文件，仍使用相同依赖预检：

```bash
set -Eeuo pipefail
bash scripts/install-ci-media-dependencies.sh
mkdir -p tmp/storage-owner
npm test -- --run \
  src/tests/aliyunNlsTranscriber.test.ts \
  src/tests/copilotWorkflowRunner.test.ts \
  src/tests/experimentVisualMedia.test.ts \
  src/tests/openAiCompatibleProvider.test.ts \
  src/tests/videoBreakdownMedia.test.ts
```

媒体依赖脚本必须保留独立短超时和有限重试。不要在公共容器内使用需要交互密码的 `sudo`。

公共镜像无法稳定提供系统 FFmpeg 时，将 `@ffmpeg-installer/linux-x64@4.1.0` 与 `@ffprobe-installer/linux-x64@5.2.0` 安装到 Job 独占临时目录，并让依赖预检明确输出所用二进制路径。不要把该目录打进 Release。

### build-release

```bash
set -Eeuo pipefail
: "${TARGET_SHA:?TARGET_SHA is required}"
: "${RUN_ID:?RUN_ID is required}"

npm run build
test -f dist/app/index.html
printf '%s\n' "$TARGET_SHA" > .video2-build-commit

artifact_dir="$(mktemp -d)"
artifact="${artifact_dir}/video2-${RUN_ID}-${TARGET_SHA}.tar.gz"
checksum="${artifact}.sha256"

tar \
  --exclude='./.git' \
  --exclude='./.env' \
  --exclude='./node_modules' \
  --exclude='./data' \
  --exclude='./storage' \
  --exclude='./tmp' \
  --exclude='./logs' \
  --exclude='./coverage' \
  --exclude='./playwright-report' \
  --exclude='./test-results' \
  -czf "$artifact" .

sha256sum "$artifact" > "$checksum"
```

通过云效 `ArtifactUpload` 或当前版本等价的制品上传步骤保存 tar 和 checksum。输出目录必须位于源码树之外，避免 tar 在归档时读取自身。制品名称必须同时包含 run ID 与完整 SHA，防止不同 run 或分支碰撞。

## 4. 制品与晋级契约

`publish-verified` 使用 `needs` 等待本轮全部必要 Job，默认全量为 13 个验证 Job，实际依冻结计划确定。先对账验证计划摘要、执行身份和测试集合，再检查制品。不要使用 `continueOnFail`、`always` 后无条件发布，或仅检查构建 Job。

下载 pending artifact 后执行：

```bash
set -Eeuo pipefail
sha256sum --check "video2-${RUN_ID}-${TARGET_SHA}.tar.gz.sha256"

inventory="$(mktemp)"
tar -tzf "video2-${RUN_ID}-${TARGET_SHA}.tar.gz" > "$inventory"

grep -Fxq './.video2-build-commit' "$inventory"
grep -Fxq './dist/app/index.html' "$inventory"
if grep -Eq '^(\./)?(\.env($|\.[^/]+$|/)|data/|storage/|[^/]*\.sqlite([.-][^/]*)?$|id_(rsa|ed25519)($|/))' "$inventory"; then
  echo 'Protected state or credentials found in artifact' >&2
  exit 65
fi

staging="$(mktemp -d)"
tar -xzf "video2-${RUN_ID}-${TARGET_SHA}.tar.gz" -C "$staging"
test "$(tr -d '[:space:]' < "$staging/.video2-build-commit")" = "$TARGET_SHA"
test -f "$staging/dist/app/index.html"
```

不要在 `set -o pipefail` 下使用 `tar -tzf ... | grep -q`；`grep` 提前退出可能让 `tar` 因 SIGPIPE 返回失败。先完整生成清单再检查。

晋级记录至少绑定：`RUN_ID`、`BASELINE_SHA`、`TARGET_SHA`、验证模式及计划摘要、选集/实跑清单与计数、不适用范围及理由、工具链/环境及输入摘要、artifact 名称、SHA-256、全部必要 Job 的 success 状态。全量模式须证明全部普通分片与媒体组覆盖完整清单。只有该记录存在时，部署步骤才能取得制品。本地下载必须精确绑定该 run 的 Packages 名称、版本和晋级 checksum，不能用 latest；合法复用必须同时绑定制品来源 run 和本轮验证 run，详见复用合同。历史可信制品按原计划合同复核，不因新增计划字段而强制重测。

旧结果只有在既有受支持校验器证明输入、命令、工具链/环境等价，并生成含原 SHA/run、输入摘要及复用理由的收据后，才能计作本轮必要门禁；原 run 不改写。局部模式把未受影响范围记为不适用，并不等于跨 SHA 复用了测试通过结果。没有复用能力时，重新执行本轮选中的测试即可，不自动升级成全仓重跑。

若 Packages 下载结果是包含 Release tar 与 checksum 的外层包装包，先解开包装包再执行上述校验；不要对包装包本身读取 `.video2-build-commit`。

受保护状态只按 Release 根目录判断。`src/**/storage/`、依赖包内的 `data/` 等代码路径不是线上共享状态；不要使用 `(^|/)data/` 或 `(^|/)storage/` 这类任意层级匹配。修改表达式后，用真实制品 inventory 证明允许代码目录，再用 `.env`、`data/`、`storage/`、SQLite 和 `id_ed25519` 的根目录样例证明仍会阻止敏感内容。

## 5. 并发、超时与计费

- 优先通过已授权资源 API 核验当前并发额度；API 不可读时按[无网页登录的并发与额度核验](yunxiao-readiness.md#7-无网页登录的并发与额度核验)记录额度未知和实际 Job 重叠，不强制打开“Flow → 资源用量”。不要根据套餐宣传页、历史配置或已观察并发推定实际最大配额。
- 按现有配额调度计划中的独立 Job；局部模式仅运行必要 Job，不自动开通按量计费或弹性扩容。
- 公共集群按任务实际运行的 CPU 核数 × 分钟计核分。并行主要缩短墙钟时间，不会自动减少累计核分；独立 `npm ci` 可能略微增加核分。
- Job 排队时间不应记为构建核分，但必须计入整体发布墙钟时间。
- 单片测试目标约 10–15 分钟；普通 Job 可从 20 分钟预算起评估，并计入独立安装、工具准备和上传。quality 15、media 20、build 15、publish 5 分钟仅作起点，按相近环境 P95 和冷缓存成本留余量。若单个重文件已接近预算，提前单独安排或诊断，不依赖超时后整片重跑；测试断言时限不变。
- 单个测试分片的孤立时序断言只有在同一 SHA、同一命令已有成功 run，且失败日志显示其余测试通过时，才允许一次原命令复核。不得通过增加 sleep、修改预期或 `continueOnFail` 把波动隐藏掉；复核再次失败就停止并按代码问题处理。
- 同一共享基础设施原因连续失败三次时停止受影响的剩余矩阵，诊断公共故障。孤立审计超时按预检参考的分层预算处理，保留仍健康的独立 Job；不要把请求重试次数当作整轮矩阵次数，也不要用重跑矩阵代替诊断。
