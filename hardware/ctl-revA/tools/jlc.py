"""Search the JLCPCB/LCSC parts catalogue.  usage: jlc.py "keyword" [n]"""
import json, sys, urllib.request
URL = "https://jlcpcb.com/api/overseas-pcb-order/v1/shoppingCart/smtGood/selectSmtComponentList"
def search(kw, n=8):
    body = json.dumps({"keyword": kw, "currentPage": 1, "pageSize": n}).encode()
    req = urllib.request.Request(URL, body, {"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"})
    import time
    for i in range(5):
        try:
            d = json.load(urllib.request.urlopen(req, timeout=40))
            break
        except OSError:
            time.sleep(3 * (i + 1))
    else:
        raise
    return (d.get("data") or {}).get("componentPageInfo", {}).get("list") or []
if __name__ == "__main__":
    for c in search(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 8):
        p = c.get("componentPrices") or [{}]
        print(f'{c.get("componentCode"):>9} {c.get("componentModelEn","")[:28]:28} {c.get("componentSpecificationEn","")[:22]:22} '
              f'stock={c.get("stockCount"):>7} {c.get("componentLibraryType"):8} ${p[0].get("productPrice","?")} '
              f'{(c.get("noBuyReason") or "")[:30]} | {(c.get("describe") or "")[:70]}')


def datasheet(code):
    """Download the LCSC datasheet for a C-number into ~/dl-untrusted/ds/ and return the path."""
    import os
    c = [x for x in search(code, 3) if x.get("componentCode") == code][0]
    d = os.path.expanduser("~/dl-untrusted/ds")
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, f"{code}.pdf")
    if not os.path.exists(path):
        req = urllib.request.Request(c["dataManualFileAccessIdUrl"], headers={"User-Agent": "Mozilla/5.0"})
        open(path, "wb").write(urllib.request.urlopen(req, timeout=120).read())
    return path


def basic(kw, n=30):
    """First JLC *basic* part matching kw (no extended-part loading fee), else None."""
    for c in search(kw, n):
        if c.get("componentLibraryType") == "base" and (c.get("stockCount") or 0) > 1000:
            return c
    return None
