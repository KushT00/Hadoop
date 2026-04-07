import pdfplumber
import os

def extract_text_from_pdf(pdf_path):
    """
    Extracts text from a PDF file using pdfplumber.
    """
    text = ""
    try:
        with pdfplumber.open(pdf_path) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"
    except Exception as e:
        print(f"Error extracting text from {pdf_path}: {e}")
    return text

def convert_pdf_to_txt(pdf_path, output_dir):
    """
    Converts a PDF file to a TXT file in the specified output directory.
    Returns the path to the created TXT file.
    """
    text = extract_text_from_pdf(pdf_path)
    filename = os.path.basename(pdf_path)
    txt_filename = os.path.splitext(filename)[0] + ".txt"
    txt_path = os.path.join(output_dir, txt_filename)
    
    with open(txt_path, "w", encoding="utf-8") as f:
        f.write(text)
    
    return txt_path
