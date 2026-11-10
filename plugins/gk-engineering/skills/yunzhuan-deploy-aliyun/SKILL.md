---
name: yunzhuan-deploy-aliyun
description: 通过云效 Flow 公共构建集群的并行质量门禁，通过 Workbench CLI 的 video2 profile 将 Video2 的不可变 Git SHA 安全部署到阿里云 ECS，并验证 PM2 在线进程的真实运行目录。用于用户明确要求“云转部署阿里云”、使用云效替代或绕过 GitHub Actions 发布、优化云效串行测试、排查 Codeup/Packages/公共执行器环境问题，或确认阿里云正在运行指定 Video2 版本时。
---

# 云转部署阿里云

以“ECS 上的 API 与 Web 在线进程均从本次冻结 SHA 的 Release 目录运行”为完成条件。云效流水线成功、Release 目录存在、`current` 软链正确或公网能打开，都不能单独证明部署完成。

## 固定目标与边界

- Video2 根目录：`/Users/gkjiale/aigc/video2`
- GitHub 仓库：`git@github.com:jialezhang/video2.git`
- Codeup SSH 推送地址：`jingzhun@jingzhun-cn-hangzhou.devops.aliyuncs.com:codeup/video2.git`（用户名为 jingzhun）。
- Codeup 镜像：`https://jingzhun-cn-hangzhou.devops.aliyuncs.com/codeup/video2.git`
- 云效流水线：固定复用 Flow `1441793`，显示名可随候选 SHA 更新为 `video2-ci-<TARGET_SHA_SHORT>`；保留七路门禁和 publish-verified，正式运行前移除或禁用会自动发布的旧 VMDeploy Job，避免重复发布。
- Workbench CLI：固定 `--profile video2 --region cn-hangzhou --instance-id i-bp11prwf96sm8jc0agfu --user-name ecs-user --output json`；不得依赖当前默认 profile 或默认 root 用户。旧主机组 video2-production/video2prod 仅为历史部署配置，不是本通道的依赖。
- ECS 根目录：`/opt/video2`
- ECS 服务用户：`ecs-user`；必须复用 `/home/ecs-user/.pm2`，不得以 `root` 启动 Video2 PM2 应用。
- 公网入口：`https://47.98.184.79/`
- 部署记录：`/Users/gkjiale/aigc/video2-local/部署记录/部署记录.md`，必须保留在 Git 仓库之外。
- 不同步、覆盖或重建 `data/`、`storage/`、`.env`、SQLite 数据或其他受保护状态。
- 不强推 `main`、`present` 或 Codeup 分支，不覆盖并发提交。
- 云效直达 ECS 是用户明确授权后的替代发布通道。不得把它描述成 GitHub Actions 或 `present` 部署；不得为制造一致性而擅自移动 `present`。

## 0. 先证明云效环境可用

完整读取 [云效环境预检](references/yunxiao-readiness.md)。启动七路矩阵前先完成以下检查：

1. 核对公共执行器与本地 Packages 下载端的精确出口 IP 和最小应用范围白名单；仅包含“代码管理”和“制品仓库”。ECS 经 Workbench OSS 中转收包，无需为本流程新增 ECS Packages 白名单。
2. 分别证明公共执行器能够读取精确 Codeup ref，并能够向 run-scoped Packages 路径上传和读取探针；探针验证后只删除该探针。
3. 云效公共 Alinux 3 环境使用平台的 `python38` 运行时，并断言 Node 22、Python 不低于 3.8、`make` 和 C/C++ 编译器可用。默认 Python 3.6 不能作为 `node-gyp` 回退环境。
4. 使用 npm 的 portable FFmpeg/FFprobe 包，不依赖公共执行器的交互式 `sudo` 或不稳定系统仓库。
5. 保存流水线后重新读取已持久化 YAML，核对源 ref、完整 `TARGET_SHA`、七路 DAG、`publish-verified` 依赖和运行时选择。页面标题或旧缓存名称不构成配置证据。
6. 确认持久化 YAML 不会自动触发旧 VMDeploy 发布；用 `workbench exec` 实际证明 video2 profile 能以 ecs-user 连接目标实例。用本次 run-scoped 小探针实测 upload 与 ECS stat/checksum，成功后才启动七路矩阵。Workbench 不可用则停止，不自动换发布通道。

