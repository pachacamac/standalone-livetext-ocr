import math
from typing import NamedTuple


class Point(NamedTuple):
    x: int
    y: int


def distance(p1: Point, p2: Point) -> float:
    return math.sqrt((p1.x - p2.x) ** 2 + (p1.y - p2.y) ** 2)


class BoundingBox(NamedTuple):
    ul: Point
    ur: Point
    ll: Point
    lr: Point

    def true_width(self) -> float:
        return (distance(self.ul, self.ur) + distance(self.ll, self.lr)) / 2.0

    def true_height(self) -> float:
        return (distance(self.ul, self.ll) + distance(self.ur, self.lr)) / 2.0

    def angle(self) -> float:
        delta_x = self.ur.x - self.ul.x
        delta_y = self.ur.y - self.ul.y
        return math.atan2(delta_y, delta_x)


class Textbox(NamedTuple):
    text: str
    bb: BoundingBox
    confidence: int
    is_vertical: bool


LANG_CODE_TO_LOCALE = {
    "eng": "en-US",
    "fra": "fr-FR",
    "ita": "it-IT",
    "deu": "de-DE",
    "spa": "es-ES",
    "por": "pt-BR",
    "chi_sim": "zh-Hans",
    "chi_tra": "zh-Hant",
    "yue_sim": "yue-Hans",
    "yue_tra": "yue-Hant",
    "kor": "ko-KR",
    "jpn": "ja-JP",
    "rus": "ru-RU",
    "ukr": "uk-UA",
    "tha": "th-TH",
    "vie": "vi-VT",
    "ara": "ar-SA",
    "ars": "ars-SA",
    "tur": "tr-TR",
    "ind": "id-ID",
    "ces": "cs-CZ",
    "dan": "da-DK",
    "nld": "nl-NL",
    "nor": "no-NO",
    "nno": "nn-NO",
    "nob": "nb-NO",
    "msa": "ms-MY",
    "pol": "pl-PL",
    "ron": "ro-RO",
    "swe": "sv-SE",
}

LOCALE_TO_LANG_CODE = {v: k for k, v in LANG_CODE_TO_LOCALE.items()}


def lang_codes_to_locales(languages: list[str]) -> list[str]:
    return [LANG_CODE_TO_LOCALE.get(lang, lang) for lang in languages]
