---
name: yunzhuan-deploy-aliyun
description: 使用云效 PAT API 和 Workbench CLI 的 video2 profile，按改动影响范围验证 Video2 不可变 Git SHA 后部署到阿里云 ECS，并核对真实运行版本。用于用户要求“云转部署阿里云”、云效发布、优化部署测试范围、排查 Codeup/Packages/公共执行器或确认阿里云运行版本时。
---

# 云转部署阿里云

以“ECS 上的 API 与 Web 在线进程均从本次冻结 SHA 的 Release 目录运行”为完成条件。云效流水线成功、Release 目录存在、`current` 软链正确或公网能打开，都不能单独证明部署完成。

## 测试范围：先判断影响，再执行门禁

普通发布和“快速上线”都按实际影响选测。先分析可信基线到目标 SHA 的累计差异。边界明确时采用 `affected`，将各项改动的完整测试文件取并集并去重。只有存在下表中的全量条件才用 `full`。修复阶段和正式发布都按此判断，正式发布仍须由云效执行必要门禁并由 `publish-verified` 校验收据。

| 改动性质 | 本轮测试范围 |
| --- | --- |
| 纯文档、注释，无运行时消费者 | 格式与相关静态检查；通常无需部署。若明确发布新 SHA，仍执行下述 quality 与 build-release |
| 局部页面、样式、展示文案 | 相关完整测试文件、共享交互回归和目标页面验收；无关业务与媒体测试可标记不适用 |
| 边界明确的单个业务模块 | 模块完整测试、直接和间接调用链及相关合同回归；涉及媒体链路时包含对应媒体测试 |
| 仅影响本地验证、开发辅助工具或其测试 | 选工具自身及相关入口的完整回归。与局部业务改动一起发布时合并选集，不扩大到无关模块 |
| 共享核心逻辑、鉴权、数据库/迁移、依赖或 lockfile、跨模块合同，或实际改变生产构建、全局测试执行或发布安全机制 | 全量测试（含媒体），并补充受影响链路验收 |
| 无可信基线、不能确定依赖/影响边界，或用户明确要求全量 | 全量测试；说明具体原因 |
| 同版本失败重试、重新部署已有可信制品 | 保留有效结果，仅恢复失败/未执行 Job；已晋级且输入不变的同 SHA/同 checksum 制品无需再测或重建，部署前仍核对有效收据、运行环境变化和本轮健康检查 |

**共用脚本按子命令判断。** 从 `package.json` 和实际 Job 命令追到改动分支，检查共用函数、参数、环境、退出码和输出。只给 `scripts/verify-build.mjs` 的本地 `verify` 增加 Schema 一致性预检，若 `typecheck`、`build`、测试执行、制品和晋级行为均不变，选脚本回归（如 `src/tests/buildVerification.test.ts`）及相关合同测试。同文件改到生产打包参数、全局测试发现或隔离、制品校验或晋级条件时须全量。不得按文件名、所在目录、共享入口或上次流水线拓扑决定范围。

在 `validation-plan.json` 的影响说明中记录实际调用链、受影响和未受影响的命令及证据。若选全量，启动前指出具体触发改动、未能界定的影响或用户要求。快速上线时，预检保留必要的工具链、审计、制品探针及已知失败和代表性链路，避免重复执行整个正式选集。预检不抵扣正式门禁。

执行前固定 `BASELINE_SHA`、`TARGET_SHA`，检查两者完整差异（含新增、删除、重命名）与可信基线的验证收据。基线须是候选祖先；若基线为局部验证发布，须核对其验证链并纳入此前未被有效证据覆盖的累计改动。失败或未完成验证的 SHA 不能自动成为可信基线。若此前共享核心改动尚未被有效证据覆盖，即使本次只修两份测试，累计全量验证义务仍在；只有经验证可复用的结果才能减少本轮新执行量。缺少缓存不能扩大本来明确的局部范围，也不能抹去已有全量义务。不能只看最后一次 commit。沿 imports、调用者、共享合同、动态加载、配置和非代码资源消费者判断影响；提示词、模板和配置不是天然的“纯文档”。

