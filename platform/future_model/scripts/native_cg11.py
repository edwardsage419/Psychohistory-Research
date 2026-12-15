"""Use original socket-denied CLI harness and real web form."""
import asyncio
import json
from pathlib import Path
from shutil import which
from tempfile import TemporaryDirectory
from unittest.mock import patch

import verify_cg03 as host
from verify_cg11 import CASES


async def examples(call):
    rows = []
    for texts, expected, _, _ in CASES:
        for i, text in enumerate(texts):
            view = await call("turn" if i else "start", {
                **({**host.bind(view), "text":text} if i else {"question":text}),
                "use_local_model":False})
        t = view["semantic"]["trial"]
        assert t["authority"] == "NONE" and t["answer"] == expected
        rows.append(t["answer"])
        await call("end", host.bind(view))
    return dict(answers=rows)


def browser():
    from browser_v06 import browser_session, connect
    from browser_v08 import button, post_ui
    from playwright.sync_api import sync_playwright, expect

    rows = []
    with TemporaryDirectory() as data, sync_playwright() as pw:
        chrome = pw.chromium.launch(executable_path=which("chromium"), args=["--no-sandbox"])
        try:
            for i, (texts, expected, _, _) in enumerate(CASES):
                with browser_session(chrome, Path(data)/str(i)) as (page, url, token, _):
                    connect(page, url, token, version=None)
                    for j, text in enumerate(texts):
                        name, op, label = ("补充或修正","turn","发送") if j else ("你的决策问题","start","开始对话")
                        page.get_by_role("textbox", name=name, exact=True).fill(text)
                        view, _ = post_ui(page, host.PREFIX, op, button(page,label).click)
                    t = view["semantic"]["trial"]
                    assert t["answer"] == expected and t["authority"] == "NONE"
                    panel = page.get_by_role("region", name="只读试算")
                    if t["fields"]:
                        expect(panel).to_contain_text({"PASS":"足够","FAIL":"不足","UNKNOWN":"暂无法判断"}.get(expected,str(expected)))
                    else:
                        expect(panel).to_have_count(0)
                    rows.append(expected)
        finally:
            chrome.close()
    return rows


if __name__ == "__main__":
    with patch.object(host, "examples", examples):
        cli = asyncio.run(host.cli(host.ROOT))
    print(json.dumps(dict(cli=cli, chromium=browser())))
