#!/usr/bin/env python3
"""python3 scripts/novo_projeto.py <pasta> [--exemplo folclore-pets|zumbi-cidade|doces-pets]
Copies the kit to a working folder (the skill folder may be read-only) and installs three, esbuild and opentype.js."""
import argparse,glob,os,shutil,subprocess,sys
S=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); ex={os.path.basename(f).replace('.config.js',''):f for f in glob.glob(S+'/assets/examples/*.config.js')}
a=argparse.ArgumentParser(); a.add_argument('pasta'); a.add_argument('--exemplo',choices=sorted(ex)); a.add_argument('--sem-instalar',action='store_true'); o=a.parse_args()
if os.path.exists(os.path.join(o.pasta,'trailer.config.js')): sys.exit(f'{o.pasta} ja tem um projeto; escolha outra pasta')
shutil.copytree(S+'/assets/kit',o.pasta,dirs_exist_ok=True,ignore=shutil.ignore_patterns('node_modules','out','__pycache__','*.wav'))
for r,_,fs in os.walk(o.pasta):           # copies from a read-only skill folder keep the read-only bit
    os.chmod(r,0o755)
    for f in fs: os.chmod(os.path.join(r,f),0o644)
if o.exemplo: shutil.copy(ex[o.exemplo],os.path.join(o.pasta,'trailer.config.js')); os.chmod(os.path.join(o.pasta,'trailer.config.js'),0o644)
if not o.sem_instalar and subprocess.run([shutil.which('npm') or 'npm','install','--no-audit','--no-fund','--silent'],cwd=o.pasta).returncode: sys.exit('npm install falhou: verifique o acesso a registry.npmjs.org')
for m in('numpy','scipy','PIL'):
    if subprocess.run([sys.executable,'-c','import '+m],capture_output=True).returncode: print(f'aviso: falta o modulo Python {m} (pip install {"pillow" if m=="PIL" else m})')
print(f'projeto pronto em {os.path.abspath(o.pasta)}. Edite trailer.config.js e rode ali: {"python" if os.name=="nt" else "python3"} make.py check')
