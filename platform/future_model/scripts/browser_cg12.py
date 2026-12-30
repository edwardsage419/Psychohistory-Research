"""Fictional journeys with browser network blocked except one authenticated loopback."""
from pathlib import Path
from shutil import which
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright, expect
from browser_v05 import browser_session
from browser_v06 import connect


def journeys(browser, root):
    for visit in (1,2):
        with browser_session(browser,root) as (page,url,token,posts):
            connect(page,url,token,version=None)
            panel=page.locator('.localDesk')
            def click(name):
                panel.get_by_role('button',name=name,exact=True).click()
                expect(panel).to_be_enabled()
                assert not panel.get_by_role('alert').count()
            def assert_text(text):
                expect(panel).to_contain_text(text)
            def enter(text):
                panel.get_by_label("安排和条件").fill(text)
                click("修改并重算")
            def accept(label):
                click(label)
                click("确认"+label)
            if visit==1:
                click('两笔采购')
                click('开始试算')
                assert_text("缺 40")
                enter("装裱改为220人民币")
                assert_text("余 20")
                click("新问题")
                click("周末改期")
                click('开始试算')
                assert_text("这些安排有冲突")
                enter("装裱改到周日")
                assert_text("在给定时段内能排下")
                click("允许本机存储")
                accept("保存当前方案")
                accept("预留整组资源")
                assert_text("剩余 200")
            else:
                click('继续已保存的安排 · 摄影、装裱')
                panel.get_by_label('实付金额（主币单位）').fill('320')
                accept('记录已完成和实付')
                for value in ("120","105"):
                    panel.get_by_label('投入分钟').fill(value)
                    accept('记录或更正投入')
                    assert_text("已记录 "+value)
                assert_text('相差 -15')
                accept('撤回投入反馈')
                assert_text('已付 320')
                assert_text('剩余 180')
                page.set_viewport_size({"width":390,"height":844})
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            print(visit,len(posts),"PASS")


if __name__=="__main__":
    with TemporaryDirectory() as temp,sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=which("chromium"),args=["--no-sandbox"])
        try:
            journeys(browser,Path(temp)/"trial")
        finally:
            browser.close()
