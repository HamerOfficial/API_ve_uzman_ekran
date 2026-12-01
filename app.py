"""Local HTTP API and expert review screen. Python 3.10+, standard library only."""

import argparse
from datetime import datetime, timezone
import json
import mimetypes
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import parse_qs
from wsgiref.simple_server import make_server

from comparison import InputError, compare, count, nonempty


ROOT = Path(__file__).resolve().parent
CASES = {
    key: (ROOT / "examples" / key / "expected.json", ROOT / "examples" / key / "observed.json")
    for key in ("hatali", "dogru")
}
STATIC = {
    "/": ("index.html", "text/html"),
    "/app.js": ("app.js", "text/javascript"),
    "/style.css": ("style.css", "text/css"),
}
IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif", "image/bmp", "image/avif"}


def parse_json(raw):
    def invalid_constant(value):
        raise InputError(f"{value} geçerli bir JSON değeri değildir.")

    try:
        return json.loads(raw, parse_constant=invalid_constant)
    except InputError:
        raise
    except (ValueError, RecursionError) as error:
        raise InputError("Geçerli bir JSON belgesi bekleniyor.") from error


def read_input(path):
    try:
        return parse_json(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, InputError) as error:
        raise InputError(f"{path.name} okunamadı: {error}") from error


def read_request(environ):
    if environ.get("CONTENT_TYPE", "").split(";")[0].strip() != "application/json":
        raise InputError("Content-Type application/json olmalıdır.")
    try:
        length = int(environ.get("CONTENT_LENGTH", ""))
    except ValueError:
        raise InputError("Geçerli gövde uzunluğu gerekli.") from None
    if not 0 < length <= 1_048_576:
        raise InputError("JSON gövdesi en fazla 1 MiB olabilir ve boş olamaz.")
    values = parse_json(environ["wsgi.input"].read(length))
    if type(values) is not dict:
        raise InputError("İstek gövdesi bir JSON nesnesi olmalıdır.")
    return values


def decisions_for(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    if type(data) is not dict or any(type(items) is not dict for items in data.values()):
        raise ValueError("Geçersiz inceleme kaydı.")
    return data


def save_decision(path, comparison, body):
    if body.get("comparison_id") != comparison["comparison_id"]:
        raise InputError("Girdi çifti değişti. Sayfayı yenileyip bulguyu tekrar inceleyin.")
    finding = next((item for item in comparison["findings"] if item["id"] == body.get("finding_id")), None)
    if finding is None:
        raise InputError("İncelenecek bulgu bulunamadı.")
    action = body.get("action")
    if action not in ("approve", "reject", "correct"):
        raise InputError("Geçerli bir uzman işlemi seçin.")
    record = {
        "product_code": comparison["product_code"],
        "finding_id": finding["id"],
        "original_observed": finding["observed"],
        "action": action,
        "reviewed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    if action == "correct":
        value = body.get("corrected_observed")
        validator = count if finding["id"] == "screw_count" else nonempty
        if not validator(value):
            raise InputError("Vida sayısı negatif olmayan tam sayı, etiket boş olmayan metin olmalıdır.")
        record["corrected_observed"] = value

    data = decisions_for(path)
    data.setdefault(comparison["comparison_id"], {})[finding["id"]] = record
    temp = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as handle:
            temp = Path(handle.name)
            json.dump(data, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        temp.replace(path)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
    return record


def create_app(cases=None, review_path=None, *, image_root=None):
    demo = cases is None
    cases = CASES if demo else cases
    review_path = ROOT / "review_decisions.json" if review_path is None else review_path
    default_case = next(iter(cases))

    def app(environ, start_response):
        def respond(status, payload, content_type="application/json; charset=utf-8"):
            if not isinstance(payload, bytes):
                payload = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            start_response(status, [
                ("Content-Type", content_type),
                ("Content-Length", str(len(payload))),
                ("Cache-Control", "no-store"),
                ("X-Content-Type-Options", "nosniff"),
                ("Content-Security-Policy",
                 "default-src 'self'; style-src 'self' 'unsafe-inline'; object-src 'none'; frame-ancestors 'none'"),
            ])
            return [payload]

        method, route = environ["REQUEST_METHOD"], environ["PATH_INFO"]
        try:
            if method == "GET" and route in STATIC:
                filename, mime = STATIC[route]
                content = (ROOT / "web" / filename).read_bytes()
                return respond("200 OK", content, mime + "; charset=utf-8")
            if method == "GET" and route == "/api/cases":
                return respond("200 OK", {"cases": list(cases), "demo": demo})
            if method == "POST" and route == "/api/compare":
                body = read_request(environ)
                return respond("200 OK", compare(body.get("expected"), body.get("observed")))

            if (method, route) not in {("GET", "/api/case"), ("GET", "/api/image"),
                                       ("POST", "/api/review")}:
                return respond("404 Not Found", {"error": "Adres bulunamadı."})
            case = parse_qs(environ.get("QUERY_STRING", "")).get("case", [default_case])[0]
            if case not in cases:
                return respond("404 Not Found", {"error": "Örnek bulunamadı."})

            expected_path, observed_path = cases[case]
            result = compare(read_input(expected_path), read_input(observed_path))
            if route == "/api/image":
                base = observed_path.parent if image_root is None else image_root
                photo = base / result["evidence"]["photo"]["image"]
                mime = mimetypes.guess_type(photo)[0]
                if mime not in IMAGE_TYPES or not photo.is_file():
                    return respond("404 Not Found", {"error": "Desteklenen görsel dosyası bulunamadı."})
                return respond("200 OK", photo.read_bytes(), mime)
            if route == "/api/review":
                return respond("200 OK", save_decision(review_path, result, read_request(environ)))

            result["reviews"] = decisions_for(review_path).get(result["comparison_id"], {})
            return respond("200 OK", result)
        except InputError as error:
            return respond("400 Bad Request", {"error": str(error)})
        except (OSError, ValueError, RecursionError):
            return respond("500 Internal Server Error", {"error": "Yerel dosya okunamadı veya yazılamadı."})

    return app


def main():
    parser = argparse.ArgumentParser(description="Montaj kalite inceleme demosu")
    parser.add_argument("--expected", type=Path)
    parser.add_argument("--observed", type=Path)
    parser.add_argument("--image-root", type=Path, help="Göreli fotoğraf yollarının başlangıç dizini")
    parser.add_argument("--reviews", type=Path, help="Uzman karar dosyasının yolu")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=3000)
    args = parser.parse_args()
    if (args.expected is None) != (args.observed is None):
        parser.error("--expected ve --observed birlikte verilmelidir.")
    custom = {"dosya": (args.expected, args.observed)} if args.expected else None
    app = create_app(custom, args.reviews, image_root=args.image_root)
    with make_server(args.host, args.port, app) as server:
        print(f"Montaj kalite inceleme: http://{args.host}:{args.port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
