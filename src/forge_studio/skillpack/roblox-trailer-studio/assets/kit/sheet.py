"""python3 sheet.py pasta saida.jpg colunas quadros|N   -> folha de contato. N inteiro = N quadros igualmente espacados."""
import sys,glob,json,os
from PIL import Image,ImageDraw
d,out,cols,sel=sys.argv[1],sys.argv[2],int(sys.argv[3]),sys.argv[4] if len(sys.argv)>4 else '24'
have=sorted(int(os.path.basename(f)[1:6]) for f in glob.glob(d+'/f*.jpg'))
if not have: sys.exit('nenhum quadro em '+d)
if ',' in sel: fs=[int(x) for x in sel.split(',')]
else:
    n=min(int(sel),len(have)); fs=[have[round(i*(len(have)-1)/max(1,n-1))] for i in range(n)]
fps=json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'out/info.json'),encoding='utf-8'))['fps']
im=[Image.open(f'{d}/f{f:05d}.jpg') for f in fs];w,h=im[0].size;s=min(1,(640 if cols>=3 else 960)/max(w,h));w,h=int(w*s),int(h*s)
m=Image.new('RGB',(w*cols,h*((len(im)+cols-1)//cols)))
for i,x in enumerate(im):
    x=x.resize((w,h));ImageDraw.Draw(x).text((6,4),f'{fs[i]/fps:.2f}s  f{fs[i]}',fill='yellow');m.paste(x,((i%cols)*w,(i//cols)*h))
m.save(out,quality=88);print(out,m.size)
