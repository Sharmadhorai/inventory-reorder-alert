#!/usr/bin/env python3
"""
Stock Analyzer
Core logic for reading warehouse stock CSV files, identifying low/out of stock items,
and generating restock reports. Can be used as a CLI utility or imported as a module.
"""

import os
import csv
import argparse
import sys
from typing import List, Dict, Any, Tuple

def normalize_headers(headers: List[str]) -> Dict[str, str]:
    """
    Normalizes CSV headers by mapping variations to standard fields:
    - item_name
    - current_quantity
    - reorder_threshold
    """
    mapping = {}
    normalized = [h.strip().lower().replace("_", " ").replace("-", " ") for h in headers]
    
    # Try to find name header
    for i, h in enumerate(normalized):
        if "name" in h or h == "item":
            mapping["item_name"] = headers[i]
            break
    if "item_name" not in mapping and headers:
        # Fallback to first column if name not found
        mapping["item_name"] = headers[0]

    # Try to find quantity header
    for i, h in enumerate(normalized):
        if "qty" in h or "quantity" in h or "current" in h or "stock" in h or "count" in h:
            mapping["current_quantity"] = headers[i]
            break
    if "current_quantity" not in mapping and len(headers) > 1:
        # Fallback to second column
        mapping["current_quantity"] = headers[1]

    # Try to find threshold header
    for i, h in enumerate(normalized):
        if "threshold" in h or "reorder" in h or "limit" in h or "min" in h or "trigger" in h:
            mapping["reorder_threshold"] = headers[i]
            break
    if "reorder_threshold" not in mapping and len(headers) > 2:
        # Fallback to third column
        mapping["reorder_threshold"] = headers[2]

    return mapping

def safe_float(val: Any, default: float = 0.0) -> Tuple[float, str]:
    """
    Safely converts a value to float.
    Returns (converted_value, warning_message).
    """
    if val is None:
        return default, "Missing value coerced to 0"
    
    val_str = str(val).strip()
    if not val_str:
        return default, "Empty value coerced to 0"
    
    try:
        return float(val_str), ""
    except ValueError:
        return default, f"Invalid numeric value '{val_str}' coerced to 0"

