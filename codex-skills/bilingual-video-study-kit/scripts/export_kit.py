"""Validate a bilingual transcript and render the requested study files."""

import argparse
import base64
import html
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile


ASSETS = Path(__file__).resolve().parents[1] / "assets"
SUFFIXES = {
    "pdf": " 中英对照稿.pdf",
    "html": " 中英对照稿.html",
    "md": " 中英对照稿.md",
    "player": " 点击播放版.html",
}


THEMES = ("standard", "pmqs", "masterclass")


def check(condition, message):
    if not condition:
        raise ValueError(message)


def text(obj, key, where):
    value = obj.get(key)
    check(isinstance(value, str) and value.strip(), f"{where}.{key} 需要非空文本")
    return value


def array(obj, key, where, optional=False):
    value = obj.get(key, [] if optional else None)
    check(isinstance(value, list), f"{where}.{key} 需要数组")
    return value


def integer(value):
    return type(value) is int


def interval(value, start, end, where):
    check(isinstance(value, list) and len(value) == 2 and
          all(map(integer, value)) and start <= value[0] < value[1] <= end,
          f"{where} 需要 {start} 到 {end} ms 之间的有效起止时间")
    return value


def id_index(items, field, where):
    entries = {}
    for item in items:
        value = text(item, field, where)
        check(value not in entries, f"{where} 中 ID 重复：{value}")
        entries[value] = item
    return entries


def load_master(path):
    doc = json.loads(path.read_text(encoding="utf-8-sig"))
    media = doc["media"]
    text(media, "title", "media")
    for key in ("speaker", "venue", "subtitle_source", "collection", "cover_title", "cover_subtitle"):
        if key in media:
            text(media, key, "media")
    check(media.get("theme", "standard") in THEMES, "media.theme 须为 standard、pmqs 或 masterclass")
    duration = media.get("duration_ms")
    check(integer(duration) and duration > 0, "media.duration_ms 需要正整数")
    media["coverage_ms"] = interval(media.get("coverage_ms", [0, duration]),
                                    0, duration, "media.coverage_ms")
    coverage_start, coverage_end = media["coverage_ms"]
    sections = array(doc, "sections", "母稿")
    by_section = id_index(sections, "id", "sections")
    for sid, section in by_section.items():
        text(section, "en", sid)
        text(section, "zh", sid)

    notes = {}
    for note in array(doc, "notes", "母稿", optional=True):
        number = note.get("number")
        at = note.get("at_ms")
        check(integer(number) and number > 0 and number not in notes,
              f"批注编号应为不重复的正整数：{number!r}")
        check(integer(at) and coverage_start <= at < coverage_end,
              f"批注 {number} 的时间超出覆盖区间")
        text(note, "text", f"批注 {number}")
        notes[number] = note

    paragraphs = array(doc, "paragraphs", "母稿")
    check(paragraphs, "母稿至少需要一个段落")
    id_index(paragraphs, "id", "paragraphs")
    last_time = coverage_start - 1
    section_order = []
    anchored = set()
    for paragraph in paragraphs:
        pid = paragraph["id"]
        sid = text(paragraph, "section", pid)
        check(sid in by_section, f"{pid} 引用了不存在的章节 {sid}")
        start, _ = interval(paragraph.get("range_ms"), coverage_start, coverage_end,
                            f"{pid}.range_ms")
        check(start > last_time, f"{pid} 的起点须晚于上一段")
        last_time = start
        if not section_order or section_order[-1] != sid:
            section_order.append(sid)
            by_section[sid]["start_ms"] = start
        parts = array(paragraph, "parts", pid)
        check(parts, f"{pid} 至少需要一组双语正文")
        for part in parts:
            text(part, "en", pid)
            text(part, "zh", pid)
            for number in array(part, "note_numbers", pid, optional=True):
                check(integer(number) and number in notes and number not in anchored,
                      f"{pid} 的批注编号缺失或重复锚定：{number!r}")
                anchored.add(number)
    check(section_order == list(by_section), "章节须按母稿顺序出现，各章段落须连续且非空")
    check(anchored == set(notes), f"未关联正文的批注：{sorted(set(notes) - anchored)}")
    return media, sections, paragraphs, notes


