"""Run with CG08 source and CG08 scripts before CG09 scripts on PYTHONPATH."""
import asyncio
import json
import sys
from pathlib import Path

import verify_cg03 as runner
from native_cg09 import CASES, browser
import psychohistory.decision_query as engine


async def baseline():
    assert (runner.ROOT / "platform/future_model/src") in Path(engine.__file__).parents
    assert not (Path(engine.__file__).parent/"portfolio_language.py").exists()
    runner.CASES = CASES
    async with runner.replay_api(runner.PREFIX,runner.ROOT) as client:
        api = await runner.examples(client.request)
    cli = await runner.cli(runner.ROOT)
    assert api["cases"] == cli["cases"]
    return dict(api=api,socket_denied_cli=cli)


if __name__ == "__main__":
    result = asyncio.run(baseline())
    if "--browser" in sys.argv:
        result["loopback_browser"] = browser(record_only=True)
    print(json.dumps(result,ensure_ascii=False,indent=2))