def analyze_stock(file_path_or_stream) -> Dict[str, Any]:
    """
    Reads stock CSV data and returns analysis containing item lists, stats, and warnings.
    Supports either file path (str) or a file-like stream.
    """
    items = []
    warnings = []
    errors = []
    
    # Open file if file_path is a string
    should_close = False
    if isinstance(file_path_or_stream, str):
        try:
            if not os.path.exists(file_path_or_stream):
                return {
                    "status": "error",
                    "error": f"File not found: {file_path_or_stream}",
                    "items": [],
                    "summary": {},
                    "warnings": []
                }
            stream = open(file_path_or_stream, mode='r', encoding='utf-8')
            should_close = True
        except Exception as e:
            return {
                "status": "error",
                "error": f"Failed to open file: {str(e)}",
                "items": [],
                "summary": {},
                "warnings": []
            }
    else:
        stream = file_path_or_stream

    try:
        # Read with CSV DictReader
        # First read a line to check for empty file
        first_line = stream.readline()
        if not first_line:
            return {
                "status": "error",
                "error": "CSV file is empty",
                "items": [],
                "summary": {},
                "warnings": []
            }
        
        # Seek back or construct a custom iterator to process the CSV
        # We will wrap it in a string reader for ease
        stream_content = first_line + stream.read()
        reader = csv.reader(stream_content.splitlines())
        rows = list(reader)
        
        if not rows:
            return {
                "status": "error",
                "error": "No rows found in CSV",
                "items": [],
                "summary": {},
                "warnings": []
            }
            
        headers = rows[0]
        data_rows = rows[1:]
        
        header_map = normalize_headers(headers)
        
        # Check if we at least mapped headers
        required_keys = ["item_name", "current_quantity", "reorder_threshold"]
        missing_keys = [k for k in required_keys if k not in header_map]
        
        if missing_keys:
            return {
                "status": "error",
                "error": f"Could not map necessary headers in CSV. Headers found: {headers}",
                "items": [],
                "summary": {},
                "warnings": []
            }
            
        # Get actual column names in CSV
        name_col = header_map["item_name"]
        qty_col = header_map["current_quantity"]
        thresh_col = header_map["reorder_threshold"]
        
        # Find index for each column
        name_idx = headers.index(name_col)
        qty_idx = headers.index(qty_col) if qty_col in headers else -1
        thresh_idx = headers.index(thresh_col) if thresh_col in headers else -1

        for idx, row in enumerate(data_rows, start=2):
            # Check for malformed rows (wrong number of columns)
            if len(row) != len(headers):
                # Padd or truncate row to match headers length
                orig_len = len(row)
                if len(row) < len(headers):
                    row = row + [""] * (len(headers) - len(row))
                    warnings.append(f"Row {idx}: Missing columns (got {orig_len}, expected {len(headers)}). Padded with empty fields.")
                else:
                    row = row[:len(headers)]
                    warnings.append(f"Row {idx}: Extra columns (got {orig_len}, expected {len(headers)}). Truncated row.")
            
            # Extract item name
            raw_name = row[name_idx].strip() if name_idx < len(row) else ""
            item_name = raw_name
            row_warnings = []
            
            if not item_name:
                item_name = f"[Unnamed Item at Row {idx}]"
                row_warnings.append("Missing item name")
            
            # Extract and parse quantity
            raw_qty = row[qty_idx].strip() if (qty_idx >= 0 and qty_idx < len(row)) else None
            qty, qty_warn = safe_float(raw_qty, default=0.0)
            if qty_warn:
                row_warnings.append(f"Quantity: {qty_warn}")
            
            # Extract and parse threshold
            raw_thresh = row[thresh_idx].strip() if (thresh_idx >= 0 and thresh_idx < len(row)) else None
            threshold, thresh_warn = safe_float(raw_thresh, default=0.0)
            if thresh_warn:
                row_warnings.append(f"Threshold: {thresh_warn}")
                
            # Determine restock status & priority
            needs_restock = qty <= threshold
            
            # Priority logic: 
            # - Critical: qty <= 0, or qty < 25% of threshold
            # - Low: needs restock but >= 25% of threshold
            # - None: does not need restock
            if not needs_restock:
                priority_level = "None"
                status = "Healthy"
            else:
                if qty <= 0:
                    priority_level = "Critical"
                    status = "Out of Stock"
                elif threshold > 0 and (qty / threshold) < 0.25:
                    priority_level = "Critical"
                    status = "Low Stock"
                else:
                    priority_level = "Low"
                    status = "Low Stock"
                    
            # Suggest reorder to reach healthy stock level (target = 2x threshold)
            if needs_restock:
                suggested_reorder = max(1.0, (threshold * 2.0) - qty)
            else:
                suggested_reorder = 0.0
                
            # Keep clean ints if they have no decimal value
            display_qty = int(qty) if qty.is_integer() else qty
            display_thresh = int(threshold) if threshold.is_integer() else threshold
            display_suggested = int(suggested_reorder) if suggested_reorder.is_integer() else suggested_reorder
            
            if row_warnings:
                warnings.append(f"Row {idx} ({item_name}): " + "; ".join(row_warnings))
            
            items.append({
                "row_number": idx,
                "name": item_name,
                "quantity": display_qty,
                "threshold": display_thresh,
                "needs_restock": needs_restock,
                "status": status,
                "priority_level": priority_level,
                "suggested_reorder": display_suggested,
                "warnings": row_warnings
            })
            
    except Exception as e:
        return {
            "status": "error",
            "error": f"Error parsing CSV: {str(e)}",
            "items": [],
            "summary": {},
            "warnings": warnings
        }
    finally:
        if should_close:
            stream.close()

    # Calculate Summary Statistics
    total_items = len(items)
    needs_restock_count = sum(1 for item in items if item["needs_restock"])
    out_of_stock_count = sum(1 for item in items if item["status"] == "Out of Stock")
    low_stock_count = needs_restock_count - out_of_stock_count
    healthy_count = total_items - needs_restock_count
    
    summary = {
        "total_items": total_items,
        "needs_restock_count": needs_restock_count,
        "out_of_stock_count": out_of_stock_count,
        "low_stock_count": low_stock_count,
        "healthy_count": healthy_count,
        "warehouse_health_score": round((healthy_count / total_items * 100), 1) if total_items > 0 else 100.0
    }
    
    return {
        "status": "success",
        "items": items,
        "summary": summary,
        "warnings": warnings
    }

REFLECTION_NOTE = """
============================================================
FUTURE SCALE INSIGHTS (REFLECTION NOTE):
With more development time, the following scaling improvements are planned:
1. Automated Scheduling: Integrate with AP-Scheduler or Windows Task Scheduler to run at 6 AM daily.
2. Supplier API Integration: Auto-send REST requests to supplier ERPs to trigger draft purchase orders when critical.
3. Historical Consumption Tracking: Run rolling averages of sales/depletion rates to dynamically compute reorder thresholds.
4. User Audits: Implement roles and credentials (JWT-auth) for warehouse managers vs operations staff.
============================================================
"""

