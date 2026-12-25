# D_PF_GSD656_AWARD_V01
2026-12-25 UTC. PARTIAL / NOT_ADMITTED. Source UD Chinese GSD r2.17 train-s656, parallel zhgsd/train656, blob 9aec4ae103fb5b7218f637afd686caf3b587a8e6, lines 18700–18745. CC BY-SA 4.0 license blob 9af2e0b2f73cf29fe1f60cb6376b176d9c2ba846. https://github.com/UniversalDependencies/UD_Chinese-GSD/blob/r2.17/zh_gsd-ud-train.conllu
One complete previously incomplete sentence, 11 tokens, relevant 1/1, directly usable personal cash record 0/1. Historical scholarship award in 1918, amount/currency/receipt date UNKNOWN. Unicode codepoint half-open spans year [0,5), award verb [5,7), scholarship [16,19). Source-derived material CC BY-SA 4.0. No personal data.
Expected: exact token reconstruction and five synthetic cash controls, award alone cannot establish cash receipt; explicit received zero differs from missing. Actual Python reconstruction passed, spans as above, 5/5 cash controls. Independent hand reference: only received with known amount and currency yields amount. No native or held-out evaluation.
```python
s="1918年獲得比薩高等師範學校的獎學金。"
tokens=["1918","年","獲得","比薩","高等","師範","學校","的","獎學","金","。"]
assert ''.join(tokens)==s
print([(q,s.index(q),s.index(q)+len(q)) for q in ["1918年","獲得","獎學金"]])
def cash(status,amount,currency):
    return amount if status=="received" and amount is not None and currency else None
cases=[("awarded",None,None,None),("awarded",500,"CNY",None),("received",500,"CNY",500),("received",0,"CNY",0),("received",500,None,None)]
print(sum(cash(*c[:3])==c[3] for c in cases),len(cases))
```
PF-R cash eligibility; PF-P conditional funding scenario; PF-F award-to-receipt transition. Simplified control assumes receipt status supplied, does not parse text or authorize posting; account, date, duplicate checks still required. Main 5c72340f11930af54949be4b593030b5d42c6e51; candidate 9b2695b698ad9a7ce69807cc0fb28f29a41bf28c; D prior HEAD 0ee16f6a64820730c39b612266b8fb4b6b0db280. Target path 404; README read; historical cross-file dedup incomplete. Next D2 transitive group isolation. Zero added cost, quota unknown.