"""Validation and deterministic comparison of the two upstream contracts."""

from hashlib import sha256
import json


class InputError(ValueError):
    """Invalid input or incompatible product codes."""


def required(values, key, path, check, description):
    field = f"{path}.{key}"
    if key not in values:
        raise InputError(f"{field} zorunludur.")
    value = values[key]
    if not check(value):
        raise InputError(f"{field} için {description} bekleniyor.")
    return value


def nonempty(value):
    return type(value) is str and bool(value.strip())


def count(value):
    return type(value) is int and value >= 0


def positive_count(value):
    return count(value) and value > 0


def region(value):
    return (
        type(value) is list and len(value) == 4
        and all(count(item) for item in value)
        and value[2] > 0 and value[3] > 0
    )


def validate(expected, observed):
    for name, item in (("expected", expected), ("observed", observed)):
        if type(item) is not dict:
            raise InputError(f"{name} bir JSON nesnesi olmalıdır.")
        required(item, "product_code", name, nonempty, "boş olmayan metin")

    if expected["product_code"] != observed["product_code"]:
        raise InputError(
            f"Ürün kodları farklı: beklenen {expected['product_code']}, "
            f"gözlenen {observed['product_code']}. Karşılaştırma durduruldu."
        )

    for name, item in (("expected", expected), ("observed", observed)):
        required(item, "screw_count", name, lambda v: v is None or count(v),
                 "negatif olmayan tam sayı veya null")
        required(item, "label", name, lambda v: v is None or nonempty(v), "boş olmayan metin veya null")
    for key in ("revision", "form_decision"):
        required(expected, key, "expected", lambda v: v is None or nonempty(v), "boş olmayan metin veya null")
    required(observed, "uncertain", "observed", lambda value: type(value) is bool, "true veya false")

    document = required(expected, "evidence", "expected", lambda v: type(v) is dict, "JSON nesnesi")
    for source, location in (("spec", "page"), ("form", "row")):
        item = required(document, source, "expected.evidence", lambda v: type(v) is dict, "JSON nesnesi")
        path = f"expected.evidence.{source}"
        for key in ("file", "quote"):
            required(item, key, path, nonempty, "boş olmayan metin")
        required(item, location, path, positive_count, "pozitif tam sayı")

    photo = required(observed, "evidence", "observed", lambda v: type(v) is dict, "JSON nesnesi")
    required(photo, "image", "observed.evidence", nonempty, "boş olmayan dosya yolu")
    required(photo, "screw_regions", "observed.evidence",
             lambda v: type(v) is list and all(region(box) for box in v), "bölge listesi")
    required(photo, "label_region", "observed.evidence",
             lambda v: v is None or region(v), "[x, y, genişlik, yükseklik] veya null")


def compare(expected, observed):
    validate(expected, observed)
    snapshot = json.dumps([expected, observed], sort_keys=True, ensure_ascii=True, separators=(",", ":"))
    findings = []
    for field in ("screw_count", "label"):
        target, actual = expected[field], observed[field]
        if observed["uncertain"] or target is None or actual is None:
            status = "needs_review"
            message = "Uzman incelemesi gerekli"
        elif target != actual:
            status = "mismatch"
            message = f"Beklenen {target}, gözlenen {actual}"
        else:
            continue
        findings.append({
            "id": field,
            "status": status,
            "expected": target,
            "observed": actual,
            "message": message,
            "form_decision": expected["form_decision"],
        })

    return {
        "comparison_id": sha256(snapshot.encode()).hexdigest(),
        "product_code": expected["product_code"],
        "revision": expected["revision"],
        "expected": {key: expected[key] for key in ("screw_count", "label")},
        "observed": {key: observed[key] for key in ("screw_count", "label", "uncertain")},
        "form_decision": expected["form_decision"],
        "evidence": {**{key: expected["evidence"][key] for key in ("spec", "form")},
                     "photo": observed["evidence"]},
        "findings": findings,
    }