def format_text_report(analysis: Dict[str, Any]) -> str:
    """
    Formats the restock analysis into a human-readable text report.
    """
    summary = analysis["summary"]
    items = analysis["items"]
    warnings = analysis["warnings"]
    
    lines = []
    lines.append("=" * 75)
    lines.append("                  WAREHOUSE RESTOCK REPORT")
    lines.append("=" * 75)
    lines.append(f"Total SKUs Evaluated:   {summary['total_items']}")
    lines.append(f"Healthy Items:          {summary['healthy_count']}")
    lines.append(f"Items Needing Restock:  {summary['needs_restock_count']} (Low: {summary['low_stock_count']}, Out of Stock: {summary['out_of_stock_count']})")
    lines.append(f"Warehouse Health Score: {summary['warehouse_health_score']}%")
    lines.append("-" * 75)
    
    # Restock Needed Section
    restock_items = [item for item in items if item["needs_restock"]]
    if restock_items:
        lines.append("ITEMS REQUIRING RESTOCK:")
        lines.append(f"{'Item Name':<22} | {'Qty':<5} | {'Thresh':<6} | {'Status':<12} | {'Priority':<8} | {'Suggested Reorder':<17}")
        lines.append("-" * 75)
        for item in restock_items:
            lines.append(f"{item['name']:<22} | {item['quantity']:<5} | {item['threshold']:<6} | {item['status']:<12} | {item['priority_level']:<8} | {item['suggested_reorder']:<17}")
    else:
        lines.append("ALL ITEMS ARE HEALTHY. NO RESTOCK REQUIRED.")
        
    lines.append("-" * 75)
    
    # Warnings/Edge Cases section
    if warnings:
        lines.append("WARNINGS / PROCESSING NOTES:")
        for w in warnings:
            lines.append(f" - {w}")
        lines.append("-" * 75)
        
    lines.append(REFLECTION_NOTE)
    lines.append("Report generated automatically.")
    lines.append("=" * 75)
    
    return "\n".join(lines)

def format_csv_report(analysis: Dict[str, Any]) -> str:
    """
    Formats the restock items into a clean restock CSV format.
    """
    import io
    output = io.StringIO()
    writer = csv.writer(output)
    
    # Headers
    writer.writerow(["Item Name", "Current Quantity", "Reorder Threshold", "Status", "Priority Level", "Suggested Restock Quantity"])
    
    # Rows
    for item in analysis["items"]:
        if item["needs_restock"]:
            writer.writerow([item["name"], item["quantity"], item["threshold"], item["status"], item["priority_level"], item["suggested_reorder"]])
            
    return output.getvalue()

def main():
    parser = argparse.ArgumentParser(description="Warehouse Stock Reorder Analyzer")
    parser.add_argument("--csv", required=True, help="Path to stock CSV file to analyze")
    parser.add_argument("--report", help="Path to write the output report file (defaults to restock_report.csv in CSV format if not specified)")
    parser.add_argument("--format", choices=["txt", "csv"], default="txt", help="Format of the output report if --report is specified (default: txt)")
    
    args = parser.parse_args()
    
    if not os.path.exists(args.csv):
        print(f"Error: CSV file not found at '{args.csv}'", file=sys.stderr)
        sys.exit(1)
        
    analysis = analyze_stock(args.csv)
    
    if analysis["status"] == "error":
        print(f"Error: {analysis['error']}", file=sys.stderr)
        sys.exit(1)
        
    # Print console visual representation
    print("\n" + "=" * 75)
    print("STOCK ANALYSIS RESULTS")
    print("=" * 75)
    
    for item in analysis["items"]:
        status_marker = "[OK]"
        if item["status"] == "Out of Stock":
            status_marker = f"[OUT OF STOCK - Critical Priority]"
        elif item["status"] == "Low Stock":
            status_marker = f"[LOW STOCK - {item['priority_level']} Priority]"
            
        print(f"{item['name']:<25} Qty: {item['quantity']:<5} (Threshold: {item['threshold']:<5}) -> {status_marker} (Suggested Reorder: {item['suggested_reorder']})")
        
    print("-" * 75)
    summary = analysis["summary"]
    print(f"Total SKUs: {summary['total_items']} | "
          f"Healthy: {summary['healthy_count']} | "
          f"Needs Restock: {summary['needs_restock_count']} (Low: {summary['low_stock_count']}, Out: {summary['out_of_stock_count']})")
    print(f"Warehouse Health Score: {summary['warehouse_health_score']}%")
    print("=" * 75)
    
    if analysis["warnings"]:
        print(f"\nWarnings processed ({len(analysis['warnings'])}):")
        for warn in analysis["warnings"]:
            print(f"  * {warn}")
        print("=" * 75)
        
    # Print reflection note to terminal
    print(REFLECTION_NOTE)
    
    # Export report (defaults to restock_report.csv if --report not specified)
    report_path = args.report if args.report else "restock_report.csv"
    report_format = args.format if args.report else "csv"
    
    try:
        if report_format == "csv":
            report_content = format_csv_report(analysis)
        else:
            report_content = format_text_report(analysis)
            
        with open(report_path, "w", encoding="utf-8") as f:
            f.write(report_content)
        
        # Notify user where it saved
        if args.report:
            print(f"Report successfully saved to '{report_path}' in {report_format.upper()} format.")
        else:
            print(f"No --report path specified. Flagged items automatically written to default report: '{report_path}'")
            
    except Exception as e:
        print(f"Error saving report to '{report_path}': {str(e)}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()
