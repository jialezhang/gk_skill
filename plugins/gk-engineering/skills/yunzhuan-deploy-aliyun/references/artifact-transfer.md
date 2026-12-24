# Workbench CLI 可信制品传输

## 固定连接

官方 `workbench` 已配置 profile `video2`。每次命令显式传入参数，默认用户名是 root，不可省略 ecs-user：

```bash
workbench exec --profile video2 --region cn-hangzhou \
  --instance-id i-bp11prwf96sm8jc0agfu --user-name ecs-user \
  --output json --timeout 30 --command 'id -un'
```

先用 `workbench version` 记录版本，再检查本机 `workbench exec --help` 与 `upload --help`，以实际安装版本为准；v1.0.1 不支持 `--version`。profile 连接与云效网页登录独立，先运行上述只读命令，不因浏览器过期重建凭据。同一 profile/实例的调用会复用 session，所有 upload/exec 必须串行等待完成；长发布 exec 未结束时不要再发 exec 读取日志，实测会导致输出混入、缺失或超时。exec 每次按独立 shell 状态组织命令；通过 subprocess 参数数组传递复杂命令，或将脚本上传后显式 bash 执行，避免本地 shell 展开远端变量。本地进程退出码与 JSON exit_code 都必须是 0，timed_out 不得为 true，且业务证据完整。v1.0.1 实测超时可同时返回 JSON exit_code=0 和本地退出码124，不能只看 JSON。

## 可信制品与上传

新流程必须先执行 `node scripts/yunxiao/flow.mjs verify "$CANDIDATE_DIR"`。核对 `artifactOriginRun` 与 `artifactPlanDigest` 对应的原构建和包内计划，另核对 `runId` 与 `planDigest` 对应的晋级和验证计划。不可强制两组来源相等。新旧结果必须绑定同一个发布 SHA 和实际包摘要。

1. 重新读取 Flow 1441793 的精确验证 run，确认其全部新必要 Job 与 publish-verified SUCCESS，并逐项校验合法复用的原成功结果；默认全量核对十个普通分片及质量、媒体、构建的全部必要结果，局部模式核对选集覆盖和未执行范围的不适用理由。源 SHA、制品版本、晋级 checksum 必须一致；如有合法复用，先按 [复用合同](result-reuse.md) 分别验证制品来源 run 与验证晋级 run，不要求含被取消 Job 的来源 run 整体为 SUCCESS。重新部署同一可信制品只复核原有效晋级收据，不触发新测试/构建。Flow 不得再执行旧 VMDeploy 发布 Job。
2. 优先按下节从 PAT 可读的精确 Flow run 输出取得 Packages 下载信息，由本地 HTTP 客户端下载到 tmp/run-scoped 路径；其次使用受支持且已授权的 Packages API。缺少 Packages 管理权限不代表不能下载制品。两条路径都无法取得必要制品时才考虑已有授权网页会话；确需重新登录时，先按主技能说明具体 API 错误与阻塞。凭据只由本地客户端读取，不打印、不上传；短时签名 URL 不打印、不保存到长期日志、不发送到 ECS。校验元数据中的 size、md5/sha256 和压缩格式，拒绝 HTML 登录页。
3. 安全展开外层包装，要求恰好一个对应 Release tar 和一个 checksum。校验内层 SHA-256、.video2-build-commit、dist/app/index.html，检查根目录敏感路径；拒绝绝对路径、.. 路径穿越和逃逸链接。
4. 在 ECS /tmp 创建精确 run-scoped 独占目录，不覆盖已有路径。先上传小探针，再通过 exec 校验远端大小和 SHA-256；通过后再上传 Release。

```bash
workbench upload "$LOCAL_RELEASE" "$REMOTE_RELEASE" \
  --profile video2 --region cn-hangzhou \
  --instance-id i-bp11prwf96sm8jc0agfu --user-name ecs-user --output json
```

5. 当前已实测 v1.0.1 的 upload 即使指定 --output json 仍输出进度文本；保存原始输出和本地退出码，以远端 stat/checksum 为成功证据，不强行解析 JSON。exec 的 JSON 输出已实测可用。

   upload 通过 OSS 中转，需要 ECS 云助手 Agent 与 OSS 访问可用。成功返回不替代 ECS stat 和 SHA-256 复核。复核与本地晋级制品一致后安全解包，再调用原有 deploy-aliyun-release.sh 的 prebuilt 路径。
