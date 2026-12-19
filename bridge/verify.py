"""Run release regression tests on an isolated package and a new Blender comparison file."""
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import shutil
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
out = Path(sys.argv[1]).resolve()
package = out/'motion_tools-0.19.1.zip'
env = dict(os.environ,ALSOFT_DRIVERS='null')
env.pop('PYTHONPATH',None)


def run(*args):
    cmd = ['blender','-b','--factory-startup','-noaudio','-Y',*args]
    result = subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                            text=True,env=env,timeout=120)
    print(result.stdout,flush=True)
    result.check_returncode()


run('--command','extension','validate',package)
demo = out/'Zero-Point-Bridge.blend'
if not demo.exists():
    run(root/'Zero-Point-Coordinated.blend','--python-exit-code','1','-P',root/'bridge/demo.py','--',out)
with TemporaryDirectory() as temp:
    # Existing tests resolve a fixed package name relative to their script.
    folder = Path(temp)
    (folder/'tests').mkdir()
    shutil.copyfile(package,folder/'motion_tools-0.19.0.zip')
    for test in ['body_package','body_stance','vault_benchmark']:
        path = folder/'tests'/(test+'.py')
        shutil.copyfile(root/'tests'/path.name,path)
        scene = demo if test=='body_package' else root/'Zero-Point-Terrain.blend'
        extra = ['--','--body'] if test=='vault_benchmark' else []
        run(scene,'--python-exit-code','1','-P',path,*extra)
