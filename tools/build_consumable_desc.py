import json, re, difflib, html

secs = json.load(open('sections2.json', encoding='utf-8'))
def norm(t):
    t=t.upper().replace('Ё','Е')
    t=re.sub(r'[«»"“”„\'`]','',t).replace('-',' ').replace('–',' ').replace('—',' ')
    t=re.sub(r'[^А-ЯA-Z0-9 ]','',t)
    return re.sub(r'\s+',' ',t).strip()

NOISE=[re.compile(r'^=+ стр'), re.compile(r'^\d+\s*(FALLOUT|Глава)'),
       re.compile(r'^(ВОЛТ-ТЕК|СОДРУЖЕСТВО|ГЕЙММАСТЕРИНГ|ОБИТАТЕЛИ|ПРИКЛЮЧЕНИЕ|ВСТУПЛЕНИЕ)\b'),
       re.compile(r'^(ПРЕДМЕТ|ПРЕПАРАТ|НАЗВАНИЕ|ЭФФЕКТ)\b')]

TYPO = [('полчите','получите'), ('заживаить','заживлять'), ('травму','травму'),
        ('Рад-Х примернов','Рад-Х примерно')]


def split_long(txt, max_sent=3, soft=380):
    """Длинный абзац режем на группы по 2–3 предложения: стену текста читать тяжело."""
    if len(txt) <= 420: return [txt]
    parts = re.split(r'(?<=[.!?])\s+', txt)
    chunks, cur = [], ''
    for s in parts:
        cand = (cur + ' ' + s).strip()
        if cur and (len(cand) > soft or cur.count('. ')+1 >= max_sent):
            chunks.append(cur); cur = s
        else:
            cur = cand
    if cur: chunks.append(cur)
    # не оставлять огрызок в одно короткое предложение в конце
    if len(chunks) > 1 and len(chunks[-1]) < 60:
        chunks[-2] = chunks[-2] + ' ' + chunks[-1]; chunks.pop()
    return chunks

def clean(block):
    paras, cur, mode = [], [], 'p'
    def flush():
        nonlocal cur, mode
        if cur:
            paras.append((mode, ' '.join(cur))); cur=[]
    for raw in block.split('\n'):
        line=raw.strip()
        if not line: continue
        if any(p.match(line) for p in NOISE): continue
        bullet = ord(line[0])<32 or 127<=ord(line[0])<=159
        if bullet:
            flush(); mode='use'; cur=[line[1:].strip()]; continue
        if not bullet and mode=='use' and cur:
            cur.append(line); continue     # продолжение пункта
        cur.append(line)
    flush()
    out=[]
    for kind, txt in paras:
        txt=re.sub(r'\s+',' ',txt).strip().replace(' - ',' — ')
        for a,b in TYPO: txt=txt.replace(a,b)
        if kind=='use':
            m=re.match(r'^([^:]{3,45}):\s+(.*)$', txt)
            txt = f'<b>{html.escape(m.group(1))}:</b> {html.escape(m.group(2))}' if m else html.escape(txt)
            out.append(f'<p class="consumable-desc__use">{txt}</p>')
        else:
            for chunk in split_long(txt):
                out.append(f'<p>{html.escape(chunk)}</p>')
    return out

by = {norm(k): k for k in secs}
rows=[]
for line in open('ours.txt', encoding='utf-8'):
    p=[x.strip() for x in line.strip().split('|')]
    if len(p)>=3 and p[0].isdigit(): rows.append((int(p[0]), int(p[1]), p[2]))

FORCE = {
 'МОЗГОВОЙ ГРИБ':'МОЗГОГРИБ',
 'ПРИГОТОВЛЕННОЕ МЯСО БОЛОТНИКА С МЯГКИМ ПАНЦИРЕМ':'ПРИГОТОВЛЕННОЕ МЯСО МЯГКИМ ПАНЦЕРЕМ',
 'ОМЛЕТ ИЗ ЯЙЦА БОЛОТНИКА':'ОМЛЕТ ЯИЦ БОЛОТНИКА',
 'ОТБИВНЫЕ ИЗ ДВОРНЯГИ':'ОТБИВНЫЕ ИЗ СОБАЧАТИНЫ',
 'МЯСО РАДОЛЕНЯ':'РАДОЛЕНЬ МЯСО',
 'СТЕЙК СОЛСБЕРИ':'СОЛСБЕРИ СТЕЙК',
 'САХАРНЫЕ БОМБЫ':'САХАРНЫЕ БОМБОЧКИ',
 'ЖАРКОЕ ИЗ ЯО ГУАЯ':'ЖАРЕНЫЙ ЯО ГУАЙ',
 'ОМЛЕТ ИЗ ЯЙЦА РАДСКОРПИОНА':'ОМЛЕТ ИЗ ЯЙЦ РАДСКОРПИОН',
 'ЖАРЕНОЕ МЯСА БОЛОТНИКА':'ЖАРЕНОЕ МЯСО БОЛОТНИКА',
 'РАД Х':'РАД X', 'РАД Х РАЗБАВЛЕННЫЙ':'РАД X',
 'СТИМПАК РАЗБАВЛЕННЫЙ':'СТИМПАК', 'АНТИРАДИН РАЗБАВЛЕННЫЙ':'АНТИРАДИН',
}
res, miss, decided = {}, [], []
for i,cat,title in rows:
    n=norm(title)
    if n in by:
        bt=by[n]
    elif n in FORCE and FORCE[n] in by:
        bt=by[FORCE[n]]; decided.append((title,'→',bt,'(правило)'))
    else:
        cand=difflib.get_close_matches(n, list(by), n=1, cutoff=0.88)
        if cand: bt=by[cand[0]]; decided.append((title,'→',bt,'fuzzy %.2f'%difflib.SequenceMatcher(None,n,cand[0]).ratio()))
        else: miss.append((i,cat,title)); continue
    res[str(i)]={'id':i,'catid':cat,'title':title,'book':bt,'paras':clean(secs[bt])}

json.dump(res, open('descriptions.json','w',encoding='utf-8'), ensure_ascii=False, indent=1)
print('описаний:',len(res))
print('\n-- как сопоставлено (не 1:1):')
for d in decided: print('  ',d)
print('\n-- без описания:',len(miss))
for m in miss: print('  ',m)
