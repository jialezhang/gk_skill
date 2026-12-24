#!/usr/bin/env python3
"""Contract checks for the Yunxiao-to-Aliyun deployment skill."""

from __future__ import annotations

from pathlib import Path
import subprocess
import sys


SKILL_ROOT = Path(__file__).resolve().parents[1] / "skills" / "yunzhuan-deploy-aliyun"


def main() -> int:
    skill = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
    reference = (SKILL_ROOT / "references" / "parallel-gate.md").read_text(encoding="utf-8")
    readiness = (SKILL_ROOT / "references" / "yunxiao-readiness.md").read_text(
        encoding="utf-8"
    )
    transfer = (SKILL_ROOT / "references" / "artifact-transfer.md").read_text(
        encoding="utf-8"
    )
    reuse = (SKILL_ROOT / "references" / "result-reuse.md").read_text(encoding="utf-8")
    all_text = skill + reference + readiness + transfer + reuse

    prompt = (SKILL_ROOT / "agents" / "openai.yaml").read_text(encoding="utf-8")
    single_run_contracts = {
        "entry": (skill, ("正常上线只启动一个 Run", "scripts/yunxiao/flow.mjs",
                          "scripts/yunxiao/submit.py", "逐文件补验", "禁止整片重跑")),
        "prompt": (prompt, ("单 Run", "逐文件补验", "scripts/yunxiao/flow.mjs", "scripts/yunxiao/submit.py")),
        "plan": (reference, ("verify_stage", "preflight_public_read_job", "python_focus_job",
                             "publish_verified_job", "testFilesByJob", "node scripts/yunxiao/flow.mjs verify")),
        "trigger": (readiness, ("release-intent.json", "不重复 POST", "scripts/yunxiao/submit.py")),
        "recovery": (reuse, ("repair.json", "terminal.json", "impact", "unchangedTree", "gate-receipt.json",
                             "FAILED_FILES", "testFilesByJob", "禁止整片重跑", "未验证")),
        "artifact": (transfer, ("artifactOriginRun", "artifactPlanDigest", "planDigest", "同一 Run")),
        "local": (skill, ("npm run verify", "config/supported-agent-combinations.json",
                          "businessSchemaIdentity()", "src/db/schema.ts", "src/db/migrate.ts",
                          "phase4SupportedCombinationManifest.test.ts", "phase4ProductionDefaults.test.ts",
                          "npm@10.9.4 ci --dry-run --ignore-scripts --no-audit")),
        "coverage": (skill, ("../commit-push-lore/references/verification-scope.md",
                             "正常模型替身", "确定性边界回归", "聚焦结果不能抵扣正式门禁")),
        "startup": (skill, ("start-release", "待计算数下降到新低", "连续 180 秒没有进展")),
        "cleanup": (transfer, ("## 本轮部署临时目录清理", "持有部署锁", "归档成功",
                              "上一不同 SHA", "不跨越挂载点", "内部 API/Web/Proxy")),
    }
    for boundary, (document, markers) in single_run_contracts.items():
        missing = [marker for marker in markers if marker not in document]
        assert not missing, f"{boundary} missing single-run contracts: {missing}"
    assert (SKILL_ROOT.parent / "commit-push-lore/references/verification-scope.md").is_file()
    assert "用户看过该准确清单的明确删除授权" not in transfer
    for obsolete in ("本次 preflight run", "允许一次原命令复核", "以最小可信完整 Job 为单位恢复",
                     "同版本只恢复失败或未执行的 Job", "--reporter=json", "默认全量含晋级共 14 个"):
        assert obsolete not in all_text, f"obsolete instruction: {obsolete}"

    required_jobs = {
        "quality",
        "test-1",
        "test-10",
        "test-media",
        "build-release",
        "publish-verified",
    }
    missing_jobs = sorted(job for job in required_jobs if job not in all_text)
    assert not missing_jobs, f"missing parallel jobs: {missing_jobs}"

    required_contracts = {
        "TARGET_SHA",
        "git rev-parse HEAD",
        "npm ci",
        "scripts/plan_test_shards.py",
        "ARTIFACT_ORIGIN_RUN_ID",
        "VALIDATION_RUN_ID",
        "npm audit --omit=dev --audit-level=critical",
        "dist/app/index.html",
        ".video2-build-commit",
        "sha256sum --check",
        "PM2_HOME=/home/ecs-user/.pm2",
        "verify-aliyun-runtime.sh",
        "/proc/<pid>/cwd",
        "i-bp11prwf96sm8jc0agfu",
        "workbench exec",
        "workbench upload",
        "src/**/storage/",
    }
    missing_contracts = sorted(item for item in required_contracts if item not in all_text)
    assert not missing_contracts, f"missing deployment contracts: {missing_contracts}"

    incident_contracts = {
        "116.62.173.28",
        "47.96.173.226",
        "47.98.184.79",
        "代码管理",
        "制品仓库",
        "python38",
        "@ffmpeg-installer/linux-x64@4.1.0",
        "@ffprobe-installer/linux-x64@5.2.0",
        "源码树之外",
        "Bearer Token",
        "HTML 登录页",
        "video2-yunxiao-token",
        "RetryPipelineJobRun",
        "单层 JSON 字符串",
    }
    missing_incident_contracts = sorted(
        item for item in incident_contracts if item not in all_text
    )
    assert not missing_incident_contracts, (
        f"missing incident-derived contracts: {missing_incident_contracts}"
    )

    assert "continueOnFail" in skill
    assert "不得" in skill
    assert "present" in skill
    assert "root" in skill
    assert "基础设施失败" in skill and "代码失败" in skill
    assert "浏览器 Cookie" in all_text
    assert "data/" in reference and "storage/" in reference and ".env" in reference
    assert "^(\\./)?(" in reference
    assert "(^|/)(\\.env|data/|storage/" not in reference
    assert "普通部署禁止使用 Workbench" not in skill
    assert "Workbench CLI upload/exec" in skill
    assert "每次部署在第 5 节全部验收通过后" in skill
    assert "VIDEO2_RELEASES_TO_KEEP=2147483647" in skill
    assert "VIDEO2_BACKUPS_TO_KEEP=2147483647" in skill
    assert "## ECS Release 清理" in transfer
    assert "自动清理本次部署的 ECS 临时目录和更早历史 Release" in skill
    assert "无需逐次再次确认" in skill
    assert "无需重新请求确认" in transfer
    assert "取得用户对该清单的明确删除确认" not in transfer
    assert "数据库备份、共享状态和发布日志继续保留" in skill
    assert "只有前两条暂不可用时，才使用 Workbench" not in all_text
    assert "Workbench 文件任务中心：仅作临时 fallback" not in all_text
    assert ".artifacts.default" not in all_text
    assert "同 SHA 最多一次有证据的重试" not in all_text
    subprocess.run(
        [sys.executable, "-B", str(Path(__file__).with_name("test_yunzhuan_shard_planner.py"))],
        check=True,
    )
    print("OK: yunzhuan-deploy-aliyun skill contracts")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
