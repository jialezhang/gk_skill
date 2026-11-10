# Workbench 直接部署与验收

本参考只描述本地已验证制品的传输与部署，不要求 Flow run、Packages、Codeup 或 present。

## 固定连接与结果

```bash
workbench version
workbench exec --help
workbench upload --help
workbench exec --profile video2 --region cn-hangzhou \
  --instance-id i-bp11prwf96sm8jc0agfu --user-name ecs-user \
  --output json --timeout 30 --command 'id -un'
```

预期用户 ecs-user，不能省略用户名而使用默认 root。目标实例与公网入口来自现有 Video2 配置；配置有证据表明变更时先核对，不能把陈旧常量当作部署授权。

所有 exec/upload 串行完成，同一会话的重叠调用可能混入输出。每次 exec 都是独立 shell；复杂命令用本地文件和 subprocess 参数数组传递，避免本地展开远端变量。记录 CLI 本地退出码、exec JSON exit_code、timed_out 和业务断言：本地及远端都必须为 0，超时必须为 false。实测 v1.0.1 超时可能仍返回远端 exit_code=0，不能单看 JSON。upload 即使声明 JSON 也可能只输出文本，保存原始输出，以远端大小及 checksum 为证据。

复用已有 profile；不新建 SSH key、不导出浏览器登录态、不上传凭据。通道不可用时先诊断并报告，不自动改为 SSH、VMDeploy 或付费云端门禁。

## 部署前

- 只读核对 /opt/video2/current 与两个 PM2 进程实际 cwd，取得 PREVIOUS_SHA；与本地记录不符时以在线身份为准并保留差异。
- 检查 /opt/video2/.deploy.lock 无其他发布占用；目标 /opt/video2/releases/TARGET_SHA 不存在。存在时先查是否已上线或属于未完成尝试，不覆盖、删除或盲目重启。
- 只读 SQLite 查询以下状态总数为 0：task_records 的 queued/running、agent_runs 的 queued/running、agent_turn_executions 的 pending/running。未空闲则等待并在切换前复查，不中断业务任务。
- 检查发布根、共享 .env、数据目录/数据库、日志、备份目录和 /home/ecs-user/.pm2 的 owner/mode 可供 ecs-user 使用，以及解包、依赖和回滚空间。不打印 .env 内容，不为普通发布备份或同步数据库。
- 记录 Node/npm 版本，保持服务端受支持工具链；macOS 的 node_modules 不可替代 Linux 依赖。

## 上传与启动

1. 在 /tmp 下创建含 SHA 与本轮唯一标识的独占 staging，使用 mkdir；存在则诊断或另选标识，不覆盖。先上传非敏感小探针并复核 stat、sha256sum。
2. 上传独立校验成功的 archive，再在 ECS 校验精确字节数和 SHA-256，不能只相信 upload 退出 0。

```bash
workbench upload "$LOCAL_ARCHIVE" "$REMOTE_ARCHIVE" \
  --profile video2 --region cn-hangzhou \
  --instance-id i-bp11prwf96sm8jc0agfu --user-name ecs-user --output json
```

3. 安全解包到 staging 的新子目录，不能解包到当前 Release 或共享数据目录。再次核对 .video2-build-commit 和内层 .video2-local-verification.json 的 SHA、verified、测试零失败与 critical=0。
4. 读取候选发布脚本，确认 prebuilt、回滚及 retention 参数仍受支持。用下述环境调用：

```bash
export PM2_HOME=/home/ecs-user/.pm2
export VIDEO2_WORKFLOW_RUNTIME_DOMAIN_AGENT_VIDEO=mastra
export VIDEO2_MEMORY_RUNTIME=mastra
export RUNNER_TRACKING_ID=
export VIDEO2_RELEASES_TO_KEEP=2147483647
export VIDEO2_BACKUPS_TO_KEEP=2147483647
bash "$SOURCE/scripts/deploy-aliyun-release.sh" "$TARGET_SHA" "$SOURCE" prebuilt
```

保留值应高于实际存量，防止自动 prune；本技能不包含额外历史清理。依赖镜像若需设置，使用已验证、证书校验开启且有限超时/重试的配置，不关闭 TLS 或放宽安装门禁。

长发布使用后台任务及稳定的 PID/退出码文件，完整日志写 SHA/run 对应的 /var/log/video2/ 路径，用有界短 exec 串行观察。启动前核对本轮没有 PID/终态文件、current 仍为已捕获旧版、目标未被其他发布创建；部署体再次核对包与身份。上传部署体也校验大小/摘要，不创建第二个控制器重复提交。

连接中断、本地超时或进程退出不证明远端停止。先查终态、日志、锁和实际 PID，确认失败及回滚后才决定恢复，不覆盖现存尝试目录。

## 独立运行时与公网验证

部署退出 0 后另开一次串行 exec：

```bash
env PM2_HOME=/home/ecs-user/.pm2 \
  VIDEO2_WORKFLOW_RUNTIME_DOMAIN_AGENT_VIDEO=mastra VIDEO2_MEMORY_RUNTIME=mastra \
  bash "/opt/video2/releases/$TARGET_SHA/scripts/verify-aliyun-runtime.sh" "$TARGET_SHA"
```

要求 current 解析到目标目录；video2-api、video2-web online 且 PID>0，两个 /proc/PID/cwd 都在目标目录。不能只看 PM2 名称、pm_cwd、构建标记或软链。运行时 selectors 均为已批准的 Mastra 配置；API 3008/health、Web 5178/、Web API proxy 5178/api/auth/bootstrap-status 均 200，健康检查前后 PID/cwd 不变。

随后用正常证书校验的 curl 访问 https://47.98.184.79/，记录 HTTP、ssl_verify_result、时间和首页摘要，首页应与该包 dist/app/index.html 字节一致。不要用 -k 隐藏证书问题。明确启用维护模式时按项目当前合同验证维护响应，另保留内部健康证据；未知维护状态或 TLS 问题不能冒充正常公网验收。

上线身份或健康不符时保持未完成，读取既有日志及回滚状态，不直接修改线上源文件。完成后保留远端 staging、旧 Release、备份及远端收据；当次本地测试文档按 SKILL.md 第 4 节在验收成功且摘要落盘后删除，其他清理另按明确授权处理。编写/测试本技能只运行离线校验和本地 fixture，不触发生产发布。
