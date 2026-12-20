"""Encode the demo renders with an overlay derived from the actual join ranges."""
import json
from pathlib import Path
import subprocess
import sys

frames = Path(sys.argv[1])
out = Path(__file__).resolve().parents[1]/'docs'/'blend.mp4'
parts = []
for index, (tag, label, phases) in enumerate([
        ('run', 'Acceleration', ['Walk', 'Run', 'Sudden stop']),
        ('turn', 'Change of direction', ['Walk', 'Left turn', 'Slow stop'])], 1):
    joins = json.loads((frames/(tag+'.json')).read_text())
    count = len(list(frames.glob(tag+'-????.png')))
    graph = ["drawbox=x=0:y=0:w=960:h=61:c=0x0c1927@0.9:t=fill",
             "drawbox=x=0:y=491:w=960:h=49:c=0x0c1927@0.9:t=fill"]
    def title(text, x, y, size, color, when='1'):
        graph.append(f"drawtext=font='DejaVu Sans':text='{text}':x={x}:y={y}:fontsize={size}:fontcolor={color}:enable='{when}'")
    title(f'0{index}    /    {label}', '26', 20, 21, 'white')
    title('MOTION TOOLS     0.20', '930-tw', 23, 14, '0x9ebad4')
    stops = [0, *[j['end']-1 for j in joins], count]
    for i, phase in enumerate(phases):
        title(phase, '26', 507, 17, 'white', f'between(n,{stops[i]},{stops[i+1]-1})')
    graph.append("drawbox=x=176:y=514:w=575:h=3:c=0x42566a:t=fill")
    for join in joins:
        lo, hi = join['start']-1, join['end']-1
        x = round(176+lo*575/(count-1))
        w = round(575*(hi-lo)/(count-1))
        graph.append(f'drawbox=x={x}:y=511:w={w}:h=9:c=0x68e0c4:t=fill')
        side = 'Left' if join['support']=='l' else 'Right'
        title(side+' foot blend', '930-tw', 507, 16, '0x86eed5', f'between(n,{lo},{hi})')
    title('●', f'170+575*n/{count-1}', 509, 14, 'white')
    graph.append('format=yuv420p')
    path = frames/(tag+'.mp4')
    subprocess.run(['ffmpeg','-loglevel','error','-y','-framerate','30','-start_number','1',
                    '-i',str(frames/(tag+'-%04d.png')),'-vf',','.join(graph),'-c:v','libx264',
                    '-crf','15',str(path)],check=True)
    parts.append("file '"+path.name+"'")
playlist = frames/'clips.txt'
playlist.write_text('\n'.join(parts)+'\n')
subprocess.run(['ffmpeg','-loglevel','error','-y','-f','concat','-i',str(playlist),
                '-c','copy','-movflags','+faststart',str(out)],check=True)
