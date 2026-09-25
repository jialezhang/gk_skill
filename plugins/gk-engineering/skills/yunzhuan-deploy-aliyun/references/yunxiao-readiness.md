# 云效环境预检

## 目录

1. Codeup 与 Packages 权限
2. 公共执行器工具链
3. 流水线持久化检查
4. 本地 OpenAPI 凭据
5. 失败分类与停止条件
6. 审计网络超时与恢复预算

## 1. Codeup 与 Packages 权限

在完整矩阵前先证明 clone 和制品读写能力：

- Codeup IP 白名单的应用范围只选择“代码管理”和“制品仓库”，不要选择全部应用。
- 已观察到的公共执行器出口 IP 为 `116.62.173.28` 和 `47.96.173.226`。它们是当前基线，不是永久承诺；新日志出现不同出口 IP 时，只在证据充分后追加该精确 IP。
- 本地客户端需要读取 Packages，按实际出口 IP 核对最小白名单；Workbench OSS 上传无需 ECS 直接下载 Packages，旧 ECS 白名单不是本路径前提。
- 使用精确 `ci-target-<TARGET_SHA_SHORT>` ref 做 clone 探针，并断言完整 SHA。
- 使用 run-scoped 名称做 Packages 上传与读取探针；验证完成后只删除该探针，不清空仓库。
- clone 的 `403`、IP 白名单拒绝或 Packages 的权限错误都属于基础设施失败，不消耗代码修复后继。

不要扩大到所有阿里云应用。公共构建访问与本地下载访问是两类权限，必须使用独立 IP 组并分别审计；精确固定出口可以长期保留，临时 NAT/EIP 或宽 CIDR 必须在部署后移除。

## 2. 公共执行器工具链

公共 Alinux 3 Job 使用以下约束：

```bash
set -Eeuo pipefail

test "$(node --version | sed -E 's/^v([0-9]+).*/\1/')" = "22"
python3 - <<'PY'
import sys
assert sys.version_info >= (3, 8), sys.version
PY
command -v make >/dev/null
command -v gcc >/dev/null
command -v g++ >/dev/null
```

- 在云效运行时配置中选择 `python38`，不要依赖镜像默认 Python 3.6。`better-sqlite3` 的预构建包下载失败时会回退到 `node-gyp`，旧 Python 会在此处产生误导性代码失败。
- 只启用安装 Python 3.8 与最小编译工具所需的软件源；不要为了修一个 Job 无界扩充系统仓库。
- 媒体 Job 使用 `@ffmpeg-installer/linux-x64@4.1.0` 与 `@ffprobe-installer/linux-x64@5.2.0`，安装到 Job 独占临时目录并导出实际二进制路径。不要依赖需要交互密码的 `sudo`。
- 原生依赖与媒体安装都设置短超时和有限重试；重试后仍是同一网络或镜像错误时停止受影响任务，按第6节继续有界诊断。

## 3. 流水线持久化检查

优先通过区域 PAT API PUT pipelines/1441793 保存 name/content，再 GET 回读逐字核对实际 YAML；UI 登录失效不影响已授权 PAT 的使用。若使用 UI，校验并仅保存后同样回读 YAML，并核对：

1. 源分支是精确 `ci-target-<TARGET_SHA_SHORT>`。
2. `TARGET_SHA` 是完整 40 位 SHA。
3. 七个验证 Job 位于同一 Stage，彼此没有串行 `needs`。
4. `publish-verified` 依赖全部七个 Job。
5. 无旧 VMDeploy 自动发布 Job。
6. Node 22、`python38`、portable FFmpeg/FFprobe 和 run-scoped Packages 名称都已持久化。

页面标题可能仍显示旧流水线名。以保存后的 YAML、运行实例源 SHA 和 Job 日志为准，不以标题缓存为准。

## 4. 本地 OpenAPI 凭据

- Codeup 使用本机已登记的 SSH key 推送精确 ref；不要通过浏览器上传源码或制品。
- Flow PAT 保存到 macOS Keychain，例如 account `root`、service `video2-yunxiao-token`；只在子进程环境中读取，不打印 token。
- 浏览器外部署需要：流水线读写、流水线运行实例读写、流水线运行任务读写、精确制品读取权限。PAT 过期时间必须写入部署记录。
- 区域 PAT API 支持触发/读取 run、读取 Job 日志、读取发布单与机器日志；旧版 `RetryPipelineJobRun` 是 AK 签名 API，不能假设 PAT 路由可用。优先调用实际可用的目标重试 API；不可用时记录原因，再决定是否重跑完整矩阵。
- 固定区域基址为 `https://jingzhun-cn-hangzhou.devops.aliyuncs.com/oapi/v1/flow`。触发 run 的 `params` 是单层 JSON 字符串，不要二次 `tojson`。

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
4. 原 run 单任务重试必须确认执行的配置：平台常重用该 run 的旧 YAML。若网络修复无需改 YAML，可用已授权 API 或 Flow UI 恢复；若命令配置已改变，先证明新配置确实应用，否则新建 run。每个修复方案只触发一次完整矩阵，不能用整轮重跑探测网络。
5. 原 run 可恢复时，保留其成功结果和隔离的pending制品；只有该 run 七路结果全部SUCCESS，才允许其publish-verified晋级。run被取消、制品丢失或SHA改变时重新完整验证，禁止拿另一run的审计结果拼成全绿。

参数语义参考：[npm config](https://docs.npmjs.com/cli/v11/using-npm/config/)、[npm audit](https://docs.npmjs.com/cli/v11/commands/npm-audit/)。当前安装版本及实际日志优先于历史成功记录。
