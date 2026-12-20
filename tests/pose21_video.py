"""Add frame-accurate target rings to Workbench renders using the demo camera."""
import bpy
from bpy_extras.object_utils import world_to_camera_view
from pathlib import Path
import sys
import json
import subprocess

root = Path(__file__).resolve().parents[1]
folder = Path(sys.argv[-1])
ref = json.loads((root/'evidence/pose21-cascadeur.json').read_text())
s, rig = bpy.context.scene, bpy.context.object
headers = ['Two-hand reach', 'Fixed pelvis', 'Step and reach', 'Head and hand', 'Crouch']
script = ['''[Script Info]
ScriptType: v4.00+
PlayResX: 960
PlayResY: 540
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: A,DejaVu Sans,24,&H00FFFFFF,&H000000FF,&H00332213,&H00000000,0,0,0,0,100,100,0,0,1,0,0,5,0,0,0,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text''']
def stamp(i):
    t = i*100//30
    return f'0:00:{t//100:02}.{t%100:02}'
def draw(first,end,x,y,txt,color='FFFFFF',size=24):
    tag = r'{\pos(%d,%d)\c&H%s&\fs%d}'%(x,y,color,size)
    script.append(f'Dialogue: 1,{stamp(first)},{stamp(end)},A,,0,0,0,,{tag}{txt}')

mint, gold = 'C3F86E', '6FCFFF'
draw(0,225,138,24,'ADVANCED AUTO POSE','F3D8AD',18)
draw(0,225,743,24,'●  Move',mint,18)
draw(0,225,864,24,'●  Pin',gold,18)
for i, label in enumerate(headers):
    draw(i*45,(i+1)*45,480,24,f'0{i+1}    /    {label}',size=23)
for i in range(225):
    s.frame_set(i+1)
    case = ref['cases'][i//45]
    for key in [*case['moves'], *case['pins']]:
        p = rig.pose.bones[key].head
        u,v,z = world_to_camera_view(s, s.camera, rig.matrix_world@p)
        draw(i,i+1,round(u*960),round(540-v*540),r'{\bord1.4}◉',
             mint if key in case['moves'] else gold, 24)
path = folder/'targets.ass'
path.write_text('\n'.join(script)+'\n')
subprocess.run(['ffmpeg','-loglevel','error','-y','-framerate','30','-start_number','1',
                '-i',str(folder/'pose-%04d.png'),'-frames:v','225',
                '-vf','drawbox=x=0:y=0:w=960:h=48:c=0x0c1927@0.9:t=fill,ass=targets.ass,format=yuv420p',
                '-c:v','libx264','-crf','15','-movflags','+faststart',str(root/'docs/multi-pose.mp4')],
               cwd=folder,check=True)
