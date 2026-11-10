# Grok CLI：派工、续接与权限核对

核对日期：2026-10-31。以下使用官方资料及一次 `grok 1.0.70 (f50904eaee6c)` 的本地无推理预检；版本和模型目录会变，执行时重新读取本机帮助。不要为预检主动发起真实生成。

## 只读预检

先读 `grok --version`、`grok --help`，按实际模式读取 `grok agent --help`、`grok export --help` 或 `grok usage --help`；需要选择/核对模型时运行 `grok models`。不通过输出配置全集或环境变量寻找凭据。

该版本帮助支持 `--prompt-file`、`--output-format`、`--session-id`、`--resume`、`--permission-mode`、`--allow`、`--deny`、`--max-turns`、`--no-subagents`、`--json-schema`。参数存在不证明具体组合、权限及业务路径实跑成功。

用户给出模型名称时核对其真实 ID；本次目录中“4.7 fast”对应 `grok-4.7-build-fast`，这是日期快照，不是跨任务默认模型。保留已指定模型，缺失时报告具体阻塞，不偷偷替换。

## headless 与明确会话

新自动化优先 headless；长任务用 `--prompt-file` 避免 shell 转义和 TTY 提交歧义。`json` 在结束后输出对象，`streaming-json` 输出增量事件；解析字段应以当前实际输出为准，不能假定兼容其他 agent 的事件 Schema。公开状态观察不要开启思维增量。

以下仅是参数形状，尖括号必须替换；权限选项要按本次授权另行配置，不是通用无人值守封装：

```text
grok --cwd <工作目录> -m <模型ID> --session-id <新UUID> --prompt-file <完整任务文件> --output-format json
grok --cwd <原工作目录> -m <原模型ID> --resume <已有UUID> --prompt-file <剩余任务或集中修复文件> --output-format json
```

- 新建显式记录 UUID；续接使用 `--resume <明确UUID>`。多人/多任务共享 cwd 时，不用“最近会话”推断目标。
- 官方 headless 页将 `--session-id` 描述为 create or resume，但 Sessions 页与本机帮助说明它用于新建；这里恢复只使用 `--resume`。
- 不在旧任务可能仍运行时启动恢复进程。客户端超时、TTY 退出或本地等待结束不能证明远端取消；先检查原执行状态。
- 不为方便默认 `--fork-session`、`--restore-code` 或重新创建 worktree。尤其 `--restore-code` 会恢复原会话代码快照，可能覆盖当前共享改动。
- 活跃 TTY 不强制迁移。确需继续使用时，在公开会话记录中确认新增 User 消息及内容；不能把输入写入成功当作提交成功。`grok export <UUID>` 可查公开记录，避免反复全量导出与回灌。

来源：[Headless & Scripting](https://docs.x.ai/build/cli/headless-scripting)、[Sessions](https://docs.x.ai/build/features/sessions)、[CLI Reference](https://docs.x.ai/build/cli/reference)。

## 权限足以自检

| 模式 | 与自主执行有关的边界 |
| --- | --- |
| `default` | 未允许的操作可能询问 |
| `acceptEdits` | 编辑自动允许，shell 仍可能询问 |
| `dontAsk` | 没有显式 allow 的操作直接拒绝 |
| `auto` | 依赖功能可用性和分类结果，危险操作仍可能询问 |
| `--always-approve` / bypass | 不因一次权限失败而全局启用 |

遇到 `PermissionDenied`，先查被拒绝的工具/命令和规则、hook、sandbox 或系统层来源。已有授权覆盖的必要读取、编辑与本地检查应给予范围明确的能力；只临时代跑无法精确放行的诊断，不把权限不足变成固定分工。

官方的规则形状包括 `--allow 'Read'`、`--allow 'Bash(git *)'`、`--deny 'Bash(rm -rf *)'`，deny 优先。这些是语法示例，不是建议原样用于实现任务：`git *` 包含可能未授权的 push/reset 等动作。检查任务所需的具体命令及脚本副作用，禁止事项按当前授权确定；白名单不是完整安全边界，复杂 shell、子进程和路径保护仍须核对。

sandbox 与权限分开：`workspace` 允许写 cwd，不自动保护仓库内真实数据；macOS 的部分子进程网络限制无效。遵守当前仓库的数据、端口和发布约定，不默认修改全局配置。两个角色足够时可用 `--no-subagents` 防止无意增加层级，不能把研究/只读子角色当实现者。

来源：[Permissions](https://docs.x.ai/build/features/permissions)、[Enterprise Permissions](https://docs.x.ai/build/enterprise#permissions)、[Sandbox](https://docs.x.ai/build/features/sandbox)、[Subagents](https://docs.x.ai/build/features/subagents)。

## ACP：仅集成时读取

不要为普通派工新建 ACP 控制器，现有 headless 足够时直接使用。确需集成时先握手，并按协商结果解释生命周期：

- 本次只对 `grok agent stdio` 发送了 `initialize`，协商 `protocolVersion: 1`，声明 `loadSession` 及 list/resume/close 能力；未认证、未创建会话、未发送模型 prompt。
- ACP v1：`session/prompt` 在回合结束返回 `stopReason`；`end_turn` 不是业务验收，取消需等待 `cancelled` 确认。只有声明支持的可选方法才可调用。
- ACP v2 在核对日仍标为 Draft；其 prompt 响应仅确认接收，结束由 `state_update` 表达。不能把 v1/v2 混用。
- RPC 请求失败/超时、取消请求已发出、取消已确认分别记录；恢复前不要假定客户端断开已取消任务。

来源：[Grok ACP](https://docs.x.ai/build/cli/headless-scripting)、[ACP v1 Prompt Turn](https://agentclientprotocol.com/protocol/v1/prompt-turn)、[ACP v2 Migration](https://agentclientprotocol.com/protocol/v2/migration)。

## 用量与真实完成

`grok usage <UUID>` 提供持久化用量，可能滞后；分别报告缓存、非缓存、输出以及有依据的费用，不能将总 token 数直接换算账单。`--max-turns` 限制单轮执行，不是美元硬上限。达到资源限制时保存已完成成果和剩余项，诊断后按授权恢复。

本次实测范围只有本机帮助、模型目录和 ACP initialize。headless 执行、权限实跑、恢复、取消和新的完整业务交付均未由这些预检证明；调用时按目标路径验证，不拿文档支持或 mock 收据冒充实跑。
