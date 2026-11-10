# 云效环境预检

## 目录

1. Codeup 与 Packages 权限
2. 公共执行器工具链
3. 流水线持久化检查
4. 本地 OpenAPI 凭据
5. 失败分类与停止条件
6. 审计网络超时与恢复预算
7. 无网页登录的并发与额度核验
8. 准备成本与预检复用

## 1. Codeup 与 Packages 权限

在完整矩阵前先证明 clone 和制品读写能力。先使用现有权限做本轮探针，不先打开白名单页面：

- Codeup IP 白名单的应用范围只选择“代码管理”和“制品仓库”，不要选择全部应用。
- 已观察到的公共执行器出口 IP 为 `116.62.173.28` 和 `47.96.173.226`。它们是当前基线，不是永久承诺；新日志出现不同出口 IP 时，只在证据充分后追加该精确 IP。
- 本地客户端需要读取 Packages，记录实际出口 IP，优先通过已有已授权 API 核对最小白名单。若管理接口不支持 PAT，记录当前配置不可见与最后一次核验的时间/来源；本轮成功的实际下载证明访问能力，不证明管理配置已回读。下载已成功时不再新建本地白名单。
- Workbench OSS 上传无需 ECS 直接下载 Packages，旧 ECS 白名单不是本路径前提。
- 使用精确 `ci-target-<TARGET_SHA_SHORT>` ref 做 clone 探针，并断言完整 SHA。
- 使用 run-scoped 名称做 Packages 上传与读取探针；公共 Job 与本地客户端均要验证内容和目标 SHA。本地优先从 PAT 可读的精确 Flow run 输出取得该探针的下载信息，方法见[可信制品传输](artifact-transfer.md#优先从-flow-pat-读取精确制品)。
- 验证完成后优先通过受支持的 API 只删除该探针并回读；管理权限缺失时将精确 module、version、run ID 和原因记为待清理，不为清理非敏感探针而要求网页登录。不清空仓库，也不声称删除已完成。
- clone 的 `403`、IP 白名单拒绝或 Packages 的权限错误都属于基础设施失败，不消耗代码修复后继。

只在明确的 IP 拒绝证据后修改白名单；普通 403 先区分 PAT scope、制品授权与 IP 拒绝，不能一律扩权。新增 IP 组须确认已启用，再重跑受影响的最小探针。不要扩大到所有阿里云应用。公共构建访问与本地下载访问是两类权限，若需新增组必须独立并分别审计；精确固定出口可以长期保留，临时 NAT/EIP 或宽 CIDR 必须在部署后移除。权限新增前先确认撤销路径；不能自动撤销则说明具体权限需求，避免为了预检创建无法收回的授权。

## 2. 公共执行器工具链

公共 Alinux 3 Job 使用以下约束：

```bash
set -Eeuo pipefail

test "$(node --version | sed -E 's/^v([0-9]+).*/\1/')" = "22"
# 安装平台 python38 后，只为本 Job 设置实际入口，不更换系统解释器。
ci_python_dir="$(mktemp -d)"
ln -s "$(command -v python3.8)" "$ci_python_dir/python3"
export PATH="$ci_python_dir:$PATH"
export npm_config_python="$ci_python_dir/python3"
hash -r
command -v python3
python3 - <<'PY'
import sys
print(sys.executable, sys.version)
assert sys.version_info >= (3, 8), sys.version
PY
"$npm_config_python" -c 'import sys; assert sys.version_info >= (3, 8), sys.version'
command -v make >/dev/null
command -v gcc >/dev/null
command -v g++ >/dev/null
```

- 在云效运行时配置中选择 `python38`，不要依赖镜像默认 Python 3.6。`npm_config_python` 只约束依赖编译，测试直接执行的 `python3` 仍须单独核验；后续 PATH 扩展保留该 Job 独占入口。`better-sqlite3` 的预构建包下载失败时会回退到 `node-gyp`。
- 正式矩阵前，在同类执行器、相同锁文件和实际 PATH 下，先执行发布校验/打包工具的聚焦测试（当前包含 `src/tests/localReleasePreparation.test.ts`），保留成功与篡改拒绝断言。仅打印版本或设置环境变量不足以证明子进程兼容；已知失败按主技能第 1 节先聚焦修复。
- 只启用安装 Python 3.8 与最小编译工具所需的软件源；不要为了修一个 Job 无界扩充系统仓库。
- 媒体 Job 使用 `@ffmpeg-installer/linux-x64@4.1.0` 与 `@ffprobe-installer/linux-x64@5.2.0`，安装到 Job 独占临时目录并导出实际二进制路径。不要依赖需要交互密码的 `sudo`。
- 原生依赖与媒体安装都设置短超时和有限重试；重试后仍是同一网络或镜像错误时停止受影响任务，按第6节继续有界诊断。

## 3. 流水线持久化检查

优先通过区域 PAT API PUT pipelines/1441793 保存 name/content，再 GET 回读逐字核对实际 YAML；UI 登录失效不影响已授权 PAT 的使用。若使用 UI，校验并仅保存后同样回读 YAML，并核对：

1. 源分支是精确 `ci-target-<TARGET_SHA_SHORT>`。
2. `TARGET_SHA` 是完整 40 位 SHA。
3. 实际验证模式、计划摘要、选测清单与必要 Job 对应；独立验证 Job 位于同一 Stage，彼此没有串行 `needs`。全量默认十个普通分片加质量、媒体、构建，共 13 个独立门禁；局部模式仅按选集建立必要 Job。
4. `publish-verified` 依赖本轮全部必要 Job，并实际校验计划、SHA、选集覆盖和不适用理由；默认全量依赖 13 个必要验证 Job，数量依冻结计划确定；合法复用按来源合同校验。不能用空成功 Job 填满旧 DAG。
5. 无旧 VMDeploy 自动发布 Job。
6. Node 22、`python38`、portable FFmpeg/FFprobe 和 run-scoped Packages 名称都已持久化。

页面标题可能仍显示旧流水线名。以保存后的 YAML、运行实例源 SHA 和 Job 日志为准，不以标题缓存为准。

## 4. 本地 OpenAPI 凭据

- Codeup 使用本机已登记的 SSH key 推送精确 ref；不要通过浏览器上传源码或制品。
- Flow PAT 保存到 macOS Keychain，例如 account `root`、service `video2-yunxiao-token`；只在本地子进程内读取，使用 `x-yunxiao-token` 请求头，不打印 token，不放入命令行参数、日志或提交文件。PAT 与 Workbench profile 凭据独立，不将两者传给公共 Job 或 ECS。
- 先用 PAT `GET /pipelines/1441793` 做只读能力探测，再实际验证所需的保存、运行、日志和精确制品读取权限。响应必须是预期 JSON；HTTP 200 的 HTML 登录页不算成功。浏览器 session 过期不触发此 PAT 的续登。
- PAT 过期时间写入部署记录，注明来自当前凭据元数据还是带时间的历史记录；元数据不可读时标记“未知/未复核”，不为查看日期要求网页登录。401/明确 token 过期时停止受影响操作，请用户更新本机 Keychain；403 按接口与错误正文定位最小 scope/IP 权限，不要求用户把 token 发到聊天中，也不自动扩大范围。
- 区域 PAT API 支持触发/读取 run、读取 Job 日志及单 Job 恢复/停止。当前 `RetryPipelineJobRun` 的区域 PAT 接口与旧 AK 签名接口不同，使用下表已核对路径；接口变化时按错误诊断，不猜 URL、不默认要求网页登录或重跑矩阵。
- 固定区域基址为 `https://jingzhun-cn-hangzhou.devops.aliyuncs.com/oapi/v1/flow`。触发 run 的 `params` 是单层 JSON 字符串，不要二次 `tojson`。

### 已实测的 PAT 操作

相对上述区域基址；实际响应结构优先，不猜未支持的 Packages、额度、白名单或重试路由：

| 操作 | 方法与路径 | 必须检查 |
| --- | --- | --- |
| 保存 / 回读配置 | `PUT /pipelines/1441793`，`GET /pipelines/1441793` | PUT body 为 `name`、`content`；GET 持久化 YAML 的完整 SHA、ref 和 DAG |
| 触发运行 | `POST /pipelines/1441793/runs` | body 的 `params` 为一次 JSON 编码的字符串，含 `runningBranchs`、`envs.TARGET_SHA`、`comment` |
| 读取精确运行 | `GET /pipelines/1441793/runs/<RUN_ID>` | run 源 commit、每个 Job 的 `params.TARGET_SHA` 与输出 `CI_COMMIT_SHA` 均匹配 |
| 恢复单 Job | `PUT /pipelines/1441793/pipelineRuns/<RUN_ID>/jobs/<JOB_ID>/retry`，无请求体 | 仅在原预算足够的有界恢复中使用；回读新 Job ID、源/参数及其他成功 Job 未变 |
| 停止准确 Job | `PUT /pipelines/1441793/pipelineRuns/<RUN_ID>/jobs/<JOB_ID>/stop`，无请求体 | 获授权停止后回读远端终态；不等同于停止本地观察器 |
| 读取步骤 | `GET /pipelines/1441793/pipelineRuns/<RUN_ID>/jobs/<JOB_ID>/steps` | job、buildId、stepIndex 属于本次 run |
| 取得完整日志 | `GET /pipelines/1441793/pipelineRuns/<RUN_ID>/jobs/<JOB_ID>/step/log/url?stepIndex=<N>&buildId=<BUILD_ID>` | 本地读取完整日志，不能以截断尾部代替审计、晋级证据 |

`runningBranchs` 的键为固定 Codeup HTTPS 镜像 URL，值为本次精确 ref。运行中的源 commit 可能暂为空；等待终态并重新读取，不能用 ref 名推定源 SHA。成功 Job 的 `result` JSON 中 `data["outputsToEnv.CI_COMMIT_SHA"]` 是额外身份校验。run、Job result 与日志可能含短时下载 URL，原始响应仅存于本地受限的本次临时目录；长期报告只保留脱敏收据。

### 何时才需要用户介入

| 情况 | 默认决策 |
| --- | --- |
| 网页过期，但 PAT 与 Workbench 各自预检成功 | 继续，无需打开网页 |
| 白名单/额度管理 API 不可读，但本轮 clone、Packages 探针、审计与 Workbench 预检成功 | 记录配置可见性缺口；继续必要门禁，不扩权、不请求登录 |
| Packages 管理 API 不可用，但 PAT run 输出提供精确制品下载信息 | 按传输参考本地下载并校验，不要求网页会话 |
| 必要能力返回 401/403 或 CLI 认证失败 | 定位受影响操作与最小权限；尝试已有受支持凭据路径，仍缺权限时才请求更新对应凭据/授权 |
| 唯一受支持的必要操作需要控制台交互 | 解释 API/CLI 的具体错误、操作和阻塞后，请求一次必要登录；沿用项目 Ego 约定与已有任务空间 |

不因缺少可选控制台视图或元数据而触发网页登录。API 不支持不等于允许跳过门禁；确实缺少精确制品、完整日志或运行身份时仍阻塞。

## 5. 失败分类与停止条件

| 现象 | 分类 | 处理 |
| --- | --- | --- |
| clone 白名单、Packages 权限、Python/编译器、媒体二进制失败 | 基础设施 | 停止受影响的重复执行；采集直接证据、修复后做最小预检，按第6节分别控制诊断与恢复预算 |
| npm 审计 ETIMEDOUT、ECONNRESET、DNS/TLS 或响应体读取失败 | 基础设施 | 不算漏洞审计通过；检查实际网络路径、配置及完整响应，不能只换域名后重跑矩阵 |
| 完整有效审计报告中 critical 大于0 | 代码/依赖安全 | 阻止晋级，走代码修复；不得按网络故障重试到绿 |
| typecheck、单测、构建、Tailwind/设计系统检查失败 | 代码 | 不放宽门禁；提交最小修复后继并冻结新 SHA |
| 同一 SHA、同一命令曾成功，单个时序断言孤立失败 | 待判定波动 | 核对完整日志；允许一次不改门禁的复核，再失败则按代码处理 |
| tar 报告读取到自身或 checksum 漂移 | 制品构建 | 将输出放到源码树外的 run-scoped 临时目录后重跑 |
| 浏览器显示上传成功但 ECS 终端找不到文件 | 传输假阳性 | 作废该结果并检查 Workbench CLI 远端 stat/checksum；不得自动换通道 |

分别记录并行门禁墙钟时间、排队时间和整体部署墙钟时间。并行能缩短关键路径，但每个 Job 独立 `npm ci`，不会自动减少累计核分。


## 6. 审计网络超时与恢复预算

### 完整预检与证据一致性

- npm 安装源与漏洞审计源分别配置。可用现有获准镜像安装锁定依赖；审计默认使用 `https://registry.npmjs.org`，不假定镜像提供等价漏洞数据库。保留 `strict-ssl=true`，不得关闭证书校验或使用 `npm audit fix` 改写发布候选。
- 预检和正式 quality 使用相同完整 SHA、package.json/package-lock.json 摘要、Node/npm 版本、审计命令、代理与网络配置；输出这些身份字段。共享同一命令片段，避免诊断使用一种 npm 配置而正式任务使用另一种。独立工具目录不等于独立缓存；诊断时显式使用 Job 独占 npm cache，记录缓存是否参与。
- 若选用安装前审计，用锁定 npm 版本的 `audit --package-lock-only --omit=dev --audit-level=critical --json`，核对报告版本、依赖计数与正式锁文件范围，检查运行前后 manifest/lock 摘要不变。正式 quality 仍须自行成功执行完整审计；预检报告不能替代门禁。
- 近期有超时的网络方案，先让两个独立公共 Job 在相同配置下分别完成完整审计；记录实际出口 IP，不假定独立 Job 一定具有不同出口。若失败只集中在某出口，须验证其恢复或使用平台支持且已授权的执行器选择，不能将另一个出口成功外推给它。两次成功只是恢复准入证据，不保证后续永不超时。
- HTTP 200、小型 lodash 探针、一次孤立成功、没有有效报告的诊断 Job SUCCESS 都不足以恢复矩阵。2026-09-16 Run104 的两个官方域名完整审计成功，但 Run105 随后仍超时，说明换域名或一次成功不足以证明故障已修复。

### 分层超时

以下为本流程可调整的起始预算，不是 npm 官方默认值，也不是已证明能修复网络的参数：

| 层级 | 起始配置 | 目的 |
| --- | --- | --- |
| DNS/TCP/TLS 小探针 | 连接8秒、总20秒 | 快速区分握手失败和应用响应失败 |
| 完整审计请求 | `--fetch-timeout=120000 --fetch-retries=0` | 避免完整响应被30秒预算过早中断；由外层统一控制尝试次数 |
| 单次审计命令 | `timeout --signal=TERM --kill-after=10s 180s` | 限制整个进程，保存真实退出码、stdout/stderr和npm debug日志 |
| 单个审计 Job | 8分钟，最多2次完整尝试 | 仅网络错误允许第二次；指数退避加少量抖动，禁止嵌套多层重试相乘 |
| npm ci | 单请求60秒、fetch重试1次，命令总预算5分钟 | 原生编译所需时间根据日志另行评估，不统一放大所有Job超时 |

- 调整超时前记录连接、TLS、首字节、已接收字节、失败阶段和耗时；只有持续传输或接近预算完成的证据才支持延长。零进展、固定位置断流、权限拒绝或证书错误应修复网络/权限，不能靠增加等待掩盖。
- `ETIMEDOUT` 不等于必然命中了 `fetch-timeout`：核对实际 npm 版本、请求日志及有效配置。不要因为设置120秒就声称网络已修好。
- 有效报告的 critical 漏洞直接失败；无效JSON、缺少metadata或错误对象也不能视为“0漏洞”。日志单独保存，不把日志和JSON混为一个报告；API日志标记截断时取得完整日志后再分类。
- 安装阶段可用 `npm ci --no-audit` 消除附带的重复审计，但独立 quality 审计必须保留并成功；不得以安装成功代替漏洞审计。

### 诊断与恢复

1. 原始错误不是根因。先比较失败 Job 与成功诊断的 npm配置、代理是否启用（不打印凭据）、DNS答案、实际连接IP、出口IP、缓存、请求规模和响应阶段。按证据每次只改变一个变量；小探针用来定位层级，最终用完整锁文件审计验证。
2. 初始诊断批次最多3个不同假设、每个不超过5分钟，总计约20分钟；用户给定时间/成本预算时从其约束。记录“假设→改动→证据→结论”。达到预算后总结进展：有新直接证据且下一步低风险、成本有界时，可说明新增预算并继续；没有新证据、需要未授权网络资源或已达用户预算时才报告具体阻塞。不得重置计数伪装原样重试。
3. 单次网络请求失败不自动取消所有独立测试。隔离审计出口故障时可保留健康 Job 继续；共享 clone/工具链等基础设施原因连续失败三次时，停止受影响的剩余矩阵并诊断公共故障。取消前说明哪些 Job 仍有有效产出及取消成本。停止矩阵不等于停止低成本诊断。
4. 测试 Job 触及整体时间预算且仍持续完成文件时，先对比耗时和剩余负载；预计原预算不足就先说明并停止该受影响 Job、重划更细分片，不原配置整片重试。已结束/主动停止的旧尝试保留原状态；没有可信细粒度成功收据时，不能把截断日志中的通过行拼成发布证据。其他健康 Job 和成功结果保留。
5. 原 run 单任务重试必须确认执行的配置：平台常重用旧 YAML。SHA、验证计划及摘要、锁文件、测试清单、命令、工具链和相关配置一致时，只恢复失败或未执行 Job，保留有效成功结果；优先用已授权、受支持的 API，不猜 PAT 重试路由，也不将 AK 签名接口当作 PAT。UI 仅在确有必要操作时使用；登录过期不证明原 run 不可恢复。命令或工具配置改变后先做最小预检，核对恢复是否实际使用新配置，并标明受影响证据；不得直接把整轮重跑作为配置探针。
6. 失败 Job 恢复后，须由晋级器汇合计划中的全部必要 SUCCESS 并校验原 pending 制品；原 run 无法使用新分片配置时，按 [复用合同](result-reuse.md) 验证原成功收据并仅补验受影响选集。run被取消、制品丢失或SHA改变时，先判断证据与制品能否恢复及哪些输入改变，按主技能第 3 节选择恢复范围，不能无条件重跑全部。跨run/SHA复用须已有验证过的输入摘要与晋级收据支持；机制不支持时重新实跑必要选集，禁止手工拼全绿，不因缺少缓存而升级全量。代码修复集中通过聚焦回归后重新判断新候选的正式验证模式；确需整轮重跑时先报告无法局部恢复的证据及额外消耗。

参数语义参考：[npm config](https://docs.npmjs.com/cli/v11/using-npm/config/)、[npm audit](https://docs.npmjs.com/cli/v11/commands/npm-audit/)。当前安装版本及实际日志优先于历史成功记录。

## 7. 无网页登录的并发与额度核验

- 优先读取平台已支持且已授权的资源 API。接口不存在或当前 PAT 无管理权限时，记录“当前额度未知”；既有记录注明日期，不能当作本轮已读取的配额。不为补齐“Flow → 资源用量”截图而要求登录。
- 保持本轮计划的独立 Job 和完整汇合 DAG，让平台按现有额度排队；全量默认十个普通测试分片及质量、媒体、构建，局部模式只运行必要 Job。记录各 Job 的开始/结束时间、排队状态与实际重叠，只有实际重叠才证明本轮发生并发。观察到十个同时运行也不能推定组织的最大额度。
- 必要的本轮 Codeup、Packages、完整审计和 Workbench 预检全部通过后可以启动矩阵。持续排队或明确额度/余额拒绝时再诊断；有界观察后仍无进展则报告具体阻塞，不自动开通按量计费、购买套餐或申请扩容。
- 门禁墙钟使用 Job 最早开始至最晚结束；累计 Job 分钟、CPU 核分和组织月累计用量分开报告。没有当前运行的 CPU 资源/计费数据时标记核分未知，不把月累计或累计 Job 分钟冒充本轮核分。

## 8. 准备成本与预检复用

同一输入摘要、工具链/环境和访问配置下，恢复失败 Job 不重启已经有效的预检或成功门禁。预检成功不替代正式 quality 审计；新 SHA 的精确 clone/制品身份仍需核对。只针对变化或失败的权限、安装、网络和子进程入口补最小预检，不反复冷启动整套预检。

缓存依赖下载和按摘要固定的 FFmpeg/FFprobe 等工具，键包含 OS、架构、Node/ABI、lockfile、工具版本；每个 Job 仍独立 npm ci。禁止共享可写 node_modules、测试数据库或受保护状态。缓存失效走相同的有界安装流程，不放宽校验。固定构建镜像是后续可选优化，未构建、验证和上线前不能宣称已生效；仅更新技能不授权发布镜像。
