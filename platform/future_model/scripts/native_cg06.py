"""Exercise the shared v9 transports using fictional resource plans."""
import native_cg05 as native
import verify_cg03 as runner
from psychohistory.decision_query import CONFIRM

CASES = [
    ("职业", "本月预算300元，时间50小时；实习费用200元，耗时45小时，实习通勤30分钟，实习收入800元；面试费用80元，耗时6小时", "FAIL"),
    ("学习", "下周预算90元，时间6小时；阅读费用20元，耗时90分钟；练习费用70元，耗时4小时，练习依赖阅读，练习服务法语", "PASS"),
    ("生活", "今天预算80元，时间60分钟；买菜费用65元，耗时40分钟；取件费用30元，耗时15分钟，已到账10元，已到账5元", "PASS"),
    ("目标", "本周预算150元，时间8小时；绘画费用90元，耗时4小时，绘画服务兴趣；跑步费用70元，耗时3小时，跑步服务健康", "FAIL"),
    ("重排", "明天预算200元，时间4小时；写作费用0元，耗时3小时；游泳费用20元，耗时2小时，假设时间6小时", "PASS"),
    ("身份", "本月预算600元，时间12小时；早课费用200元，耗时6小时，早课编号MAT1；晚课费用300元，耗时6小时，晚课编号MAT2", "PASS"),
    ("反馈", "本周预算90元，时间3小时；访谈费用20元，耗时1小时；整理费用40元，耗时2小时，实际访谈费用70元", "FAIL"),
    ("撤回", "下月预算80元，时间8小时；写稿费用0元，耗时4小时；排版费用80元，耗时3小时，排版依赖写稿，撤回排版依赖写稿", "PASS"),
]
if __name__ == "__main__":
    runner.CASES = native.CASES = [(k, ["联合规划：" + text, CONFIRM], "@joint", answer)
                                   for k, text, answer in CASES]
    runner.browser_check = native.browser
    runner.main()
