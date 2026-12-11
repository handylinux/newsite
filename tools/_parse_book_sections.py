import re, json
lines = open('/tmp/book151_173.txt', encoding='utf-8').read().split('\n')

SKIP_HEAD = ('FALLOUT','ВОЛТ-ТЕК','СОДРУЖЕСТВО','ГЕЙММАСТЕРИНГ','ОБИТАТЕЛИ','ПРИКЛЮЧЕНИЕ',
        'Глава','ПРЕДМЕТ','ПРЕПАРАТ','РАСХОДНИКИ','ОБЛУЧЕННАЯ','ЕДА','НАПИТКИ','ПРЕПАРАТЫ',
        'СИЛ','ПЕРВАЯ ПОМОЩЬ','ПРОЧИЕ РАСХОДНИКИ','МАКСИМУМ ОЗ','ГУЛИ','НАЗВАНИЕ','ЭФФЕКТ')

def is_head(s):
    if not s or len(s) > 45: return False
    letters=[c for c in s if c.isalpha()]
    if len(letters) < 3: return False
    if not all(c.isupper() for c in letters): return False
    if any(k in s for k in SKIP_HEAD): return False
    if re.search(r'\d', s): return False
    return True

heads=[]
for i,l in enumerate(lines):
    if is_head(l.strip()): heads.append((i, l.strip()))
merged=[]; i=0
while i < len(heads):
    idx,t = heads[i]
    if i+1 < len(heads) and heads[i+1][0]==idx+1:
        merged.append((idx, t+' '+heads[i+1][1])); i+=2
    else:
        merged.append((idx,t)); i+=1

NOISE = [
 re.compile(r'^=+ стр'),
 re.compile(r'^\d+\s*FALLOUT'),
 re.compile(r'^\d+\s*Глава'),
 re.compile(r'^(ВОЛТ-ТЕК|СОДРУЖЕСТВО|ГЕЙММАСТЕРИНГ|ОБИТАТЕЛИ ПУСТОШИ|ПРИКЛЮЧЕНИЕ)\b'),
 re.compile(r'^(ПРЕДМЕТ|ПРЕПАРАТ|НАЗВАНИЕ|ЭФФЕКТ)\b'),
 re.compile(r'^\d+[A-ZА-Я]*\s*$'),
]
def noise(s):
    return any(p.match(s) for p in NOISE)

sections={}
for k,(idx,title) in enumerate(merged):
    end = merged[k+1][0] if k+1 < len(merged) else len(lines)
    body=[]
    for l in lines[idx+1:end]:
        s=l.strip()
        if not s: body.append(''); continue
        if noise(s): continue
        body.append(s)
    # табличные хвосты в начале/конце: строки без точки и без строчной буквы в конце
    while body and (not body[0] or not re.search(r'[а-яё]', body[0])): body.pop(0)
    while body and (not body[-1] or not re.search(r'[а-яё]', body[-1])): body.pop()
    sections[title]='\n'.join(body)
json.dump(sections, open('sections2.json','w',encoding='utf-8'), ensure_ascii=False, indent=1)
print('секций:', len(sections))
short=[(t,len(b)) for t,b in sections.items() if len(b)<90]
print('коротких:', len(short), short[:12])
print('---- СТИМПАК ----'); print(sections.get('СТИМПАК'))
print('---- СРАМ ----'); print(sections.get('СРАМ'))
