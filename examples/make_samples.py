"""Make the demo documents in examples/samples/. Every name, company, address and number in
them is INVENTED -- use them to try the anonymizer, for screenshots and for tests.

    python examples/make_samples.py
"""

from pathlib import Path

import fitz

OUT = Path(__file__).parent / "samples"
JP = "japan"          # PyMuPDF's built-in Japanese font
ACCENT = (0.31, 0.27, 0.9)


def page_with(doc, lines, title=None, font="helv", size=10.5):
    page = doc.new_page(width=595, height=842)
    y = 70
    if title:
        page.insert_text((60, y), title, fontsize=16, fontname=font)
        page.draw_line((60, y + 8), (535, y + 8), color=ACCENT, width=1.2)
        y += 36
    for ln in lines:
        if ln.startswith("## "):
            y += 6
            page.insert_text((60, y), ln[3:], fontsize=12, fontname=font)
            y += 20
            continue
        page.insert_text((60, y), ln, fontsize=size, fontname=font)
        y += size * 1.75
    return page


def support_case():
    d = fitz.open()
    page_with(d, [
        "Case No. CS-2026-0417                                     Date: 14 April 2026",
        "",
        "Customer: Ms. Laura Chen (Age: 38)",
        "          27 Maple Avenue, Springfield 62704",
        "          TEL: +1 217 555 0142    laura.chen@example-mail.test",
        "Account:  Riverside Property Management Co., Ltd. (landlord, 12 units)",
        "Product:  water purifier AP-220, serial 22A-004512, bought 3 March 2025",
        "",
        "## 1. What the customer reported",
        "Ms. Chen says the filter light stays red after a filter change. Her neighbour,",
        "Mr. Daniel Hartley, has the same model and the same problem since March.",
        "Laura Chen asked for a visit before 20 April; she works from home on Fridays.",
        "",
        "## 2. What we did",
        "- Remote check: the filter counter was not reset (firmware 2.1.4).",
        "- Visit booked: Friday 18 April, 10:00-12:00, technician Tom Becker.",
        "",
        "## 3. Follow-up",
        "Riverside Property Management Co., Ltd. wants the same check for all 12 units;",
        "contact Priya Nair, facilities manager, on +1 217 555 0199.",
        "",
        "Case owner: Sofia Marquez, Brightwave Home Appliances Inc. (s.marquez@brightwave.test)",
    ], title="Customer Support Case")
    return d


JA_LINES = [
    "2026年4月14日",
    "サンプル商事株式会社　総務部",
    "山田 太郎 様",
    "〒105-0022 東京都港区海岸1-2-3 サンプルビル5階",
    "電話: 03-1234-5678　FAX: 03-1234-5679",
    "",
    "## 件名：空調設備 点検結果のご報告",
    "貴社 本社ビル（4階会議室）の空調機（型式 AC-560X）について、",
    "下記のとおり点検結果をご報告いたします。",
    "",
    "## 1. 状況",
    "ご担当の佐藤 健一 様（45歳）より、冷房が効きにくいとのご連絡がありました。",
    "当日は鈴木 次郎 様にお立会いいただき、室外機を点検しました。",
    "",
    "## 2. 原因",
    "室外機の熱交換器に汚れが付着し、冷媒の圧力が低下していました。",
    "",
    "## 3. 処置",
    "熱交換器を洗浄し、冷媒を補充しました。運転は正常に戻っています。",
    "",
    "担当：架空設備株式会社 サービス課　高橋 美咲",
    "（takahashi@kakuu-setsubi.test　携帯 090-8765-4321）",
]


def japanese_report():
    d = fitz.open()
    page_with(d, JA_LINES, title="空調設備 点検報告書", font=JP, size=10.5)
    return d


def maritime_report():
    """For the maritime profile (TEXTANON_PROFILE=maritime): ships, hull numbers, shipyards."""
    d = fitz.open()
    page_with(d, [
        "Report No. SR-2026-0233                                   Date: 2 March 2026",
        "",
        "To:   Example Shipping Co., Ltd.  -  Technical Department",
        "Attn: Mr. Daniel Hartley, Technical Superintendent",
        "      4-5-6 Harbor Street, Kobe 650-0042, Japan",
        "      TEL: +81 78 555 0142   d.hartley@example-shipping.test",
        "",
        "Vessel: M/V OCEAN BREEZE (IMO 9876543), built by Sample Shipyard Co., Ltd., S.NO. 1234",
        "Master: Capt. Elena Petrova     Chief Engineer: Peter Novak (Age: 52)",
        "",
        "## Findings",
        "The level gauge of No.3 ballast tank (model LG-3500) read about 40% low.",
        "Peter Novak confirmed that the sensor cable was cut near the cable gland.",
        "The cable was replaced; the reading now agrees with the sounding within 1%.",
        "",
        "Service engineer: Kenji Morimoto, Sample Marine Instruments (k.morimoto@sample-marine.test)",
    ], title="Service Report - Tank Level Gauge")
    return d


def scanned(doc):
    """The same pages as pictures only (no text layer), slightly grey: like a scan."""
    out = fitz.open()
    for page in doc:
        pix = page.get_pixmap(dpi=150, colorspace=fitz.csGRAY)
        p = out.new_page(width=page.rect.width, height=page.rect.height)
        p.insert_image(p.rect, pixmap=pix)
    return out


EML = """From: Sofia Marquez <s.marquez@brightwave.test>
To: Laura Chen <laura.chen@example-mail.test>
Cc: Tom Becker <t.becker@brightwave.test>
Subject: Your water purifier - visit on Friday 18 April
Date: Tue, 14 Apr 2026 16:20:00 +0900
Content-Type: text/plain; charset=utf-8

Dear Ms. Chen,

Thank you for your call this morning. As agreed, our technician Tom Becker will visit
you at 27 Maple Avenue on Friday 18 April between 10:00 and 12:00.

Riverside Property Management Co., Ltd. asked us to check the other units too; Priya Nair
will let us know which ones. If anything changes, call me on +1 217 555 0100.

Best regards,
Sofia Marquez
Customer Care, Brightwave Home Appliances Inc.
"""


def main():
    OUT.mkdir(exist_ok=True)
    support_case().save(OUT / "support_case_Laura Chen_Brightwave.pdf")
    ja = japanese_report()
    ja.save(OUT / "点検報告書_サンプル商事_山田様.pdf")
    scanned(ja).save(OUT / "scan_点検報告書_サンプル商事.pdf")
    maritime_report().save(OUT / "maritime_service_report_OCEAN BREEZE.pdf")
    (OUT / "mail_Laura Chen_visit.eml").write_text(EML, "utf-8")
    print("\n".join(sorted(p.name for p in OUT.iterdir())))


if __name__ == "__main__":
    main()
