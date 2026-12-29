#!/usr/bin/env python3
"""Неразрывные пробелы в текстах страниц.

    tool/typo.py            поправить все *.html в корне сайта
    tool/typo.py --check    только показать, где правки нужны

Запускайте после правки текстов. Ставит &nbsp;:
- после слов из одной-двух русских букв (в, на, с, и, не, по, от ...), чтобы
  предлог не оставался в конце строки;
- перед тире и стрелкой;
- между числом и следующим словом (17 мм, 5 В, 100 метров, 14 дней) и вокруг ×;
- в «iOS 17» и «Android 8.0».
Трогает только текст внутри <body>, теги и атрибуты не меняет. Повторный
запуск ничего не меняет.
"""
import glob
import os
import re
import sys

SITE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NB = "&nbsp;"
INLINE = re.compile(r"<(a|b|i|em|strong|span)[\s>]")


def fix(text, glue_end):
    text = re.sub(r" (?=[—→])", NB, text)
    text = re.sub(r"(?<=×) | (?=×)", NB, text)
    # число и слово за ним, но не союз или предлог: «8.0 и новее», «от 1 до 10»
    text = re.sub(r"(?<=\d) (?!(?:и|а|в|к|у|о|до|на|по|из|от|не|но|за|или)\b)(?=[A-Za-zА-Яа-яЁё])", NB, text)
    text = re.sub(r"\b(iOS|Android) (?=\d)", r"\1" + NB, text)
    # единица после числа (5 В, 3 г) вперёд не приклеивается
    short = r"(?<![\w-])(?<!\d&nbsp;)([А-Яа-яЁё]{1,2}) "
    text = re.sub(short + r"(?=\S)", r"\1" + NB, text)
    if glue_end:  # «на <a>странице</a>»: слово перед строчным тегом
        text = re.sub(short + r"$", r"\1" + NB, text)
    return text


def page(html):
    head, sep, body = html.partition("<body>")
    parts = re.split(r"(<[^>]+>)", body)
    for i in range(0, len(parts), 2):
        nxt = parts[i + 1] if i + 1 < len(parts) else ""
        parts[i] = fix(parts[i], bool(INLINE.match(nxt)))
    return head + sep + "".join(parts)


def main():
    check = "--check" in sys.argv
    dirty = 0
    for path in sorted(glob.glob(os.path.join(SITE, "*.html"))):
        with open(path, encoding="utf-8") as f:
            old = f.read()
        new = page(old)
        if new != old:
            dirty += 1
            print(("нужны правки: " if check else "поправлен: ") + os.path.basename(path))
            if not check:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(new)
    sys.exit(1 if check and dirty else 0)


if __name__ == "__main__":
    main()
