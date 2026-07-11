from __future__ import annotations

import re
import shutil
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt
from docx.text.paragraph import Paragraph

FRAMEWORK_ROOT = Path(__file__).resolve().parents[1]
BOOK = FRAMEWORK_ROOT / "books" / "class-10-science-practice-booklet"
OUTPUT = BOOK / "output" / "Class 10 Science Practice Booklet - Raw Material.docx"
BACKUP = BOOK / "work" / "before_numbering_and_layout_fix.docx"

MARK_HEADING = re.compile(r"\b([1-5])\s*-?\s*(?:marks?|अंक)\b", re.IGNORECASE)

def has_devanagari(value: str) -> bool:
    return any("\u0900" <= character <= "\u097f" for character in value)

def set_run_font(run) -> None:
    txt = run.text
    has_dev = has_devanagari(txt)
    run.font.name = "Mangal" if has_dev  else "Times New Roman"
    run.font.size = Pt(11)
    rpr = run._element.get_or_add_rPr()
    fonts = rpr.rFonts
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        rpr.insert(0, fonts)
    fonts.set(qn("w:ascii"), "Times New Roman")
    fonts.set(qn("w:hAnsi"), "Times New Roman")
    fonts.set(qn("w:cs"), "Mangal" if has_dev else "Times New Roman")

def remove_paragraph(paragraph) -> None:
    paragraph._element.getparent().remove(paragraph._element)

def insert_divider_after(paragraph):
    p_element = paragraph._p
    new_p = OxmlElement('w:p')
    if p_element.pPr is not None:
        import copy
        new_pPr = copy.deepcopy(p_element.pPr)
        new_p.append(new_pPr)
    p_element.addnext(new_p)
    
    new_paragraph = Paragraph(new_p, paragraph._parent)
    new_paragraph.text = "-" * 80
    new_paragraph.paragraph_format.space_before = Pt(6)
    new_paragraph.paragraph_format.space_after = Pt(6)
    return new_paragraph

def prefix_confirmed_number(paragraphs, phrase: str, number: int) -> None:
    matches = [p for p in paragraphs if phrase in p.text]
    if len(matches) != 1:
        raise RuntimeError(f"Expected one source-confirmed match for {phrase!r}; found {len(matches)}")
    paragraph = matches[0]
    if not re.match(r"^\s*\d+[.)]\s*", paragraph.text):
        paragraph.text = f"{number}. {paragraph.text}"

def replace_h_labels(paragraphs) -> None:
    for paragraph in paragraphs:
        match = re.match(r"^H([1-6])\.\s*(.*)$", paragraph.text)
        if match:
            paragraph.text = f"{match.group(1)}. {match.group(2)}"

def apply_source_confirmed_numbering(paragraphs) -> None:
    two_mark = [
        ("Write the definition of latent heat of fusion", 2),
        ("Write the definition of latent heat of vaporization", 3),
        ("Write the three methods of heat transmission", 4),
        ("Write the definition of specific heat", 5),
        ("Why are electricity and telephone wires", 6),
        ("Convert 52 K into Celsius", 7),
        ("Why does a balloon filled with gas", 8),
        ("Write the ratio of the coefficient of linear expansion", 9),
        ("Write the relation between the coefficient of areal expansion and the coefficient of linear", 10),
        ("Write the relation between the coefficient of areal expansion and the coefficient of volume", 11),
    ]
    three_mark = [
        ("Convert 98.6", 1),
        ("Convert 37°C into the Fahrenheit scale", 2),
        ("Explain the thermal expansion in gases", 3),
        ("Write two differences between conduction, convection, and radiation", 4),
        ("Write two differences between the coefficient of linear expansion", 5),
        ("In the given heating curve figure", 6),
        ("Write about the anomalous behavior of water", 7),
        ("Define 1 calorie", 8),
        ("Write 3 uses of the specific heat of water", 9),
        ("Draw a diagram comparing the Celsius, Kelvin, and Fahrenheit", 10),
    ]
    chapter_six_one_word = [
        ("How is an ammeter connected in an electric circuit", 1),
        ("Which type of arrangement is used for domestic circuits", 2),
        ("Write the mathematical expression for Ohm's law", 3),
        ("Write the S.I. unit of specific resistance", 4),
        ("Who formulated the thermal law for electrical circuits", 5),
    ]
    for phrase, number in two_mark + three_mark + chapter_six_one_word:
        prefix_confirmed_number(paragraphs, phrase, number)
    prefix_confirmed_number(paragraphs, "चुंबकीय बल रेखाएँ क्या हैं? उनकी तीन विशेषताएँ", 1)
    prefix_confirmed_number(paragraphs, "A ________ lens is called a converging lens", 1)
    prefix_confirmed_number(paragraphs, "The image formed by a convex lens is generally", 2)
    replace_h_labels(paragraphs)

