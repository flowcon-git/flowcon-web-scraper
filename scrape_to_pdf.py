import requests
from bs4 import BeautifulSoup, NavigableString
from fpdf import FPDF
import urllib3
import re
from datetime import datetime

urllib3.disable_warnings()

BASE_URL = "https://www.blitzschutz.at"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
}


def get_all_links(base_url):
    r = requests.get(base_url, verify=False, headers=HEADERS, timeout=15)
    soup = BeautifulSoup(r.text, "html.parser")

    nav = soup.find("ul", class_=re.compile(r"main-nav"))
    if not nav:
        nav = soup

    ordered = []
    seen = set()
    for a in nav.find_all("a", href=True):
        href = a["href"].split("#")[0].split("?")[0].rstrip("/")
        if not href:
            continue
        if href.startswith("/"):
            href = base_url + href
        if "blitzschutz.at" in href and "mailto:" not in href and "tel:" not in href:
            if not any(ext in href for ext in [".jpg", ".png", ".pdf", ".css", ".js"]):
                if href not in seen:
                    seen.add(href)
                    ordered.append(href)

    return ordered


def extract_text(url):
    r = requests.get(url, verify=False, headers=HEADERS, timeout=15)
    soup = BeautifulSoup(r.text, "html.parser")

    title_tag = soup.find("title")
    page_title = title_tag.get_text(strip=True) if title_tag else url

    for tag in soup.find_all(["script", "style", "nav", "header", "footer", "noscript"]):
        tag.decompose()

    content_area = (
        soup.find("main")
        or soup.find("article")
        or soup.find("div", {"id": "content"})
        or soup.find("div", {"class": re.compile(r"content|main|page", re.I)})
        or soup.body
    )

    if not content_area:
        return page_title, []

    blocks = []
    seen = set()

    for element in content_area.find_all(
        ["h1", "h2", "h3", "h4", "p", "li", "td", "span", "div", "blockquote"]
    ):
        if element.find_all(["h1", "h2", "h3", "h4", "p", "li", "td", "blockquote"]):
            continue

        text = element.get_text(" ", strip=True)
        text = re.sub(r"\s+", " ", text)

        if len(text) < 3 or text in seen:
            continue
        seen.add(text)

        tag_name = element.name
        if tag_name in ("h1", "h2", "h3", "h4"):
            blocks.append(("heading", tag_name, text))
        elif tag_name == "li":
            blocks.append(("list", None, f"  •  {text}"))
        else:
            blocks.append(("text", None, text))

    return page_title, blocks


class PDF(FPDF):
    def __init__(self):
        super().__init__()
        self.add_font("DejaVu", "", "fonts/DejaVuSans.ttf")
        self.add_font("DejaVu", "B", "fonts/DejaVuSans-Bold.ttf")

    def page_header(self):
        self.set_font("DejaVu", "B", 8)
        self.set_text_color(150, 150, 150)
        self.cell(0, 6, "blitzschutz.at — Website-Inhalte", align="R", new_x="LMARGIN", new_y="NEXT")
        self.ln(2)

    def footer(self):
        self.set_y(-15)
        self.set_font("DejaVu", "", 8)
        self.set_text_color(150, 150, 150)
        self.cell(0, 10, f"Seite {self.page_no()}", align="C")