将范围决策保存为本轮 run-scoped `tmp/` 目录下的 `validation-plan.json`：基线/目标身份、模式（`full` / `affected`）、变更与影响依据、选中测试文件、未执行范围及不适用理由、必要 Job/命令、工具链/环境与输入摘要。运行前报告实际测试文件数、必要 Job 数及全量原因（如有）；没有可靠边界时扩大范围，禁止用空选集或 `--passWithNoTests` 冒充通过。

新 SHA 的实际发布始终保留 quality（完整类型检查、补丁格式、完整 lockfile 的 critical 生产依赖审计）、build-release、制品身份/摘要校验及部署后运行身份和健康检查。`affected` 模式未受影响的测试写“不适用/未执行”，不能写通过，也不要求先实现跨 SHA 缓存：本轮选中测试在目标 SHA 实跑即可。只有把旧执行结果计作本轮必要门禁时，才要求已验证的输入摘要与复用收据；不得手工拼接旧结果。

这是技能执行策略，不表示线上流水线已经支持局部选测。下次获授权部署时先核对持久化 YAML 与晋级校验是否支持本轮计划；仍固定旧四分片或不支持计划/复用校验时，先在部署授权范围内完成最小适配和聚焦验证，再正式运行；本次只更新技能时不得修改云效或启动测试。无法适配则报告具体阻塞，不静默扩大为整轮全量、删除必要门禁或宣称局部能力已上线。仅请求修改技能不授权修改云效或部署生产。

## 默认通道与网页登录边界

- 云效控制面默认使用本机 Keychain 中的 PAT：保存并回读 YAML、触发和读取 run、读取完整日志、取得精确 run 的制品下载信息。ECS 操作默认使用 Workbench CLI `video2` profile。两者分别验证，网页登录过期不代表 PAT 或 Workbench 失效。
- 启动时先做 PAT 只读请求和 Workbench 实际连接/小文件传输预检；正常路径不打开浏览器、不要求用户登录。具体 API、权限与并发检查见[云效环境预检](references/yunxiao-readiness.md)。
- 白名单和额度管理接口不可读时，以本轮精确 SHA 的 clone、Packages 上传/本地读取探针和 Job 调度证据验证实际能力；历史配置只标记为历史证据，不谎称已经回读当前管理配置。没有实际拒绝时不新建白名单、不扩权，不为补齐控制台截图而请求登录。
- 只有必要操作已被具体权限或接口能力阻塞、且 PAT/CLI 的受支持路径无法解决时，才考虑浏览器。先记录操作、HTTP/CLI 错误、已尝试的路径及阻塞影响；需要用户介入时说明这些具体原因，并仅请求必要凭据或权限。只有确实需要交互认证时才请求网页登录，不因可选元数据或清理视图不可见而要求登录。
- 必要门禁或运行身份缺失仍然阻塞发布。探针制品等非敏感临时产物若无管理 API，可记录精确名称/版本为待清理；本次新增的临时权限必须撤销，无法撤销时明确报告并请求必要协助，不能声称权限清理完成。

## 固定目标与边界

- Video2 根目录：`/Users/gkjiale/aigc/video2`
- GitHub 仓库：`git@github.com:jialezhang/video2.git`
- Codeup SSH 推送地址：`jingzhun@jingzhun-cn-hangzhou.devops.aliyuncs.com:codeup/video2.git`（用户名为 jingzhun）。
- Codeup 镜像：`https://jingzhun-cn-hangzhou.devops.aliyuncs.com/codeup/video2.git`
- 云效流水线：固定复用 Flow `1441793`，显示名可随候选 SHA 更新为 `video2-ci-<TARGET_SHA_SHORT>`；按本轮验证计划设置必要 Job，保留 quality、build-release 和 publish-verified；全量普通测试默认按历史耗时均衡拆成 10 个独立 Job，另加 quality、test-media、build-release，共 13 个必要验证 Job（publish-verified 另计）。正式运行前移除或禁用会自动发布的旧 VMDeploy Job，避免重复发布。
- Workbench CLI：固定 `--profile video2 --region cn-hangzhou --instance-id i-bp11prwf96sm8jc0agfu --user-name ecs-user --output json`；不得依赖当前默认 profile 或默认 root 用户。旧主机组 video2-production/video2prod 仅为历史部署配置，不是本通道的依赖。
- ECS 根目录：`/opt/video2`
- ECS 服务用户：`ecs-user`；必须复用 `/home/ecs-user/.pm2`，不得以 `root` 启动 Video2 PM2 应用。
- 公网入口：`https://47.98.184.79/`
- 部署记录：`/Users/gkjiale/aigc/video2-local/部署记录/部署记录.md`，必须保留在 Git 仓库之外。
- 不同步、覆盖或重建 `data/`、`storage/`、`.env`、SQLite 数据或其他受保护状态。
- 不强推 `main`、`present` 或 Codeup 分支，不覆盖并发提交。
- 云效直达 ECS 是用户明确授权后的替代发布通道。不得把它描述成 GitHub Actions 或 `present` 部署；不得为制造一致性而擅自移动 `present`。