6. 不使用外层 exec 替换连接 shell；复杂命令用 `/bin/bash` 执行脚本。发布与独立 verify 都使用 ecs-user、PM2_HOME=/home/ecs-user/.pm2 和两个 mastra runtime 变量。完整发布日志写在 staging 外与 SHA/run 绑定的位置；输出短摘要。
7. 长命令使用明确有界 timeout，保存日志到 staging 外。若需持续查看进度，先设计后台任务及持久化 PID/退出码，再串行轮询，不能与前台 exec 并发。若连接中断或超时，先停止重叠调用，必要时关闭本次会话并重建连接，再读取日志、进程和锁判断远端执行状态，不立即重跑；关闭会话不等于原远端命令已停止。只有目标 PID/cwd 和健康检查稳定通过才 complete。

## 失败与清理

Workbench 是用户指定的正常发布通道；禁止自动退回 VMDeploy、浏览器、SSH 或其他渠道。失败保留直接诊断证据，修复有证据的故障后才重试。

在本项目持续清理授权有效且适用的范围内，成功验收后自动删除本轮部署临时目录和更早历史 Release，只保留当前与上一版 Release。每轮仍须先解析、盘点并展示精确清单，但该范围内的 SHA、run 和路径随部署变化无需重新请求确认。没有适用授权、验收失败、回滚或身份不明时保留现场。范围外或归属不明的条目保留并报告。保留可复用的 verified 制品及收据、数据库备份、共享状态和发布日志。不创建一次性 SSH key，不复制浏览器登录态，不把 Workbench 凭据传给云效公共执行器或 ECS。

发布前盘点 releases 和备份数量；检查目标制品的发布脚本仍支持 `VIDEO2_RELEASES_TO_KEEP` 与 `VIDEO2_BACKUPS_TO_KEEP`，并在发布命令中将二者设为高于现有数量的保留值，避免既有脚本在独立验收前自动 prune Release 或备份。

## ECS Release 清理

仅在部署命令成功、独立运行时身份验证和内外网健康检查全部通过后，自动清理 `/opt/video2/releases` 下的更早历史 Release。上一版本必须是部署前记录的 `current` 实际指向的完整 SHA 目录；同 SHA 重部署时，沿用最近一次已验收部署记录中仍可核实的上一不同 SHA。不能按修改时间猜测，也不能使用部署后的 `current` 推断。若无法核实当前与上一两个不同版本、部署回滚、运行身份不稳定或验证失败，停止清理并报告原因。

1. 通过独立 `workbench exec` 以 `ecs-user` 获取 `current`、两个 PM2 PID/cwd、部署锁状态及 `/opt/video2/releases` 直属条目清单，列出每个候选目录的规范路径、SHA、占用空间和文件类型。目标 Release 与上一 Release 必须都是该目录下真实的 40 位 SHA 目录，且 `.video2-build-commit` 与目录名一致。对额外的链接、挂载点、非 SHA 目录或未知状态只报告，不删除。
2. 将当前与上一 Release 从清单中排除，其余已确认身份的历史 SHA 目录为自动删除候选；保存并展示精确路径及预估释放空间后，依据上述持续授权执行，无需再次确认。绝不把 `/opt/video2`、`releases` 根目录、`current` 链接、共享 `.env`、`data/`、`storage/`、SQLite、备份或日志列入删除范围；删除 Release 时不跟随其中指向共享状态的链接，也不跨越挂载点。
3. 在持有 `/opt/video2/.deploy.lock` 的单次远端清理会话中再次核对：`current` 仍指向 `TARGET_SHA`，两个在线 PID/cwd 仍指向目标 Release，上一 Release 仍在原路径，待删列表与盘点清单一致且没有进程从这些目录运行。对清单中每个目录再次检查真实目录、非链接、非挂载点、直属位置、40 位 SHA 名称和身份文件，然后逐个按精确路径删除；不使用通配符或按时间排序的批量 prune。任何前提变化即停止，不继续删除。
4. 再次盘点直属 Release 目录，核对已授权删除项与当前、上一版本和其他保留项；重跑目标 Release 的身份与健康检查，并记录 `df` 前后空间、实际删除路径和未处理异常。清理失败不改变已验证的部署结果，但不能声称存储回收已完成；保留证据并报告。

