"""汇总矩阵模式下各账号的结果快照，拼成一条通知（标题 + 正文）。

背景：sign-in 为每账号一个 job（方案 A，独占 runner 规避 Cap 风控），
若各 job 自行推送会变成 5 条消息。现在各 job 只落盘 result-accN.json
（rainyun.py 的 write_result_snapshot），由工作流末尾的「汇总通知」job
下载全部快照、调用本脚本合并成单条推送。

单独调试：
    python summarize_notify.py --dir artifacts --accounts 5
    python summarize_notify.py --dir artifacts --accounts 5 --send
"""
import argparse
import glob
import json
import os
import sys
from datetime import datetime, timedelta, timezone


TRIGGER_DESC = {
    "schedule": "定时任务",
    "workflow_dispatch": "手动触发",
}


def load_snapshots(directory):
    """读取目录下所有结果快照（支持 artifact 下载后的嵌套目录）。"""
    snapshots = []
    pattern = os.path.join(directory, "**", "*.json")
    for path in sorted(glob.glob(pattern, recursive=True)):
        try:
            with open(path, encoding="utf-8") as fp:
                data = json.load(fp)
        except (OSError, ValueError):
            # 半截文件/非本脚本产物：跳过，不能因此让整条汇总通知发不出去
            continue
        if isinstance(data, dict) and isinstance(data.get("results"), list):
            snapshots.append(data)
    return snapshots


def _index_of(snapshot, fallback):
    try:
        index = int(snapshot.get("account_index") or 0)
    except (TypeError, ValueError):
        index = 0
    return index if index > 0 else fallback


def _row_text(position, label, result):
    """单个账号在正文里的一行，格式与脚本内部通知保持一致。"""
    name = result.get("username") or label or f"账号{position}"
    points = result.get("points") or "未获取"
    if result.get("status"):
        mark = "✅ 成功"
        if result.get("already_done"):
            mark = "✅ 今日已签到"
        return f"{position}. {name}: {mark} - 积分 {points}"
    reason = result.get("msg") or "未知原因"
    return f"{position}. {name}: ❌ 失败 - {reason}｜当前积分 {points}"


def build_payload(snapshots, total_accounts=5, repo="", run_url="", trigger=""):
    """把各账号快照合并为一条通知，返回 {title, content, total, success, failed}。"""
    ordered = {}
    for position, snapshot in enumerate(snapshots, 1):
        ordered.setdefault(_index_of(snapshot, position), snapshot)

    account_total = max([total_accounts] + list(ordered.keys()))
    rows = []
    success = 0
    failed = 0
    already_done = 0
    checked_at = ""

    # 全量模式（5 个账号）按 1..N 逐个占位，缺哪个就报哪个失败；
    # 单账号调试模式（--accounts 1）只描述实际收到的那一个账号。
    if total_accounts <= 1:
        keys = sorted(ordered.keys()) or [1]
    else:
        keys = list(range(1, account_total + 1))
    account_total = len(keys)

    for position, key in enumerate(keys, 1):
        snapshot = ordered.get(key)
        if not snapshot:
            # 该账号 job 在产出快照前就挂了（环境/依赖/被跳过），仍要占一行，
            # 否则「5 个账号只收到 4 行」会让人误以为漏跑
            rows.append(f"{position}. 账号{key}: ❌ 失败 - 未产出结果"
                        f"（该账号任务未完成，请查看日志）｜当前积分 未获取")
            failed += 1
            continue

        results = snapshot.get("results") or [{}]
        first = results[0] if isinstance(results[0], dict) else {}
        label = snapshot.get("account_label") or f"账号{key}"
        rows.append(_row_text(position, label, first))
        if first.get("status"):
            success += 1
            if first.get("already_done"):
                already_done += 1
        else:
            failed += 1
        stamp = str(snapshot.get("checked_at") or "")
        if stamp > checked_at:
            checked_at = stamp

    if not checked_at:
        checked_at = (datetime.now(timezone.utc)
                      + timedelta(hours=8)).strftime("%Y-%m-%d %H:%M")

    if failed == 0:
        mark = "✅"
    elif success == 0:
        mark = "❌"
    else:
        mark = "⚠️"

    title = f"{mark} 雨云签到 {success}/{account_total} 成功"
    if already_done:
        title += f"（{already_done} 个已完成）"

    trigger_text = TRIGGER_DESC.get(trigger, trigger or "未知")
    lines = [
        f"运行时间: {checked_at}",
        f"触发方式: {trigger_text}",
        f"总账户数: {account_total} | 成功: {success} | 失败: {failed}",
    ]
    if run_url:
        lines.append(f"运行日志: {run_url}")
    if repo:
        lines.append(f"仓库: {repo}")
    lines.append("")
    lines.append("详细结果：")
    lines.append("")
    content = "\n".join(lines) + "\n" + "\n".join(rows)

    return {
        "title": title,
        "content": content,
        "total": account_total,
        "success": success,
        "failed": failed,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="汇总雨云多账号签到结果并推送一条通知")
    parser.add_argument("--dir", default="artifacts", help="结果快照所在目录")
    parser.add_argument("--accounts", type=int, default=5, help="应到账号数")
    parser.add_argument("--repo", default=os.getenv("REPO", ""))
    parser.add_argument("--run-url", default=os.getenv("RUN_URL", ""))
    parser.add_argument("--trigger", default=os.getenv("TRIGGER_EVENT", ""))
    parser.add_argument("--send", action="store_true", help="调用 notify 发送汇总通知")
    args = parser.parse_args(argv)

    snapshots = load_snapshots(args.dir)
    payload = build_payload(snapshots, args.accounts, args.repo, args.run_url, args.trigger)

    print(payload["title"])
    print("-" * 40)
    print(payload["content"])
    print("-" * 40)
    print(f"快照数: {len(snapshots)} | 成功: {payload['success']} | 失败: {payload['failed']}")

    if not args.send:
        return 0

    import notify

    result = notify.send(payload["title"], payload["content"])
    print(f"通知结果: {result}")
    # 与脚本内部保持同一套语义：所有渠道都失败才判为失败，触发运行标红
    if result == "failed":
        print("所有通知渠道均推送失败", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