## 0. 先证明云效环境可用

完整读取 [云效环境预检](references/yunxiao-readiness.md)。新候选启动本轮必要 Job 前完成以下检查；重新部署同一可信制品只复核必要访问、有效收据与变化的环境，不启动新测试矩阵：

1. 记录公共执行器与本地 Packages 下载端的实际出口 IP，优先通过已授权 API 核对白名单。管理配置不可读时按上节记录可见性缺口，并用本轮探针验证实际访问；仅在明确 IP 拒绝后补充精确 IP，应用范围仅含“代码管理”和“制品仓库”。ECS 经 Workbench OSS 中转收包，无需新增 ECS Packages 白名单。
2. 分别证明公共执行器能够读取精确 Codeup ref，并能够向 run-scoped Packages 路径上传和读取探针；本地也必须成功下载并校验该探针。优先用受支持 API 精确删除探针；无管理权限时记录待清理，不因此要求网页登录。
3. 云效公共 Alinux 3 环境使用平台的 `python38` 运行时，并核对测试子进程实际调用的 `python3`、`npm_config_python`、Node 22、`make` 和 C/C++ 编译器。安装 `python38` 或设置 `npm_config_python` 不会自动切换 `python3`；按预检参考设置 Job 独占 PATH，两个 Python 入口都须不低于 3.8，并在相同环境执行发布工具聚焦测试。未通过不启动正式矩阵。
4. 使用 npm 的 portable FFmpeg/FFprobe 包，不依赖公共执行器的交互式 `sudo` 或不稳定系统仓库。
5. 保存流水线后重新读取已持久化 YAML，核对源 ref、完整 `TARGET_SHA`、验证计划摘要、实际 DAG、`publish-verified` 必要依赖和运行时选择。页面标题或旧缓存名称不构成配置证据。
6. 确认持久化 YAML 不会自动触发旧 VMDeploy 发布；用 `workbench exec` 实际证明 video2 profile 能以 ecs-user 连接目标实例。用本次 run-scoped 小探针实测 upload 与 ECS stat/checksum，成功后才启动本轮必要 Job。Workbench 不可用则停止，不自动换发布通道。

7. 在同类公共执行器上，用冻结 SHA 的完整锁文件运行与 quality 相同的 npm 审计命令；连接探针、小包审计或本地成功不能代替完整审计预检。近期出现网络超时时，按参考文件在两个独立 Job 中验证同一修复方案后再启动矩阵。

预检失败先区分网络/工具链故障与有效审计发现的 critical 漏洞。前者继续有界诊断，后者按代码门禁处理；不要启动完整测试矩阵来重复制造同一失败。

## 1. 聚焦修复后冻结唯一候选

