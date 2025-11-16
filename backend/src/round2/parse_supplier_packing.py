"""
Parse purchase orders and inventory receiving PDFs to extract supplier packing efficiency data.
Extracts supplier names, pallet counts, and monetary values to calculate average value per pallet.
"""

from __future__ import annotations

import csv
import re
from pathlib import Path
from typing import Dict, List, Optional

try:
    from PyPDF2 import PdfReader, errors as pdf_errors
except ImportError:
    PdfReader = None
    pdf_errors = None


PURCHASE_ORDER_DIR = Path("data/antm/purchase_orders/pdf")
INVENTORY_RECEIVING_DIR = Path("data/antm/inventory_receiving/pdf")
OUTPUT_CSV = Path("data/output/supplier_packing_efficiency.csv")


def parse_purchase_order(pdf_path: Path) -> Optional[Dict]:
    """Parse a purchase order PDF and extract supplier, PO number, and total value."""
    if PdfReader is None:
        raise RuntimeError("PyPDF2 is required for PDF parsing.")
    
    try:
        reader = PdfReader(str(pdf_path))
        text = "\n".join([page.extract_text() or "" for page in reader.pages])
    except pdf_errors.PdfReadError:
        return None
    
    # Extract PO number
    po_match = re.search(r'PO[-\s]*Number[:\s]*(PO[-\s]*\d+)', text, re.IGNORECASE)
    po_number = po_match.group(1).strip() if po_match else None
    
    # Extract supplier name
    # In the PDF structure: SUPPLIER:\nSHIP TO:\n<Company Name>\n<Address>...
    # The company name is the first line after "SHIP TO:"
    supplier_match = re.search(r'SHIP\s+TO[:\s]*\n([^\n]+)', text, re.IGNORECASE)
    if supplier_match:
        supplier = supplier_match.group(1).strip()
        # Filter out common non-supplier words
        if supplier.lower() in ['warehouse', 'wh', 'ship to', '']:
            supplier = None
    else:
        supplier = None
    
    # Alternative: Look for company name pattern before address
    if not supplier:
        # Look for line with "Inc." or similar after SUPPLIER/SHIP TO section
        company_match = re.search(r'(?:SUPPLIER|SHIP\s+TO)[:\s]*\n([A-Z][^\n]*(?:Inc\.|LLC|Corp|Company|Distributors)[^\n]*)', text, re.IGNORECASE)
        if company_match:
            supplier = company_match.group(1).strip()
    
    # Extract total value (look for "Total:" followed by dollar amount)
    total_matches = re.findall(r'Total[:\s]*\$?\s*([\d,]+\.?\d*)', text, re.IGNORECASE)
    if total_matches:
        # Sum all totals found
        try:
            total_value = sum(float(t.replace(',', '')) for t in total_matches)
        except ValueError:
            total_value = None
    else:
        total_value = None
    
    # Alternative: Look for line item totals and sum them
    if total_value is None:
        line_item_totals = re.findall(r'\$\s*([\d,]+\.?\d*)\s*\n', text)
        if line_item_totals:
            try:
                # Get the last few which are likely the totals column
                totals = [float(t.replace(',', '')) for t in line_item_totals[-10:]]
                total_value = sum(totals) if totals else None
            except ValueError:
                total_value = None
    
    if supplier and po_number:
        return {
            "po_number": po_number,
            "supplier": supplier,
            "total_value": total_value,
        }
    return None


def parse_inventory_receiving(pdf_path: Path) -> Optional[Dict]:
    """Parse an inventory receiving PDF and extract PO number, pallet count, and value."""
    if PdfReader is None:
        raise RuntimeError("PyPDF2 is required for PDF parsing.")
    
    try:
        reader = PdfReader(str(pdf_path))
        text = "\n".join([page.extract_text() or "" for page in reader.pages])
    except pdf_errors.PdfReadError:
        return None
    
    # Extract PO number
    po_match = re.search(r'PO[-\s]*Number[:\s]*(PO[-\s]*\d+)', text, re.IGNORECASE)
    po_number = po_match.group(1).strip() if po_match else None
    
    # Extract pallet count
    pallet_match = re.search(r'Pallet[-\s]*Count[:\s]*(\d+)', text, re.IGNORECASE)
    pallet_count = int(pallet_match.group(1)) if pallet_match else None
    
    # Extract total value (sum of received item values)
    # Look for "Value" column values
    value_matches = re.findall(r'\$\s*([\d,]+\.?\d*)', text)
    if value_matches:
        try:
            # Get values from the value column (usually after "Unit Cost")
            values = [float(v.replace(',', '')) for v in value_matches if float(v.replace(',', '')) > 100]
            total_value = sum(values) if values else None
        except ValueError:
            total_value = None
    else:
        total_value = None
    
    if po_number and pallet_count:
        return {
            "po_number": po_number,
            "pallet_count": pallet_count,
            "total_value": total_value,
        }
    return None


