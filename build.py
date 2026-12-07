#!/usr/bin/env python3
"""Dựng sách "Đánh vần tiếng Anh" (A5) từ dữ liệu trong data/*.txt → HTML → PDF (Chrome headless).

Bốn phiên bản dùng chung dữ liệu:
  mau   bản màu, 2 quyển → out/*.pdf                      (style.css)
  in    bản in tiết kiệm mực, 2 quyển → out/*.pdf         (+ style_lon.css + style_in.css)
  2mat  bản in 2 mặt, 6 tập ≤ 26 tờ, lề đối xứng → out/   (+ style_lon.css + style_in.css + style_2mat.css)
  web   sách trên web, 6 tập, 12–16 từ mỗi bài → docs/ (GitHub Pages)  (+ style_lon.css + style_web.css, web/viewer.*)

Cách dùng:  python3 build.py            # dựng mọi phiên bản
            python3 build.py 2mat web   # chỉ một/vài phiên bản: mau | in | 2mat | web
            python3 build.py phathanh   # đưa PDF in 2 mặt (out/) lên GitHub Releases cho trang chủ
            python3 build.py --check    # chỉ kiểm tra dữ liệu + tràn trang, không xuất PDF
"""
from __future__ import annotations

import html
import math
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

import tts

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
BUILD = ROOT / "build"
OUT = ROOT / "out"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

DATA_FILES = ["q1_p1.txt", "q1_p2.txt", "q1_p34.txt", "q1_p5.txt", "q2_p67.txt", "q2_p89.txt", "q2_p10_13.txt"]
COLORS = {"green", "orange", "pink", "purple", "blue", "teal", "red"}
WEB_WORDS = (12, 16)  # số từ mỗi bài trên bản web (6 từ in + từ thêm)

# Mỗi sách (quyển/tập) = một dãy phần liên tiếp, đánh số theo @part trong dữ liệu.
QUYEN = [
    {"name": "Danh_Van_Tieng_Anh_Quyen_1", "label": "Quyển 1", "parts": ["1", "2", "3", "4", "5"],
     "subtitle": "Chữ cái · Vần ngắn · Phụ âm ghép", "color": "orange"},
    {"name": "Danh_Van_Tieng_Anh_Quyen_2", "label": "Quyển 2", "parts": ["6", "7", "8", "9", "10", "11", "12", "13"],
     "subtitle": "Nguyên âm dài · Nguyên âm đôi · Quy tắc đọc", "color": "green"},
]
TAP = [
    {"name": "Danh_Van_Tieng_Anh_Tap_1", "label": "Tập 1", "parts": ["1"],
     "subtitle": "26 chữ cái", "color": "green"},
    {"name": "Danh_Van_Tieng_Anh_Tap_2", "label": "Tập 2", "parts": ["2"],
     "subtitle": "Nguyên âm ngắn & họ vần", "color": "orange"},
    {"name": "Danh_Van_Tieng_Anh_Tap_3", "label": "Tập 3", "parts": ["3", "4", "5"],
     "subtitle": "Phụ âm ghép · Phụ âm hỗn hợp · Cụm phụ âm cuối", "color": "teal"},
    {"name": "Danh_Van_Tieng_Anh_Tap_4", "label": "Tập 4", "parts": ["6", "7", "8"],
     "subtitle": "Chữ E câm · Hai nguyên âm · Nguyên âm uốn lưỡi", "color": "pink"},
    {"name": "Danh_Van_Tieng_Anh_Tap_5", "label": "Tập 5", "parts": ["9", "10"],
     "subtitle": "Nguyên âm + R · Phụ âm biến hoá", "color": "orange"},
    {"name": "Danh_Van_Tieng_Anh_Tap_6", "label": "Tập 6", "parts": ["11", "12", "13"],
     "subtitle": "Đuôi từ & âm tiết · Từ phá luật · Phụ lục", "color": "purple"},
]
EDITIONS = {
    "mau": {"css": ["style.css"], "body": "", "suffix": "", "toc_rows": 30, "volumes": QUYEN},
    # chữ và emoji to, chỉ emoji + chữ tô đỏ có màu, không nền, lề trái rộng để đóng gáy
    "in": {"css": ["style.css", "style_lon.css", "style_in.css"], "body": "ed-lon ed-in", "suffix": "_Ban_In",
           "toc_rows": 22, "volumes": QUYEN},
    # như bản "in" nhưng in 2 mặt: lề gáy đối xứng (trang chẵn lề phải rộng), số trang chẵn, mỗi tập ≤ 26 tờ
    "2mat": {"css": ["style.css", "style_lon.css", "style_in.css", "style_2mat.css"], "body": "ed-lon ed-in ed-2mat",
             "suffix": "_In_2_Mat", "toc_rows": 22, "volumes": TAP, "duplex": True, "max_pages": 52},
    # sách trên web (GitHub Pages, thư mục docs/): màu + chữ lớn, 6 tập, bài học thêm từ "+ " (12–16 từ, trang cuộn)
    "web": {"css": ["style.css", "style_lon.css", "style_web.css"], "body": "ed-lon ed-web", "suffix": "_Web",
            "toc_rows": 22, "volumes": TAP, "web": True},
}


# ───────────────────────────── dữ liệu ─────────────────────────────
@dataclass
class Word:
    emoji: str
    word: str
    ipa: str
    meaning: str