- 先整理已有失败、失败边界和受影响链路。修复阶段按“失败用例 → 受影响完整测试文件 → 相关回归”验证，在既有修复授权和预算内收敛；已知失败未清零前，不把全量矩阵当作修复循环的每一步。不放宽断言、时限或发布准入。
- 推送 Codeup 与启动云效矩阵前，先在本地完成三项确定性防漏门禁：
  1. 运行 `npm run verify`（前置校验 `config/supported-agent-combinations.json` 的 `schemaVersion` 与 `businessSchemaIdentity()` 一致，防止启动 `supported_combination_schema_mismatch` 拖垮真实服务端 E2E）。
  2. 按上面的影响分析执行相关完整测试文件。可用 `vitest related` 辅助发现消费者，再核对实际分支、动态加载和子进程入口，避免共用脚本或大模块的静态引用把本地聚焦集扩大到全仓。涉及 `src/db/schema.ts` / `src/db/migrate.ts` 或启动配置时，额外将 `phase4SupportedCombinationManifest.test.ts` 与 `phase4ProductionDefaults.test.ts` 纳入本地和云效预检聚焦集。
  3. 只要 `package.json` 或 `package-lock.json` 有改动，推送前先在本机用与云效/ECS 一致的 npm 10 版本执行一次 `npx --yes npm@10.9.4 ci --dry-run --ignore-scripts --no-audit`，提前暴露本机 npm 11 与目标环境 npm 10 的 lockfile/overrides 差异。
- 聚焦验证使用与正式 Job 相同的 Node/Python、依赖与必要媒体工具；本地诊断不能外推为云端环境已通过。需要云端 checkout 时可提交诊断候选，仅运行聚焦 Job；聚焦结果仅证明其范围，正式发布还须满足冻结计划中的全部必要门禁。
- 已知失败清零、相关回归和预检通过后，冻结候选及验证计划，按 `affected` 或 `full` 模式执行一次正式验证；首次发现的新失败按第 3 节恢复或返回聚焦修复，不直接开启另一轮全量。

1. 读取目标仓库的 `AGENTS.md` 和部署脚本，检查仓库根目录、remote、当前分支与脏工作树。
2. 取得用户指定的完整 40 位 `TARGET_SHA`；未指定时，先按仓库发布规则形成一个已提交候选，再冻结 SHA。
3. 验证候选对象存在且属于预期 `main` 历史。冻结后不追逐继续前进的 `main`。
4. 将精确 SHA 推送到独立 Codeup 分支，例如 `ci-target-<TARGET_SHA_SHORT>`。使用 compare-and-swap 或精确 refspec；推送后用 `git ls-remote` 证明远端 ref 等于 `TARGET_SHA`。
5. 不把本地未提交改动、可变分支名或工作目录现状当作发布身份。

## 2. 建立并行云效门禁

配置或检查流水线前，完整读取 [并行门禁参考](references/parallel-gate.md)，按验证计划选择拓扑。

`affected` 模式保留 quality、build-release，加上执行选定完整测试文件的 test-affected；仅受影响媒体测试进入 test-media，零测试仅限有充分依据的纯文档/注释。文件多时可拆分选集，但不固定启动四个全仓分片。实际测试集合必须等于计划选集；在收据中明确其余范围不适用。

`full` 模式在同一 Stage 默认创建 13 个独立验证 Job：quality、按历史耗时均衡的 `test-1` 至 `test-10`、test-media、build-release。它们互无串行 `needs`；publish-verified 依赖本轮全部必要 Job，另计。测试少于 10 文件时不创建空分片；用户指定分片数时从其要求。局部选集按体量拆分，不为凑十路扩大范围。

使用 [离线分片规划脚本](scripts/plan_test_shards.py) 为完整文件选集生成确定性清单；历史耗时需同类工具链/执行器，保留来源与时间，缺失时使用记录的保守估算。默认先放最重文件，再分配给当前估算负载最小的 Job。记录每片清单、输入摘要、估算与实测安装/测试/上传时间，验证并集准确且无重复。分片内部先保留现有单 worker 和文件隔离；不靠加 worker、共享数据库或放宽断言提速。

遵守以下约束：

