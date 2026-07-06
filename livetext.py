import logging
import math
import multiprocessing as mp
import platform
from pathlib import Path

import Cocoa
import objc
import Vision
from PyObjCTools import AppHelper

from common import LOCALE_TO_LANG_CODE, BoundingBox, Point, Textbox

Vision  # to silence unused import warning

log = logging.getLogger(__name__)

livetext_supported = int(platform.mac_ver()[0].split(".")[0]) >= 13  # macOS Ventura or later
supported_languages_livetext: list[str] = []
if livetext_supported:
    app_info = Cocoa.NSBundle.mainBundle().infoDictionary()
    app_info["LSBackgroundOnly"] = "1"
    objc.registerMetaDataForSelector(
        b"VKCImageAnalyzer",
        b"processRequest:progressHandler:completionHandler:",
        {
            "arguments": {
                3: {
                    "callable": {
                        "retval": {"type": b"v"},
                        "arguments": {
                            0: {"type": b"^v"},
                            1: {"type": b"d"},
                        },
                    }
                },
                4: {
                    "callable": {
                        "retval": {"type": b"v"},
                        "arguments": {
                            0: {"type": b"^v"},
                            1: {"type": b"@"},
                            2: {"type": b"@"},
                        },
                    }
                },
            }
        },
    )
    VKCImageAnalyzer = objc.lookUpClass("VKCImageAnalyzer")
    VKCImageAnalyzerRequest = objc.lookUpClass("VKCImageAnalyzerRequest")
    with objc.autorelease_pool():
        for locale in VKCImageAnalyzer.supportedRecognitionLanguages():
            if locale in LOCALE_TO_LANG_CODE:
                supported_languages_livetext.append(LOCALE_TO_LANG_CODE[locale])
            else:
                log.debug("Locale '%s' not mapped to any language code.", locale)


def _ocr_child_main(
    q: mp.Queue, image_file: Path, width: int, height: int, locales: list[str]
):
    result = None

    def _process_handler(analysis, error):
        nonlocal result
        lines: list[Textbox] = []
        response_lines = analysis.allLines()
        if response_lines:
            for line in response_lines:
                pts = []
                quad = line.quad()
                pts.append((quad.topLeft().x * width, quad.topLeft().y * height))
                pts.append((quad.topRight().x * width, quad.topRight().y * height))
                pts.append((quad.bottomRight().x * width, quad.bottomRight().y * height))
                pts.append((quad.bottomLeft().x * width, quad.bottomLeft().y * height))
                cx = sum(p[0] for p in pts) / 4.0
                cy = sum(p[1] for p in pts) / 4.0

                pts.sort(key=lambda p: math.atan2(p[1] - cy, p[0] - cx))

                ideal_ul_angle = -3 * math.pi / 4
                min_diff = float("inf")
                ul_index = -1
                for i, p in enumerate(pts):
                    angle = math.atan2(p[1] - cy, p[0] - cx)
                    diff = abs(angle - ideal_ul_angle)
                    if diff > math.pi:
                        diff = abs(diff - 2 * math.pi)
                    if diff < min_diff:
                        min_diff = diff
                        ul_index = i
                ul = Point(int(pts[ul_index][0]), int(pts[ul_index][1]))
                ur = Point(int(pts[(ul_index + 1) % 4][0]), int(pts[(ul_index + 1) % 4][1]))
                lr = Point(int(pts[(ul_index + 2) % 4][0]), int(pts[(ul_index + 2) % 4][1]))
                ll = Point(int(pts[(ul_index + 3) % 4][0]), int(pts[(ul_index + 3) % 4][1]))
                bb = BoundingBox(ul, ur, ll, lr)
                is_vert = line.layoutDirection() == 5
                lines.append(
                    Textbox(
                        line.string(),
                        bb,
                        100,
                        is_vert,
                    )
                )
        AppHelper.stopEventLoop()
        result = lines

    with objc.autorelease_pool():
        analyzer = VKCImageAnalyzer.alloc().init()
        nsimg = Cocoa.NSImage.alloc().initWithContentsOfFile_(image_file.as_posix())
        req = VKCImageAnalyzerRequest.alloc().initWithImage_requestType_(
            nsimg,
            1,  # VKAnalysisTypeText
        )
        req.setLocales_(locales)
        analyzer.processRequest_progressHandler_completionHandler_(
            req, lambda progress: None, _process_handler
        )
        AppHelper.runConsoleEventLoop()

    if result is None:
        raise RuntimeError("VKCImageAnalyzerRequest returned no result")

    q.put(result)


def ocr_image(
    image_file: Path, width: int, height: int, locales: list[str]
) -> list[Textbox]:
    """OCR a single image file using macOS Live Text."""
    if not livetext_supported:
        raise RuntimeError("Live Text OCR requires macOS 13 (Ventura) or later")

    mp.set_start_method("spawn", force=True)
    q: mp.Queue = mp.Queue()
    p = mp.Process(
        target=_ocr_child_main,
        args=(q, image_file, width, height, locales),
    )
    p.start()
    p.join(30)
    if p.is_alive():
        p.terminate()
        p.join()
        raise RuntimeError("Live Text OCR timed out")

    if q.empty():
        raise RuntimeError("Live Text OCR failed")

    return q.get()
