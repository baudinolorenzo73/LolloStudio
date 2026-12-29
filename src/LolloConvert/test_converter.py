import hashlib
import tempfile
import unittest
from pathlib import Path

from converter import convert, page_numbers
from docx import Document
from PIL import Image
from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen.canvas import Canvas

def create_pdf(path, texts):
    pdf=Canvas(str(path))
    for text in texts:
        pdf.drawString(40,700,text)
        pdf.showPage()
    pdf.save()

class ConvertTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temporary = tempfile.TemporaryDirectory(prefix="lolloconvert-test-")
        cls.addClassCleanup(temporary.cleanup)
        cls.root = Path(temporary.name)
        cls.a=cls.root/"a.pdf"
        cls.b=cls.root/"b.pdf"
        create_pdf(cls.a,["Uno","Due","Tre"])
        create_pdf(cls.b,["Quattro"])
        cls.original=hashlib.sha256(cls.a.read_bytes()).digest()

    def tearDown(self):
        self.assertEqual(hashlib.sha256(self.a.read_bytes()).digest(),self.original)

    def test_merge_in_selected_order(self):
        output=self.root/"unito.pdf"
        convert("merge",[self.b,self.a],output)
        self.assertEqual([p.extract_text().strip() for p in PdfReader(output).pages],["Quattro","Uno","Due","Tre"])

    def test_extract_and_rotate(self):
        extract,rotate=self.root/"estratto.pdf",self.root/"ruotato.pdf"
        convert("extract",[self.a],extract,"3,1")
        self.assertEqual([p.extract_text().strip() for p in PdfReader(extract).pages],["Tre","Uno"])
        convert("rotate",[self.a],rotate,"2",270)
        self.assertEqual([p.rotation for p in PdfReader(rotate).pages],[0,270,0])

    def test_extract_text_and_detect_scan(self):
        file=self.root/"testo.txt"
        convert("text",[self.a],file,"2")
        self.assertEqual(file.read_text(encoding="utf-8").strip(),"Due")
        empty=self.root/"empty.pdf"
        writer=PdfWriter()
        writer.add_blank_page(20,20)
        writer.write(empty)
        with self.assertRaisesRegex(ValueError,"OCR"):
            convert("text",[empty],self.root/"empty.txt")

    def test_images(self):
        image_a,image_b=self.root/"ritratto.png",self.root/"paesaggio.webp"
        Image.new("RGBA",(120,300),(12,90,100,100)).save(image_a)
        Image.new("RGB",(300,110),(220,140,80)).save(image_b)
        output=self.root/"immagini.pdf"
        convert("images",[image_a,image_b],output)
        first,second=PdfReader(output).pages
        self.assertGreater(first.mediabox.height,first.mediabox.width)
        self.assertGreater(second.mediabox.width,second.mediabox.height)

    def test_docx_and_txt(self):
        docx=self.root/"Esempio.docx"
        document=Document()
        document.add_heading("Oltre il Sentiero",0)
        document.add_paragraph("Città, montagna e caffè. " * 22)
        table=document.add_table(rows=1,cols=2)
        table.cell(0,0).text="Prima cella"
        table.cell(0,1).text="Seconda cella"
        document.save(docx)
        result=self.root/"documento.pdf"
        convert("document",[docx],result)
        extracted=PdfReader(result).pages[0].extract_text()
        self.assertIn("caffè",extracted)
        self.assertIn("Prima cella",extracted)
        source=self.root/"utf16.txt"
        source.write_text(("Riga di prova con accenti: è, à e ù.\n"*70),encoding="utf-16")
        output=self.root/"da-testo.pdf"
        convert("document",[source],output)
        reader=PdfReader(output)
        self.assertGreater(len(reader.pages),1)
        self.assertIn("è, à e ù",reader.pages[-1].extract_text())

    def test_no_overwrites_or_incomplete_files(self):
        existing=self.root/"esistente.pdf"
        existing.write_bytes(b"contenuto preesistente")
        with self.assertRaises(FileExistsError):
            convert("rotate",[self.a],existing)
        self.assertEqual(existing.read_bytes(),b"contenuto preesistente")
        destination=self.root/"inv.pdf"
        with self.assertRaises(ValueError):
            convert("extract",[self.a],destination,"9")
        self.assertFalse(destination.exists())
        self.assertFalse(list(self.root.glob(".lolloconvert-*")))

    def test_pages(self):
        self.assertEqual(page_numbers(" 2,1-2,3 ",3),[1,0,2])
        for bad in ("0","5-2","foo","1,"):
            with self.assertRaises(ValueError):
                page_numbers(bad,5)

if __name__=="__main__":

    unittest.main(verbosity=2)
