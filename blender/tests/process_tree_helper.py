import sys,time,subprocess,json
from pathlib import Path
time.sleep(.5)
child=subprocess.Popen([sys.executable,'-s','-c','import time; time.sleep(120)'],creationflags=subprocess.CREATE_NO_WINDOW)
Path(sys.argv[1]).write_text(json.dumps(dict(pid=child.pid)),encoding='utf8')
child.wait()
