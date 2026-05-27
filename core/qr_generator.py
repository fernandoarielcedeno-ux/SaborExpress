import io
import sys
from pathlib import Path
import qrcode

sys.path.append(str(Path(__file__).resolve().parent.parent))
import config


def build_chat_url(base_url: str, qr_token: str) -> str:
    base_url = base_url.rstrip("/")
    return f"{base_url}/Chat_Cliente?mesa={qr_token}"


def generate_qr_png(data: str) -> bytes:
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=4,
    )
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#1f3d2b", back_color="white")
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    return buffer.getvalue()


def save_qr_for_table(base_url: str, qr_token: str, label: str) -> Path:
    url = build_chat_url(base_url, qr_token)
    png = generate_qr_png(url)
    safe_label = label.lower().replace(" ", "_")
    out_path = config.ASSETS_DIR / f"qr_{safe_label}.png"
    with open(out_path, "wb") as f:
        f.write(png)
    return out_path