- 每个 Job 都从 Codeup 精确 ref checkout，并在第一条业务命令前断言 `git rev-parse HEAD == TARGET_SHA`。
- 每个 Job 使用 Node 22 和独立的 `npm ci`。公共集群 Job 不共享工作目录或 `node_modules`。
- 每个 Job 在 `npm ci` 前断言 Python 与原生编译工具链；媒体 Job 按参考文件安装 portable FFmpeg/FFprobe。
- 全量模式的全部普通分片与媒体测试必须覆盖完整测试集合；局部模式覆盖计划选集及受影响链路。不得为了适配并发额度而遗漏必要测试、增加 skip 或改成 `continueOnFail`；已有 skip 单独记录。
- 并发额度优先读取受支持的已授权 API；不可读时明确标记额度未知，以本轮 Job 起止时间和实际重叠记录调度，不为读取“资源用量”要求网页登录。额度不足时仍保留计划中的独立 Job，由平台排队补位，报告实际并发与等待；局部模式只调度必要 Job。不自动开通计费或扩容。
- 单片测试目标约 10–15 分钟，并非完成时长保证；Job 预算包含安装、工具准备、测试、收据上传，按相近环境历史耗时/P95 留余量。接近预算先看进度与剩余负载；持续执行但预算不足时先重分片，不原配置整片重试。断言时限不变，下载等子步骤保留短超时与有界重试。
- 缓存仅用于依赖下载或按版本/摘要固定的工具；键包含 OS/架构、Node/ABI、lockfile 及工具版本。每个 Job 仍独立 npm ci，不共享可写 node_modules、工作树或测试数据库；冷缓存可正常完成，不能用缓存命中替代校验。
- `build-release` 可以与质量 Job 并行生成 pending artifact，但该制品在全部门禁成功前不可信、不可部署。

## 3. 晋级唯一可信制品

1. `publish-verified` 的 `needs` 必须覆盖本轮全部新执行的必要 Job，并逐项校验合法复用的原成功收据；普通全量无复用时为 13 个，实际依计划选集与分片数确定。累计必要门禁由新结果与有效复用共同满足，不要求旧成功 Job 在新 run 重跑，也不用假成功的空 Job 填满旧 DAG。
2. 只有全部必要 Job 成功、选集完整且不适用理由经过校验后，下载 `build-release` 的 pending artifact、校验：
   - 流水线源 SHA、制品 `.video2-build-commit` 与 `TARGET_SHA` 完全一致；
   - `dist/app/index.html` 存在；
   - SHA-256 与构建 Job 上传的校验文件一致；
   - 制品不包含 `.env`、`data/`、`storage/`、SQLite、Git 凭据或 SSH 密钥。