def audio_cuts(media, paragraphs):
    """Keep each speech span intact while sharing padding between neighbors."""
    lo, hi = media["coverage_ms"]
    spans = []
    cuts = []
    fixed = []
    inferred = []
    for paragraph in paragraphs:
        pid = paragraph["id"]
        if "speech_ms" not in paragraph:
            inferred.append(pid)
        speech = interval(paragraph.get("speech_ms", paragraph["range_ms"]),
                          lo, hi, f"{pid}.speech_ms")
        spans.append(speech)
        if "clip_ms" in paragraph:
            clip = interval(paragraph["clip_ms"], lo, hi, f"{pid}.clip_ms")
            check(clip[0] <= speech[0] and clip[1] >= speech[1],
                  f"{pid}.clip_ms 未覆盖语音区间")
            cuts.append(clip.copy())
            fixed.append(True)
        else:
            cuts.append([max(lo, speech[0] - 250), min(hi, speech[1] + 550)])
            fixed.append(False)

    for i in range(len(cuts) - 1):
        left, right = cuts[i:i + 2]
        if left[1] <= right[0] or all(fixed[i:i + 2]):
            continue
        tail, head = spans[i][1], spans[i + 1][0]
        if fixed[i]:
            boundary = left[1]
        elif fixed[i + 1]:
            boundary = right[0]
        else:
            boundary = max(right[0], min(left[1], (tail + head) // 2))
        check(tail <= boundary <= head,
              f"{paragraphs[i]['id']} 与 {paragraphs[i + 1]['id']} 的切界会截断语音，"
              "请复核语音范围、合并段落或明确提供两个 clip_ms")
        left[1] = boundary
        right[0] = boundary
    return cuts, inferred


def clock(ms):
    seconds = ms // 1000
    hours, remaining = divmod(seconds, 3600)
    minutes, seconds = divmod(remaining, 60)
    value = f"{minutes:02}:{seconds:02}"
    return f"{hours:02}:{value}" if hours else value


def note_label(note):
    return f"〔{note['number']} · {clock(note['at_ms'])} · {note['text']}〕"


def md_text(value):
    return re.sub(r"([\\\x60*_{}\[\]#|~])", r"\\\1", html.escape(value, quote=False))


def metadata(media):
    details = [(label, media[key]) for key, label in
               (("speaker", "讲者"), ("venue", "场合"), ("subtitle_source", "字幕来源"))
               if media.get(key)]
    details.append(("片源时长", clock(media["duration_ms"])))
    start, end = media["coverage_ms"]
    details.append(("本稿范围", f"{clock(start)}–{clock(end)}"))
    return details


def emit_markdown(path, media, sections, paragraphs, notes):
    lines = [f"# {md_text(media['title'])}", ""]
    lines.extend(f"- {label}　{md_text(value)}" for label, value in metadata(media))
    current = None
    by_section = {section["id"]: section for section in sections}
    for paragraph in paragraphs:
        sid = paragraph["section"]
        if current != sid:
            section = by_section[sid]
            lines.extend(("", f"## {md_text(section['zh'])} · {md_text(section['en'])} · {clock(section['start_ms'])}"))
            current = sid
        lines.extend(("", "**" + clock(paragraph["range_ms"][0]) + "**", ""))
        for part in paragraph["parts"]:
            lines.extend(f"> {md_text(line)}" for line in part["en"].splitlines())
            lines.extend(("", md_text(part["zh"]), ""))
            for number in part.get("note_numbers", []):
                note = notes[number]
                lines.append(f"*〔注 {number}〕{clock(note['at_ms'])}　{md_text(note['text'])}*")
            lines.append("")
    path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def json_script(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")


def template(name, title, content):
    page = (ASSETS / name).read_text(encoding="utf-8")
    theme = content.get("theme", "standard")
    check(theme in THEMES, f"未知主题：{theme}")
    fields = {"TITLE": html.escape(title), "DATA": json_script(content), "THEME": theme,
              "THEME_CSS": (ASSETS / "themes.css").read_text(encoding="utf-8")}
    return re.sub(r"@@(TITLE|DATA|THEME|THEME_CSS)@@", lambda match: fields[match[1]], page)


def run(command, timeout=None):
    result = subprocess.run([str(arg) for arg in command], capture_output=True,
                            encoding="utf-8", errors="replace", timeout=timeout,
                            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
    if result.returncode:
        raise ValueError(f"{Path(command[0]).name} 退出码 {result.returncode}：{result.stderr.strip()[-1500:]}")
    return result.stdout


def program(name):
    binary = shutil.which(name)
    check(binary, f"找不到工具 {name}，请使用工具参数指定可执行文件路径")
    return binary


def browser_program(selected):
    if selected:
        return program(selected)
    for name in ("chrome", "chromium", "chromium-browser", "msedge", "google-chrome"):
        result = shutil.which(name)
        if result:
            return result
    for root in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
        location = os.getenv(root)
        if location:
            for candidate in ("Google/Chrome/Application/chrome.exe",
                              "Microsoft/Edge/Application/msedge.exe"):
                full_path = Path(location) / candidate
                if full_path.is_file():
                    return full_path
    raise ValueError("找不到 Chromium、Chrome 或 Edge，请用 --browser 指定")


def probe_audio(ffprobe, source):
    data = json.loads(run([ffprobe, "-v", "error", "-select_streams", "a:0",
                           "-show_entries", "stream=duration:format=duration", "-of", "json", source]))
    check(data.get("streams"), f"{source.name} 缺少音轨")
    stream = data["streams"][0]
    container = data.get("format", {}).get("duration")
    duration = stream.get("duration")
    if not duration or duration == "N/A":
        duration = container
    check(duration and duration != "N/A", f"无法确定 {source.name} 的音频时长")
    audio_ms = round(float(duration) * 1000)
    container_ms = round(float(container) * 1000) if container and container != "N/A" else audio_ms
    return audio_ms, container_ms


def encode_clips(media, paragraphs, args, work):
    check(args.media and args.media.is_file(), "导出播放器时请用 --media 指定同版本本地媒体")
    check(args.kbps > 0, "音频码率须为正整数")
    ffmpeg, ffprobe = program(args.ffmpeg), program(args.ffprobe)
    available, container_ms = probe_audio(ffprobe, args.media)
    start, end = media["coverage_ms"]
    check(end <= container_ms + 50, f"媒体容器只有 {container_ms} ms，母稿范围超出片源")
    cuts, inferred = audio_cuts({**media, "coverage_ms": [start, min(end, available)]}, paragraphs)
    clips = []
    for i, (start, end) in enumerate(cuts):
        paragraph = paragraphs[i]
        path = work / f"clip-{i}.m4a"
        intended = end - start
        seconds = f"{intended / 1000:.3f}"
        run([ffmpeg, "-nostdin", "-v", "error", "-ss", f"{start / 1000:.3f}",
             "-i", args.media, "-map", "0:a:0", "-t", seconds,
             "-c:a", "aac", "-b:a", f"{args.kbps}k", "-ac", "1", "-ar", "44100", path])
        duration, _ = probe_audio(ffprobe, path)
        check(duration > 0 and abs(duration - intended) <= 65,
              f"{paragraph['id']} 音频实际时长 {duration} ms，与目标 {intended} ms 不符")
        run([ffmpeg, "-nostdin", "-v", "error", "-xerror", "-i", path, "-f", "null", "-"])
        clips.append({"id": paragraph["id"], "start_ms": start, "duration_ms": duration,
                      "base64": base64.b64encode(path.read_bytes()).decode("ascii")})
    if inferred:
        print(f"有 {len(inferred)} 段以字幕区间推算切点，请试听核对：{', '.join(inferred)}")
    return clips


def render_pages(data, destination, pdf, args, work):
    browser = browser_program(args.browser)
    draft = work / "paginate.html"
    draft.write_text(template("paginated.html", data["title"], data), encoding="utf-8")
    chromium = [browser, "--headless", "--disable-gpu", "--disable-background-networking",
                "--no-first-run", f"--user-data-dir={work / 'chromium-profile'}"]
    result = run(chromium + ["--virtual-time-budget=3000", "--dump-dom", draft.as_uri()], timeout=45)
    failure = re.search(r'<html[^>]*data-pagination-error="([^"]*)"', result)
    if failure:
        raise ValueError(f"分页失败：{html.unescape(failure[1])}")
    success = re.search(r'<html[^>]*data-page-count="([1-9]\d*)"', result)
    check(success, "浏览器未返回分页完成状态")
    # Retain the measured page DOM and inline styles so HTML and PDF share the same breaks.
    snapshot = re.sub(r"<script\b[^>]*>.*?</script>", "", result, flags=re.S | re.I)
    destination.write_text(snapshot, encoding="utf-8")
    if pdf:
        run(chromium + ["--no-pdf-header-footer", f"--print-to-pdf={pdf}", destination.as_uri()], timeout=45)
        check(pdf.is_file() and pdf.stat().st_size > 0, "浏览器未生成 PDF")
    print(f"分页完成：{success[1]} 页")


def output_stem(title):
    stem = re.sub(r'[<>:"/\\|?*\x00-\x1f]', ' ', title).strip(" .")
    return stem[:120].rstrip(" .") or "视频双语精读"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("master", type=Path, help="UTF-8 JSON 双语母稿")
    parser.add_argument("--out", type=Path, help="输出目录，默认 outputs/")
    parser.add_argument("--formats", nargs="+", choices=tuple(SUFFIXES), default=list(SUFFIXES))
    parser.add_argument("--theme", choices=THEMES, help="页面主题，优先于母稿 media.theme")
    parser.add_argument("--media", type=Path, help="本地媒体文件，播放器导出时需要")
    parser.add_argument("--browser", help="Chrome、Chromium 或 Edge 的路径")
    parser.add_argument("--ffmpeg", default="ffmpeg")
    parser.add_argument("--ffprobe", default="ffprobe")
    parser.add_argument("--kbps", type=int, default=48)
    parser.add_argument("--validate-only", action="store_true")
    args = parser.parse_args()
    try:
        media, sections, paragraphs, notes = load_master(args.master)
        formats = list(dict.fromkeys(args.formats))
        print(f"母稿有效：{len(sections)} 节，{len(paragraphs)} 段，{len(notes)} 条批注")
        if args.validate_only:
            if "player" in formats:
                _, inferred = audio_cuts(media, paragraphs)
                print(f"切点有效：{len(inferred)} 段使用字幕时间作为初始依据")
            return 0
        out = (args.out or Path("outputs")).resolve()
        out.mkdir(parents=True, exist_ok=True)
        stem = output_stem(media["title"])
        paths = {kind: out / (stem + SUFFIXES[kind]) for kind in formats}
        for path in paths.values():
            check(not path.exists(), f"输出已存在：{path}，请另选输出目录")
        data = {"title": media["title"], "details": metadata(media), "collection": media.get("collection"),
                "cover_title": media.get("cover_title"), "cover_subtitle": media.get("cover_subtitle"),
                "theme": args.theme or media.get("theme", "standard"),
                "sections": sections, "paragraphs": paragraphs, "notes": notes}
        with tempfile.TemporaryDirectory(prefix=".bilingual-work-", dir=out) as directory:
            work = Path(directory)
            staged = {kind: work / path.name for kind, path in paths.items()}
            if "html" in staged or "pdf" in staged:
                render_pages(data, staged.get("html", work / "pages.html"),
                             staged.get("pdf"), args, work)
            if "md" in staged:
                emit_markdown(staged["md"], media, sections, paragraphs, notes)
            if "player" in staged:
                data["clips"] = encode_clips(media, paragraphs, args, work)
                staged["player"].write_text(template("player.html", media["title"], data),
                                            encoding="utf-8")
            for kind, path in paths.items():
                check(not path.exists(), f"输出已存在：{path}")
                staged[kind].rename(path)
                print(path)
        return 0
    except (ValueError, KeyError, AttributeError, TypeError, OSError, subprocess.TimeoutExpired) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    raise SystemExit(main())
