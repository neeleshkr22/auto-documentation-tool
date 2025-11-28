"""
PERFECT PDF generation with correct figure caption positioning
"""
from pathlib import Path
from typing import Optional
import os

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image
from reportlab.lib.enums import TA_CENTER


def convert_markdown_to_pdf(
    markdown_path: Path,
    output_pdf_path: Path,
    frames_dir: Optional[Path] = None
) -> Path:
    """
    PERFECT PDF with images and captions positioned correctly
    """
    print("🚀 PERFECT PDF: Starting generation with correct caption positioning...")
    
    try:
        # Read markdown content
        md_content = markdown_path.read_text(encoding="utf-8")
        base_dir = markdown_path.parent
        
        print(f"🚀 PERFECT PDF: Base dir: {base_dir}")
        
        # Create PDF document
        doc = SimpleDocTemplate(
            str(output_pdf_path),
            pagesize=A4,
            rightMargin=50,
            leftMargin=50,
            topMargin=50,
            bottomMargin=50,
        )
        
        elements = []
        styles = getSampleStyleSheet()
        title_style = styles['Title']
        heading_style = styles['Heading1'] 
        subheading_style = styles['Heading2']
        body_style = styles['Normal']
        
        # Create caption style
        caption_style = ParagraphStyle(
            'Caption',
            parent=body_style,
            fontSize=9,
            alignment=TA_CENTER,
            spaceBefore=3,
            spaceAfter=12,
            textColor='#666666'
        )

        lines = md_content.strip().split('\n')
        print(f"🚀 PERFECT PDF: Processing {len(lines)} lines...")
        
        i = 0
        while i < len(lines):
            line = lines[i].strip()
            
            if i % 10 == 0:
                print(f"🚀 PERFECT PDF: Line {i}/{len(lines)}")
            
            if not line:
                i += 1
                continue
                
            # Handle titles
            if line.startswith('# '):
                elements.append(Paragraph(line[2:].strip(), title_style))
                elements.append(Spacer(1, 12))
                
            # Handle headings
            elif line.startswith('## '):
                elements.append(Paragraph(line[3:].strip(), heading_style))
                elements.append(Spacer(1, 8))
                
            # Handle subheadings
            elif line.startswith('### '):
                elements.append(Paragraph(line[4:].strip(), subheading_style))
                elements.append(Spacer(1, 6))
                
            # Handle images WITH captions
            elif line.startswith('![') and '](' in line and line.endswith(')'):
                try:
                    # Parse image
                    path_start = line.find('(') + 1
                    path_end = line.find(')')
                    img_path_str = line[path_start:path_end]
                    
                    print(f"🖼️ PROCESSING IMAGE: {img_path_str}")
                    
                    # Resolve image path
                    if not os.path.isabs(img_path_str):
                        img_path = base_dir / img_path_str
                    else:
                        img_path = Path(img_path_str)
                    
                    if img_path.exists():
                        # Add image
                        img_element = Image(str(img_path), width=5*inch, height=3.75*inch, lazy=2)
                        elements.append(img_element)
                        print(f"✅ ADDED IMAGE: {img_path.name}")
                        
                        # Check if NEXT line is a figure caption
                        if i + 1 < len(lines):
                            next_line = lines[i + 1].strip()
                            if next_line.startswith(('Figure ', 'figure ')):
                                # Add caption immediately after image
                                elements.append(Paragraph(next_line, caption_style))
                                print(f"📝 ADDED CAPTION: {next_line[:50]}...")
                                i += 1  # Skip the caption line
                            else:
                                elements.append(Spacer(1, 8))
                        else:
                            elements.append(Spacer(1, 8))
                    else:
                        print(f"❌ IMAGE NOT FOUND: {img_path}")
                        elements.append(Paragraph(f"[Image not found: {img_path_str}]", body_style))
                        
                except Exception as e:
                    print(f"❌ IMAGE ERROR: {e}")
                    elements.append(Paragraph(f"[Image error: {line}]", body_style))
                    
            # Handle standalone figure captions (shouldn't happen now)
            elif line.startswith(('Figure ', 'figure ')):
                elements.append(Paragraph(line, caption_style))
                    
            # Everything else as regular text
            else:
                if line.startswith(('1.', '2.', '3.', '4.', '5.')):
                    elements.append(Paragraph(f"• {line[2:].strip()}", body_style))
                else:
                    elements.append(Paragraph(line, body_style))
                elements.append(Spacer(1, 2))
                
            i += 1
        
        print("🚀 PERFECT PDF: Building document...")
        
        # Build the PDF
        doc.build(elements)
        print(f"✅ PERFECT PDF: Generated with correct captions: {output_pdf_path}")
        return output_pdf_path
        
    except Exception as e:
        print(f"❌ PERFECT PDF: Error: {e}")
        raise