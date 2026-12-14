from web_search import search_web
r=search_web('Revolução Francesa causas fases cronologia Assembleia Nacional Terror Napoleão',8)
print('RESULTS',len(r))
for i,x in enumerate(r,1): print(i,x['domain'],'|',x['title'],'|',len(x['snippet']),x['url'][:180])