清理工具应复用一次盘点清单，在归档完成后、持锁逐项删除前核对候选内容；避免归档前后连续重复整批全目录哈希，再逐项读取同一批内容。合并重复遍历时保留最后删除前的内容/身份、路径、owner/inode、挂载点、链接、进程引用及保护状态检查，并以离线换路径/换 inode、内容变化、链接/挂载逃逸、活跃引用和保护路径拒绝场景验证。不得仅按文件时间、锁龄或旧摘要删除。修改本参考不表示既有清理脚本已优化；实际脚本适配只在获授权范围内执行并单独验证，不额外部署或重跑业务矩阵。

## 本轮部署临时目录清理

与历史 Release 清理使用相同的成功验收前提和持续授权；部署前记录每次创建的 ECS 临时路径及其 SHA/run 归属，验收后自动清理，不扫描并删除其他任务的临时目录。

1. 盘点本轮创建的上传目录、压缩包、探针、源码、staging 和部署控制文件，记录规范路径、类型、归属及占用空间并展示精确待删清单。当前部署中已结束的失败尝试，其临时路径须有本轮创建记录才可纳入；不按目录名前缀、修改时间或通配符扩大范围，不删除 `/tmp`、`/opt/video2` 等父目录。
2. 删除前将完整发布日志、控制任务退出码、制品 checksum、验收收据和清理清单归档到所有待删路径之外、与 SHA/run 绑定的持久位置，并核实归档成功。确认可复用的 verified 制品及其收据仍保存在可信制品仓库或本地；ECS 上仅用于本轮传输的临时副本可删除，不因此删除云效制品或本地验收证据。
3. Workbench 调用继续串行执行。在持有部署锁的清理会话中复核运行身份、保留版本和清单未变，确认本轮部署控制任务及子进程均已结束，无进程仍使用待删路径。逐个验证路径归属本轮、非链接且无挂载点，不跟随目录内链接；共享状态、备份、发布日志和其他任务目录始终排除。前提变化则停止并报告，不能把超时或本地命令退出当作远端任务结束。
4. 按核实后的精确路径逐个删除，记录每项结果。最后重新验证 `current`、两个在线 PID 的真实 cwd、当前与上一 Release、内部 API/Web/Proxy 和公网健康状态，并将 `df` 前后空间、实际删除路径、归档位置和保留异常写入仓库外部署记录；只有清理及复核均成功才能报告自动清理完成。

## 优先从 Flow PAT 读取精确制品

本地 PAT `GET /pipelines/1441793/runs/<RUN_ID>` 已能提供制品信息，不要求 Packages 管理 API 或网页会话。普通路径中制品与验证 run 相同；合法复用时分别使用 `ARTIFACT_ORIGIN_RUN_ID` 和 `VALIDATION_RUN_ID`，前者定位原构建包，后者定位完整晋级收据。来源失败/取消不否定其独立成功 Job，也不能把失败 Job 当成功：

