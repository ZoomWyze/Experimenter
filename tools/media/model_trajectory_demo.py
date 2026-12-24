"""Compose six independent demos from the authoritative GPT-6-Sol visual episodes.

Only recorded public tool calls, public decision summaries and original RTX captures
are used. No reference agent, new model call, scene reconstruction or GPU is involved.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageStat

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "runs/representative-dual-20261125"
OUTPUT = ROOT / "videos/gpt6sol-representative-20261126"
TITLES = {"gravity": "重力加速度与运动规律辨识", "rc_circuit_fault": "RC 电路故障诊断与修复", "buffer_prep": "目标 pH 缓冲液配制"}
CATEGORIES = {"gravity": "辨识实验", "rc_circuit_fault": "诊断实验", "buffer_prep": "配制实验"}
LABELS = {"help": "查看实验说明", "state_hypothesis": "提出假设", "set_drop_height": "设置释放高度", "release_apple": "释放苹果", "observe": "读取原始画面", "submit": "提交最终结果", "prepare_beaker": "准备烧杯", "add_naoh": "加入氢氧化钠", "add_water": "加水调整", "measure_capacity": "测量缓冲容量", "select_resistor": "切换电阻", "set_source": "设置电源", "start_cycle": "启动充放电", "wait": "等待并采集", "reset_capacitor": "复位电容", "replace_component": "更换元件", "start_validation": "开始修复验证"}
CHECKS = {"gravity_conclusion": "运动规律判断", "g_accuracy": "重力加速度精度", "measurement_diagnosis": "观测异常判断与定位", "request_budget": "操作预算", "target_reached": "目标 pH", "buffer_capacity": "目标缓冲容量", "product_capacity": "成品体积", "model_position_rms": "运动模型整体位置误差", "model_position_max": "运动模型最大位置误差", "model_acceleration_accuracy": "加速度模型精度"}
BG, PANEL, TEXT, DIM, BLUE, GREEN, RED = "#0c1422", "#131e30", "#edf3fa", "#a0afc3", "#72caff", "#77dfb0", "#ffab9e"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def relative(path):
    return path.resolve().relative_to(ROOT).as_posix()


def load_cell(cell):
    result_path = SOURCE / cell["result_path"]
    assert digest(result_path) == cell["result_sha256"], "authority result hash mismatch"
    assert len(cell["raw_sessions"]) == 1
    session = SOURCE / "post-audit-pipeline" / cell["raw_sessions"][0]["directory"]
    manifest = read(session / "trajectory_manifest.json")
    assert manifest["model"] == "gpt-6-sol"
    assert manifest["benchmark_difficulty"] == cell["level"]
    assert manifest["task"] == cell["task"] and manifest["seed"] == cell["seed"]
    events = [json.loads(line) for line in (session / "trajectory.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    steps, calls, images = [], {}, {}
    for event in events:
        kind = event["type"]
        if kind == "tool_call":
            step = {"index": len(steps) + 1, "call_id": event["call_id"], "name": event["name"], "arguments": event.get("arguments", {}), "decision_summary": event.get("decision_summary", ""), "time": event.get("time"), "result": {}, "captures": []}
            steps.append(step)
            calls[step["call_id"]] = step
        elif kind == "tool_result":
            calls[event["call_id"]]["result"] = event.get("result", {})
        elif kind == "model_visual_input":
            artifacts = {Path(a["path"]).name: a["sha256"] for a in event.get("artifacts", [])}
            paths = event.get("image_paths") or [event["image_path"]]
            verified = []
            for raw in paths:
                path = session / "frames" / Path(raw).name
                sha = digest(path)
                assert artifacts[path.name] == sha, "original frame hash mismatch"
                with Image.open(path) as im:
                    im.verify()
                images[relative(path)] = sha
                verified.append(relative(path))
            calls[event["call_id"]]["captures"].append({"mode": event.get("capture_mode", "single"), "camera": event.get("camera"), "fps": event.get("fps", 30), "paths": verified})
    result = read(result_path)
    assert result["model"] == "gpt-6-sol" and result["difficulty"] == cell["level"]
    assert bool(result["passed"]) == (cell["status"] == "passed")
    assert steps and steps[-1]["name"] == "submit", "episode must retain the actual final submission"
    return {"cell_id": cell["cell_id"], "task": cell["task"], "level": cell["level"], "title": TITLES[cell["task"]], "model": "gpt-6-sol", "seed": cell["seed"], "version": cell["version"], "revision": cell["revision"], "session": session.name, "journal": relative(session / "trajectory.jsonl"), "journal_sha256": digest(session / "trajectory.jsonl"), "result_path": relative(result_path), "result_sha256": cell["result_sha256"], "status": cell["status"], "score": result["score"], "checks": result.get("outcome", {}).get("checks", []), "failed_gates": result.get("failed_gates", []), "candidate_answer": result.get("candidate_answer"), "steps": steps, "original_frames": images}


class Painter:
    def __init__(self, data):
        self.data = data
        font = Path("C:/Windows/Fonts/msyh.ttc")
        bold = Path("C:/Windows/Fonts/msyhbd.ttc")
        self.fonts = {s: ImageFont.truetype(str(font), s) for s in (18, 20, 22, 24, 28, 34)}
        self.bold = ImageFont.truetype(str(bold), 34)
        self.cache = {}

    def fit(self, draw, text, width, size=22):
        text = str(text).replace("\n", " ")
        if draw.textlength(text, font=self.fonts[size]) <= width:
            return text
        while text and draw.textlength(text + "…", font=self.fonts[size]) > width:
            text = text[:-1]
        return text + "…"

    def lines(self, draw, text, x, y, width, size=22, limit=8, fill=TEXT):
        lines, current = [], ""
        for char in re.findall(r"[A-Za-z0-9_./:+-]+\s*|[^A-Za-z0-9_./:+-]", str(text)):
            if char == "\n" or draw.textlength(current + char, font=self.fonts[size]) > width:
                lines.append(current)
                current = "" if char == "\n" else char
            else:
                current += char
        if current:
            lines.append(current)
        if len(lines) > limit:
            lines = lines[:limit]
            lines[-1] = self.fit(draw, lines[-1] + "…", width, size)
        for line in lines:
            draw.text((x, y), line, font=self.fonts[size], fill=fill)
            y += size + 10
        return y

    def image(self, path):
        if path not in self.cache:
            with Image.open(ROOT / path) as raw:
                im = raw.convert("RGB")
            assert ImageStat.Stat(im.resize((64, 36)).convert("L")).mean[0] > 3, "black source frame"
            self.cache[path] = ImageOps.contain(im, (1280, 720), Image.Resampling.LANCZOS)
        return self.cache[path]

    def frame(self, step=None, main=None, views=(), note="", final=False):
        data = self.data
        im = Image.new("RGB", (1920, 1080), BG)
        d = ImageDraw.Draw(im)
        d.text((28, 13), data["title"] + "  /  " + data["level"], font=self.bold, fill=TEXT)
        d.text((29, 61), f"BenchTop  ·  GPT-6-Sol  ·  真实模型视觉轨  ·  seed {data['seed']}  ·  v{data['version']}", font=self.fonts[20], fill=DIM)
        badge = "L2 · 已知规律 / 真实状态" if data["level"] == "L2" else "L4 · 未知规律 / 真实状态"
        d.text((1310, 27), badge, font=self.fonts[24], fill=BLUE)
        if main:
            original = self.image(main)
            im.paste(original, ((1280 - original.width) // 2, 96 + (720 - original.height) // 2))
        else:
            d.text((380, 390), "等待模型首次视觉观测", font=self.bold, fill=DIM)
            d.text((330, 447), "严格按照原始工具记录与图像顺序回放", font=self.fonts[24], fill=DIM)
        d.rectangle((0, 816, 1279, 1079), fill=PANEL)
        d.text((25, 829), "真实操作轨迹", font=self.fonts[24], fill=BLUE)
        pos = step["index"] if step else 0
        d.text((1050, 831), f"{pos:02d} / {len(data['steps']):02d}", font=self.fonts[22], fill=TEXT)
        for n, row in enumerate(data["steps"][max(0, pos - 4):pos]):
            active = row["index"] == pos
            args = json.dumps(row["arguments"], ensure_ascii=False, separators=(",", ":"))
            text = f"{'>' if active else ' '} {row['index']:02d}  {row['name']}({args[1:-1]})"
            y = 870 + n * 45
            d.text((25, y), self.fit(d, text, 1215, 20), font=self.fonts[20], fill=BLUE if active else DIM)
        d.rectangle((1280, 96, 1919, 1079), fill=PANEL)
        y = 118
        if final:
            passed = data["status"] == "passed"
            d.text((1308, y), "最终评测：" + ("通过" if passed else "未通过"), font=self.bold, fill=GREEN if passed else RED)
            y += 62
            for check in data["checks"]:
                label = CHECKS.get(check["id"], check["id"])
                y = self.lines(d, ("通过 · " if check["passed"] else "未通过 · ") + label, 1310, y, 570, 22, 2, GREEN if check["passed"] else RED) + 7
            y += 14
            d.text((1310, y), "模型最终提交（节选）", font=self.fonts[24], fill=BLUE)
            y += 45
            answer = data["candidate_answer"] or {}
            for key, value in answer.items():
                if key in {"reasoning", "measurements", "measurement_assessment", "anomalous_readings"}:
                    continue
                if y > 930:
                    break
                y = self.lines(d, f"{key}: {json.dumps(value, ensure_ascii=False)}", 1310, y, 570, 20, 2) + 6
        else:
            label = LABELS.get(step["name"], step["name"]) if step else "真实评测轨迹"
            d.text((1308, y), label, font=self.bold, fill=TEXT)
            y += 60
            if step:
                d.text((1310, y), "公开操作目的 · 原文", font=self.fonts[22], fill=BLUE)
                y += 40
                y = self.lines(d, step["decision_summary"] or "本步骤未记录公开操作目的。", 1310, y, 570, 22, 6) + 24
                d.text((1310, y), "工具参数", font=self.fonts[22], fill=BLUE)
                y += 40
                y = self.lines(d, json.dumps(step["arguments"], ensure_ascii=False), 1310, y, 570, 20, 5) + 20
                success = step["result"].get("success", False)
                y = self.lines(d, ("成功 · " if success else "失败 · ") + str(step["result"].get("message", "")), 1310, y, 570, 20, 3, GREEN if success else RED) + 14
            else:
                y = self.lines(d, CATEGORIES[data["task"]] + "\n" + "来自已完成评测的独立 episode。画面为当次 Isaac Sim 原始截图，保留全部工具调用顺序。模型等待时间已压缩。", 1310, y, 570, 24, 8)
            if len(views) > 1:
                # Other original simultaneous instrument views; never substitute later captures.
                for path in views[1:3]:
                    if y + 166 > 994:
                        break
                    thumb = ImageOps.contain(self.image(path), (520, 160), Image.Resampling.LANCZOS)
                    im.paste(thumb, (1310, y))
                    y += 174
        d.text((1310, 1006), self.fit(d, note, 575, 18), font=self.fonts[18], fill=BLUE)
        d.text((1310, 1040), "原始评测记录 · 操作等待已压缩", font=self.fonts[18], fill=DIM)
        d.line((0, 1076, int(1280 * pos / len(data["steps"])), 1076), fill=BLUE, width=6)
        return im


def compose(data, out, ffmpeg, preview_only=False):
    painter = Painter(data)
    stem = data["task"] + "_" + data["level"]
    chapters, last, count = [], None, 0
    with tempfile.TemporaryDirectory(prefix="benchtop-model-demo-") as tmp:
        folder = Path(tmp)
        listing = []

        def emit(image, seconds, step, kind):
            nonlocal count
            path = folder / f"{count:05}.png"
            image.save(path, compress_level=1)
            listing.extend([f"file '{path.as_posix()}'", f"duration {seconds:.6f}"])
            chapters.append({"start_s": round(sum(c["duration_s"] for c in chapters), 4), "duration_s": seconds, "step": step, "kind": kind})
            count += 1

        emit(painter.frame(), 3.0, 0, "intro")
        preview_saved = False
        for step in data["steps"]:
            if step["name"] == "submit":
                emit(painter.frame(step, last, final=True, note="完整提交与核验来源见同名 timeline.json"), 10.0, step["index"], "evaluation")
                painter.frame(step, last, final=True).save(out / (stem + "_result.jpg"), quality=92)
                continue
            captures = step["captures"]
            if not captures:
                emit(painter.frame(step, last, note="本步骤没有采集新画面；保留上一观测" if last else "本步骤未采集图像"), 1.5, step["index"], "tool")
            for cap in captures:
                paths = cap["paths"]
                if cap["mode"] == "sequence":
                    # Every captured sample is retained, at 5x slow playback (30 / 6).
                    for i, path in enumerate(paths):
                        last = path
                        emit(painter.frame(step, last, note=f"原始序列 {i+1}/{len(paths)} · 5 倍慢放"), 1 / 6, step["index"], "sequence")
                    emit(painter.frame(step, last, note="本次原始序列结束"), 1.5, step["index"], "sequence_end")
                else:
                    # Each simultaneous view gets the large display so fine scales stay legible.
                    for i, path in enumerate(paths):
                        last = path
                        frame = painter.frame(step, last, paths[i:] + paths[:i], note=f"本次原始仪表画面 {i+1}/{len(paths)}")
                        emit(frame, 2.2 if len(paths) == 1 else 1.8, step["index"], "instrument")
                if not preview_saved:
                    painter.frame(step, paths[len(paths)//3], note="原始模型视觉观测").save(out / (stem + "_preview.jpg"), quality=92)
                    preview_saved = True
        listing.append(listing[-2])
        (folder / "list.txt").write_text("\n".join(listing) + "\n", encoding="utf-8")
        video = out / (stem + ".mp4")
        if not preview_only:
            subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(folder / "list.txt"), "-vf", "fps=30,format=yuv420p", "-c:v", "libx264", "-preset", "fast", "-crf", "21", "-threads", "4", "-movflags", "+faststart", str(video)], check=True)
    data["playback"] = {"width": 1920, "height": 1080, "fps": 30, "sequence_playback_fps": 6, "all_tool_calls_retained": True, "all_captured_frames_retained": True, "chapters": chapters}
    write(out / (stem + ".timeline.json"), data)
    summary = {k: data[k] for k in ("cell_id", "task", "title", "level", "status", "score", "version", "revision", "session", "journal", "journal_sha256", "result_path", "result_sha256", "failed_gates")}
    summary.update(video=video.name, duration_s=round(sum(c["duration_s"] for c in chapters), 2), tool_calls=len(data["steps"]), original_frames=len(data["original_frames"]), composed_frames=count)
    if video.exists() and not preview_only:
        summary.update(bytes=video.stat().st_size, sha256=digest(video))
    print(json.dumps(summary, ensure_ascii=True), flush=True)
    return summary


def verify_and_index(out):
    """Fully decode every MP4 and publish a small local viewing index."""
    import cv2
    import imageio_ffmpeg
    manifest = read(out / "manifest.json")
    (out / "verification").mkdir(exist_ok=True)
    rows, cards, report = [], [], []
    for video in manifest["videos"]:
        path = out / video["video"]
        assert digest(path) == video["sha256"]
        run = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-i", str(path), "-f", "null", "-"], capture_output=True, check=True)
        assert not run.stderr.strip(), run.stderr.decode(errors="replace")
        cap = cv2.VideoCapture(str(path))
        width, height = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        fps, count = cap.get(cv2.CAP_PROP_FPS), int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        assert (width, height) == (1920, 1080) and abs(fps - 30) < .01
        duration = count / fps
        assert abs(duration - video["duration_s"]) < .15, (path, duration, video["duration_s"])
        samples = []
        for t in (0.8, duration * .4, duration - 2):
            cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
            ok, frame = cap.read()
            assert ok
            sample = out / "verification" / (path.stem + f"_qa_{len(samples)}.jpg")
            Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)).save(sample, quality=88)
            samples.append(sample.relative_to(out).as_posix())
        cap.release()
        report.append({"video": path.name, "full_decode": "passed", "width": width, "height": height, "fps": fps, "frames": count, "duration_s": duration, "sha256_verified": True, "samples": samples})
        title = html.escape(video["title"] + " · " + video["level"])
        status = "通过" if video["status"] == "passed" else "未通过"
        cards.append(f'<article><h2>{title}</h2><video controls preload="metadata" poster="{path.stem}_preview.jpg" src="{path.name}"></video><p>{duration:.1f} 秒 · {video["tool_calls"]} 次工具调用 · {video["original_frames"]} 张原始图像 · 最终{status}</p><a href="{path.name}" download>下载独立 MP4</a> · <a href="{path.stem}.timeline.json">完整时间线与原始来源</a></article>')
        rows.append(f'| {video["title"]} | {video["level"]} | [{path.name}]({path.name}) | {duration:.1f} s | {video["tool_calls"]} | {video["original_frames"]} | {status} |')
    page = '''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>BenchTop · GPT6sol 独立实验 Demo</title><style>body{margin:0;background:#0c1422;color:#edf3fa;font:16px system-ui}main{max-width:1480px;margin:auto;padding:30px}h1{font-size:32px}header p{color:#a0afc3;line-height:1.8}.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:24px}article{padding:20px;background:#131e30;border:1px solid #2a3d54;border-radius:12px}h2{font-size:22px}video{width:100%;aspect-ratio:16/9;background:black}article p{color:#a0afc3;font-size:14px}a{color:#72caff}@media(max-width:850px){.grid{grid-template-columns:1fr}}</style><main><header><h1>三个代表实验 · 六个独立 Demo</h1><p>GPT-6-Sol · 真实模型视觉轨 · seed 1107 · L2 / L4 · 1920×1080 / 30 fps<br>原始评测截图、公开操作目的、工具调用与最终结果。每个实验和档位均为独立视频；模型等待时间已压缩。</p></header><div class="grid">CARDS</div></main></html>'''
    (out / "index.html").write_text(page.replace("CARDS", "\n".join(cards)), encoding="utf-8")
    (out / "README.md").write_text("# GPT-6-Sol 代表实验独立 Demo\n\n三个实验各 L2、L4，共六个独立 MP4。参照 `videos/l1` 的大画面、侧栏和滚动操作日志样式制作。\n\n来源为 2026-11-26 当前权威索引绑定的真实模型 episode，seed 1107；科学 revision `54a5579bbb4d679f71a0648e51864634baf914777fb2bca5b8ae1b380f7c6965`。保留全部工具调用和 model_visual_input 事件内的原始截图，按记录顺序播放。未新跑模型、未使用 GPU、未重新构造场景。\n\n视频为 1920×1080、H.264、30 fps、无音轨；重力序列以 6 帧/秒慢放，原始采集为 30 帧/秒，其余操作压缩等待。无新图像的步骤保留上一观测并明确标注；首次采集前显示等待页。全部视频完整解码通过。\n\n[播放入口](index.html) · [来源及视频摘要](manifest.json) · [解码核验](verification.json)\n\n| 实验 | 档位 | 独立视频 | 时长 | 工具调用 | 原始图像 | 最终评测 |\n| --- | --- | --- | ---: | ---: | ---: | --- |\n" + "\n".join(rows) + "\n\n同名 `.timeline.json` 保存完整公开工具参数、返回、图像哈希、原始轨迹和最终结果来源。画面侧栏只展示公开决策摘要，不展示模型私有推理；末尾保留真实评测结果。缓冲液与 RC 的未通过项为异常判断与定位；重力 L4 为运动模型精度。未选用旧版更高分结果。\n\n复现：`python tools/media/model_trajectory_demo.py`，再调用同模块 `verify_and_index(OUTPUT)`。\n", encoding="utf-8")
    write(out / "verification.json", {"all_full_decodes_passed": True, "videos": report})
    print(json.dumps(report, ensure_ascii=True), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=OUTPUT)
    parser.add_argument("--preview-only", action="store_true")
    parser.add_argument("--task", choices=list(TITLES))
    args = parser.parse_args()
    import imageio_ffmpeg
    args.out.mkdir(parents=True, exist_ok=True)
    authority = read(SOURCE / "authoritative-index.json")
    cells = [c for c in authority["cells"] if c["task"] in TITLES and c["track"] == "visual" and c["level"] in {"L2", "L4"}]
    assert len(cells) == 6 and all(c["model"] == "gpt-6-sol" and c["state"] == "complete" for c in cells)
    cells.sort(key=lambda c: (list(TITLES).index(c["task"]), c["level"]))
    selected = [c for c in cells if not args.task or c["task"] == args.task]
    summaries = [compose(load_cell(c), args.out, imageio_ffmpeg.get_ffmpeg_exe(), args.preview_only) for c in selected]
    write(args.out / "manifest.json", {"schema": "benchtop-real-model-demo-v1", "authority": relative(SOURCE / "authoritative-index.json"), "authority_sha256_at_composition": digest(SOURCE / "authoritative-index.json"), "model": "gpt-6-sol", "seed": 1107, "source_type": "existing_real_model_visual_episodes", "reference_layout": "videos/l1", "new_model_requests": 0, "gpu_workloads": 0, "videos": summaries})
    if not args.preview_only and not args.task:
        verify_and_index(args.out)


if __name__ == "__main__":
    main()
