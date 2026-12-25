"""pixel-brand-video 端對端檢查：用自己合成的測試素材把每支腳本和範本真的跑一遍，不連 Mixkit。
用法（在 repo 任何位置）：
  python3 .claude/skills/verify/scripts/smoke.py              # 全部項目
  python3 .claude/skills/verify/scripts/smoke.py mix cues     # 只跑指定項目：bpm logo cues mix template
  選項：--keep DIR  把過程檔案與擷圖留在 DIR（預設用暫存資料夾，跑完刪除）
需求：python3（pillow、numpy）、ffmpeg／ffprobe；template 另需 Node.js 22+ 與能連 npm。
任何一項失敗，結束碼為 1。
"""
import argparse, concurrent.futures as cf, json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

SKILL = Path(__file__).resolve().parents[4] / "pixel-brand-video"
MIX = SKILL / "assets/audio-pipeline/build_mix.py"
NODE_DIR = Path.home() / ".cache/pixel-brand-video-verify"      # hyperframes 與 gsap 裝在這裡，第二次就不用重裝
SR = 48000


def run(cmd, cwd=None, env=None, inp=None, ok=True, timeout=300):
    r = subprocess.run([str(c) for c in cmd], cwd=cwd, env=env, input=inp, capture_output=True, timeout=timeout)
    if ok and r.returncode:
        raise RuntimeError("%s 失敗（%d）：%s" % (Path(str(cmd[0])).name, r.returncode, (r.stderr or r.stdout).decode("utf-8", "ignore")[-600:]))
    return r

def text(r): return r.stdout.decode("utf-8", "ignore")

def encode(path, x):
    path.parent.mkdir(parents=True, exist_ok=True)
    pcm = (np.clip(x, -1, 1) * 30000).astype("<i2").tobytes()
    run(["ffmpeg", "-y", "-v", "error", "-f", "s16le", "-ar", SR, "-ac", 1, "-i", "-", "-b:a", "192k", path], inp=pcm)