def mark_from_heading(text: str) -> int | None:
    match = MARK_HEADING.search(text)
    if match:
        return int(match.group(1))
    match = re.search(r"\b0?([1-5])M\b", text, re.IGNORECASE)
    if match:
        return int(match.group(1))
    match = re.search(r"\bSA\s*I?\s*-\s*\d+\s*(?:x|\()*([1-5])M\b", text, re.IGNORECASE)
    if match:
        return int(match.group(1))
    return None

def check_reset_marks(text: str) -> bool:
    text_lower = text.lower()
    if (text_lower.startswith(("chapter", "अध्याय")) or
        "वस्तुनिष्ठ" in text_lower or
        "objective" in text_lower or
        "सही विकल्प" in text_lower or
        "correct option" in text_lower or
        "रिक्त स्थान" in text_lower or
        "fill in the blank" in text_lower or
        "उचित संबंध" in text_lower or
        "match the" in text_lower):
        return True
    return False

QUESTION_START = re.compile(r"^(?:प्रश्न|q|question)?\s*(\d+)(?:\s*(?:&|,)\s*\d+)*\s*[\.\):)]", re.IGNORECASE)
SUB_ITEM = re.compile(r"^(?:\([a-z]\)|[a-z]\.|[a-z]\))?\s*[A-Za-z0-9\s'\-\/&]+(?:\s*\(.*?\))?$", re.IGNORECASE)
HYPHEN_OR_DOT_LINE = re.compile(r"^[-\.]+$")

def is_question_start(p_text: str) -> bool:
    return bool(QUESTION_START.match(p_text.strip()))

def get_question_number(text: str) -> str | None:
    match = QUESTION_START.match(text.strip())
    if match:
        return match.group(1)
    return None

def is_sub_item(p_text: str) -> bool:
    text = p_text.strip()
    if not text:
        return False
    if len(text) > 100:
        return False
    if text.endswith("?"):
        return False
    if re.match(r"^[-\._\s]+$", text):
        return False
    text_lower = text.lower()
    if text_lower.startswith(("unit", "chapter", "अध्याय", "इकाई")):
        return False
    return bool(SUB_ITEM.match(text))

def is_instruction_header(p_text: str, next_p_text: str) -> bool:
    if not next_p_text:
        return False
    p_clean = p_text.strip().lower()
    next_clean = next_p_text.strip().lower()
    if (p_clean.endswith(":") or "following" in p_clean or "निम्नलिखित" in p_clean) and re.match(r"^\d+[\.\)]", next_clean):
        return True
    return False

def insert_dotted_line_after(paragraph):
    p_element = paragraph._p
    new_p = OxmlElement('w:p')
    if p_element.pPr is not None:
        import copy
        new_pPr = copy.deepcopy(p_element.pPr)
        new_p.append(new_pPr)
    p_element.addnext(new_p)
    
    new_paragraph = Paragraph(new_p, paragraph._parent)
    new_paragraph.text = "." * 150 # Full width dots
    new_paragraph.paragraph_format.space_before = Pt(3)
    new_paragraph.paragraph_format.space_after = Pt(3)
    new_paragraph.paragraph_format.line_spacing = Pt(14)
    return new_paragraph

f_replacements = {
    "O2-<क्ष-<Mg2+": "O2-<F-<Mg2+",
    "(4) ल्लोरीन (क्ष)": "(4) फ्लोरीन (F)",
    "क्षe2O3": "Fe2O3",
    "क्षeS2": "FeS2",
    "क्षeSO4": "FeSO4",
    "क्ष-": "F-",
    "(क्ष)": "(F)",
    "क्ष": "F"
}

