import base64
import io
import os
from functools import wraps

from flask import Flask, jsonify, request, send_file

from link_parser import LinkResolutionError, resolve_first_media


app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 32 * 1024
MAX_BASE64_BYTES = 12 * 1024 * 1024


def cors_headers(response):
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization, X-API-Key, X-Requested-With"
    response.headers["Access-Control-Expose-Headers"] = ", ".join(
        [
            "Content-Disposition",
            "Content-Type",
            "X-Doubao-Link-Kind",
            "X-Doubao-Link-Suffix",
            "X-Doubao-API-Version",
            "X-Doubao-API-Output",
        ]
    )
    response.headers["Cache-Control"] = "no-store"
    return response


@app.after_request
def add_cors(response):
    return cors_headers(response)


def json_response(payload, status=200):
    return cors_headers(jsonify(payload)), status


def read_url():
    payload = request.get_json(silent=True) or request.form or {}
    return str(payload.get("url") or payload.get("share_url") or "").strip()


def resolve_media_response(raw_url, api_version=None, output="binary"):
    media = resolve_first_media(raw_url)
    if output == "base64":
        if len(media["data"]) > MAX_BASE64_BYTES:
            return json_response(
                {
                    "ok": False,
                    "error": "该媒体超过 base64 输出限制，请使用默认二进制输出",
                    "code": "base64_size_limit",
                    "max_bytes": MAX_BASE64_BYTES,
                },
                413,
            )
        encoded = base64.b64encode(media["data"]).decode("ascii")
        return json_response(
            {
                "ok": True,
                "api_version": api_version or "v1",
                "kind": media["kind"],
                "mime_type": media["mimetype"],
                "filename": f"doubao-original{media['suffix']}",
                "size_bytes": len(media["data"]),
                "data_base64": encoded,
            }
        )
    response = send_file(
        io.BytesIO(media["data"]),
        mimetype=media["mimetype"],
        as_attachment=True,
        download_name=f"doubao-original{media['suffix']}",
        max_age=0,
    )
    response.headers["X-Doubao-Link-Mode"] = "dedicated-render-resolver"
    response.headers["X-Doubao-Link-Kind"] = media["kind"]
    response.headers["X-Doubao-Link-Suffix"] = media["suffix"].lstrip(".")
    if api_version:
        response.headers["X-Doubao-API-Version"] = api_version
        response.headers["X-Doubao-API-Output"] = "binary"
    return response


@app.get("/")
def index():
    return jsonify(
        {
            "service": "doubao-link-resolver-api",
            "status": "ok",
            "endpoints": ["POST /api/resolve-link", "POST /api/v1/resolve", "GET /api/v1/health"],
        }
    )


@app.get("/openapi.json")
def openapi():
    return send_file(os.path.join(os.path.dirname(__file__), "openapi.json"), mimetype="application/json", max_age=300)


@app.get("/healthz")
@app.get("/api/v1/health")
def health():
    return jsonify(
        {
            "ok": True,
            "service": "doubao-link-resolver-api",
            "api_version": "v1",
            "capabilities": ["doubao_thread_video", "doubao_video_sharing", "doubao_image"],
            "outputs": ["binary", "base64"],
            "limits": {"url_chars": 2048, "base64_bytes": MAX_BASE64_BYTES},
        }
    )


@app.route("/api/resolve-link", methods=["POST"])
def resolve_link():
    raw_url = read_url()
    if not raw_url:
        return json_response({"ok": False, "error": "请先粘贴豆包公开分享链接", "code": "missing_url"}, 400)
    if len(raw_url) > 2048:
        return json_response({"ok": False, "error": "链接超过 2048 个字符", "code": "url_too_long"}, 400)
    try:
        return resolve_media_response(raw_url)
    except LinkResolutionError as error:
        return json_response({"ok": False, "error": str(error), "code": "resolve_failed"}, 422)
    except Exception:
        app.logger.exception("resolver_unexpected_error")
        return json_response({"ok": False, "error": "解析服务暂时不可用，请稍后重试", "code": "internal_error"}, 500)


@app.route("/api/v1/resolve", methods=["POST"])
def resolve_api():
    raw_url = read_url()
    if not raw_url:
        return json_response({"ok": False, "error": "缺少 url 参数", "code": "missing_url"}, 400)
    if len(raw_url) > 2048:
        return json_response({"ok": False, "error": "url 参数超过 2048 个字符", "code": "url_too_long"}, 400)
    payload = request.get_json(silent=True) or request.form or {}
    output = request.args.get("output") or payload.get("output") or payload.get("response_mode") or "binary"
    output = "base64" if str(output).lower() == "base64" else "binary"
    try:
        return resolve_media_response(raw_url, api_version="v1", output=output)
    except LinkResolutionError as error:
        return json_response({"ok": False, "error": str(error), "code": "resolve_failed"}, 422)
    except Exception:
        app.logger.exception("resolver_api_unexpected_error")
        return json_response({"ok": False, "error": "解析服务暂时不可用，请稍后重试", "code": "internal_error"}, 500)


@app.route("/api/<path:resource>", methods=["OPTIONS"])
def api_preflight(resource):
    return ("", 204)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "10000")))