1. 普通路径重新读取同一 run 终态、验证计划及全部必要 Job（包含同一 Run 内的前置、正式验证和晋级，实际依计划确定）；合法复用则读取 VALIDATION_RUN_ID 的成功晋级及其全部新必要 Job，并逐项验证 ARTIFACT_ORIGIN_RUN_ID 中保留的成功 Job，不把已取消的旧分片纳入成功项，也不要求来源 run 整体 SUCCESS。确认源 commit、每个必要 Job 的 `params.TARGET_SHA`、成功 Job 的 `outputsToEnv.CI_COMMIT_SHA` 均为完整 `TARGET_SHA`，并核对必要门禁及 `publish-verified` 的 SUCCESS。局部模式还需核对计划摘要、选集与不适用理由；历史可信制品按其原计划合同复核。运行中的源 commit 暂为空时等待，不能以分支名替代。
2. 在 ARTIFACT_ORIGIN_RUN_ID 中找到保留的成功 `build-release` 的 `jobSign`（已实测 `verify_stage-build_release_job`）。解析其 `result` JSON 的 `data.ARTIFACTS` 和上传步骤的 `<jobSign>-upload_pending.dynamic_output.<后缀>`；动态后缀不固定，必须按本次已持久化 YAML 中的步骤标识匹配且唯一。字段可能包含嵌套 JSON 字符串，逐层解码并验证结构；未知或歧义结构停止，不猜字段、不选择 latest。
3. 将 ARTIFACTS 的完整 `name`（`video2-<完整 SHA>`）、`version`、`fileSize` 与动态输出的 `version`、`downloadUrl`、`md5` 交叉核对；版本必须为 `1441793-<ARTIFACT_ORIGIN_RUN_ID>`；普通路径中它等于本轮 RUN_ID。URL 必须是 HTTPS、固定区域 host，路径为 `/generic/flow_generic_repo/files/video2-<完整 SHA>`（可有平台路径前缀），query 的 version 必须匹配；拒绝跨 host 重定向。URL 或格式变化时诊断当前协议，不自动放宽绑定。
4. 本地有界下载，校验完整字节数、包装包 MD5 与 gzip 格式；这些只证明传输完整性。仍必须安全检查外层与内层 tar、验证 `.video2-build-commit`，并使 Release SHA-256 与本轮 VALIDATION_RUN_ID 的 `publish-verified` 完整日志的 `VERIFIED_ARTIFACT_SHA256`（或当前晋级步骤的等价明确收据）一致。build 上传成功不构成晋级，包装包 MD5 不能替代内层 SHA-256。
5. 探针绑定同一 Run 的 `preflight_job.upload_probe`、`video2-preflight-<完整 SHA>` 与版本。核对探针内容，不另发预检。合法复用同 SHA 预检时核对原来源。

短时 URL 过期时重新读取同一 run 的有效输出，或用受支持的制品 API 续取同一版本；不能改用其他 run 或 latest。原始 run/Job 输出含 URL 时仅保存在本地受限临时目录，长期收据只记录 run、SHA、module/version、大小与摘要。

## 例外：已授权网页会话的 Packages 元数据

仅在上述 API 路径无法取得必要制品、且已说明具体原因时使用；沿用项目 Ego 浏览器约定，不导出浏览器 Cookie 或 Bearer Token。区域站点为 `https://jingzhun-cn-hangzhou.devops.aliyuncs.com`。已授权会话的 JSON 接口：

- `GET /packages/ui/repo/GENERIC/repos/flow_generic_repo/modules?pageNum=0&pageSize=10&search=<精确制品名>&labelIds=&orderBy=latestUpdate&sort=desc`：从 modules 中按完整 module 名和 versions 的 `1441793-<RUN_ID>` 精确筛选，不能直接选 latestVersion。
- `GET /packages/ui/repo/GENERIC/repos/flow_generic_repo/versions/<VERSION_ID>/resources`：取得包装包的短时签名 url、size、md5、sha256。先断言 module/version 匹配本次 run，再由本地客户端读取该 url；必须校验返回字节数与包装包摘要。

接口返回 successful 不等于制品晋级；仍须独立读取验证 run 全部新必要 Job 的 SUCCESS、合法复用收据与 publish-verified 日志；按实际 DAG 检查所有任务，数量不得硬编码替代计划校验。底层协议或权限变化时按具体错误诊断，不靠猜 URL 或复制 Cookie 继续。


## ECS 安装与 Workbench 超时配合

- 发布前按实际日志选择已授权安装源，仅通过本次命令环境传入，不改共享 `.env`、锁文件或全局 npm 配置。此前 npm 官方安装源在 ECS 停滞、现有 `https://registry.npmmirror.com` 路径成功，可作为待复核线索；不能当作永久可用保证。
- 安装请求建议起始 `npm_config_fetch_timeout=60000`、`npm_config_fetch_retries=1`、`npm_config_strict_ssl=true`。仅在精确候选的云效独立审计已通过后，才可设置 `npm_config_audit=false` 关闭安装附带审计；不改变可信制品晋级要求。
- 业务空闲等待、依赖安装、发布脚本和 Workbench 客户端各有独立时间预算。长发布优先用一次exec启动带日志、PID及退出码文件的后台任务，再串行短exec观察；观察连接超时不能充当远端任务终态。
- 若限制安装进程时长，超时必须返回到原发布脚本触发其回滚并留出回滚预算。不得直接杀死发布父进程或把Workbench超时等同于远端取消。恢复前检查进程owner/cwd、部署锁和日志，确认旧尝试已结束及旧版健康，才能重发。