def fix_mixed_characters(text: str) -> str:
    for k, v in f_replacements.items():
        if k in text:
            text = text.replace(k, v)
    text = re.sub(r"\bक्षe\b", "Fe", text)
    text = re.sub(r"\bक्षeS\b", "FeS", text)
    text = re.sub(r"\bक्षeSO\b", "FeSO", text)
    text = re.sub(r"\bक्षill\b", "fill", text)
    text = re.sub(r"\bक्षirst\b", "first", text)
    text = re.sub(r"\bक्षlotation\b", "flotation", text)
    text = re.sub(r"\bक्षfluorine\b", "fluorine", text)
    text = re.sub(r"\bक्षlux\b", "flux", text)
    text = re.sub(r"\bक्षollowing\b", "following", text)
    text = re.sub(r"\bक्षor\b", "for", text)
    text = re.sub(r"\bक्षormation\b", "formation", text)
    text = re.sub(r"\bक्षormic\b", "formic", text)
    text = re.sub(r"\bक्षormula\b", "formula", text)
    text = re.sub(r"\bक्षour\b", "four", text)
    text = re.sub(r"\bक्षresh\b", "fresh", text)
    text = re.sub(r"\bक्षroth\b", "froth", text)
    text = re.sub(r"\bक्षlotation\b", "flotation", text)

    text = re.sub(r"\bक्षe\b", "Fe", text)
    text = re.sub(r"\bक्षeS\b", "FeS", text)
    text = re.sub(r"\bक्षeSO\b", "FeSO", text)
    text = re.sub(r"\bक्षill\b", "Fill", text)
    text = re.sub(r"\bक्षirst\b", "First", text)
    text = re.sub(r"\bक्षlotation\b", "Flotation", text)
    text = re.sub(r"\bक्षfluorine\b", "Fluorine", text)
    text = re.sub(r"\bक्षlux\b", "Flux", text)
    text = re.sub(r"\bक्षollowing\b", "Following", text)
    text = re.sub(r"\bक्षor\b", "For", text)
    text = re.sub(r"\bक्षormation\b", "Formation", text)
    text = re.sub(r"\bक्षormic\b", "Formic", text)
    text = re.sub(r"\bक्षormula\b", "Formula", text)
    text = re.sub(r"\bक्षour\b", "Four", text)
    text = re.sub(r"\bक्षresh\b", "Fresh", text)
    text = re.sub(r"\bक्षroth\b", "Froth", text)

    text = re.sub(r"\bज्ञाa\b", "Ga", text)
    text = re.sub(r"\bज्ञाangue\b", "gangue", text)
    text = re.sub(r"\bज्ञाases\b", "gases", text)
    text = re.sub(r"\bज्ञाe\b", "Ge", text)
    text = re.sub(r"\bज्ञाenerally\b", "generally", text)
    text = re.sub(r"\bज्ञाerman\b", "German", text)
    text = re.sub(r"\bज्ञाive\b", "give", text)
    text = re.sub(r"\bज्ञाold\b", "gold", text)
    text = re.sub(r"\bज्ञाranular\b", "granular", text)
    text = re.sub(r"\bज्ञाravity\b", "gravity", text)

    text = re.sub(r"\bज्ञाa\b", "Ga", text)
    text = re.sub(r"\bज्ञाangue\b", "Gangue", text)
    text = re.sub(r"\bज्ञाases\b", "Gases", text)
    text = re.sub(r"\bज्ञाe\b", "Ge", text)
    text = re.sub(r"\bज्ञाenerally\b", "Generally", text)
    text = re.sub(r"\bज्ञाerman\b", "German", text)
    text = re.sub(r"\bज्ञाive\b", "Give", text)
    text = re.sub(r"\bज्ञाold\b", "Gold", text)
    text = re.sub(r"\bज्ञाranular\b", "Granular", text)
    text = re.sub(r"\bज्ञाravity\b", "Gravity", text)

    text = text.replace("CREDA।", "CREDA.")
    text = re.sub(r"(?<=[\u0900-\u097f])F|F(?=[\u0900-\u097f])", "क्ष", text)
    return text

