import os
import re
import tempfile
from typing import Dict, List

import pdfplumber
from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.responses import JSONResponse

app = FastAPI(title="Covering Letter (Collection) Extractor API")

# -------- Field regex patterns --------
FIELD_REGEXES: Dict[str, List[str]] = {
    "date": [r"Date[:\s]*([0-9]{1,2}[-/][0-9]{1,2}[-/][0-9]{4})"],
    "bank_name": [r"The Manager,\s*([\s\S]*?)Dear Sir"],
    "lc_no": [r"LC NO\.?\s*([0-9]+)"],
    "lc_date": [r"DATED\s*([0-9]{1,2}[-/][0-9]{1,2}[-/][0-9]{4})"],
    "issuing_bank": [r"ISSUED BY\s*([^\n\r]+)"],

    # Documents with Originals & Copies
    "bill_of_exchange": [r"Bill of Exchange\s+([0-9]+)\s+([0-9]+)"],
    "invoice": [r"Invoice\s+([0-9]+)\s+([0-9]+)"],
    "packing_list": [r"Packing list\s+([0-9]+)\s+([0-9]+)"],
    "bills_of_lading": [r"Bills of lading.*?\s+([0-9]+)\s+([0-9]+)"],
    "certificate_of_origin": [r"Certificate of origin\s+([0-9]+)\s+([0-9]+)"],
    "exchange_control_copy": [r"Original Exchange control copy\s+([0-9]+)\s+([0-9]+)"],

    # Collecting Bank details
    "collecting_bank_details": [
        r"collecting bank name and address as below:([\s\S]*?)Please incorporate"
    ],
}


def extract_text_from_pdf(path: str) -> str:
    """Extract text from PDF using pdfplumber"""
    texts = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text()
            if page_text:
                texts.append(page_text)
    return "\n".join(texts)


def apply_regex_list(regex_list: List[str], text: str) -> str:
    for rx in regex_list:
        try:
            m = re.search(rx, text, flags=re.IGNORECASE | re.MULTILINE)
        except re.error:
            continue
        if m:
            if m.groups():
                return " ".join([g.strip() for g in m.groups() if g])
            return m.group(0).strip()
    return ""


def extract_fields(text: str) -> Dict[str, str]:
    data = {}
    for field, regex_list in FIELD_REGEXES.items():
        val = apply_regex_list(regex_list, text)
        data[field] = val or ""
    return data


@app.post("/extract_covering_letter_collection")
async def extract_covering_letter_collection(file: UploadFile = File(...)):
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported")

    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
        tmp_path = tmp.name
        content = await file.read()
        tmp.write(content)

    try:
        text = extract_text_from_pdf(tmp_path)
        if not text:
            raise HTTPException(status_code=422, detail="No text found in PDF")

        data = extract_fields(text)
        return JSONResponse(content={"success": True, "fields": data})
    finally:
        os.unlink(tmp_path)


@app.get("/")
def root():
    return {"info": "Upload a Covering Letter (Collection) PDF at /extract_covering_letter_collection"}
