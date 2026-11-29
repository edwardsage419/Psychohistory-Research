"""Replay fictional open requests through the release conversation."""
from contextlib import ExitStack
import json
from tempfile import TemporaryDirectory

from diagnose_cr04_revisions import call, create_conversation_root
from diagnose_cr08_tracking_rollover import DAY_ONE, fixed_clock


CASES = {
    "schedule": ("帮我安排接下来两天的培训。", "培训必须完成，花费20元。"),
    "conditional_actions": ("如果场地开放就培训，否则线上学习。哪种安排有把握？",
                            "场地开放与关闭两种情况都需要核对。"),
    "conditional_hard_limit": ("如果下雨，若车站开放，步行最多十五分钟。",
                               "现在下雨，车站是否开放还不知道。"),
    "training_decision_control": ("这次培训值得报名吗？",),
    "transport_decision_control": ("我该选公交还是步行？",),
}


def main():
    with TemporaryDirectory() as root, ExitStack() as stack:
        fixed_clock(stack, DAY_ONE)
        hub = create_conversation_root(root)
        results = {}
        for name, turns in CASES.items():
            view = None
            rows = []
            for utterance in turns:
                view = (call(hub, "turn", view, text=utterance) if view else
                        call(hub, "start", question=utterance))
                summary = view["summary"]
                rows.append({"source": utterance, "question": summary["question"],
                             "warning": summary["warning"], "analysis_present": view["analysis"] is not None})
            results[name] = rows
        print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