kruti_map = {
    "1. lYQkbM v;Ld": "1. सल्फाइड अयस्क",
    "a. izxyu": "a. प्रगलन",
    "2. dkcksZusV v;Ld": "2. कार्बोनेट अयस्क",
    "b. HktZUk": "b. भर्जन",
    "3. dksd ds lkक्षk vip;u": "3. कोक के साथ अपचयन",
    "3. dksd ds lkFk vip;u": "3. कोक के साथ अपचयन",
    "c. fuLrkiu": "c. निस्तापन",
    "4. dkij dh 'kks/ku": "4. कॉपर का शोधन",
    "d. tksu 'kks/ku": "d. जोन शोधन",
    "5. xksYM] flYoj dk 'kqf)dj.k": "5. गोल्ड, सिल्वर का शुद्धीकरण",
    "e. fo|qr vi?kVuh fof/k": "e. विद्युत अपघटनी विधि",
    "a. >kx mRIykou fof/k": "a. झाग उत्प्लावन विधि",
    "b. xq:Roi`क्षkDdj.k": "b. गुरुत्वीय पृथक्करण",
    "b. xq:Roi`FkDdj.k": "b. गुरुत्वीय पृथक्करण",
    "c. tksu 'kks/ku": "c. जोन शोधन",
    "d. nzo.k": "d. द्रवण",
    "e. pqEcdh; i`क्षkDdj.k": "e. चुंबकीय पृथक्करण",
    "e. pqEcdh; i`FkDdj.k": "e. चुंबकीय पृथक्करण",
    "2- mHk;/kehZ vkWDlkbM": "2- उभयधर्मी ऑक्साइड",
    "3- {kkjh; vkWDlkbM": "3- क्षारीय ऑक्साइड",
    "4- mnklhu vkWDlkbM": "4- उदासीन ऑक्साइड",
    "5- gkbMर्kstu vkWDlkbM": "5- हाइड्रोजन ऑक्साइड"
}

def get_option_prefix_and_text(p_text):
    text = p_text.strip()
    hi_match = re.match(r"^([अबसद])\s*[\.\)°]?\s*(.*)$", text)
    if hi_match:
        letter_map = {'अ': 0, 'ब': 1, 'स': 2, 'द': 3}
        letter = letter_map[hi_match.group(1)]
        return 'hi', letter, hi_match.group(2).strip()
        
    en_match = re.match(r"^\(?([a-d])\s*[\.\)]\s*(.*)$", text)
    if en_match:
        letter_map = {'a': 0, 'b': 1, 'c': 2, 'd': 3}
        letter = letter_map[en_match.group(1)]
        return 'en', letter, en_match.group(2).strip()
    return None

def format_option_group(group, to_delete_set, start_idx):
    hi_map = {}
    en_map = {}
    
    for p_item in group:
        res_info = get_option_prefix_and_text(p_item.text)
        if res_info:
            lang, letter, clean_text = res_info
            if lang == 'hi':
                hi_map[letter] = clean_text
            else:
                en_map[letter] = clean_text

    last_kept_offset = 0

    if hi_map and en_map:
        hi_markers = {0: 'अ', 1: 'ब', 2: 'स', 3: 'द'}
        en_markers = {0: 'a', 1: 'b', 2: 'c', 3: 'd'}
        
        for i in range(4):
            hi_text = hi_map.get(i, "")
            en_text = en_map.get(i, "")
            hi_mark = hi_markers[i]
            en_mark = en_markers[i]
            
            if i < len(group):
                target_p = group[i]
                target_p.text = ""
                if hi_text and en_text:
                    r1 = target_p.add_run(f"{hi_mark}. {hi_text}\t")
                    set_run_font(r1)
                    r2 = target_p.add_run(f"{en_mark}. {en_text}")
                    set_run_font(r2)
                elif hi_text:
                    r1 = target_p.add_run(f"{hi_mark}. {hi_text}")
                    set_run_font(r1)
                elif en_text:
                    r1 = target_p.add_run(f"{en_mark}. {en_text}")
                    set_run_font(r1)
                
                from docx.enum.text import WD_TAB_ALIGNMENT
                from docx.shared import Inches
                target_p.paragraph_format.tab_stops.add_tab_stop(Inches(3.2), WD_TAB_ALIGNMENT.LEFT)
            else:
                pass
                
        for extra_p in group[4:]:
            to_delete_set.add(extra_p)
        last_kept_offset = 3 if len(group) >= 4 else len(group) - 1
            
    else:
        active_map = hi_map if hi_map else en_map
        markers = {0: 'अ', 1: 'ब', 2: 'स', 3: 'द'} if hi_map else {0: 'a', 1: 'b', 2: 'c', 3: 'd'}
        
        total_len = sum(len(active_map.get(i, "")) for i in range(4))
        
        if total_len < 35:
            target_p = group[0]
            target_p.text = ""
            for i in range(4):
                marker = markers[i]
                opt_text = active_map.get(i, "")
                if opt_text:
                    suffix = "\t" if i < 3 else ""
                    r = target_p.add_run(f"{marker}. {opt_text}{suffix}")
                    set_run_font(r)
            
            from docx.enum.text import WD_TAB_ALIGNMENT
            from docx.shared import Inches
            target_p.paragraph_format.tab_stops.add_tab_stop(Inches(1.6), WD_TAB_ALIGNMENT.LEFT)
            target_p.paragraph_format.tab_stops.add_tab_stop(Inches(3.2), WD_TAB_ALIGNMENT.LEFT)
            target_p.paragraph_format.tab_stops.add_tab_stop(Inches(4.8), WD_TAB_ALIGNMENT.LEFT)
            
            for extra_p in group[1:]:
                to_delete_set.add(extra_p)
            last_kept_offset = 0
                
        elif total_len < 75:
            for line_idx in range(2):
                if line_idx < len(group):
                    target_p = group[line_idx]
                    target_p.text = ""
                    idx1 = line_idx * 2
                    idx2 = idx1 + 1
                    
                    m1 = markers[idx1]
                    t1 = active_map.get(idx1, "")
                    m2 = markers[idx2]
                    t2 = active_map.get(idx2, "")
                    
                    r1 = target_p.add_run(f"{m1}. {t1}\t")
                    set_run_font(r1)
                    r2 = target_p.add_run(f"{m2}. {t2}")
                    set_run_font(r2)
                    
                    from docx.enum.text import WD_TAB_ALIGNMENT
                    from docx.shared import Inches
                    target_p.paragraph_format.tab_stops.add_tab_stop(Inches(3.2), WD_TAB_ALIGNMENT.LEFT)
                    
            for extra_p in group[2:]:
                to_delete_set.add(extra_p)
            last_kept_offset = 1 if len(group) >= 2 else len(group) - 1
        else:
            last_kept_offset = len(group) - 1

    return start_idx + last_kept_offset