@dataclass
class Lesson:
    title: str
    ipa: str
    nickname: str
    how: str
    emoji: str
    words: list[Word] = field(default_factory=list)  # 6 từ cho mọi bản (dòng "- ")
    more: list[Word] = field(default_factory=list)   # từ thêm chỉ cho bản web (dòng "+ ")
    tip: str = ""
    sentence: str = ""
    translation: str = ""
    num: int = 0
    src: str = ""


@dataclass
class Rule:
    title: str
    lines: list[str] = field(default_factory=list)


@dataclass
class Table:
    title: str
    rows: list[tuple[str, str, str]] = field(default_factory=list)


@dataclass
class Part:
    num: str
    name: str
    subtitle: str
    color: str
    items: list = field(default_factory=list)  # Rule | Lesson | Table


class DataError(Exception):
    pass


def fields(line: str, n: int, where: str) -> list[str]:
    parts = [p.strip() for p in line.split("|")]
    if len(parts) != n or not all(parts):
        raise DataError(f"{where}: cần {n} trường không rỗng, có {len(parts)}: {line!r}")
    return parts


def parse(path: Path) -> list[Part]:
    parts: list[Part] = []
    block: Rule | Table | None = None
    lesson: Lesson | None = None
    for no, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        where = f"{path.name}:{no}"
        line = raw.rstrip()
        if block is not None:
            if line.strip() == "@end":
                block = None
            elif isinstance(block, Rule):
                block.lines.append(line)
            elif line.strip():
                block.rows.append(tuple(fields(line, 3, where)))  # type: ignore[arg-type]
            continue
        s = line.strip()
        if not s or (s.startswith("#") and not s.startswith("##")):
            continue
        if s.startswith("@part"):
            num, name, sub, color = fields(s[5:], 4, where)
            if color not in COLORS:
                raise DataError(f"{where}: màu lạ {color!r}")
            parts.append(Part(num, name, sub, color))
            lesson = None
            continue
        if not parts:
            raise DataError(f"{where}: nội dung trước @part")
        part = parts[-1]
        if s.startswith("@rule"):
            block = Rule(s[5:].strip())
            part.items.append(block)
            lesson = None
        elif s.startswith("@table"):
            block = Table(s[6:].strip())
            part.items.append(block)
            lesson = None
        elif s.startswith("##"):
            lesson = Lesson(*fields(s[2:], 5, where), src=where)
            part.items.append(lesson)
        elif lesson is None:
            raise DataError(f"{where}: dòng ngoài bài: {s!r}")
        elif s.startswith("- "):
            lesson.words.append(Word(*fields(s[2:], 4, where)))
        elif s.startswith("+ "):
            lesson.more.append(Word(*fields(s[2:], 4, where)))
        elif s.startswith("!"):
            lesson.tip = s[1:].strip()
        elif s.startswith(">"):
            en, _, vi = s[1:].partition(" = ")
            lesson.sentence, lesson.translation = en.strip(), vi.strip()
        else:
            raise DataError(f"{where}: không hiểu dòng: {s!r}")
    if block is not None:
        raise DataError(f"{path.name}: thiếu @end cho {block.title!r}")
    for part in parts:
        for it in part.items:
            if isinstance(it, Lesson):
                if len(it.words) != 6:
                    raise DataError(f"{it.src}: bài {it.title!r} có {len(it.words)} từ in (dòng '- ', cần 6)")
                total = it.words + it.more
                if not WEB_WORDS[0] <= len(total) <= WEB_WORDS[1]:
                    raise DataError(f"{it.src}: bài {it.title!r} có {len(total)} từ cho bản web "
                                    f"(dòng '- ' + '+ ', cần {WEB_WORDS[0]}–{WEB_WORDS[1]})")
                seen = [tts.spoken(w.word).lower() for w in total]
                if dup := sorted({w for w in seen if seen.count(w) > 1}):
                    raise DataError(f"{it.src}: bài {it.title!r} có từ lặp: {', '.join(dup)}")
            if isinstance(it, Table) and not 1 <= len(it.rows) <= 14:
                raise DataError(f"{path.name}: bảng {it.title!r} có {len(it.rows)} dòng")
    return parts


# ───────────────────────────── HTML ─────────────────────────────
E = html.escape


def hl(text: str) -> str:
    """`c[a]k[e]` → chữ trong ngoặc vuông được tô đỏ."""
    out, pos = [], 0
    for m in re.finditer(r"\[([^\]]*)\]", text):
        out.append(E(text[pos:m.start()]))
        out.append(f'<b class="hl">{E(m.group(1))}</b>')
        pos = m.end()
    out.append(E(text[pos:]))
    return "".join(out)


def sent(text: str) -> str:
    """`The {cat} sat` → từ trong ngoặc nhọn được tô màu."""
    out, pos = [], 0
    for m in re.finditer(r"\{([^}]*)\}", text):
        out.append(E(text[pos:m.start()]))
        out.append(f'<b class="tw">{hl(m.group(1))}</b>')
        pos = m.end()
    out.append(E(text[pos:]))
    return "".join(out)


def emo(e: str) -> str:
    return f'<span class="emo">{E(e)}</span>'


def page(cls: str, color: str, body: str, num: int | None, pid: str) -> str:
    foot = f'<div class="pno">{num}</div>' if num else ""
    return f'<section class="page {cls} c-{color}" id="{pid}">{body}{foot}</section>'


