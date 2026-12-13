"""CG08 release transport probes with identical readback checks."""

import native_cg05 as native
import verify_cg03 as runner

STORY = "我的生活账户有100人民币，余额结转，本月有120分钟，必须支付80人民币，下月有60分钟，先到账50人民币，学习要60人民币和60分钟，够吗"
DELAY = "下月到账推迟到付款后"

if __name__ == "__main__":
    runner.CASES = native.CASES = [
        ("到账延期", [STORY, DELAY], "@joint", "FAIL"),
        ("取消", [STORY, "取消学习"], "@joint", "PASS"),
        (
            "约见",
            ["今天预算100元，时间60分钟，约见要80元和50分钟，够吗", "币种是人民币"],
            "@joint",
            "PASS",
        ),
        (
            "多目标",
            [
                "本月预算90元，时间4小时，面试要50元和2小时，培训要60元和3小时，面试服务就业，培训服务学习，够吗",
                "币种是人民币",
            ],
            "@joint",
            "FAIL",
        ),
    ]
    runner.browser_check = native.browser
    runner.main()