7. 在同类公共执行器上，用冻结 SHA 的完整锁文件运行与 quality 相同的 npm 审计命令；连接探针、小包审计或本地成功不能代替完整审计预检。近期出现网络超时时，按参考文件在两个独立 Job 中验证同一修复方案后再启动矩阵。

预检失败先区分网络/工具链故障与有效审计发现的 critical 漏洞。前者继续有界诊断，后者按代码门禁处理；不要启动完整测试矩阵来重复制造同一失败。

## 1. 冻结唯一候选

1. 读取目标仓库的 `AGENTS.md` 和部署脚本，检查仓库根目录、remote、当前分支与脏工作树。
2. 取得用户指定的完整 40 位 `TARGET_SHA`；未指定时，先按仓库发布规则形成一个已提交候选，再冻结 SHA。
3. 验证候选对象存在且属于预期 `main` 历史。冻结后不追逐继续前进的 `main`。
4. 将精确 SHA 推送到独立 Codeup 分支，例如 `ci-target-<TARGET_SHA_SHORT>`。使用 compare-and-swap 或精确 refspec；推送后用 `git ls-remote` 证明远端 ref 等于 `TARGET_SHA`。
5. 不把本地未提交改动、可变分支名或工作目录现状当作发布身份。

## 2. 建立并行云效门禁

配置或检查流水线前，完整读取 [并行门禁参考](references/parallel-gate.md)。

在同一验证 Stage 中创建七个独立 Job；同一 Stage 内不声明彼此 `needs`，让云效默认并行调度：

1. `quality`：typecheck、`git diff --check`、critical 生产依赖审计。
2. `test-1`：普通测试 shard 1/4。
3. `test-2`：普通测试 shard 2/4。
4. `test-3`：普通测试 shard 3/4。
5. `test-4`：普通测试 shard 4/4。
6. `test-media`：五组 FFmpeg/媒体测试和有界依赖预检。
7. `build-release`：生产构建并上传 run-scoped 预构建制品及 SHA-256。

遵守以下约束：

- 每个 Job 都从 Codeup 精确 ref checkout，并在第一条业务命令前断言 `git rev-parse HEAD == TARGET_SHA`。
- 每个 Job 使用 Node 22 和独立的 `npm ci`。公共集群 Job 不共享工作目录或 `node_modules`。
- 每个 Job 在 `npm ci` 前断言 Python 与原生编译工具链；媒体 Job 按参考文件安装 portable FFmpeg/FFprobe。
- 普通测试的四个 shard 与媒体测试必须覆盖完整测试集合；不得为了适配并发额度而合并遗漏、跳过或改成 `continueOnFail`。
- 公共集群实际最大并发数从“Flow → 资源用量”读取。额度为 3 时仍保留七个 Job，由平台排队补位；不得退回一个 90 分钟串行 Job。
- 为每个 Job 设置与实际耗时匹配的短超时；依赖下载、媒体安装等子步骤使用更短的有界重试。
- `build-release` 可以与质量 Job 并行生成 pending artifact，但该制品在全部门禁成功前不可信、不可部署。

## 3. 晋级唯一可信制品

1. 新增 `publish-verified` Job，并让它 `needs` 全部七个验证 Job。
2. 只有七个 Job 全部成功时，下载 `build-release` 的 pending artifact、校验：
   - 流水线源 SHA、制品 `.video2-build-commit` 与 `TARGET_SHA` 完全一致；
   - `dist/app/index.html` 存在；
   - SHA-256 与构建 Job 上传的校验文件一致；
   - 制品不包含 `.env`、`data/`、`storage/`、SQLite、Git 凭据或 SSH 密钥。