def format_document(document: Document) -> None:
    for section in document.sections:
        section.page_width = Cm(21)
        section.page_height = Cm(29.7)
        section.top_margin = Cm(1.6)
        section.bottom_margin = Cm(1.6)
        section.left_margin = Cm(1.7)
        section.right_margin = Cm(1.7)
    for paragraph in document.paragraphs:
        text = paragraph.text.strip()
        if HYPHEN_OR_DOT_LINE.match(text):
            continue
        paragraph.paragraph_format.space_after = Pt(3)
        if text.startswith(("Q.", "Question ", "प्रश्न")):
            paragraph.paragraph_format.keep_with_next = True
        if re.match(r"^(?:[ivx]+|[a-z])\.\s", text, re.IGNORECASE):
            paragraph.paragraph_format.left_indent = Cm(0.8)
            paragraph.paragraph_format.first_line_indent = Cm(-0.45)
        for run in paragraph.runs:
            set_run_font(run)

def main() -> None:
    BACKUP.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(OUTPUT, BACKUP)
    
    document = Document(OUTPUT)
    paragraphs = list(document.paragraphs)
    print(f"Initial paragraph count: {len(paragraphs)}")

    to_delete = set()

    # 1. DELETE DUPLICATE BLOCKS (Chapter 4 Periodic Table & Chapter 12 starts)
    if len(paragraphs) > 494:
        p_start_txt = paragraphs[467].text.strip()
        p_last_txt = paragraphs[494].text.strip()
        if "Chapter 4: Periodic Classification of Elements" in p_start_txt and p_last_txt.startswith("-"):
            print("Deleting Chapter 4 duplicates...")
            for idx in range(467, 495):
                to_delete.add(paragraphs[idx])

    idx_start = 2941
    if idx_start < len(paragraphs):
        p_ch12_start_txt = paragraphs[idx_start].text.strip()
        if "What are magnetic lines of force?" in p_ch12_start_txt:
            print("Deleting Chapter 12 duplicates...")
            for idx in range(idx_start, idx_start + 4):
                to_delete.add(paragraphs[idx])

    for p in to_delete:
        remove_paragraph(p)

    document.save(OUTPUT)
    
    # Reload document
    document = Document(OUTPUT)
    paragraphs = list(document.paragraphs)
    to_delete = set()

    # 2. GLOBAL CHARACTER REPLACEMENTS & KRUTI DEV TRANSLATIONS
    print("Applying character and font translation cleanups...")
    for p in paragraphs:
        text = p.text
        trimmed = text.strip()
        if trimmed in kruti_map:
            p.text = kruti_map[trimmed]
            for run in p.runs:
                set_run_font(run)
        else:
            new_text = fix_mixed_characters(text)
            if new_text != text:
                p.text = new_text
                for run in p.runs:
                    set_run_font(run)

    # 3. MCQ OPTION GROUPING AND DIVIDERS RESTORATION
    print("Grouping MCQ options and inserting MCQ dividers...")
    idx = 0
    while idx < len(paragraphs):
        p = paragraphs[idx]
        if p in to_delete:
            idx += 1
            continue
            
        text = p.text.strip()
        if (text.startswith(("Question", "प्रश्न", "Q.", "Q")) or 
            re.match(r"^\d+\.", text)):
            idx += 1
            continue
            
        res = get_option_prefix_and_text(p.text)
        if res:
            group = [p]
            next_idx = idx + 1
            while next_idx < len(paragraphs):
                next_p = paragraphs[next_idx]
                if not next_p.text.strip():
                    next_idx += 1
                    continue
                if get_option_prefix_and_text(next_p.text):
                    group.append(next_p)
                    next_idx += 1
                else:
                    break
            
            if len(group) > 1:
                last_kept_idx = format_option_group(group, to_delete, idx)
                
                # Check for dividers
                next_check_idx = last_kept_idx + 1
                next_p = None
                while next_check_idx < len(paragraphs):
                    p_check = paragraphs[next_check_idx]
                    if p_check not in to_delete:
                        if p_check.text.strip():
                            next_p = p_check
                            break
                    next_check_idx += 1
                    
                if next_p:
                    next_text = next_p.text.strip()
                    is_heading = (next_text.startswith(("लघुउत्तरीय", "दीर्घउत्तरीय", "अति लघु", "अध्याय", "Chapter")) or 
                                  "अंक" in next_text)
                    is_divider = (next_text == "-" * 80 or (next_text.startswith("-") and len(next_text) > 10))
                    
                    if not is_heading and not is_divider:
                        insert_divider_after(paragraphs[last_kept_idx])
                
                idx = next_idx
                continue
        idx += 1

    # 4. MCQ DIVIDERS REPLACEMENT (HYPHENS -> "-" * 80)
    current_mark = None
    idx = 0
    while idx < len(paragraphs):
        p = paragraphs[idx]
        if p in to_delete:
            idx += 1
            continue
        
        if check_reset_marks(p.text):
            current_mark = None
            
        heading_mark = mark_from_heading(p.text)
        if heading_mark:
            current_mark = heading_mark
            
        if HYPHEN_OR_DOT_LINE.match(p.text.strip()):
            group = [p]
            next_idx = idx + 1
            while next_idx < len(paragraphs):
                next_p = paragraphs[next_idx]
                if next_p in to_delete:
                    next_idx += 1
                    continue
                if HYPHEN_OR_DOT_LINE.match(next_p.text.strip()):
                    group.append(next_p)
                    next_idx += 1
                else:
                    break
            
            if current_mark is None or current_mark == 1:
                group[0].text = "-" * 80
                group[0].paragraph_format.space_before = Pt(6)
                group[0].paragraph_format.space_after = Pt(6)
                for extra_p in group[1:]:
                    to_delete.add(extra_p)
            idx = next_idx
            continue
        idx += 1

    # Delete extra paragraphs
    for p in to_delete:
        remove_paragraph(p)

    document.save(OUTPUT)

    # Reload and Apply confirmed numbering & formatting
    document = Document(OUTPUT)
    paragraphs = list(document.paragraphs)
    apply_source_confirmed_numbering(paragraphs)
    format_document(document)
    document.save(OUTPUT)

    # 5. DOTTED ANSWER LINES INSERTION & CLEANUP
    # Reload for dotted lines pass
    document = Document(OUTPUT)
    paragraphs = list(document.paragraphs)
    to_delete = set()
    actions = []
    current_mark = None

    # First Pass: Delete residual page numbers
    for p in paragraphs:
        txt = p.text.strip()
        if txt.isdigit():
            to_delete.add(p)

    # Second Pass: Delete dotted lines under Unit/Chapter headers
    for idx, p in enumerate(paragraphs):
        text_lower = p.text.strip().lower()
        if text_lower.startswith(("unit", "chapter", "अध्याय", "इकाई")):
            check_idx = idx + 1
            while check_idx < len(paragraphs):
                check_p = paragraphs[check_idx]
                check_text = check_p.text.strip()
                if not check_text:
                    check_idx += 1
                    continue
                if HYPHEN_OR_DOT_LINE.match(check_text):
                    to_delete.add(check_p)
                    check_idx += 1
                else:
                    break

    # Third Pass: Scan and queue short/long answer questions dotted lines
    idx = 0
    while idx < len(paragraphs):
        p = paragraphs[idx]
        if p in to_delete:
            idx += 1
            continue
        
        if check_reset_marks(p.text):
            current_mark = None
            
        heading_mark = mark_from_heading(p.text)
        if heading_mark:
            current_mark = heading_mark
            idx += 1
            continue
            
        if current_mark is None or current_mark < 2:
            idx += 1
            continue
            
        if is_question_start(p.text) or is_sub_item(p.text):
            block = [p]
            next_idx = idx + 1
            
            while next_idx < len(paragraphs):
                next_p = paragraphs[next_idx]
                if next_p in to_delete:
                    next_idx += 1
                    continue
                next_text = next_p.text.strip()
                
                if check_reset_marks(next_p.text) or mark_from_heading(next_p.text):
                    break
                next_lower = next_text.lower()
                if next_lower.startswith(("unit", "chapter", "अध्याय", "इकाई")):
                    break
                if is_question_start(next_p.text) or is_sub_item(next_p.text):
                    break
                if HYPHEN_OR_DOT_LINE.match(next_text):
                    break
                if not next_text:
                    block.append(next_p)
                    next_idx += 1
                    continue
                    
                block.append(next_p)
                next_idx += 1
                
            check_idx = next_idx
            space_paragraphs = []
            while check_idx < len(paragraphs):
                check_p = paragraphs[check_idx]
                if check_p in to_delete:
                    check_idx += 1
                    continue
                check_text = check_p.text.strip()
                if not check_text:
                    check_idx += 1
                    continue
                if HYPHEN_OR_DOT_LINE.match(check_text):
                    space_paragraphs.append(check_p)
                    check_idx += 1
                else:
                    break
                    
            next_non_empty_p = None
            peek_idx = check_idx
            while peek_idx < len(paragraphs):
                peek_p = paragraphs[peek_idx]
                if peek_p in to_delete:
                    peek_idx += 1
                    continue
                if peek_p.text.strip():
                    next_non_empty_p = peek_p
                    break
                peek_idx += 1
                
            last_block_p = block[-1]
            next_p_text = next_non_empty_p.text if next_non_empty_p else ""
            if is_instruction_header(last_block_p.text, next_p_text):
                idx = next_idx
                continue
                
            if space_paragraphs:
                keep_count = current_mark
                for s_idx, s_p in enumerate(space_paragraphs):
                    if s_idx < keep_count:
                        actions.append(("format_dots", s_p, None))
                    else:
                        to_delete.add(s_p)
                if len(space_paragraphs) < keep_count:
                    remaining = keep_count - len(space_paragraphs)
                    actions.append(("insert_dots", space_paragraphs[-1], remaining))
            else:
                actions.append(("insert_dots", last_block_p, current_mark))
                
            idx = next_idx
            continue
        idx += 1

    # Execute dot line adjustments
    for action_type, target_p, count in reversed(actions):
        if action_type == "insert_dots":
            current_target = target_p
            for _ in range(count):
                current_target = insert_dotted_line_after(current_target)
        elif action_type == "format_dots":
            target_p.text = "." * 150
            target_p.paragraph_format.space_before = Pt(3)
            target_p.paragraph_format.space_after = Pt(3)
            target_p.paragraph_format.line_spacing = Pt(14)

    # Perform final deletions
    for p in to_delete:
        remove_paragraph(p)

    # 6. Global format check: make sure all remaining dotted-only paragraphs are full-width (150 dots)
    for p in document.paragraphs:
        txt = p.text.strip()
        if re.match(r"^\.+$", txt):
            p.text = "." * 150
            p.paragraph_format.space_before = Pt(3)
            p.paragraph_format.space_after = Pt(3)
            p.paragraph_format.line_spacing = Pt(14)

    document.save(OUTPUT)
    print(f"Perfect Output Booklet generated successfully at {OUTPUT}")


if __name__ == "__main__":
    main()
