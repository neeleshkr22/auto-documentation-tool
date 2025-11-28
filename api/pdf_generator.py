"""
SUPER FAST PDF generation from markdown documentation with embedded images
Optimized for speed - minimal processing
"""
from pathlib import Path
from typing import Optional
import re
import os

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.colors import black


def convert_markdown_to_pdf(
    markdown_path: Path,
    output_pdf_path: Path,
    frames_dir: Optional[Path] = None
) -> Path:
    """
    SUPER FAST Convert markdown to PDF - minimal processing for speed
    """
    print("🚀 FAST PDF: Starting super-fast PDF generation...")
    
    try:
        # Read markdown content
        md_content = markdown_path.read_text(encoding="utf-8")
        
        # Base directory for resolving image paths
        base_dir = markdown_path.parent
        
        # Create PDF document with minimal settings
        doc = SimpleDocTemplate(
            str(output_pdf_path),
            pagesize=A4,
            rightMargin=50,
            leftMargin=50,
            topMargin=50,
            bottomMargin=50,
        )
        
        # Container for the 'Flowable' objects
        elements = []
        
        print(f"🚀 FAST PDF: Processing {len(md_content)} chars of content...")
    except Exception as e:
        print(f"❌ FAST PDF: Error reading file: {e}")
        raise
    
    # Define styles
    styles = getSampleStyleSheet()
    
    # Custom styles matching the beautiful markdown format
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=26,
        textColor=HexColor('#1a237e'),
        spaceAfter=20,
        spaceBefore=12,
        leading=32,
        alignment=TA_LEFT
    )
    
    heading2_style = ParagraphStyle(
        'CustomHeading2',
        parent=styles['Heading2'],
        fontSize=20,
        textColor=HexColor('#283593'),
        spaceAfter=14,
        spaceBefore=20,
        leading=24,
        borderWidth=0,
        borderPadding=0,
        borderColor=HexColor('#3949ab'),
        borderRadius=0,
    )
    
    heading3_style = ParagraphStyle(
        'CustomHeading3',
        parent=styles['Heading3'],
        fontSize=16,
        textColor=HexColor('#3949ab'),
        spaceAfter=10,
        spaceBefore=16,
        leading=20,
    )
    
    body_style = ParagraphStyle(
        'CustomBody',
        parent=styles['BodyText'],
        fontSize=11,
        leading=17,
        spaceBefore=4,
        spaceAfter=4,
        alignment=TA_JUSTIFY
    )
    
    caption_style = ParagraphStyle(
        'Caption',
        parent=styles['BodyText'],
        fontSize=9,
        textColor=HexColor('#666666'),
        leading=12,
        spaceBefore=2,
        spaceAfter=12,
        alignment=TA_CENTER,
        fontName='Helvetica-Oblique'
    )
    
    note_style = ParagraphStyle(
        'Note',
        parent=styles['BodyText'],
        fontSize=11,
        leading=16,
        leftIndent=20,
        spaceBefore=4,
        spaceAfter=4,
        textColor=HexColor('#424242')
    )
    
    # Parse markdown and convert to PDF elements
    lines = md_content.split('\n')
    i = 0
    
    while i < len(lines):
        line = lines[i].strip()
        
        if not line:
            elements.append(Spacer(1, 0.15 * inch))
            i += 1
            continue
        
        # Handle images with format: ![filename](path/to/image.png)
        img_match = re.match(r'!\[([^\]]*)\]\(([^)]+)\)', line)
        if img_match:
            img_name = img_match.group(1)
            img_path_str = img_match.group(2)
            img_path = base_dir / img_path_str
            
            if img_path.exists():
                try:
                    # Use image path directly without loading in memory - MUCH faster!
                    # Calculate dimensions for PDF layout
                    max_width = 5.5 * inch
                    max_height = 7 * inch
                    
                    # Get original image dimensions quickly
                    with PILImage.open(img_path) as pil_img:
                        img_width, img_height = pil_img.size
                    
                    # Convert pixels to points (72 DPI)
                    img_width_pts = img_width * 72 / 96
                    img_height_pts = img_height * 72 / 96
                    
                    # Scale to fit within page bounds while maintaining aspect ratio
                    if img_width_pts > max_width:
                        scale = max_width / img_width_pts
                        img_width_pts = max_width
                        img_height_pts = img_height_pts * scale
                    
                    if img_height_pts > max_height:
                        scale = max_height / img_height_pts
                        img_height_pts = max_height
                        img_width_pts = img_width_pts * scale
                    
                    # Add some spacing before image
                    elements.append(Spacer(1, 0.1 * inch))
                    
                    # Add image directly from file path (reportlab handles it efficiently)
                    # This is faster than loading into memory
                    img = Image(str(img_path), width=img_width_pts, height=img_height_pts, lazy=2)
                    img.hAlign = 'CENTER'
                    elements.append(img)
                    
                except Exception as e:
                    print(f"Error adding image {img_path}: {e}")
                    # Add placeholder text
                    elements.append(Paragraph(f"[Image: {img_name}]", caption_style))
            else:
                print(f"Image not found: {img_path}")
                elements.append(Paragraph(f"[Image not found: {img_name}]", caption_style))
            continue
        
        # Handle Figure captions: "Figure X (timestamp): *description*"
        fig_match = re.match(r'Figure\s+\d+\s*\([^)]+\):\s*\*(.+)\*', line)
        if fig_match:
            caption_text = fig_match.group(1)
            elements.append(Paragraph(f"<i>{line}</i>", caption_style))
            elements.append(Spacer(1, 0.15 * inch))
            i += 1
            continue
        
        # Handle headings
        if line.startswith('# '):
            elements.append(Spacer(1, 0.2 * inch))
            elements.append(Paragraph(line[2:], title_style))
            elements.append(Spacer(1, 0.1 * inch))
        elif line.startswith('## '):
            elements.append(Spacer(1, 0.15 * inch))
            elements.append(Paragraph(line[3:], heading2_style))
        elif line.startswith('### '):
            elements.append(Paragraph(line[4:], heading3_style))
        
        # Handle bold text with **
        elif '**' in line:
            # Convert markdown bold to HTML
            formatted_line = re.sub(r'\*\*([^*]+)\*\*', r'<b>\1</b>', line)
            # Convert markdown italic to HTML
            formatted_line = re.sub(r'\*([^*]+)\*', r'<i>\1</i>', formatted_line)
            elements.append(Paragraph(formatted_line, body_style))
        
        # Handle bullet lists with - or *
        elif line.startswith('- ') or line.startswith('* '):
            content = line[2:]
            # Convert markdown formatting in list items
            content = re.sub(r'\*\*([^*]+)\*\*', r'<b>\1</b>', content)
            content = re.sub(r'\*([^*]+)\*', r'<i>\1</i>', content)
            formatted_line = f'<bullet>•</bullet> {content}'
            elements.append(Paragraph(formatted_line, note_style))
        
        # Handle numbered lists
        elif re.match(r'^\d+\.\s+', line):
            content = re.sub(r'^\d+\.\s+', '', line)
            # Convert markdown formatting
            content = re.sub(r'\*\*([^*]+)\*\*', r'<b>\1</b>', content)
            content = re.sub(r'\*([^*]+)\*', r'<i>\1</i>', content)
            elements.append(Paragraph(content, body_style))
        
        # Regular paragraph
        else:
            # Convert markdown formatting
            formatted_line = re.sub(r'\*\*([^*]+)\*\*', r'<b>\1</b>', line)
            formatted_line = re.sub(r'\*([^*]+)\*', r'<i>\1</i>', formatted_line)
            
            # Handle special characters
            formatted_line = formatted_line.replace('&', '&amp;').replace('<b>', '<b>').replace('</b>', '</b>')
            formatted_line = formatted_line.replace('<i>', '<i>').replace('</i>', '</i>')
            
            elements.append(Paragraph(formatted_line, body_style))
        
        i += 1
    
    # Build PDF with progress feedback
    print(f"Building PDF with {len(elements)} elements...")
    try:
        doc.build(elements)
        print(f"PDF successfully created at: {output_pdf_path}")
    except Exception as e:
        print(f"ERROR building PDF: {e}")
        raise
    
    return output_pdf_path
