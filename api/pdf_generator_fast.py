"""
SUPER FAST PDF generation - includes images but optimized for speed
"""
from pathlib import Path
from typing import Optional
import os

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image


def convert_markdown_to_pdf(
    markdown_path: Path,
    output_pdf_path: Path,
    frames_dir: Optional[Path] = None
) -> Path:
    """
    SUPER FAST PDF with images included - optimized processing
    """
    print("🚀 FAST PDF: Starting super-fast PDF with images...")
    
    try:
        # Read markdown content
        md_content = markdown_path.read_text(encoding="utf-8")
        base_dir = markdown_path.parent
        
        print(f"🚀 FAST PDF: Base dir: {base_dir}")
        
        # Create PDF document with minimal settings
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

        lines = md_content.strip().split('\n')
        print(f"🚀 FAST PDF: Processing {len(lines)} lines...")
        
        for i, line in enumerate(lines):
            if i % 10 == 0:
                print(f"🚀 FAST PDF: Line {i}/{len(lines)}")
            
            line = line.strip()
            if not line:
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
                
            # Handle images - KEEP THEM but make fast
            elif line.startswith('![') and '](' in line and line.endswith(')'):
                try:
                    # Quick image parsing
                    path_start = line.find('(') + 1
                    path_end = line.find(')')
                    img_path_str = line[path_start:path_end]
                    
                    print(f"🖼️ PROCESSING IMAGE: {img_path_str}")
                    
                    # Resolve image path
                    if not os.path.isabs(img_path_str):
                        img_path = base_dir / img_path_str
                    else:
                        img_path = Path(img_path_str)
                    
                    print(f"🔍 CHECKING PATH: {img_path}")
                    print(f"🔍 EXISTS: {img_path.exists()}")
                    
                    if img_path.exists():
                        # Add image with reasonable size - FAST but VISIBLE
                        try:
                            # Make images bigger and more visible
                            img_element = Image(str(img_path), width=5*inch, height=3.75*inch, lazy=2)
                            elements.append(img_element)
                            print(f"✅ ADDED IMAGE: {img_path.name}")
                            
                            # Look ahead for the figure caption on the next line
                            if i + 1 < len(lines):
                                next_line = lines[i + 1].strip()
                                if next_line.startswith(('Figure ', 'figure ')):
                                    # Add minimal space before caption
                                    elements.append(Spacer(1, 2))
                                    # Add the caption immediately 
                                    elements.append(Paragraph(next_line, body_style))
                                    # Skip the next line since we just processed it
                                    lines[i + 1] = ""
                                    # Add space after caption
                                    elements.append(Spacer(1, 8))
                                else:
                                    # No caption, add normal spacing
                                    elements.append(Spacer(1, 8))
                            else:
                                # Last line, add normal spacing
                                elements.append(Spacer(1, 8))
                                
                        except Exception as img_err:
                            print(f"⚠️ IMAGE ERROR {img_path.name}: {img_err}")
                            # Still add a placeholder
                            elements.append(Paragraph(f"[Image: {img_path.name}]", body_style))
                    else:
                        print(f"❌ IMAGE NOT FOUND: {img_path}")
                        elements.append(Paragraph(f"[Image not found: {img_path_str}]", body_style))
                        
                except Exception as e:
                    print(f"❌ IMAGE PARSING ERROR: {e}")
                    # Add placeholder text
                    elements.append(Paragraph(f"[Image error: {line}]", body_style))
                    
            # Skip figure captions that are already processed with images
            elif line.startswith(('Figure ', 'figure ')):
                # Check if this line was already processed (marked as empty)
                if line:
                    # This is a standalone caption, add it normally
                    elements.append(Paragraph(line, body_style))
                    elements.append(Spacer(1, 8))
                    
            # Everything else as regular text
            else:
                if line.startswith(('1.', '2.', '3.', '4.', '5.')):
                    elements.append(Paragraph(f"• {line[2:].strip()}", body_style))
                else:
                    elements.append(Paragraph(line, body_style))
                elements.append(Spacer(1, 2))
        
        print("🚀 FAST PDF: Building document...")
        
        # Build the PDF
        doc.build(elements)
        print(f"✅ FAST PDF: Success! Generated: {output_pdf_path}")
        return output_pdf_path
        
    except Exception as e:
        print(f"❌ FAST PDF: Error: {e}")
        raise