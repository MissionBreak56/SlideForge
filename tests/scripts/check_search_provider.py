from urllib.request import Request,urlopen
from urllib.parse import quote
urls=['https://html.duckduckgo.com/html/?q='+quote('Revolução Francesa fases causas consequências fonte histórica'),'https://pt.wikipedia.org/w/api.php?action=query&list=search&srsearch='+quote('Revolução Francesa')+'&format=json&utf8=1']
for u in urls:
 try:
  req=Request(u,headers={'User-Agent':'Mozilla/5.0 SlideForge/2.0'})
  with urlopen(req,timeout=20) as r: d=r.read(5000); print('OK',r.status,len(d),r.geturl(),d[:180])
 except Exception as e: print('ERR',type(e).__name__,str(e))