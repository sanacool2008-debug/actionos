"""Join the finished explainer to a user-supplied hardware clip, preserving both files."""
import json
import subprocess
import argparse
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("footage",type=Path)
parser.add_argument("--intro",type=Path,default=Path("ActionOS.mp4"))
parser.add_argument("--output",type=Path,default=Path("ActionOS-with-demo.mp4"))
args=parser.parse_args()
if not args.footage.is_file() or not args.intro.is_file():
    parser.error("Supply both video files.")
probe=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",args.footage]))
has_audio=any(s["codec_type"]=="audio" for s in probe["streams"])
inputs=["-i",args.intro,"-i",args.footage]
if not has_audio:
    inputs.extend(["-f","lavfi","-t",probe["format"]["duration"],"-i","anullsrc=r=48000:cl=stereo"])
filters=[]
for i in (0,1):
    filters.append(f"[{i}:v:0]scale=1920:1080:force_original_aspect_ratio=decrease:force_divisible_by=2,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30,format=yuv420p,setpts=PTS-STARTPTS[v{i}]")
    source=2 if i==1 and not has_audio else i
    filters.append(f"[{source}:a:0]aresample=48000,aformat=channel_layouts=stereo,asetpts=PTS-STARTPTS[a{i}]")
filters.append("[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]")
subprocess.run(["ffmpeg","-n","-v","warning",*inputs,"-filter_complex",";".join(filters),"-map","[v]","-map","[a]","-c:v","libx264","-crf","17","-preset","veryfast","-c:a","aac","-b:a","224k","-movflags","+faststart",args.output],check=True)
