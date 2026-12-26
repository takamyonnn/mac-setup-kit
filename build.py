"""Render all Japanese setup files from one catalog. Python 3.9+, no dependencies."""
import argparse
import json
from pathlib import Path
import re
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo
from io import BytesIO

ROOT = Path(__file__).resolve().parent
FILES = {'標準':'Mac-setup.md','Google活用':'Mac-setup-Google.md','AIを活用':'Mac-setup-AI.md',
         '仕事・会議':'Mac-setup-Work.md','デザイン・動画':'Mac-setup-Design.md','全項目':'Mac-setup-All.md'}
REQUIRED = set('voice discord notion line muse chrome clipy drive slack zoom lark canva capcut affinity blender ray rect shot'.split())
GOOGLE = set('slides sheets docs gmail calendar meet forms keep driveweb gemini notebook translate'.split())
LINKS = {'voice':'typeless.com/ja/downloads','discord':'discord.com/download','notion':'notion.com/ja/desktop',
         'muse':'ai.meta.com/muse/download/','line':'id539883307','slides':'slides.google.com/'}
def require(condition, message):
    if not condition:
        raise ValueError(message)

def render():
    x = json.loads((ROOT/'src/catalog.json').read_text(encoding='utf-8'))
    rows = x['items']
    sets = x['presets']
    ids = [r['id'] for r in rows]
    groups = list(dict.fromkeys(r['group'] for r in rows))
    require(len(set(ids))==len(rows),'Duplicate IDs')
    require(list(sets)==list(FILES),'Missing or unexpected preset')
    require(set(sets['全項目'])==set(ids),'Incomplete full preset')
    require([r['id'] for r in rows if r['default']]==sets['標準'],'Default and standard diverged')
    for pos,r in enumerate(rows):
        key=r['id']
        require(re.fullmatch('[a-z]+',key) and r['text'].strip(), key)
        require(set(r['dep'])<=set(ids[:pos]),'Ordering or dependency issue in '+key)
        if key in REQUIRED:
            require('https://' in r['text'],key+' requires a download link')
        if key in LINKS:
            require(LINKS[key] in r['text'],'Missing official link for '+key)
    for name,selected in sets.items():
        selected_ids=set(selected)
        require(REQUIRED|GOOGLE<=selected_ids,'Missing apps in '+name)
        require(set(sets['標準'])<=selected_ids,'Common selection lost in '+name)
        require(selected==[k for k in ids if k in selected_ids], 'Order or selection error in '+name)
        for row in rows:
            if row['id'] in selected_ids:
                require(set(row['dep'])<=selected_ids, name+' missing dependency for '+row['id'])
    results={}
    for name,filename in FILES.items():
        active=[r for r in rows if r['id'] in sets[name]]
        contents=[x['index']+f'（{len(active)}項目）']
        for group in groups:
            titles=[r['title'] for r in active if r['group']==group]
            if titles:
                contents.append('- **'+group+'**　'+' ／ '.join(titles))
        steps=['### '+str(i)+'. '+r['title']+'\n\n'+r['text'] for i,r in enumerate(active,1)]
        doc='\n\n'.join([x['start'],'\n'.join(contents),x['begin'],*steps,x['end']])+'\n'
        numbers=re.findall(r'^### (\d+)\. ',doc,re.M)
        require(numbers==[str(i+1) for i in range(len(active))],filename+' section mismatch')
        results[filename]=doc
    template=(ROOT/'src/template.html').read_text(encoding='utf-8')
    payload=json.dumps(x,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')
    results['Mac-setup.html']=template.replace('%%JSON%%',payload).replace('%%COUNT%%',str(len(rows))).replace('%%GROUPS%%',str(len(groups)))
    checklist=['# セット別の収録一覧','','● は標準で選択される項目です。どのセットでも選択画面で個別に変更できます。ChatGPTとCodexの事前準備は全セットに共通です。','',
      '| 項目 | '+' | '.join('['+s+'・'+str(len(sets[s]))+']('+f+')' for s,f in FILES.items())+' |',
      '|---|' + ':---:|'*len(sets)]
    for r in rows:
        checklist.append('| '+r['title']+' | '+' | '.join('●' if r['id'] in sets[name] else '―' for name in FILES)+' |')
    results['CHECKLIST.md']='\n'.join(checklist)+'\n'
    readme=(ROOT/'README.md').read_text(encoding='utf-8')
    for name,filename in FILES.items():
        require('('+filename+')' in readme and str(len(sets[name]))+'項目' in readme, 'Update README for '+name)
    results['README.md']=readme
    for filename,txt in results.items():
        require(not re.search(r'/Users/|@gmail\.com|%%[A-Z]+%%',txt),'Check for personal data or placeholders in '+filename)
    results={k:v.encode('utf-8') for k,v in results.items()}
    output=BytesIO()
    with ZipFile(output,'w') as z:
        for path,body in sorted(results.items()):
            info=ZipInfo('Mac-setup-kit/'+path,(2026,1,1,0,0,0))
            info.compress_type=ZIP_DEFLATED
            info.external_attr=0o100644<<16
            z.writestr(info,body)
    results['Mac-setup-kit.zip']=output.getvalue()
    return results

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--check',action='store_true',help='Verify generated documents without writing')
    args=p.parse_args()
    for filename,body in render().items():
        path=ROOT/filename
        if args.check:
            if filename.endswith('.zip'):
                with ZipFile(path) as a, ZipFile(BytesIO(body)) as b:
                    require(a.namelist()==b.namelist() and all(a.read(n)==b.read(n) for n in b.namelist()),filename)
            else:
                require(path.read_bytes()==body,filename+' differs')
        elif filename!='README.md':
            path.write_bytes(body)
        print('OK',filename)