3. 将校验后的制品标记为 verified，收据绑定验证计划摘要、模式、基线/目标 SHA、run ID、选集与实跑/既有 skip 数、不适用范围、必要 Job 结果、工具链/输入摘要和制品 checksum。局部通过不能宣称全仓通过。
4. 任一必要门禁失败时禁止发布。这里的同一验证版本要求 SHA、验证计划、manifest/lock、测试清单、命令、工具链及相关环境配置一致；仅 SHA 相同不够。同版本只恢复失败或未执行的 Job，保留成功 Job 与隔离的 pending artifact。先读取 [成功结果复用与局部恢复](references/result-reuse.md)：原 run 无法应用更细分片时，可在已验证的同 SHA 跨 run 校验支持下新建仅补验选集的 run；由晋级器显式汇合原成功收据和新结果，分别记录制品来源与验证 run。停止或超时的 Job 不计成功，不重启有效成功 Job，不清理整个制品根目录。
5. 失败出现即报告具体文件/Job、已完成范围和恢复方向，不等待整轮结束才报告。先区分基础设施失败、代码失败与测试契约失败；共享故障按预检参考停止受影响运行。若全量多路分片已暴露系统性代码/契约阻断（例如启动 manifest 漂移），且本地通过复现与 `vitest related` 已能覆盖完整影响面，应立即取消剩余全量分片止损，避免白烧整轮算力；仅当剩余健康分片用于收集本地无法复现的额外环境证据时才保留至结束。代码或夹具修复返回第 1 节，集中完成聚焦验证后再形成下一正式候选；不得通过改弱断言、临时删改计划或放宽必要门禁晋级。
6. 基础设施恢复遵循[分层超时与恢复预算](references/yunxiao-readiness.md#6-审计网络超时与恢复预算)：先核对终态与恢复实际使用的配置，再使用已授权、受支持的单 Job 恢复能力；不猜 PAT 重试路由。PAT 不支持或网页登录过期，不等于原 run 不可恢复。恢复只补失败和未执行阶段，不能把整轮矩阵当作网络/工具链探针。预算不足造成的超时先按耗时重划该分片；只有证据表明原预算足够的偶发基础设施故障，才考虑一次有界原 Job 重试，重复同源超时立即返回诊断。
   - SHA 或配置改变时，先记录变更与失效证据范围，再做聚焦验证并重新确定计划；不得仅因新 SHA 就无条件重跑全矩阵。新候选需要正式全量时，先收敛修复再启动。
   - 跨 SHA/run 复用只有在输入摘要校验和晋级收据机制已实现并验证时才允许；收据保留原 SHA/run、命令、工具链、输入摘要及复用理由，不能把旧结果改称新版本实跑。现有汇合只支持同 run/SHA 时，明确能力限制，不靠手工拼接绕过；新制品仍绑定新 SHA，构建/审计等检查按实际输入变化判断。
   - 同版本只有在原 run 的受支持恢复路径确实不可用、必要配置无法应用，或必要证据/制品无法补回且当前晋级机制不能接纳补验时，才考虑整轮重跑；先说明阻塞证据、受影响 Job、为何不能局部恢复和额外时间/资源。不得因可选管理元数据缺失静默重启。
7. 同一 SHA 的单个时序断言只在已有至少一次同命令成功证据、日志显示其余用例通过且失败与资源时序一致时，允许一次不改门禁的复核。复核仍失败就按代码失败处理；不得增加 sleep、放宽断言或使用 `continueOnFail`。

## 4. 部署到 ECS

部署前完整读取 [Workbench CLI 可信制品传输](references/artifact-transfer.md)。普通部署使用：

```text
按验证计划执行云效必要门禁 → publish-verified → 本地校验可信制品 → Workbench CLI upload/exec（profile video2）→ ecs-user 发布与验收
```

1. 重新读取 `VALIDATION_RUN_ID` 的验证计划、全部新必要 Job 和 publish-verified SUCCESS，并验证全部复用成功收据，绑定源 SHA、制品版本和 checksum；全量模式核对计划中的全部普通分片、媒体、质量与构建门禁及合法复用来源。重新部署已有可信制品复核其原始有效收据，不触发新矩阵。禁止直接部署尚未晋级的 build-release 制品。
2. 优先用 PAT 读取 `ARTIFACT_ORIGIN_RUN_ID` 的成功构建制品输出，再由本地客户端下载匹配 SHA/来源 run 的 Packages 包，并对照验证 run 的晋级摘要；普通路径两个 run ID 相同。受支持的 Packages API 为次选。按[传输参考](references/artifact-transfer.md)校验版本、大小和摘要，保存到仓库 tmp 下的 run-scoped 目录；认证只在本地使用，不复制浏览器 Cookie 或 Bearer Token 到 ECS。
3. 校验包装包、唯一 Release tar/checksum、完整构建 SHA、dist/app/index.html 及敏感路径清单；只把经过校验的 Release 上传到 ECS 的独占 run-scoped 路径。
4. 所有 Workbench 命令显式指定 profile video2、cn-hangzhou、目标实例和 ecs-user。同一会话串行执行 upload/exec，长发布期间不并发发出诊断 exec；保存 JSON、stdout/stderr、本地与远端退出码、timed_out 与耗时；远端复算 checksum 后才能解包。
5. 复杂脚本通过显式 `/bin/bash` 执行。每次 exec 是独立 shell，不依赖上一次 cd/export；不得把超时、命令已发送或上传进度当完成。
6. Workbench 失败时先检查远端进程、日志与部署锁，确定前次命令是否仍运行，再决定恢复；不得盲目重发发布命令。没有完整运行时证据则 blocked。
7. 不自动转用 VMDeploy、浏览器传包、直接 SSH 或其他发布路线。用户已选择 Workbench CLI 为正常路径，不属于旧技能的紧急 fallback。
8. 不在 ECS 重新构建其他代码；复用目标制品内的发布脚本，以 prebuilt 模式安装锁定依赖并发布。
9. 敏感路径检查只匹配 Release 根目录的 .env*、data/、storage/、SQLite 和 SSH 私钥，不能误杀 src/**/storage/ 或依赖包的 data/。
10. 解包前拒绝绝对路径、路径穿越和指向 staging 外的链接。校验失败保留诊断证据，盘点精确临时路径后按用户授权范围处理，不清空共享目录。
11. 部署前检查运行中任务数；运行时不空闲则等待，不得强制切换。
12. 盘点 `/opt/video2`、目标 Release、共享 `.env`、业务数据库与日志目录的 owner/mode。不得修改受保护数据。
    在切换前记录 `current` 解析出的上一 Release 完整路径与 SHA；若不是 `/opt/video2/releases/<40位 SHA>` 下的真实目录，部署后不得自动清理历史 Release。检查目标制品中的发布脚本是否仍支持 `VIDEO2_RELEASES_TO_KEEP` 与 `VIDEO2_BACKUPS_TO_KEEP`；它可能在返回前调用 `prune-aliyun-artifacts.sh`。先盘点 Release 与备份数量，确认下列保留值均高于现有数量，避免验收前删掉回滚版本或数据库备份；若脚本不再接受该控制，不得继续部署。
13. 始终以线上服务用户执行发布：

   ```bash
   env PM2_HOME=/home/ecs-user/.pm2 \
     VIDEO2_RELEASES_TO_KEEP=2147483647 \
     VIDEO2_BACKUPS_TO_KEEP=2147483647 \
     RUNNER_TRACKING_ID= \
     VIDEO2_WORKFLOW_RUNTIME_DOMAIN_AGENT_VIDEO=mastra \
     VIDEO2_MEMORY_RUNTIME=mastra \
     bash /path/to/scripts/deploy-aliyun-release.sh \
       "$TARGET_SHA" "$STAGING_DIR" prebuilt
   ```

14. 将部署 stdout/stderr 保存到与 `TARGET_SHA` 绑定的日志，再向控制台输出短尾部摘要。部署脚本失败时必须自动恢复上一 Release；不要手工拼凑半成功状态。
15. 不以 `root` 调用 Release 内的 PM2。若发现 `/root/.pm2`，先证明其中没有 Video2 进程，再只清理该错误 PM2 实例的 Video2 状态。

## 5. 验证真实运行身份

部署脚本成功后，通过另一次 `workbench exec --profile video2 ... --user-name ecs-user` 独立运行目标 Release 自带的验证脚本；以下是 exec 的远端命令：

```bash
env PM2_HOME=/home/ecs-user/.pm2 \
  VIDEO2_WORKFLOW_RUNTIME_DOMAIN_AGENT_VIDEO=mastra \
  VIDEO2_MEMORY_RUNTIME=mastra \
  bash "/opt/video2/releases/$TARGET_SHA/scripts/verify-aliyun-runtime.sh" \
    "$TARGET_SHA"
```

必须取得以下全部证据：

- `/opt/video2/current` 解析到 `/opt/video2/releases/<TARGET_SHA>`。
- `video2-api` 与 `video2-web` 均为 `online`，且 PID 大于 0。
- 两个 PID 的 `/proc/<pid>/cwd` 都解析到目标 Release。
- 身份核验之后，内部 API、Web、Proxy 健康检查均为 HTTP 200。
- 最后访问公网首页；非维护模式必须为 200。受保护 API 返回 401 不代表服务故障。

PID 在健康检查过程中变化、cwd 不匹配、内部请求失败或公网异常都表示尚未完成。继续诊断或让自动回滚生效，不得只报告软链或目录状态。

## 6. 清理、记录与报告

1. 只有第 5 节全部验收通过后，按 [ECS Release 清理](references/artifact-transfer.md#ecs-release-清理) 盘点历史版本：保护本次目标 Release 和切换前记录的上一 Release；只有用户已看过准确待删清单并明确授权、且范围未变时，才自动处理历史版本，无需再次请求用户确认。未获此授权则保留并记录；失败、回滚或身份不明时不清理。清理后重新核对 `current`、两个 PM2 cwd、保留目录及磁盘空间。数据库备份、共享状态和发布日志不属于此次清理范围。
2. 清理前解析并盘点每个精确临时目标。只删除本次 run 的临时密钥、源码、staging 和 pending artifact；保留 verified 制品、当前与上一 Release。
3. 再次确认一次性 Codeup Deploy Key 和临时白名单已移除。公共执行器与本地 Packages 下载端的精确最小白名单可以保留，但要在报告中说明；旧 ECS 白名单未使用时明确记录，不擅自删除其他工作流的权限。
   清理优先使用受支持的已授权 API；没有创建权限时记录“未新增”，不为取得清理页截图请求登录。探针等非敏感临时产物的待清理项单列；本次新增权限未撤销时必须报告未完成并请求必要协助。
4. 更新仓库外部署记录。记录时间、完整 SHA、相对上版变化、并行门禁墙钟时间、部署与验收耗时、失败/重试、Release 清理清单与释放空间、本轮费用及核算证据、剩余风险。
5. 检查 Video2 工作树，明确现有未提交修改不属于已冻结 SHA。
6. 最终报告提供：
   - 云效 run 链接、验证模式、基线/目标 SHA、选测依据、全部必要门禁结果及未执行范围；重新部署时注明原制品收据；
   - 完整 `TARGET_SHA` 与制品 checksum；
   - 两个 PM2 PID 及目标 cwd；
   - 内部与公网 HTTP 状态；
   - 整体墙钟时间和最终成功链路时间；拆开预检、首次验证、修复/重测、排队、依赖准备、晋级、传包、发布和验收时间，不能把累计 Job 分钟当作墙钟；
   - 并行门禁墙钟时间与累计核分口径的区别；每片估算/实测、实际并发、复用/新执行文件数，以及每次重试范围和额外消耗；
   - 本轮用了多少钱：实际扣费、估算或无法核实；币种、费用范围、额外重试消耗及证据来源，遵循下节核算口径；
   - Workbench CLI 版本、profile video2、实例、登录用户、上传结果、远端 checksum、exec 退出码和耗时；确认旧 VMDeploy 未执行；
   - `present` 是否未变化；
   - 当前与上一 Release SHA、已删除的历史 Release 路径和释放空间；若未清理，说明原因；
   - 临时权限清理结果与未处理风险。
   - PAT/Workbench 能力预检、管理配置的可见性缺口、并发额度的证据来源、待清理制品；若用了浏览器，记录必要操作与 API/CLI 无法完成的具体原因。

### 本轮用了多少钱

- 每次部署结束（含失败或回滚）都在最终回复和仓库外部署记录中报告本轮费用。范围覆盖本轮所有预检、失败尝试、重试、成功发布与验收；绑定实际 SHA/run/Job 或账单项，去重汇总。复用历史成功收据不重复计作本轮新消耗，额外重试费用单列。
- 优先使用现有授权的只读账单、扣费明细和用量记录。记录金额、币种、计费时段、查询时间、来源及含税/折扣口径；分别列出云效构建、制品存储/流量、Workbench/OSS 传输及本轮新增 ECS 等实际发生的费用或未核实项。既有 ECS 包年包月等固定成本单列，不擅自分摊为本轮新增支出。
- 区分实际扣费、未出账估算和套餐/免费额度消耗。核实新增现金扣费为 0 时，仍报告已消耗的核分、流量或存储额度；尚未出账、账单无权限或查不到明细不代表免费，不能直接写“0 元”。
- 仅在实际资源规格、可计费时长/用量和当前适用单价均有依据时估算金额，注明公式、计费取整、套餐抵扣、优惠及假设。没有实际 CPU 核数时核分未知；不能用墙钟、累计 Job 分钟、内存大小或组织月累计用量直接推算本轮核分/金额。无法核实的项目单列，部分已知费用不得冒充完整总额。
- 最终回复明确写“本轮费用：已核实 ¥X（来源/口径）”，或“本轮费用：估算 ¥X（依据；实际扣费未核实）”；缺少必要证据时写“本轮费用：无法核实（缺少的账单/规格/单价；已知用量）”。使用实际币种，保留对应核算证据到本轮 `tmp/` 目录。
- 费用查询不可用时如实报告缺口，不因此重跑测试、阻塞已授权部署或要求无关网页登录；新增计费权限、购买套餐或开通付费资源仍需单独授权。仅修改本技能不授权查询账单、修改云效或再次部署。

缺少任一运行时证据时继续执行或明确报告阻塞，不要把“云效成功”“已上传制品”或“部署命令已发送”表述为线上已经运行目标版本。
