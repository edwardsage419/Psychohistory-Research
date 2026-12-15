"""CG10 author development. Reuse CG09 transport checks unchanged."""
import native_cg09 as host

CASES = [
    ("职业", ["本月有1小时，我的通勤账户40人民币，培训账户100人民币，面试从通勤账户花50人民币用40分钟，够吗",
            "假设从培训账户转10人民币到通勤账户"], "@joint", "PASS"),
    ("学习", ["我的书本账户有90人民币，考试账户有80人民币，本月有2小时，基础从书本账户花30人民币用1小时，下月有1小时，考试从考试账户花80人民币用1小时，考试依赖基础，够吗",
            "基础改为3小时"], "@joint", "FAIL"),
    ("生活", ["我的日用账户有70人民币，储蓄账户有50人民币，本月有2小时，日用账户付款后到账50人民币，买菜从日用账户花80人民币用15分钟，够吗"], "@joint", "FAIL"),
    ("跨期", ["本月有2小时，我的住房账户有200人民币，应急账户有60人民币，住房账户必须支付150人民币，下月有1小时，维修从住房账户花60人民币用20分钟，够吗",
            "住房账户改为210人民币"], "@joint", "PASS"),
]
if __name__ == "__main__":
    host.CASES = host.runner.CASES = CASES
    host.runner.browser_check = host.browser
    host.runner.main()
