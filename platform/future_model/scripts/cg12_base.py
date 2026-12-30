"""Fixed v9 API replay, public synthetic inputs only."""
import asyncio
import json
from pathlib import Path
from evaluate_v07_public import ROOT, V09_PREFIX, bind, replay_api

PUBLIC = json.loads((Path(__file__).resolve().parents[1]/'reports/cg12/public.json').read_text())


def prompts():
    for case in PUBLIC['cases']:
        yield case['id'], [case['text'], case['followup']['text']]
    for i, (a,b,_,_) in enumerate(PUBLIC['pairs'], 1):
        yield f'a{i}', a.split('|')
        yield f'b{i}', b.split('|')


async def baseline():
    result = {}
    async with replay_api(V09_PREFIX, ROOT) as api:
        for label, texts in prompts():
            result[label] = []
            for i, text in enumerate(texts):
                body = {**bind(view), 'text':text} if i else {'question':text}
                view = await api.request('turn' if i else 'start', {**body,'use_local_model':False})
                trial = view['semantic'].get('trial', {})
                result[label].append([trial.get('answer'), trial.get('fields'), bool(view.get('analysis'))])
            await api.request('end', bind(view))
    return result


if __name__ == '__main__':
    print(json.dumps(asyncio.run(baseline()), ensure_ascii=False, indent=2))
