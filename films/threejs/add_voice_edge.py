# Swap the built-in narration for a Microsoft Edge neural voice. Run this on your laptop
# (Edge TTS is blocked in the sandbox that rendered the video).
#   pip install edge-tts      (ffmpeg must be on PATH)
#   python add_voice_edge.py                       -> cheapest-flights-threejs-edge.mp4
#   python add_voice_edge.py --voice en-IN-PrabhatNeural --rate +5%
import argparse, asyncio, json, os, subprocess, tempfile
import edge_tts

ap = argparse.ArgumentParser()
ap.add_argument('--video', default='cheapest-flights-threejs.mp4')
ap.add_argument('--music', default='music.m4a')
ap.add_argument('--timeline', default='timeline.json')
ap.add_argument('--voice', default='en-US-AndrewNeural')
ap.add_argument('--rate', default='+0%')
ap.add_argument('--out', default='cheapest-flights-threejs-edge.mp4')
a = ap.parse_args()
TL = json.load(open(a.timeline))
tmp = tempfile.mkdtemp()

def dur(p):
    return float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', p]).decode())

async def main():
    for i, s in enumerate(TL):
        await edge_tts.Communicate(s['say'], a.voice, rate=a.rate).save(os.path.join(tmp, f'{i:02d}.mp3'))
        print('voiced', i + 1, '/', len(TL))
asyncio.run(main())

inputs, filters = ['-i', a.video, '-i', a.music], []
for i, s in enumerate(TL):
    p = os.path.join(tmp, f'{i:02d}.mp3'); inputs += ['-i', p]
    # the original line's length plus the usual 0.55 s after it, less a breath: a scene's extra thinking or
    # viewing time (tools/build.mjs EXTRA) comes after that and stays silent
    room = s['audio'] + 0.4
    tempo = min(1.3, max(1.0, dur(p) / room))                    # speed up only if a line would overrun
    filters.append(f'[{i + 2}:a]atempo={tempo:.3f},adelay={int(s["voiceAt"] * 1000)}:all=1[v{i}]')
mix = ''.join(f'[v{i}]' for i in range(len(TL)))
filters.append(f'{mix}amix=inputs={len(TL)}:normalize=0[voice]')
# silence after the mix, so -shortest ends with the video, never with the last line (or the music) before it;
# resampled first, since ffmpeg 6 fed amix straight into apad writes an mp4 it cannot finish
filters.append('[1:a][voice]amix=inputs=2:normalize=0,loudnorm=I=-16:TP=-1.5,aresample=48000,apad[a]')
subprocess.check_call(['ffmpeg', '-y', *inputs, '-filter_complex', ';'.join(filters), '-map', '0:v', '-map', '[a]', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-shortest', a.out])
print('wrote', a.out)
