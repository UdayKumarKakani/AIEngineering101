"""
Create the sample images used for the vision examples (already committed in data/attachments/):

    invoice_A-1042.png      a GST tax invoice for order A-1042
    upi_payment_failed.png  a phone screenshot of a failed UPI payment
    tickets_per_month.png   a chart of support tickets per month, from data/seed.json

Run:  python scripts/make_sample_attachments.py
"""

import json
from collections import Counter
from datetime import datetime
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "attachments"


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    for name in ["Arial Bold.ttf", "DejaVuSans-Bold.ttf"] if bold else ["Arial.ttf", "DejaVuSans.ttf"]:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


def invoice() -> None:
    order = next(o for o in json.loads((ROOT / "data/seed.json").read_text())["orders"] if o["id"] == "A-1042")
    total = order["amount_inr"]
    taxable = round(total / 1.12, 2)  # prices include 12% GST in this example
    gst = round(total - taxable, 2)

    img = Image.new("RGB", (900, 1100), "white")
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, 900, 110], fill="#1f3a5f")
    d.text((40, 30), "ACME RETAIL PVT LTD", font=font(38, True), fill="white")
    d.text((40, 75), "GSTIN 29ABCDE1234F1Z5  |  Koramangala, Bengaluru 560034", font=font(18), fill="white")
    d.text((40, 140), "TAX INVOICE", font=font(30, True), fill="#1f3a5f")
    rows = [
        ("Invoice No:", "INV-2026-01042"),
        ("Invoice Date:", order["created_at"][:10]),
        ("Order ID:", order["id"]),
        ("Payment:", order["payment_method"]),
    ]
    for i, (k, v) in enumerate(rows):
        d.text((40, 200 + i * 36), k, font=font(22, True), fill="black")
        d.text((240, 200 + i * 36), v, font=font(22), fill="black")
    d.line([40, 370, 860, 370], fill="#999", width=2)
    d.text((40, 385), "Item", font=font(22, True), fill="black")
    d.text((520, 385), "Qty", font=font(22, True), fill="black")
    d.text((660, 385), "Amount (Rs)", font=font(22, True), fill="black")
    d.line([40, 420, 860, 420], fill="#999", width=2)
    d.text((40, 440), order["product"], font=font(22), fill="black")
    d.text((530, 440), str(order["quantity"]), font=font(22), fill="black")
    d.text((680, 440), f"{taxable:,.2f}", font=font(22), fill="black")
    for i, (k, v) in enumerate([("Taxable value", taxable), ("IGST @ 12%", gst), ("TOTAL", total)]):
        bold = k == "TOTAL"
        d.text((440, 540 + i * 44), k, font=font(24 if bold else 22, bold), fill="black")
        d.text((680, 540 + i * 44), f"{v:,.2f}", font=font(24 if bold else 22, bold), fill="black")
    d.text(
        (40, 1020),
        "This is a computer-generated invoice. Thank you for shopping with Acme!",
        font=font(18),
        fill="#555",
    )
    img.save(OUT / "invoice_A-1042.png")


def upi_error() -> None:
    img = Image.new("RGB", (540, 960), "#f4f6fb")
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, 540, 70], fill="#2d2d6e")
    d.text((24, 22), "Pay to Acme Retail", font=font(24, True), fill="white")
    d.ellipse([220, 160, 320, 260], fill="#d93025")
    d.text((256, 180), "!", font=font(56, True), fill="white")
    d.text((140, 300), "Payment Failed", font=font(34, True), fill="#d93025")
    d.text((70, 370), "Rs 2,113.00 for order A-1042", font=font(24), fill="black")
    d.text((40, 440), "Error U30: Transaction declined by", font=font(22), fill="#333")
    d.text((40, 472), "remitter bank. Amount debited will", font=font(22), fill="#333")
    d.text((40, 504), "be reversed within 3-5 working days.", font=font(22), fill="#333")
    d.text((40, 580), "UPI Ref No: 612345678901", font=font(20), fill="#555")
    d.text((40, 612), "15 Oct 2026, 08:42 PM", font=font(20), fill="#555")
    d.rounded_rectangle([40, 820, 500, 890], radius=16, fill="#2d2d6e")
    d.text((200, 840), "Try again", font=font(26, True), fill="white")
    img.save(OUT / "upi_payment_failed.png")


def tickets_chart() -> None:
    tickets = json.loads((ROOT / "data/seed.json").read_text())["tickets"]
    weeks = Counter(datetime.fromisoformat(t["created_at"]).strftime("%Y-%m") for t in tickets)
    months = sorted(weeks)
    fig, ax = plt.subplots(figsize=(8, 4.5), dpi=110)
    ax.bar(months, [weeks[m] for m in months], color="#1f3a5f")
    ax.set_title("Acme support tickets per month (2026)")
    ax.set_xlabel("Month")
    ax.set_ylabel("Tickets")
    for i, m in enumerate(months):
        ax.text(i, weeks[m] + 0.5, str(weeks[m]), ha="center", fontsize=9)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(OUT / "tickets_per_month.png")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    invoice()
    upi_error()
    tickets_chart()
    print("Wrote", ", ".join(p.name for p in sorted(OUT.glob("*.png"))))