def render_lesson(l: Lesson, part: Part, num: int, words: list[Word]) -> str:
    rows = "".join(
        f'<div class="row">{emo(w.emoji)}<div class="w">{hl(w.word)}</div>'
        f'<div class="ipa">{E(w.ipa)}</div><div class="mean">{E(w.meaning)}</div></div>'
        for w in words
    )
    tip = f'<div class="tip"><b>💡 Mẹo nhỏ:</b> {hl(l.tip)}</div>' if l.tip else ""
    read = (
        f'<div class="read"><div class="en"><span class="lbl">📖 Đọc thử:</span> {sent(l.sentence)}</div>'
        f'<div class="vi">{E(l.translation)}</div></div>'
        if l.sentence else ""
    )
    tlen = len(re.sub(r"[\[\]]", "", l.title))
    tsize = 46 if tlen <= 3 else 38 if tlen <= 5 else 30 if tlen <= 8 else 24
    isize = 17 if len(l.ipa) <= 7 else 13 if len(l.ipa) <= 13 else 11
    psize = 12.5 if len(l.ipa) <= 7 else 10 if len(l.ipa) <= 11 else 8.5
    body = f"""
<div class="card">
  <div class="top"><span class="bai">Bài {l.num}</span><span class="pname">Phần {E(part.num)} · {E(part.name)}</span></div>
  <h1 class="ttl"><span class="g" style="--fs:{tsize}pt">{hl(l.title)}</span><span class="tipa" style="--fs:{isize}pt">{E(l.ipa)}</span></h1>
  <div class="memo-l">Cách ghi nhớ:</div>
  <div class="memo">
    <div class="m1"><div class="pill" style="--fs:{psize}pt">{E(l.ipa)}</div><div class="nick">{E(l.nickname)}</div></div>
    <div class="m2"><div class="h">Cách phát âm</div><div class="how">{hl(l.how)}</div></div>
    <div class="m3">{emo(l.emoji)}</div>
  </div>
  <div class="words">{rows}</div>
  <div class="extra">{tip}{read}</div>
</div>"""
    return page("lesson", part.color, body, num, f"p{num}")


def render_rule(r: Rule, part: Part, num: int) -> str:
    html_parts, para = [], []

    def flush():
        if para:
            html_parts.append(f"<p>{hl(' '.join(para))}</p>")
            para.clear()

    for ln in r.lines:
        s = ln.strip()
        if not s:
            flush()
        elif s.startswith("* "):
            flush()
            html_parts.append(f'<div class="bul">{hl(s[2:])}</div>')
        elif s.startswith("= "):
            flush()
            html_parts.append(f'<div class="ex">{hl(s[2:])}</div>')
        else:
            para.append(s)
    flush()
    body = f"""
<div class="card">
  <div class="top"><span class="bai">Quy tắc</span><span class="pname">Phần {E(part.num)} · {E(part.name)}</span></div>
  <h2 class="rtitle">{hl(r.title)}</h2>
  <div class="rbody">{''.join(html_parts)}</div>
</div>"""
    return page("rule", part.color, body, num, f"p{num}")


def render_table(t: Table, part: Part, num: int) -> str:
    rows = "".join(
        f'<div class="trow"><div class="tw1">{hl(a)}</div><div class="ipa">{E(b)}</div><div class="mean">{E(c)}</div></div>'
        for a, b, c in t.rows
    )
    body = f"""
<div class="card">
  <div class="top"><span class="bai">Phụ lục</span><span class="pname">Phần {E(part.num)} · {E(part.name)}</span></div>
  <h2 class="rtitle">{hl(t.title)}</h2>
  <div class="table">{rows}</div>
</div>"""
    return page("tablep", part.color, body, num, f"p{num}")


def render_part_cover(part: Part, num: int) -> str:
    chips = "".join(
        f'<span class="chip"><small>{it.num}</small> {hl(it.title)}</span>'
        for it in part.items if isinstance(it, Lesson)
    )
    body = f"""
<div class="pc">
  <div class="pc-n">PHẦN {E(part.num)}</div>
  <div class="pc-name">{E(part.name)}</div>
  <div class="pc-sub">{E(part.subtitle)}</div>
  <div class="chips">{chips}</div>
</div>"""
    return page("partcover", part.color, body, num, f"p{num}")


def render_cover(vol: dict, n_lessons: int, n_words: int) -> str:
    deco = "".join(
        f'<span class="dl d{i}">{c}</span>' for i, c in enumerate("AbcEsXoT")
    )
    body = f"""
<div class="cover">
  {deco}
  <div class="cloud">
    <div class="ct1">ĐÁNH VẦN<br>TIẾNG ANH</div>
    <div class="ct2">PHONICS – MỖI TRANG MỘT ÂM</div>
    <div class="ct3">{E(vol['label'])}</div>
  </div>
  <div class="csub">{E(vol['subtitle'])}</div>
  <div class="cemo">🐱 🐶 🦁 🐸 🐝</div>
  <div class="cstats"><span>{n_lessons} bài</span><span>{n_words} từ vựng</span><span>Phiên âm IPA</span></div>
  <div class="cfoot">Biên soạn theo phương pháp Progressive Phonics</div>
</div>"""
    return page("coverp", vol["color"], body, None, "cover")