def render_content_page(pdf, url, title, blocks):
    pdf.add_page()
    anchor = url.replace(BASE_URL, "").strip("/") or "startseite"
    pdf.set_font("DejaVu", "", 1)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(0, 0, anchor, new_x="LMARGIN", new_y="NEXT", link="")
    dest_name = f"page_{anchor}"
    pdf.add_page = pdf.add_page  # keep reference
    page_num = pdf.page

    pdf.set_font("DejaVu", "", 9)
    pdf.set_text_color(100, 100, 100)
    pdf.cell(0, 6, url, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)

    pdf.set_font("DejaVu", "B", 20)
    pdf.set_text_color(0, 0, 0)
    pdf.multi_cell(0, 10, title)
    pdf.ln(3)

    pdf.set_draw_color(200, 200, 200)
    pdf.line(pdf.l_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
    pdf.ln(5)

    if not blocks:
        pdf.set_font("DejaVu", "", 11)
        pdf.set_text_color(150, 150, 150)
        pdf.cell(0, 8, "(Kein Textinhalt gefunden)", new_x="LMARGIN", new_y="NEXT")
        return page_num

    for block_type, tag, text in blocks:
        if block_type == "heading":
            sizes = {"h1": 16, "h2": 14, "h3": 12, "h4": 11}
            pdf.ln(4)
            pdf.set_font("DejaVu", "B", sizes.get(tag, 11))
            pdf.set_text_color(30, 30, 30)
            pdf.multi_cell(0, 7, text)
            pdf.ln(2)
        elif block_type == "list":
            pdf.set_font("DejaVu", "", 10)
            pdf.set_text_color(50, 50, 50)
            pdf.multi_cell(0, 6, text)
            pdf.ln(1)
        else:
            pdf.set_font("DejaVu", "", 10)
            pdf.set_text_color(50, 50, 50)
            pdf.multi_cell(0, 6, text)
            pdf.ln(3)

    return page_num


def build_pdf(pages, output_path):
    pdf = PDF()
    pdf.set_auto_page_break(auto=True, margin=20)

    # Titelseite
    pdf.add_page()
    pdf.ln(60)
    pdf.set_font("DejaVu", "B", 28)
    pdf.set_text_color(0, 0, 0)
    pdf.cell(0, 15, "blitzschutz.at", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(5)
    pdf.set_font("DejaVu", "", 14)
    pdf.set_text_color(100, 100, 100)
    pdf.cell(0, 10, "Website-Inhalte aller Unterseiten", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(10)
    pdf.set_font("DejaVu", "", 11)
    pdf.cell(0, 8, f"Erstellt am: {datetime.now().strftime('%d.%m.%Y')}", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 8, f"Anzahl Seiten: {len(pages)}", align="C", new_x="LMARGIN", new_y="NEXT")

    # Erst alle Inhaltsseiten rendern, um Seitenzahlen zu sammeln
    page_numbers = []
    for url, title, blocks in pages:
        page_num = render_content_page(pdf, url, title, blocks)
        page_numbers.append(page_num)

    # Inhaltsverzeichnis einfügen nach Titelseite (Seite 2)
    toc_page = pdf.add_page()
    pdf.page = 2
    pdf.pages[2] = pdf.pages.pop(pdf.page_no())

    # Einfacher Ansatz: PDF nochmal bauen mit bekannten Seitenzahlen
    # fpdf2 hat keine einfache Möglichkeit Seiten umzusortieren,
    # daher bauen wir das PDF in zwei Durchgängen

    # Durchgang 2: finales PDF mit korrektem Inhaltsverzeichnis
    pdf2 = PDF()
    pdf2.set_auto_page_break(auto=True, margin=20)

    # Titelseite
    pdf2.add_page()
    pdf2.ln(60)
    pdf2.set_font("DejaVu", "B", 28)
    pdf2.set_text_color(0, 0, 0)
    pdf2.cell(0, 15, "blitzschutz.at", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf2.ln(5)
    pdf2.set_font("DejaVu", "", 14)
    pdf2.set_text_color(100, 100, 100)
    pdf2.cell(0, 10, "Website-Inhalte aller Unterseiten", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf2.ln(10)
    pdf2.set_font("DejaVu", "", 11)
    pdf2.cell(0, 8, f"Erstellt am: {datetime.now().strftime('%d.%m.%Y')}", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf2.cell(0, 8, f"Anzahl Seiten: {len(pages)}", align="C", new_x="LMARGIN", new_y="NEXT")

    # Inhaltsverzeichnis mit Links
    pdf2.add_page()
    pdf2.set_font("DejaVu", "B", 18)
    pdf2.set_text_color(0, 0, 0)
    pdf2.cell(0, 12, "Inhaltsverzeichnis", new_x="LMARGIN", new_y="NEXT")
    pdf2.ln(5)

    toc_offset = 2
    content_start = toc_offset + 1

    # Vorberechnung: wie viele Seiten braucht jede Unterseite
    page_counts = []
    for i in range(len(pages)):
        start = page_numbers[i]
        if i + 1 < len(pages):
            end = page_numbers[i + 1]
        else:
            end = pdf.page_no() + 1
        page_counts.append(end - start)

    running_page = content_start
    for i, (url, title, _) in enumerate(pages):
        path = url.replace(BASE_URL, "") or "/ (Startseite)"
        label = f"{i+1}. {path}"
        page_label = f"S. {running_page}"

        pdf2.set_font("DejaVu", "", 11)
        pdf2.set_text_color(30, 80, 180)
        link = pdf2.add_link(page=running_page)
        pdf2.cell(0, 7, f"{label}  ...  {page_label}", new_x="LMARGIN", new_y="NEXT", link=link)

        running_page += page_counts[i]

    # Inhaltsseiten nochmal rendern
    for url, title, blocks in pages:
        render_content_page(pdf2, url, title, blocks)

    pdf2.output(output_path)
    return output_path


def main():
    print("Sammle alle Unterseiten...")
    links = get_all_links(BASE_URL)
    print(f"  -> {len(links)} Seiten gefunden\n")

    pages = []
    for url in links:
        path = url.replace(BASE_URL, "") or "/"
        print(f"  Scrape: {path}")
        try:
            title, blocks = extract_text(url)
            pages.append((url, title, blocks))
            text_count = len([b for b in blocks if b[0] == "text"])
            print(f"    ->{len(blocks)} Blöcke ({text_count} Textabsätze)")
        except Exception as e:
            print(f"    ->FEHLER: {e}")
            pages.append((url, path, []))

    output = "blitzschutz_at_inhalte.pdf"
    print(f"\nErstelle PDF: {output}")
    build_pdf(pages, output)
    print(f"  -> Fertig! {len(pages)} Seiten exportiert.")


if __name__ == "__main__":
    main()
