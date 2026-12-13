"""Exercise unprefixed queries through real v9 transports and the shared Web panel."""

import native_cg05 as native
import verify_cg03 as runner

CASES = [
    ("职业", "本月预算100元，时间8小时，面试要50元和4小时，实习要70元和5小时，够吗", "FAIL"),
    (
        "学习",
        "我这周只有100块钱和5个小时，想读书也想跑步，读书要60块和2个小时，跑步需要50块和3个小时，这两件事能不能一起做？",
        "FAIL",
    ),
    ("被动", "明天预算30元，时间3小时，取件要10元和1小时，送件要20元和2小时，取件被送件依赖，够吗", "PASS"),
    ("倒装", "下周120元是预算，时间5小时，调研要80元和4小时，够吗", "PASS"),
    ("修订", "每月预算120元，时间6小时，读报要30元和2小时，更正它耗时为7小时，够吗", "FAIL"),
    ("情景", "今天预算10元，时间1小时，午餐要15元和1小时，假设预算为20元，够吗", "PASS"),
    ("反馈", "下月预算90元，时间8小时，复习要60元和4小时，实际复习耗时为5小时，够吗", "PASS"),
    ("目标", "本周预算70元，时间3小时，素描要30元和1小时，素描服务艺术，素描编号ART，够吗", "PASS"),
]
if __name__ == "__main__":
    runner.CASES = native.CASES = [(k, [s, "币种是人民币"], "@joint", y) for k, s, y in CASES]
    runner.browser_check = native.browser
    runner.main()