3. 将校验后的制品标记为 verified，并记录云效 run 链接、run ID、目标 SHA、checksum 和各 Job 结果。
4. 任一门禁失败时禁止发布。若可在原 run 内恢复失败 Job，隔离保留该 run 的 pending artifact 供原晋级步骤校验；确认放弃该 run 后再精确清理。不得跨 run 拼接成功结果，不清理整个制品根目录。
5. 先区分基础设施失败与代码失败：clone 白名单、Packages 权限、Python/编译器和媒体二进制属于基础设施；typecheck、测试、构建和设计系统检查属于代码。不得通过改弱命令、跳过测试或放宽设计门禁把代码失败伪装成基础设施修复。
6. 基础设施恢复按[分层超时与恢复预算](references/yunxiao-readiness.md#6-审计网络超时与恢复预算)执行：请求内重试、独立诊断、失败 Job 恢复和整轮重跑分别计数。停止无变化的重复运行，不因“一次重试用完”停止仍有新证据的低成本诊断。只有改变的网络/工具配置通过完整预检后才恢复门禁。优先恢复原 run 的失败 Job；PAT 不支持时检查已授权 Flow UI 的单任务重试，不能直接推定整轮重跑是唯一选择。配置无法应用到原 run、原 run 已不可恢复或源 SHA 改变时才重跑全矩阵，并记录原因及额外消耗。代码失败默认只允许一个修复后继：提交最小代码修复、冻结新的 SHA、推送新的精确 Codeup ref，并重新运行全部门禁。
7. 同一 SHA 的单个时序断言只在已有至少一次同命令成功证据、日志显示其余用例通过且失败与资源时序一致时，允许一次不改门禁的复核。复核仍失败就按代码失败处理；不得增加 sleep、放宽断言或使用 `continueOnFail`。

## 4. 部署到 ECS

部署前完整读取 [Workbench CLI 可信制品传输](references/artifact-transfer.md)。普通部署使用：

```text
七路云效门禁 → publish-verified → 本地校验可信制品 → Workbench CLI upload/exec（profile video2）→ ecs-user 发布与验收
```

1. 重新读取精确 run 的七路门禁及 publish-verified SUCCESS，绑定源 SHA、制品版本和 checksum；禁止直接部署尚未晋级的 build-release 制品。
2. 使用已授权的 Packages API 下载到仓库 tmp 下的 run-scoped 目录；认证只在本地客户端使用，不复制浏览器 Cookie 或 Bearer Token 到 ECS。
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
4. 更新仓库外部署记录。记录时间、完整 SHA、相对上版变化、并行门禁墙钟时间、部署与验收耗时、失败/重试、Release 清理清单与释放空间、剩余风险。
5. 检查 Video2 工作树，明确现有未提交修改不属于已冻结 SHA。
6. 最终报告提供：
   - 云效 run 链接与七个门禁结果；
   - 完整 `TARGET_SHA` 与制品 checksum；
   - 两个 PM2 PID 及目标 cwd；
   - 内部与公网 HTTP 状态；
   - 整体墙钟时间和最终成功链路时间；
   - 并行门禁墙钟时间与累计核分口径的区别；
   - Workbench CLI 版本、profile video2、实例、登录用户、上传结果、远端 checksum、exec 退出码和耗时；确认旧 VMDeploy 未执行；
   - `present` 是否未变化；
   - 当前与上一 Release SHA、已删除的历史 Release 路径和释放空间；若未清理，说明原因；
   - 临时权限清理结果与未处理风险。

缺少任一运行时证据时继续执行或明确报告阻塞，不要把“云效成功”“已上传制品”或“部署命令已发送”表述为线上已经运行目标版本。