def beat(bpm, offset, bars, drop):
    """有 kick 的測試曲：drop 小節之後音量變大"""
    x = np.zeros(int((offset + bars * 240 / bpm) * SR))
    t = np.arange(int(.18 * SR)) / SR
    kick = np.sin(2 * np.pi * (50 * t + 2 * (1 - np.exp(-t * 30)))) * np.exp(-t * 18)
    for b in range(bars * 4):
        i = int((offset + b * 60 / bpm) * SR)
        x[i:i + len(kick)] += (.9 if b // 4 >= drop else .35) * kick[:len(x) - i]
    return x


def check_bpm(tmp, expect):
    for bpm, off in [(96, .2), (124, .131), (138, .33)]:
        f = tmp / ("%d.wav" % bpm)
        encode(f, beat(bpm, off, 16, 8))
        got = [float(v) for v in re.findall(r"~ ([\d.]+)", text(run([sys.executable, SKILL / "scripts/estimate_bpm.py", f])))[:2]]
        expect(abs(got[0] - bpm) <= .25 and abs(got[1] - off) < .02, "%d BPM、第一拍 %.3f s → 估出 %s" % (bpm, off, got))
    r = run([sys.executable, SKILL / "scripts/estimate_bpm.py", "no-such-file.mp3"], ok=False)
    expect(r.returncode != 0 and b"Traceback" not in r.stderr, "檔案不存在時說明原因，不丟 traceback")


def check_logo(tmp, expect):
    def blocks(path, w, h):
        """換算成範本 Logo 框（1060×248）裡，一個像素方塊有多寬"""
        a = np.asarray(Image.open(path).convert("RGBA")).astype(int)
        edges = np.where(np.abs(np.diff(a, axis=1)).sum(2).max(0) > 0)[0]
        return np.diff(edges).min() * min(1060 / w, 248 / h)
    for w, h in [(1200, 280), (300, 70), (4800, 1120), (900, 900)]:
        im = Image.new("RGBA", (w, h)); d = ImageDraw.Draw(im)
        for i in range(12):                                              # 斜條紋：每個方塊顏色都不同，量得到方塊寬度
            d.polygon([(w * i / 12, 0), (w * (i + 1) / 12, 0), (w * i / 12, h), (w * (i - 1) / 12, h)], fill=(20 * i, 255 - 20 * i, (i * 73) % 255, 255))
        (tmp / str(w)).mkdir(); im.save(tmp / str(w) / "logo.png")
        run([sys.executable, SKILL / "scripts/pixelate_logo.py", tmp / str(w) / "logo.png"])
        size = blocks(tmp / str(w) / "logo_px1.png", w, h)
        expect(18 <= size <= 30, "%d×%d 的 Logo：最粗一段的方塊在畫面上約 %.0f px（目標 25）" % (w, h, size))


def project(tmp, cues=None, seconds=30, fps=30):
    """建立測試專案；cues 有給就換掉音效表"""
    src = MIX.read_text(encoding="utf-8")
    if cues is not None:
        a, b = src.index("# ================= CUE SHEET"), src.index("# ================= build filter graph")
        src = src[:a] + cues + "\n" + src[b:]
    for d in ("audio/raw", "audio/sfx", "renders"):
        (tmp / d).mkdir(parents=True, exist_ok=True)
    (tmp / "audio/build_mix.py").write_text(src, encoding="utf-8")
    run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=%d:d=%d" % (fps, seconds), "-pix_fmt", "yuv420p", tmp / "renders/output.mp4"])
    return src

def check_cues(tmp, expect):
    """每個音效的峰值要落在指定秒數（±20 ms）。測試音只有一個短脈衝，位置已知"""
    def pulse(at):
        x = np.zeros(SR * 3); t = np.arange(960) / SR; i = int(at * SR)
        x[i:i + 960] = np.sin(2 * np.pi * 1000 * t) * np.exp(-t * 300)
        return x
    want = {3: "pk", 6: "pk + 降 5 半音", 9: "pk + 升 7 半音", 12: "pk + ss", 15: "峰值 1.5 s、沒給 d", 18: "rev 倒轉"}
    project(tmp, """
ev(sfx(9001), 3, pk=0.5, g=-6)
ev(sfx(9001), 6, pk=0.5, st=-5, d=1.0, g=-6)
ev(sfx(9001), 9, pk=0.5, st=7, d=1.0, g=-6)
ev(sfx(9002), 12, pk=1.5, ss=1.0, d=1.0, g=-6)
ev(sfx(9002), 15, pk=1.5, g=-6)
ev(sfx(9001), 18, pk=1.0, d=1.5, rev=True, g=-6)
ev(sfx(9001), 0.2, pk=0.5, g=-60)
ev(sfx(9001), 31, pk=0.5, g=-6)
""")
    encode(tmp / "audio/sfx/9001.mp3", pulse(.5)); encode(tmp / "audio/sfx/9002.mp3", pulse(1.5))
    encode(tmp / "audio/raw/bgm_623.mp3", np.zeros(SR * 50))
    out = text(run([sys.executable, "audio/build_mix.py"], cwd=tmp, env=dict(os.environ, PYTHONIOENCODING="utf-8")))
    expect(out.count("warning:") == 2, "放不進開頭與超出片長的音效各有一則警告")
    # loudnorm 沒辦法處理幾乎全靜音的測試檔，只看母帶前的 premaster
    run(["bash", "ffmpeg_mix.sh"], cwd=tmp, ok=False)
    x = np.abs(np.frombuffer(run(["ffmpeg", "-v", "error", "-i", tmp / "audio/premaster.wav", "-ac", 1, "-f", "f32le", "-"]).stdout, "<f4"))
    for t, name in want.items():
        seg = x[int((t - 1.4) * SR):int((t + 1.4) * SR)]
        at = t - 1.4 + seg.argmax() / SR if seg.max() > .02 else None
        expect(at is not None and abs(at - t) < .02, "%s：應在 %d s，實際 %s" % (name, t, "沒有聲音" if at is None else "%.3f s" % at))


def check_mix(tmp, expect):
    """預設音效表完整混一次（檔名故意用空格與中文），並試長度不符的影片"""
    src = project(tmp, fps=60)
    src = src.replace('"audio/raw/bgm_623.mp3"', '"my music/配樂 $1.mp3"').replace('"output_esdesign_sound.mp4"', '"成品 final.mp4"')
    (tmp / "audio/build_mix.py").write_text(src, encoding="utf-8")
    encode(tmp / "my music/配樂 $1.mp3", beat(124, .131, 24, 8) * .8)
    t = np.arange(SR * 3) / SR
    ids = sorted(set(re.findall(r"sfx\((\d+)\)", src)))
    with cf.ThreadPoolExecutor(4) as ex:
        list(ex.map(lambda i: encode(tmp / "audio/sfx" / (i + ".mp3"), .8 * np.sin(2 * np.pi * (400 + int(i) * 37 % 2500) * t) * np.exp(-t * 3)), ids))
    run([sys.executable, "audio/build_mix.py"], cwd=tmp)
    run(["bash", "ffmpeg_mix.sh"], cwd=tmp)
    out = tmp / re.search(r'^OUT = "(.+?)"', src, re.M).group(1)
    info = json.loads(text(run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", out])))
    v = next(s for s in info["streams"] if s["codec_type"] == "video")
    expect(any(s["codec_type"] == "audio" for s in info["streams"]), "成品有音軌：%s" % out.name)
    expect(abs(float(info["format"]["duration"]) - 30) < .1, "長度 %s s（原片 30）" % info["format"]["duration"])
    expect(v["r_frame_rate"] == "60/1", "FPS %s（原片 60/1）" % v["r_frame_rate"])
    log = run(["ffmpeg", "-hide_banner", "-nostats", "-i", out, "-af", "ebur128=peak=true", "-f", "null", "-"]).stderr.decode("utf-8", "ignore")
    lufs, peak = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", log)[-1]), float(re.findall(r"Peak:\s+(-?[\d.]+) dBFS", log)[-1])
    expect(abs(lufs + 15) <= 1, "響度 %.1f LUFS（目標 -15 ±1）" % lufs)
    expect(peak <= -1, "True peak %.1f dBTP（上限 -1）" % peak)
    tail = np.frombuffer(run(["ffmpeg", "-v", "error", "-ss", "29.9", "-i", tmp / "mix_audio.wav", "-ac", 1, "-f", "f32le", "-"]).stdout, "<f4")
    db = 20 * np.log10(np.sqrt((tail ** 2).mean()) + 1e-9)
    expect(db < -35, "最後 0.1 秒 %.0f dBFS（要低於 -35）" % db)
    run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=30:d=34", "-pix_fmt", "yuv420p", tmp / "renders/output.mp4"])
    r = run(["bash", "ffmpeg_mix.sh"], cwd=tmp, ok=False)
    expect(r.returncode != 0 and b"DUR" in r.stderr, "影片 34 s、DUR 30 s 時停下來說明，不默默剪掉")


def check_template(tmp, expect):
    """沒改過的範本要能通過 hyperframes check，並擷取六個時間點的畫面"""
    env = dict(os.environ, DO_NOT_TRACK="1", HYPERFRAMES_NO_TELEMETRY="1", HYPERFRAMES_NO_UPDATE_CHECK="1", HYPERFRAMES_SKIP_SKILLS="1")
    if "HYPERFRAMES_BROWSER_PATH" not in env and os.path.exists("/opt/pw-browsers/chromium"):
        env["HYPERFRAMES_BROWSER_PATH"] = "/opt/pw-browsers/chromium"    # Claude Code 雲端環境內建的瀏覽器
    NODE_DIR.mkdir(parents=True, exist_ok=True)
    html = (SKILL / "assets/template/index.html").read_text(encoding="utf-8")
    cdn = re.search(r"https://cdn\.jsdelivr\.net/npm/(gsap@[\d.]+)/dist/gsap\.min\.js", html)
    if not (NODE_DIR / "package.json").exists():
        (NODE_DIR / "package.json").write_text("{}")
    run(["npm", "i", "--no-audit", "--no-fund", "hyperframes@latest", cdn.group(1)], cwd=NODE_DIR, env=env)
    hf = NODE_DIR / "node_modules/.bin/hyperframes"
    run([hf, "init", "demo", "--example", "blank", "--non-interactive"], cwd=tmp, env=env)
    demo = tmp / "demo"
    shutil.copytree(SKILL / "assets/template", demo, dirs_exist_ok=True)
    for p in (SKILL / "assets/placeholders").glob("*.png"):
        shutil.copy(p, demo)
    shutil.copy(NODE_DIR / "node_modules/gsap/dist/gsap.min.js", demo)   # 測試用本機 GSAP，不受 CDN 影響
    (demo / "index.html").write_text(html.replace(cdn.group(0), "gsap.min.js"), encoding="utf-8")
    out = text(run([hf, "check", "--json", "--no-cache"], cwd=demo, env=env, ok=False))
    rep = json.loads(out[out.index("{"):])
    for part in ("lint", "runtime", "layout", "motion", "contrast", "craft"):
        errs = [f for f in rep[part]["findings"] if f.get("severity") == "error"]
        expect(not errs, "hyperframes check / %s：%s" % (part, "沒有錯誤" if not errs else "; ".join("%s %s" % (f.get("code"), f.get("selector") or "") for f in errs)))
    run([hf, "snapshot", "--at", "2.5,5,12,21,26,29", "--no-end", "-o", tmp / "stills"], cwd=demo, env=env)
    n = len(list((tmp / "stills").rglob("*.png")))
    expect(n >= 6, "擷取 %d 張畫面到 %s（要自己打開看）" % (n, tmp / "stills"))


CHECKS = dict(bpm=check_bpm, logo=check_logo, cues=check_cues, mix=check_mix, template=check_template)

def one(name, base):
    lines, bad = [], 0
    def expect(cond, msg):
        nonlocal bad
        bad += not cond; lines.append("  %s %s" % ("ok  " if cond else "FAIL", msg))
    tmp = base / name
    shutil.rmtree(tmp, ignore_errors=True); tmp.mkdir(parents=True)
    try:
        CHECKS[name](tmp, expect)
    except Exception as e:
        expect(False, "%s: %s" % (type(e).__name__, e))
    return name, bad, lines

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("names", nargs="*", metavar="項目"); ap.add_argument("--keep", metavar="DIR")
    a = ap.parse_args()
    if set(a.names) - set(CHECKS):
        ap.error("項目只能是 " + " ".join(CHECKS))
    base = Path(a.keep).resolve() if a.keep else Path(tempfile.mkdtemp(prefix="pbv-verify-"))
    failed = 0
    with cf.ThreadPoolExecutor(4) as ex:
        for name, bad, lines in ex.map(lambda n: one(n, base), a.names or list(CHECKS)):
            print("[%s] %s" % (name, "FAIL" if bad else "PASS")); print("\n".join(lines), flush=True); failed += bad
    if not a.keep:
        shutil.rmtree(base, ignore_errors=True)
    sys.exit(1 if failed else 0)