def parse_all_pdfs() -> List[Dict]:
    """Parse all purchase orders and inventory receiving PDFs, join by PO number."""
    # Parse purchase orders
    po_data: Dict[str, Dict] = {}
    print(f"Parsing purchase orders from {PURCHASE_ORDER_DIR}...")
    po_files = [f for f in PURCHASE_ORDER_DIR.iterdir() if f.suffix == '.pdf' and not f.name.startswith('._')]
    for pdf_path in po_files[:500]:  # Parse more for better accuracy
        po_info = parse_purchase_order(pdf_path)
        if po_info and po_info["po_number"]:
            po_data[po_info["po_number"]] = po_info
    
    print(f"Parsed {len(po_data)} purchase orders")
    
    # Parse inventory receiving
    rr_data: Dict[str, Dict] = {}
    print(f"Parsing inventory receiving reports from {INVENTORY_RECEIVING_DIR}...")
    rr_files = [f for f in INVENTORY_RECEIVING_DIR.iterdir() if f.suffix == '.pdf' and not f.name.startswith('._')]
    for pdf_path in rr_files[:500]:  # Parse more for better accuracy
        rr_info = parse_inventory_receiving(pdf_path)
        if rr_info and rr_info["po_number"]:
            rr_data[rr_info["po_number"]] = rr_info
    
    print(f"Parsed {len(rr_data)} inventory receiving reports")
    
    # Join PO and RR data
    joined_data: List[Dict] = []
    for po_number, po_info in po_data.items():
        if po_number in rr_data:
            rr_info = rr_data[po_number]
            if rr_info.get("pallet_count") and rr_info.get("total_value"):
                value_per_pallet = rr_info["total_value"] / rr_info["pallet_count"]
                joined_data.append({
                    "supplier": po_info.get("supplier", "Unknown"),
                    "po_number": po_number,
                    "pallet_count": rr_info["pallet_count"],
                    "total_value": rr_info["total_value"],
                    "value_per_pallet": value_per_pallet,
                })
    
    print(f"Joined {len(joined_data)} records with both PO and receiving data")
    return joined_data


def aggregate_by_supplier(joined_data: List[Dict]) -> List[Dict]:
    """Aggregate data by supplier to calculate average value per pallet."""
    supplier_stats: Dict[str, List[float]] = {}
    
    for record in joined_data:
        supplier = record["supplier"]
        value_per_pallet = record["value_per_pallet"]
        
        if supplier not in supplier_stats:
            supplier_stats[supplier] = []
        supplier_stats[supplier].append(value_per_pallet)
    
    aggregated = []
    for supplier, values in supplier_stats.items():
        if values:
            aggregated.append({
                "supplier": supplier,
                "avg_value_per_pallet": sum(values) / len(values),
                "shipment_count": len(values),
            })
    
    return sorted(aggregated, key=lambda x: x["avg_value_per_pallet"], reverse=True)


def save_to_csv(data: List[Dict], output_path: Path):
    """Save aggregated supplier data to CSV."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    with output_path.open("w", newline="", encoding="utf-8") as f:
        if not data:
            return
        
        writer = csv.DictWriter(f, fieldnames=data[0].keys())
        writer.writeheader()
        writer.writerows(data)
    
    print(f"Saved {len(data)} supplier records to {output_path}")


def main():
    """Main function to parse PDFs and generate supplier packing efficiency data."""
    if PdfReader is None:
        print("ERROR: PyPDF2 is required. Install with: pip install PyPDF2")
        return
    
    print("Starting PDF parsing for supplier packing efficiency...")
    
    # Parse all PDFs
    joined_data = parse_all_pdfs()
    
    if not joined_data:
        print("WARNING: No data extracted from PDFs")
        return
    
    # Aggregate by supplier
    aggregated = aggregate_by_supplier(joined_data)
    
    # Save to CSV
    save_to_csv(aggregated, OUTPUT_CSV)
    
    if aggregated:
        print(f"\nTop supplier: {aggregated[0]['supplier']}")
        print(f"  Average value per pallet: ${aggregated[0]['avg_value_per_pallet']:.2f}")
        print(f"  Shipment count: {aggregated[0]['shipment_count']}")


if __name__ == "__main__":
    main()