def render_notes(num: int, color: str) -> str:
    """Trang lót cuối tập (để tổng số trang chẵn khi in 2 mặt): dòng kẻ để ghi chú/luyện viết."""
    lines = '<div class="ln"></div>' * 15
    body = ('<div class="card"><div class="top"><span class="bai">Ghi chú</span><span class="pname">Luyện viết</span></div>'
            f'<h2 class="rtitle">Ghi chú</h2><div class="lines">{lines}</div></div>')
    return page("notes", color, body, num, f"p{num}")


GUIDE = """
<div class="card">
  <div class="top"><span class="bai">Hướng dẫn</span><span class="pname">Đọc trước khi học</span></div>
  <h2 class="rtitle">Cách dùng cuốn sách này</h2>
  <div class="rbody">
    <div class="bul"><b>Mỗi trang một âm.</b> Trên cùng là chữ cái/vần và phiên âm. Hộp <b>Cách ghi nhớ</b> cho biết biệt danh của âm và cách đặt miệng, lưỡi.</div>
    <div class="bul"><b>Chữ màu đỏ</b> là phần tạo ra âm của bài. Con nhìn phần đỏ, đọc âm, rồi ghép cả từ: <b>c – a – t → cat</b>.</div>
    <div class="bul"><b>Đọc cùng con.</b> Bố mẹ đọc phần chữ đen, con đọc các <b>từ to màu đỏ</b> – như hai người cùng diễn một vở kịch.</div>
    <div class="bul"><b>Đọc thử</b> ở cuối trang: đọc cả câu, tìm các từ được tô màu.</div>
    <div class="bul"><b>Đừng vội.</b> Lực sĩ không luyện xong trong một ngày, trẻ học đọc cũng vậy. Mỗi ngày 1–2 trang, đọc lại nhiều lần để mắt quen đọc từ trái sang phải.</div>
    <div class="bul"><b>Học xong một phần</b> mới sang phần sau; thấy khó thì quay lại ôn phần trước.</div>
    <div class="bul">Phiên âm theo giọng Anh–Anh (từ điển Oxford). Ký hiệu <b>(r)</b> cuối từ: giọng Anh không đọc, giọng Mỹ đọc nhẹ /r/. Dấu <b>ˈ</b> đứng trước âm tiết được nhấn.</div>
    <div class="ex">Và quan trọng nhất: <b class="hl">học thật vui!</b> 🎉</div>
  </div>
</div>"""


def render_toc(entries: list[tuple[str, str, str, int]], first_num: int, color: str, per_page: int) -> list[str]:
    pages = []
    for i in range(0, len(entries), per_page):
        chunk = entries[i:i + per_page]
        rows = "".join(
            f'<div class="toc-part">{E(a)}</div>' if kind == "part" else
            f'<div class="toc-row"><span class="tl">{a}</span><span class="dots"></span><span class="tp">{n}</span></div>'
            for kind, a, _, n in chunk
        )
        head = '<h2 class="rtitle">Mục lục</h2>' if i == 0 else ""
        body = f'<div class="card"><div class="top"><span class="bai">Mục lục</span><span class="pname"></span></div>{head}<div class="toc">{rows}</div></div>'
        num = first_num + len(pages)
        pages.append(page("tocp", color, body, num, f"p{num}"))
    return pages


def load_parts() -> list[Part]:
    """Đọc toàn bộ dữ liệu, đánh số bài liên tục cho cả bộ."""
    parts = [p for f in DATA_FILES for p in parse(DATA / f)]
    n = 1
    ipa: dict[str, tuple[str, str]] = {}  # file phát âm → (IPA, nơi gặp đầu tiên)
    for p in parts:
        for it in p.items:
            if isinstance(it, Lesson):
                it.num = n
                n += 1
                # cùng chữ viết thì dùng chung một file phát âm, nên không được có hai cách đọc
                for w in it.words + it.more:
                    first = ipa.setdefault(tts.slug(tts.spoken(w.word)), (w.ipa, it.src))
                    if first[0] != w.ipa:
                        raise DataError(f"{it.src}: {tts.spoken(w.word)!r} đọc {w.ipa} nhưng {first[1]} đọc {first[0]} "
                                        "(chung một file phát âm, hãy đổi từ)")
    return parts


