---
name: project-code-stats
description: 只读统计项目代码、测试和可选文档的文件数、物理行、非空行及净代码行；适用于“代码有多少行”“再次统计”“测试代码占比”和同口径增量对比。
---

# 项目代码统计

使用 [scripts/count_lines.py](scripts/count_lines.py) 统计当前工作区，包含未提交和未跟踪文件。统计不修改项目。

## 口径

- 默认统计根目录代码文件，以及 `src/`、`scripts/`、`config/` 内的 `.ts/.mts/.tsx/.js/.jsx/.mjs/.cjs/.css/.html/.sh/.py`；测试代码单列，但计入代码总量。
- 用户要整体总览或文档行数时加 `--docs`：只计 `docs/` 内 Markdown/HTML。文档没有“净代码行”。
- 物理行包含空行和注释；非空行排除纯空白行；净代码行排除空行与纯注释行，保留代码后面的行内注释所在行。该分类是轻量词法估算，复杂语言构造可能需要人工核查。
- 排除依赖、构建产物、工作树副本、资产、锁文件、结构化运行数据等。代码根目录或语言不同时，先查看仓库结构，再传 `--code-root` 和 `--code-ext`，并在报告中列出实际范围。

## 执行

```bash
python3 scripts/count_lines.py /absolute/path/to/project
python3 scripts/count_lines.py /absolute/path/to/project --docs
python3 scripts/count_lines.py /absolute/path/to/project --docs --json
```

以上路径以本 skill 目录为当前目录。`--code-root` 可重复传入；一旦传入，将替代默认三个代码目录，根目录代码文件仍计入。`--code-ext` 同理。若用户只问代码行数，报告净代码行、测试占比、文件数和物理行；若问整体总览，分别列代码、测试、文档及合计，不把文档行算作净代码。

再次统计时，优先读取上次保存的本脚本 JSON，用 `--baseline /path/to/previous.json` 得出同口径增量。脚本会拒绝不同项目或不同统计范围的基线。若只有历史文字结果，先核对项目、目录、扩展名、文档范围和指标定义，再手工对比；口径变化须明确说明，不伪称严格可比。

报告说明当前工作树状态、纳入和排除范围，以及必要的验证结果。不要把其他项目或旧提交的统计当作当前工作区结果。
