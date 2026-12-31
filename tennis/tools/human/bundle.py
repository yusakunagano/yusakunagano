import json
from pathlib import Path
from human import SP
o={k:json.load(open(SP+k+'.json')) for k in('male','female','hand')}
open(Path(__file__).resolve().parents[2]/'models/human.js','w').write('// Anatomical players and their clothes. Built by tools/human from MakeHuman data (CC0).\nwindow.HUMAN='+json.dumps(o,separators=(',',':'))+';\n')