def build_volume(vol: dict, ed: dict, all_parts: list[Part]) -> tuple[str, list[str], list[str], list]:
    parts = [p for p in all_parts if p.num in vol["parts"]]
    if [p.num for p in parts] != vol["parts"]:
        raise DataError(f"{vol['name']}: không tìm thấy đủ các phần {vol['parts']}")
    lessons = [it for p in parts for it in p.items if isinstance(it, Lesson)]
    web = ed.get("web", False)

    def lesson_words(l: Lesson) -> list[Word]:
        return l.words + l.more if web else l.words

    # bố cục trang: bìa, hướng dẫn, mục lục, nội dung
    toc_entries: list[tuple[str, str, str, int]] = []
    seq: list[tuple[str, object, Part]] = []
    for p in parts:
        seq.append(("cover", p, p))
        toc_entries.append(("part", f"Phần {p.num} · {p.name}", "", 0))
        for it in p.items:
            seq.append(("item", it, p))
            if isinstance(it, Lesson):
                toc_entries.append(("row", f"<b>Bài {it.num}</b> &nbsp;{hl(it.title)} <span class='ipa'>{E(it.ipa)}</span>", "", 0))
            elif isinstance(it, Rule):
                title = it.title if it.title.lower().startswith("quy tắc") else f"Quy tắc: {it.title}"
                toc_entries.append(("row", f"<i>{hl(title)}</i>", "", 0))
            else:
                toc_entries.append(("row", f"<i>{hl(it.title)}</i>", "", 0))
    toc_pages_n = math.ceil(len(toc_entries) / ed["toc_rows"])
    first_content = 3 + toc_pages_n
    pages_html = []
    pno = first_content
    ti = 0
    for kind, obj, p in seq:
        if kind == "cover":
            pages_html.append(render_part_cover(p, pno))
        elif isinstance(obj, Lesson):
            pages_html.append(render_lesson(obj, p, pno, lesson_words(obj)))
        elif isinstance(obj, Rule):
            pages_html.append(render_rule(obj, p, pno))
        else:
            pages_html.append(render_table(obj, p, pno))
        k, a, b, _ = toc_entries[ti]
        toc_entries[ti] = (k, a, b, pno)
        ti += 1
        pno += 1
    toc = render_toc(toc_entries, 3, vol["color"], ed["toc_rows"])
    assert len(toc) == toc_pages_n
    n_words = sum(len(lesson_words(l)) for l in lessons)
    allpages = [render_cover(vol, len(lessons), n_words), page("guide", vol["color"], GUIDE, 2, "p2"), *toc, *pages_html]
    if ed.get("duplex"):
        if len(allpages) % 2:
            allpages.append(render_notes(len(allpages) + 1, vol["color"]))
        # trang chẵn nằm bên trái khi mở sách → lề gáy ở bên phải
        allpages = [pg.replace('class="page ', 'class="page verso ', 1) if i % 2 else pg
                    for i, pg in enumerate(allpages)]
    limit = ed.get("max_pages")
    if limit and len(allpages) > limit:
        raise DataError(f"{vol['name']}: {len(allpages)} trang, vượt giới hạn {limit} trang ({limit // 2} tờ)")
    sheets = f", {math.ceil(len(allpages) / 2)} tờ in 2 mặt" if ed.get("duplex") else ""
    doc = f"""<!doctype html><html lang="vi"><head><meta charset="utf-8">
<title>Đánh vần tiếng Anh – {E(vol['label'])}</title>{''.join(f'<link rel="stylesheet" href="../{c}">' for c in ed["css"])}</head>
<body class="{ed['body']}">{''.join(allpages)}
<script>
const bad=[];
document.fonts.ready.then(()=>{{
 for(const pg of document.querySelectorAll('.page')){{
  const c=pg.querySelector('.card,.pc,.cover')||pg;
  if(c.scrollHeight>c.clientHeight+1) bad.push(pg.id+':h'+(c.scrollHeight-c.clientHeight));
  for(const el of pg.querySelectorAll('.w,.mean,.ipa,.nick,.tl,.chip,.tw1,.ttl,.pill,.m2'))
    if(el.scrollWidth>el.clientWidth+1) bad.push(pg.id+':w:'+el.className+':'+el.textContent.trim());
 }}
 document.body.setAttribute('data-overflow', bad.join(' ; ')||'none');
}});
</script></body></html>"""
    info = [f"{vol['label']}: {len(allpages)} trang{sheets}, {len(lessons)} bài "
            f"(Bài {lessons[0].num}–{lessons[-1].num}), {n_words} từ"]
    return doc, info, allpages, toc_entries


# ───────────────────────────── web (GitHub Pages) ─────────────────────────────
DOCS = ROOT / "docs"
WEB_SRC = ROOT / "web"
SITE = "Katie Phonics"
REPO = "phamtanlong/katie-phonics"
REPO_URL = f"https://github.com/{REPO}"
# PDF bản in để trên GitHub Releases (không làm phình repo): python3 build.py phathanh
PDF_TAG = "ban-in"
PDF_URL = f"{REPO_URL}/releases/download/{PDF_TAG}"
# Đếm lượt truy cập bằng GoatCounter (miễn phí, không cookie): đăng ký https://www.goatcounter.com/signup
# rồi điền mã (phần trước .goatcounter.com), dựng lại web. Để trống = không gắn.
GOATCOUNTER = "katie-phonics"
ANALYTICS = (f'<script data-goatcounter="https://{GOATCOUNTER}.goatcounter.com/count" async '
             'src="https://gc.zgo.at/count.js"></script>') if GOATCOUNTER else ""


