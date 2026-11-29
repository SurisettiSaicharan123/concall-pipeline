"""Build samples/demo_transcript.pdf (SYNTHETIC two-column transcript with headers/footers) for offline testing."""
import fitz

TEXT = open("samples/demo_transcript.txt", encoding="utf-8").read().split("\n\n")
doc = fitz.open()
page = None
y = 0
def new_page(n):
    p = doc.new_page()
    p.insert_text((50, 30), "Demo Industries Limited - Q1 FY27 Earnings Conference Call", fontsize=8)
    p.insert_text((260, 820), f"Page {n}", fontsize=8)
    return p
n = 1
page = new_page(n); col = 0; y = 60
for para in TEXT:
    box = fitz.Rect(50 + col * 260, y, 290 + col * 260, 800)
    rc = page.insert_textbox(box, para, fontsize=9)
    used = (800 - y) - rc if rc >= 0 else 740
    y += used + 8
    if rc < 0 or y > 780:
        y = 60
        col += 1
        if col > 1:
            n += 1; page = new_page(n); col = 0
        page.insert_textbox(fitz.Rect(50 + col * 260, y, 290 + col * 260, 800), para, fontsize=9)
        y += 60
doc.save("samples/demo_transcript.pdf")
print("pages:", len(doc))
