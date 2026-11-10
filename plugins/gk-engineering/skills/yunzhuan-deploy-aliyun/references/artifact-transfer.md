# Workbench CLI 可信制品传输

## 固定连接

官方 `workbench` 已配置 profile `video2`。每次命令显式传入参数，默认用户名是 root，不可省略 ecs-user：

```bash
workbench exec --profile video2 --region cn-hangzhou \
  --instance-id i-bp11prwf96sm8jc0agfu --user-name ecs-user \
  --output json --timeout 30 --command 'id -un'
```

先检查本机 `workbench exec --help` 与 `upload --help`，以实际安装版本为准。同一 profile/实例的调用会复用 session，所有 upload/exec 必须串行等待完成；长发布 exec 未结束时不要再发 exec 读取日志，实测会导致输出混入、缺失或超时。exec 每次按独立 shell 状态组织命令；通过 subprocess 参数数组传递复杂命令，或将脚本上传后显式 bash 执行，避免本地 shell 展开远端变量。本地进程退出码与 JSON exit_code 都必须是 0，timed_out 不得为 true，且业务证据完整。v1.0.1 实测超时可同时返回 JSON exit_code=0 和本地退出码124，不能只看 JSON。

## 可信制品与上传

1. 重新读取 Flow 1441793 的精确 run，确认七路门禁和 publish-verified 全部 SUCCESS；源 SHA、制品版本、晋级 checksum 必须一致。Flow 不得再执行旧 VMDeploy 发布 Job。
2. 经授权 Packages API 在本地 tmp/run-scoped 路径下载包装包；凭据只由本地客户端读取，不打印、不上传。PAT 缺少制品读权限时，可用已授权云效会话读取精确版本的 resources 元数据，取得短时签名 URL，再由本地 HTTP 客户端下载。元数据读取沿用项目浏览器约定；签名 URL 不打印、不保存到长期日志、不发送到 ECS。此方式依然通过 Workbench CLI 上传制品，不使用浏览器传包。校验元数据中的 size、md5/sha256 和压缩格式，拒绝 HTML 登录页。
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

先解析和盘点本次精确临时文件，再按已授权范围清理。历史 Release 只有在用户看过准确清单并明确授权且范围不变时才按下述规则删除，否则保留并记录；保留 verified 制品、当前和上一 Release、发布日志。不创建一次性 SSH key，不复制浏览器登录态，不把 Workbench 凭据传给云效公共执行器或 ECS。

发布前盘点 releases 和备份数量；检查目标制品的发布脚本仍支持 `VIDEO2_RELEASES_TO_KEEP` 与 `VIDEO2_BACKUPS_TO_KEEP`，并在发布命令中将二者设为高于现有数量的保留值，避免既有脚本在独立验收前自动 prune Release 或备份。

## ECS Release 清理

仅在部署命令成功、独立运行时身份验证和内外网健康检查全部通过后，清理 `/opt/video2/releases` 下的历史 Release。上一版本必须是部署前记录的 `current` 实际指向的完整 SHA 目录；不能按修改时间猜测，也不能使用部署后的 `current` 推断。若没有可验证的上一版本、当前与上一版本相同、部署回滚、运行身份不稳定或验证失败，停止清理并报告原因。

1. 通过独立 `workbench exec` 以 `ecs-user` 获取 `current`、两个 PM2 PID/cwd、部署锁状态及 `/opt/video2/releases` 直属条目清单，列出每个候选目录的规范路径、SHA、占用空间和文件类型。目标 Release 与上一 Release 必须都是该目录下真实的 40 位 SHA 目录，且 `.video2-build-commit` 与目录名一致。对额外的链接、挂载点、非 SHA 目录或未知状态只报告，不删除。
2. 精确列出待删的旧 SHA 目录及预估释放空间并保存清单；确认已有用户看过该准确清单的明确删除授权。缺少授权或清单变化则保留，不执行删除；同一已授权清单无需重复确认。绝不把 `/opt/video2`、`releases` 根目录、`current` 链接、共享 `.env`、`data/`、`storage/`、SQLite、备份或日志列入删除范围。
3. 在持有 `/opt/video2/.deploy.lock` 的单次远端清理会话中再次核对：`current` 仍指向 `TARGET_SHA`，两个在线 PID/cwd 仍指向目标 Release，上一 Release 仍在原路径，待删列表与盘点清单一致且没有进程从这些目录运行。对清单中每个目录再次检查真实目录、非链接、非挂载点、直属位置、40 位 SHA 名称和身份文件，然后逐个按精确路径删除；不使用通配符或按时间排序的批量 prune。任何前提变化即停止，不继续删除。
4. 再次盘点直属 Release 目录，核对已授权删除项与当前、上一版本和其他保留项；重跑目标 Release 的身份与健康检查，并记录 `df` 前后空间、实际删除路径和未处理异常。清理失败不改变已验证的部署结果，但不能声称存储回收已完成；保留证据并报告。

## 已验证的 Packages 元数据读取入口

区域站点为 `https://jingzhun-cn-hangzhou.devops.aliyuncs.com`。已授权会话的 JSON 接口：

- `GET /packages/ui/repo/GENERIC/repos/flow_generic_repo/modules?pageNum=0&pageSize=10&search=<精确制品名>&labelIds=&orderBy=latestUpdate&sort=desc`：从 modules 中按完整 module 名和 versions 的 `1441793-<RUN_ID>` 精确筛选，不能直接选 latestVersion。
- `GET /packages/ui/repo/GENERIC/repos/flow_generic_repo/versions/<VERSION_ID>/resources`：取得包装包的短时签名 url、size、md5、sha256。先断言 module/version 匹配本次 run，再由本地客户端读取该 url；必须校验返回字节数与包装包摘要。

接口返回 successful 不等于制品晋级；仍须独立读取 Flow 八个 Job 的 SUCCESS 与 publish-verified 日志。底层协议或权限变化时按具体错误诊断，不靠猜 URL 或复制 Cookie 继续。


## ECS 安装与 Workbench 超时配合

- 发布前按实际日志选择已授权安装源，仅通过本次命令环境传入，不改共享 `.env`、锁文件或全局 npm 配置。此前 npm 官方安装源在 ECS 停滞、现有 `https://registry.npmmirror.com` 路径成功，可作为待复核线索；不能当作永久可用保证。
- 安装请求建议起始 `npm_config_fetch_timeout=60000`、`npm_config_fetch_retries=1`、`npm_config_strict_ssl=true`。仅在精确候选的云效独立审计已通过后，才可设置 `npm_config_audit=false` 关闭安装附带审计；不改变可信制品晋级要求。
- 业务空闲等待、依赖安装、发布脚本和 Workbench 客户端各有独立时间预算。长发布优先用一次exec启动带日志、PID及退出码文件的后台任务，再串行短exec观察；观察连接超时不能充当远端任务终态。
- 若限制安装进程时长，超时必须返回到原发布脚本触发其回滚并留出回滚预算。不得直接杀死发布父进程或把Workbench超时等同于远端取消。恢复前检查进程owner/cwd、部署锁和日志，确认旧尝试已结束及旧版健康，才能重发。