def plain(s: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", s)).replace("\xa0", " ").strip()


def web_page(vol: dict, ed: dict, pages: list[str], toc: list, idx: int, vols: list[dict]) -> str:
    """Một tập trên web: mỗi trang A5 nằm trong một .leaf, viewer.js hiện 1 trang (hoặc 2 trang trên màn hình rộng)
    và cho cuộn dọc khi trang dài (bài học 12–16 từ); mọi nút điều hướng nằm ở thanh trên cùng."""
    # mục lục / chip bài học thành liên kết #trang-N
    lesson_page = {int(m.group(1)): n for kind, a, _, n in toc
                   if kind == "row" and (m := re.match(r"<b>Bài (\d+)</b>", a))}
    body = "".join(pages)
    body = re.sub(r'<div class="toc-row">(.*?)<span class="tp">(\d+)</span></div>',
                  r'<a class="toc-row" href="#trang-\2">\1<span class="tp">\2</span></a>', body)
    body = re.sub(r'<span class="chip"><small>(\d+)</small>(.*?)</span>',
                  lambda m: f'<a class="chip" href="#trang-{lesson_page[int(m.group(1))]}"><small>{m.group(1)}</small>'
                            f'{m.group(2)}</a>', body)
    # phát âm: ô từ và câu "Đọc thử" có file âm thanh → thẻ <a class="say" data-say=…> bấm để nghe
    def say_row(m: re.Match) -> str:
        text = plain(m.group(2))
        if not tts.has_audio(text):
            return m.group(0)
        return f'<a class="row say" role="button" tabindex="0" data-say="{tts.slug(text)}">{m.group(1)}</a>'

    def say_sent(m: re.Match) -> str:
        text = plain(re.sub(r'<span class="lbl">.*?</span>', "", m.group(1)))
        if not tts.has_audio(text):
            return m.group(0)
        return f'<a class="en say" role="button" tabindex="0" data-say="{tts.slug(text)}">{m.group(1)}</a>'

    body = re.sub(r'<div class="row">(<span class="emo">.*?</span><div class="w">(.*?)</div>'
                  r'<div class="ipa">.*?</div><div class="mean">.*?</div>)</div>', say_row, body)
    body = re.sub(r'<div class="en">(.*?)</div>', say_sent, body)
    leaves = re.findall(r'<section class="page .*?</section>', body, re.S)
    assert len(leaves) == len(pages)
    leaves_html = "".join(f'<div class="leaf"{"" if i == 0 else " hidden"}>{lf}</div>' for i, lf in enumerate(leaves))
    opts, group = ['<option value="1">Bìa</option>', '<option value="3">Mục lục</option>'], False
    for kind, a, _, n in toc:
        if kind == "part":
            opts.append(("</optgroup>" if group else "") + f'<optgroup label="{E(plain(a))}">')
            group = True
            opts.append(f'<option value="{n}">{E(plain(a))}</option>')
        else:
            opts.append(f'<option value="{n}">{E(plain(a))}</option>')
    opts.append("</optgroup>")
    prev_url = f"tap-{idx}.html#cuoi" if idx > 0 else ""
    next_url = f"tap-{idx + 2}.html" if idx + 1 < len(vols) else ""
    prev_l = f'<a class="vol" href="{prev_url}">← {E(vols[idx - 1]["label"])}</a>' if prev_url else ""
    next_l = f'<a class="vol" href="{next_url}">{E(vols[idx + 1]["label"])} →</a>' if next_url else ""
    css = "".join(f'<link rel="stylesheet" href="assets/{c}">' for c in [*ed["css"], "viewer.css"])
    return f"""<!doctype html>
<html lang="vi"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{E(vol['label'])} · {E(vol['subtitle'])} – {SITE}</title>
<meta name="description" content="Đánh vần tiếng Anh (Phonics) – {E(vol['label'])}: {E(vol['subtitle'])}. Mỗi trang một âm, 12–16 ví dụ.">
<link rel="icon" href="assets/favicon.svg">{PWA_HEAD}{css}</head>
<body class="{ed['body']} viewer c-{vol['color']}" data-prev="{prev_url}" data-next="{next_url}">
<header class="bar">
  <a class="home" href="./" title="Trang chủ">&lt; Home</a>
  <div class="vtitle"><b>{E(vol['label'])}</b><span> · {E(vol['subtitle'])}</span></div>
  {prev_l}
  <button class="nav" id="prev" title="Trang trước (←)" aria-label="Trang trước">◀</button>
  <select id="jump" aria-label="Chuyển đến bài">{''.join(opts)}</select>
  <span id="pg"></span>
  <button class="nav" id="next" title="Trang sau (→)" aria-label="Trang sau">▶</button>
  {next_l}
</header>
<main id="stage"><div id="book">{leaves_html}</div></main>
<script src="assets/viewer.js"></script>
{SW_REG}{ANALYTICS}
</body></html>"""


def web_index(ed: dict, cards: list[dict]) -> str:
    import pymupdf

    items = "".join(
        f"""<a class="vcard c-{c['color']}" href="tap-{i + 1}.html">
  <span class="vemo">{c['emoji']}</span>
  <b class="vlabel">{E(c['label'])}</b>
  <span class="vsub">{E(c['subtitle'])}</span>
  <span class="vmeta">Bài {c['first']}–{c['last']} · {c['pages']} trang</span>
</a>""" for i, c in enumerate(cards))
    pdfs = []
    for c in cards:
        fn = f"{c['name']}{EDITIONS['2mat']['suffix']}.pdf"
        p = OUT / fn
        meta = (f"{pymupdf.open(p).page_count // 2} tờ · {p.stat().st_size / 1e6:.1f} MB" if p.exists() else "")
        pdfs.append(f'<a class="pdf c-{c["color"]}" href="{PDF_URL}/{fn}">📄 <b>{E(c["label"])}</b>'
                    f'<span>{E(c["subtitle"])}</span><small>{meta}</small></a>')
    return f"""<!doctype html>
<html lang="vi"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{SITE} – Đánh vần tiếng Anh, mỗi trang một âm</title>
<meta name="description" content="Sách Phonics đánh vần tiếng Anh cho trẻ em Việt Nam: 161 bài, mỗi trang một âm, 12–16 ví dụ có hình, phiên âm IPA và phát âm.">
<link rel="icon" href="assets/favicon.svg">{PWA_HEAD}
<link rel="stylesheet" href="assets/style.css"><link rel="stylesheet" href="assets/viewer.css"></head>
<body class="home-page">
<header class="hero">
  <div class="hemo">🐱 🐶 🦁 🐸 🐝</div>
  <h1>{SITE}</h1>
  <p class="lead">Đánh vần tiếng Anh – <b>mỗi trang một âm</b>, 12–16 ví dụ có hình, phiên âm IPA và phát âm.<br>
  Chọn một tập để mở sách.</p>
</header>
<main class="vols">{items}</main>
<section class="prints">
  <h2>📄 Bản in (PDF)</h2>
  <p>Khổ A5, <b>in 2 mặt</b> (lật theo cạnh dài), lề gáy đối xứng; chỉ emoji và chữ cần nhớ có màu để tiết kiệm mực.
  Mỗi tập tối đa 26 tờ, bấm ghim ở gáy là thành sách.</p>
  <div class="pdfs">{''.join(pdfs)}</div>
</section>
<footer class="foot">
  <p>Mẹo: dùng nút ◀ ▶ trên cùng, phím ← → hoặc vuốt ngang trên điện thoại để sang trang; kéo lên xuống để xem hết các từ. Bấm vào ô từ 🔊 để nghe đọc.</p>
  <p id="offline" class="offline"></p>
  <p>Biên soạn theo phương pháp Progressive Phonics · Mã nguồn trên <a href="{REPO_URL}">GitHub</a>.</p>
</footer>
{SW_REG}{ANALYTICS}
<script>
const st = document.getElementById('offline');
if ('serviceWorker' in navigator) {{
  st.textContent = '⏳ Đang tải sách về máy để dùng không cần mạng…';
  navigator.serviceWorker.ready.then(() => {{ st.textContent = '✅ Đã tải xong – mở được cả khi không có mạng. Thêm vào màn hình chính để dùng như ứng dụng.'; }});
}}
</script>
</body></html>"""


PWA_HEAD = ('<link rel="manifest" href="manifest.webmanifest"><meta name="theme-color" content="#f08a24">'
            '<link rel="apple-touch-icon" href="assets/icon-180.png"><meta name="apple-mobile-web-app-capable" content="yes">'
            f'<meta name="mobile-web-app-capable" content="yes"><meta name="apple-mobile-web-app-title" content="{SITE}">')
SW_REG = "<script>if ('serviceWorker' in navigator) navigator.serviceWorker.register('sw.js');</script>"


def write_pwa() -> None:
    """manifest + service worker tải sẵn mọi file của trang → dùng được khi không có mạng."""
    import hashlib
    import json

    manifest = {
        "name": f"{SITE} – Đánh vần tiếng Anh", "short_name": SITE, "lang": "vi",
        "start_url": "./", "scope": "./", "display": "standalone",
        "background_color": "#fffaf2", "theme_color": "#f08a24",
        "icons": [{"src": f"assets/icon-{s}.png", "sizes": f"{s}x{s}", "type": "image/png"} for s in (192, 512)],
    }
    (DOCS / "manifest.webmanifest").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    tmpl = DOCS / "assets" / "sw.template.js"
    sw = tmpl.read_text(encoding="utf-8")
    tmpl.unlink()
    files = sorted(p for p in DOCS.rglob("*") if p.is_file() and p.name not in {".nojekyll", ".DS_Store", "sw.js"})
    h = hashlib.sha1()
    for p in files:
        h.update(p.relative_to(DOCS).as_posix().encode())
        h.update(p.read_bytes())
    urls = ["./", *(p.relative_to(DOCS).as_posix() for p in files)]
    sw = sw.replace("__VERSION__", h.hexdigest()[:12]).replace("__FILES__", json.dumps(urls))
    (DOCS / "sw.js").write_text(sw, encoding="utf-8")


def write_site(ed: dict, built: list[tuple[dict, list[str], list]]) -> None:
    import shutil

    if DOCS.exists():
        shutil.rmtree(DOCS)
    assets = DOCS / "assets"
    shutil.copytree(ROOT / "fonts", assets / "fonts")
    if tts.AUDIO.exists():
        shutil.copytree(tts.AUDIO, DOCS / "audio", ignore=shutil.ignore_patterns("*.part", ".DS_Store"))
    for c in ed["css"]:
        shutil.copy(ROOT / c, assets / c)
    for f in WEB_SRC.iterdir():
        shutil.copy(f, assets / f.name)
    (DOCS / ".nojekyll").write_text("")
    vols = [v for v, _, _ in built]
    cards = []
    for i, (vol, pages, toc) in enumerate(built):
        (DOCS / f"tap-{i + 1}.html").write_text(web_page(vol, ed, pages, toc, i, vols), encoding="utf-8")
        nums = [int(m.group(1)) for kind, a, _, _ in toc if kind == "row" and (m := re.match(r"<b>Bài (\d+)</b>", a))]
        first_lesson = next(it for p in vol["_parts"] for it in p.items if isinstance(it, Lesson))
        cards.append({**vol, "first": nums[0], "last": nums[-1], "pages": len(pages), "emoji": first_lesson.emoji})
    (DOCS / "index.html").write_text(web_index(ed, cards), encoding="utf-8")
    write_pwa()


def chrome(args: list[str]) -> str:
    r = subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-sandbox",
                        "--allow-file-access-from-files", *args],
                       capture_output=True, text=True, timeout=300)
    return r.stdout


