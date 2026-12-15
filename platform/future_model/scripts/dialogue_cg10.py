"""Separate clarification paths. Same transport assertions as CG09."""
import native_cg09 as host

INTRO = ("本月有1小时，我的职业账户90人民币，成长账户60人民币，"
         "培训用30分钟花50人民币从成长账户，面试花80人民币从职业账户用20分钟，够吗")
CASES = [
    ("预算归属分歧", [INTRO, "它改为70人民币"], "@joint", "UNKNOWN"),
    ("明确预算归属", [INTRO, "它改为70人民币", "它指的是培训"], "@joint", "FAIL"),
    ("明确共享时间", [INTRO, "如果加班，取消培训", "条件不成立", "面试改为25分钟"], "@joint", "PASS"),
]
if __name__ == "__main__":
    host.CASES = host.runner.CASES = CASES
    host.runner.browser_check = host.browser
    host.runner.main()
