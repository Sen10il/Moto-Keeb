"""Print the text of a PDF (pages optional).  usage: pdftext.py file.pdf [first last]"""
import sys, pymupdf
d = pymupdf.open(sys.argv[1])
a, b = (int(sys.argv[2]), int(sys.argv[3])) if len(sys.argv) > 3 else (1, len(d))
for i in range(a - 1, min(b, len(d))):
    print(f"--- page {i + 1}"); print(d[i].get_text())