def dropped_emoji() -> list[str]:
    """Một số emoji mới của Apple bị Chrome bỏ khi in PDF: in thử lưới emoji rồi tìm ô trống."""
    import pymupdf  # pip install pymupdf

    used = sorted({e for f in DATA_FILES for p in parse(DATA / f) for it in p.items if isinstance(it, Lesson)
                   for e in [it.emoji, *(w.emoji for w in it.words + it.more)]})
    cells = "".join(f'<div class="c">{E(e)}</div>' for e in used)
    rows = math.ceil(len(used) / 10)
    hp, pdf = BUILD / "emoji_test.html", BUILD / "emoji_test.pdf"
    hp.write_text(
        f"<!doctype html><meta charset='utf-8'><style>@page{{size:600px {rows * 60}px;margin:0}}"
        "body{margin:0;width:600px}.c{width:60px;height:60px;display:inline-block;font:40px/60px 'Apple Color Emoji';"
        f"text-align:center;vertical-align:top}}</style>{cells}", encoding="utf-8")
    chrome(["--no-pdf-header-footer", f"--print-to-pdf={pdf}", hp.as_uri()])
    pix = pymupdf.open(pdf)[0].get_pixmap(dpi=96)
    bad = []
    for i, e in enumerate(used):
        x0, y0 = (i % 10) * 60, (i // 10) * 60
        ink = sum(1 for y in range(y0 + 10, y0 + 50, 3) for x in range(x0 + 10, x0 + 50, 3)
                  if min(pix.pixel(x, y)[:3]) < 235)
        if ink < 5:
            bad.append(e)
    return bad


def publish_pdfs() -> int:
    """Đưa PDF bản in 2 mặt lên GitHub Releases (tag cố định → đường dẫn trên trang chủ không đổi)."""
    files = [OUT / f"{v['name']}{EDITIONS['2mat']['suffix']}.pdf" for v in TAP]
    missing = [f.name for f in files if not f.exists()]
    if missing:
        print("Thiếu PDF, hãy chạy python3 build.py 2mat trước:", *missing)
        return 1
    gh = ["gh", "--repo", REPO, "release"]
    if subprocess.run([*gh, "view", PDF_TAG], capture_output=True).returncode:
        subprocess.run([*gh, "create", PDF_TAG, "--title", "Bản in PDF (A5, in 2 mặt)",
                        "--notes", "6 tập Katie Phonics khổ A5, in 2 mặt, lề gáy đối xứng."], check=True)
    subprocess.run([*gh, "upload", PDF_TAG, *map(str, files), "--clobber"], check=True)
    print(f"Đã đưa {len(files)} PDF lên {PDF_URL}/")
    return 0


def main() -> int:
    if "phathanh" in sys.argv:
        return publish_pdfs()
    check_only = "--check" in sys.argv
    eds = [a for a in sys.argv[1:] if a in EDITIONS] or list(EDITIONS)
    BUILD.mkdir(exist_ok=True)
    OUT.mkdir(exist_ok=True)
    try:
        all_parts = load_parts()
    except DataError as e:
        print(f"LỖI DỮ LIỆU: {e}")
        return 1
    ok = True
    for ek in eds:
        ed = EDITIONS[ek]
        web_built: list[tuple[dict, list[str], list]] = []
        for vol in ed["volumes"]:
            try:
                doc, info, pages, toc = build_volume(vol, ed, all_parts)
            except DataError as e:
                print(f"[{ek}] LỖI: {e}")
                ok = False
                continue
            name = vol["name"] + ed["suffix"]
            hp = BUILD / f"{name}.html"
            hp.write_text(doc, encoding="utf-8")
            print(f"[{ek}]", *info)
            dom = chrome(["--virtual-time-budget=20000", "--dump-dom", hp.as_uri()])
            m = re.search(r'data-overflow="([^"]*)"', dom)
            status = html.unescape(m.group(1)) if m else "?? (không đọc được kết quả kiểm tra)"
            print(f"  Tràn trang: {status}")
            if status != "none":
                ok = False
            if ed.get("web"):
                web_built.append(({**vol, "_parts": [p for p in all_parts if p.num in vol["parts"]]}, pages, toc))
            elif not check_only:
                pdf = OUT / f"{name}.pdf"
                chrome(["--no-pdf-header-footer", "--virtual-time-budget=20000",
                        f"--print-to-pdf={pdf}", hp.as_uri()])
                print(f"  → {pdf.relative_to(ROOT)}")
        if ed.get("web") and not check_only and ok:
            new = tts.generate([it for p in all_parts for it in p.items if isinstance(it, Lesson)])
            print(f"  Phát âm: {new} file mới")
            write_site(ed, web_built)
            print(f"  → {DOCS.relative_to(ROOT)}/ (GitHub Pages)")
    if ok:  # dữ liệu hợp lệ mới kiểm tra emoji
        bad = dropped_emoji()
        print(f"Emoji mất khi in PDF: {' '.join(bad) if bad else 'none'}")
        ok = not bad
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
